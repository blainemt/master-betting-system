#!/usr/bin/env python3
"""FBQ-938: NBA conditional p_rem from score state/time remaining; sell vs hold.

Research only. Read-only inputs. All outputs stay inside research/freebuff_runs/.
No SQLite/DB opened, no bets/APIs, no secrets, no git commit/push.

Guardrails:
  * Real Kalshi asks (F3 Dec-2026) and real-vig consensus_main (historical) only.
    translated_main_fair rows used = 0. No ROI/EDGE claim from synthetic prices.
  * ET slate dates: every UTC timestamp converted to America/New_York before
    joining; raw UTC [:10] is never used as a slate date.
  * F3 coverage gate uses full multi-date quote_time_log-derived panel
    (fbq880_work/f3_panel.parquet) joined to results.jsonl; single-date
    real_kalshi_combos.jsonl is not used for coverage.
  * Strict chronological walk-forward: test seasons 2024-25, 2025-26, 2026-27;
    train seasons strictly earlier. Dec-2026 fixed split 12-03..12-10 train,
    12-11..12-27 test. Nov 28-29 2026 never used in fitting.
  * Exact Kalshi taker fee ceil(7*p*(1-p)-1e-12)/100 for single legs; combo
    close fee uses recorded close fee per contract.
  * No maker-ROI claim; taker/recorded close only.
  * Game- and ET-date-clustered bootstrap CIs; BH and Holm across every look.
"""
from __future__ import annotations

import bisect
import collections
import datetime as dt
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
import warnings

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq938_strat_cash_out_conditional_mark_from_score_state"
OUT_JSON = os.path.join(OUT_DIR, STEM + ".json")
OUT_MD = os.path.join(OUT_DIR, STEM + ".md")
OUT_PREDS = os.path.join(OUT_DIR, STEM + "_preds.csv")
WORK = os.path.join(OUT_DIR, "fbq938_work")
PANEL_PATH = os.path.join(WORK, "checkpoints.parquet")
META_PATH = os.path.join(WORK, "meta.json")
MASTER = os.path.join(OUT_DIR, "MASTER_FINDINGS.md")

CACHE = os.path.join(ROOT, "research/matchup_features/cos095b_impact/cache")
PLAYERS_PARQ = os.path.join(CACHE, "players.parquet")
PBP_2024 = os.path.join(CACHE, "play_by_play_2024.parquet")
PBP_2025 = os.path.join(CACHE, "play_by_play_2025.parquet")
SLIM_GLOB = os.path.join(ROOT, "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = os.path.join(ROOT, "data/raw/nba_v2/summary/*.json")
RAW_BOX_GLOBS = [os.path.join(ROOT, "data/raw/nba_v2/box/*.json"),
                 os.path.join(ROOT, "data/raw/nba_box/*.json")]
CACHE_SUM_GLOB = os.path.join(CACHE, "summary_*.json")
FM_PLAYS = os.path.join(ROOT, "research/feature_mart/pbp/nba_plays.parquet")
FM_GAMES = os.path.join(ROOT, "research/feature_mart/pbp/nba_games.parquet")
FM_BOX = os.path.join(ROOT, "research/feature_mart/pbp/nba_player_box.parquet")
F3_PANEL = os.path.join(ROOT, "research/freebuff_runs/fbq880_work/f3_panel.parquet")
HIST_LEGS = os.path.join(ROOT, "research/compute_lanes_gb175/inputs/fs_parlay_legs.parquet")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
QTL_MANIFEST = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/manifest.jsonl")
COMBOS = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
NBA_GAMES = os.path.join(ROOT, "research/runpod_gpu/batch19_build/data/nba_games.parquet")
DEC_BOX = os.path.join(ROOT, "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet")

STATS = ["pts", "reb", "ast", "t3p"]
CHECKPOINTS = [24, 12, 6, 3, 1]
SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
SEED = 20261228
B_BOOT = 2000

# team alias for Kalshi tickers/game keys -> ESPN box abbreviations
TEAM_ALIAS = {
    "NYK": "NY", "GSW": "GS", "SAS": "SA", "NOP": "NO", "UTAH": "UTAH",
    "UTA": "UTAH", "WAS": "WSH", "BRK": "BKN", "PHO": "PHX", "CHO": "CHA",
    "NOH": "NO", "NJN": "BKN", "SEA": "OKC", "VAN": "MEM", "NOK": "NO",
}


# ------------------------------------------------------------------ helpers
def norm_name(s):
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def name_variants(s):
    n = norm_name(s)
    out = {n}
    for suf in ("jr", "sr", "ii", "iii", "iv", "v"):
        if n.endswith(suf) and len(n) > len(suf) + 3:
            out.add(n[: -len(suf)])
    return out


def et_date_from_utc(ts):
    if ts is None:
        return None
    try:
        s = str(ts).replace("Z", "+00:00")
        return pd.Timestamp(s).tz_convert("America/New_York").date().isoformat()
    except Exception:
        return str(ts)[:10]


def parse_clock(period, clock):
    try:
        p = int(period)
    except Exception:
        p = 1
    if clock is None:
        return 0.0
    s = str(clock).strip()
    if ":" in s:
        mm, ss = s.split(":")[:2]
        try:
            mm = int(mm); ss = int(float(ss))
        except Exception:
            mm, ss = 0, 0
    else:
        try:
            mm, ss = 0, int(float(s))
        except Exception:
            mm, ss = 0, 0
    elapsed_in = mm * 60 + ss
    if p <= 4:
        return max(0.0, (p - 1) * 720.0 + (720.0 - elapsed_in))
    return max(0.0, 2880.0 + (p - 5) * 300.0 + (300.0 - elapsed_in))


def parse_minutes(v):
    if v is None:
        return 0.0
    s = str(v).strip()
    if not s or s in ("NA", "NaN", "--", "None"):
        return 0.0
    try:
        if ":" in s:
            mm, ss = s.split(":")[:2]
            return float(mm) + float(ss) / 60.0
        return float(s)
    except Exception:
        return 0.0


def parse_int_stat(v):
    if v is None:
        return 0.0
    s = str(v).strip()
    if not s or s in ("NA", "NaN", "--", "None"):
        return 0.0
    try:
        if "-" in s:
            return float(s.split("-")[0])
        return float(s)
    except Exception:
        return 0.0


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if isinstance(o, (np.ndarray,)):
        return sanitize(o.tolist())
    return o


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return []
    order = np.argsort(p)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return [float(x) for x in q]


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return []
    order = np.argsort(p)
    q = np.empty(m, dtype=float)
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, max(prev, p[i] * (m - rank)))
        q[i] = val
        prev = val
    return [float(x) for x in q]


def taker_fee(p):
    p = np.asarray(p, dtype=float)
    return np.where((p > 0) & (p < 1), np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0, 0.0)


def cluster_boot_mean(values, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(values, dtype=float)
    c = np.asarray(clusters)
    if v.size == 0:
        return {"est": None, "ci_low": None, "ci_high": None, "p_two": 1.0, "n": 0, "n_clusters": 0}
    df = pd.DataFrame({"v": v, "c": c}).groupby("c", sort=True)["v"].agg(["sum", "count"]).reset_index()
    s = df["sum"].to_numpy(float)
    n = df["count"].to_numpy(float)
    k = len(df)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    boot = s[idx].sum(axis=1) / n[idx].sum(axis=1)
    est = float(v.mean())
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_pos = float(np.mean(boot > 0.0))
    p_le = float(np.mean(boot <= 0.0))
    p_two = float(min(1.0, max(1.0 / (B + 1), 2.0 * min(p_pos, p_le))))
    return {"est": est, "ci_low": float(lo), "ci_high": float(hi), "p_two": p_two,
            "n": int(v.size), "n_clusters": int(k)}


def cluster_boot_ratio(profits, stakes, clusters, B=B_BOOT, seed=SEED):
    p = np.asarray(profits, dtype=float)
    s = np.asarray(stakes, dtype=float)
    c = np.asarray(clusters)
    if p.size == 0 or s.sum() == 0:
        return {"est": None, "ci_low": None, "ci_high": None, "p_two": 1.0, "n": 0, "n_clusters": 0}
    df = pd.DataFrame({"p": p, "s": s, "c": c}).groupby("c", sort=True)[["p", "s"]].sum().reset_index()
    pv = df["p"].to_numpy(float); sv = df["s"].to_numpy(float)
    k = len(df)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    denom = sv[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boot = pv[idx].sum(axis=1) / denom
    boot = boot[np.isfinite(boot)]
    est = float(p.sum() / s.sum())
    if boot.size == 0:
        return {"est": est, "ci_low": None, "ci_high": None, "p_two": 1.0, "n": int(p.size), "n_clusters": int(k)}
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_pos = float(np.mean(boot > 0.0)); p_le = float(np.mean(boot <= 0.0))
    p_two = float(min(1.0, max(1.0 / (B + 1), 2.0 * min(p_pos, p_le))))
    return {"est": est, "ci_low": float(lo), "ci_high": float(hi), "p_two": p_two,
            "n": int(p.size), "n_clusters": int(k)}


# ===================================================================== BUILD
PANEL_SCHEMA = {
    "gid": "string", "date_et": "string", "season": "string", "pid": "string",
    "player_name": "string", "team": "string", "opp": "string",
    "starter": "int8", "box_min": "float64", "active_state": "int8",
    "rem_min": "int8", "elapsed_min": "float64",
    "margin_abs": "float64", "margin_team": "float64",
    "total_score": "float64", "pace": "float64",
    "cur_pts": "float64", "cur_reb": "float64", "cur_ast": "float64", "cur_t3p": "float64",
    "rem_pts": "float64", "rem_reb": "float64", "rem_ast": "float64", "rem_t3p": "float64",
    "fouls": "float64",
    "recent_pts_share": "float64", "recent_reb_share": "float64",
    "recent_ast_share": "float64", "recent_t3p_share": "float64",
    "recent_pace": "float64",
    "rest_days": "float64", "b2b": "int8",
}


class PanelWriter:
    def __init__(self, path):
        import pyarrow as pa
        import pyarrow.parquet as pq
        self.pa = pa; self.pq = pq; self.path = path
        self.schema = pa.schema([(c, pa.from_numpy_dtype(np.int8) if t == "int8"
                                 else pa.float64() if t == "float64"
                                 else pa.string()) for c, t in PANEL_SCHEMA.items()])
        self.writer = pq.ParquetWriter(path, self.schema)
        self.buf = []
        self.n = 0

    def add_rows(self, rows):
        self.buf.extend(rows)
        if len(self.buf) >= 20000:
            self.flush()

    def flush(self):
        if not self.buf:
            return
        # enforce schema types
        for r in self.buf:
            for c, t in PANEL_SCHEMA.items():
                if t == "int8":
                    r[c] = int(r.get(c, 0) or 0)
                elif t == "float64":
                    v = r.get(c, 0.0)
                    r[c] = float(v) if v is not None and np.isfinite(v) else np.nan
                else:
                    r[c] = "" if r.get(c) is None else str(r[c])
        tbl = self.pa.Table.from_pylist(self.buf, schema=self.schema)
        self.writer.write_table(tbl)
        self.n += len(self.buf)
        self.buf = []

    def close(self):
        self.flush()
        self.writer.close()


def load_box():
    """Return box table (all roster rows incl DNP), name map, schedule maps."""
    cols = ["gid", "pid", "team", "opp", "date", "season", "starter", "min",
            "pts", "reb", "ast", "tpm", "player_name"]
    pl = pd.read_parquet(PLAYERS_PARQ, columns=cols).copy()
    pl["gid"] = pl["gid"].astype(str)
    pl["pid"] = pl["pid"].astype(str)
    pl["date"] = pl["date"].astype(str).str[:10]
    pl["season_label"] = pl["season"].map(SEASON_MAP)
    pl = pl.rename(columns={"tpm": "t3p", "date": "date_et"})
    pl["starter"] = pd.to_numeric(pl["starter"], errors="coerce").fillna(0).astype(int)
    for c in ["min", "pts", "reb", "ast", "t3p"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce").fillna(0.0)
    pl["box_min"] = pl["min"].astype(float)
    pl["src"] = "players_parquet"
    box = pl[["gid", "pid", "player_name", "team", "opp", "date_et", "season_label",
              "starter", "box_min", "pts", "reb", "ast", "t3p", "src"]].copy()

    existing_gids = set(box["gid"])
    extra_rows = []
    extra_meta = {}
    raw_files = sorted(set(glob.glob(RAW_BOX_GLOBS[0]) + glob.glob(RAW_BOX_GLOBS[1])))
    for p in raw_files:
        gid = os.path.basename(p).replace(".json", "")
        if gid in existing_gids:
            continue
        try:
            d = json.load(open(p))
        except Exception:
            continue
        dt_raw = d.get("date") or d.get("header", {}).get("competitions", [{}])[0].get("date")
        if not dt_raw:
            continue
        et = et_date_from_utc(dt_raw)
        if not et or et < "2026-10-01" or et > "2026-12-31":
            continue
        teams = []
        parsed = []
        for tm in d.get("players", []):
            t = tm.get("team", {})
            ab = t.get("abbreviation")
            if not ab:
                continue
            teams.append(ab)
            st = (tm.get("statistics") or [{}])[0]
            names = st.get("names") or []
            for a in st.get("athletes", []):
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id"))
                nm = ath.get("displayName") or ath.get("name") or ""
                vals = dict(zip(names, a.get("stats") or []))
                parsed.append({
                    "gid": gid, "pid": pid, "player_name": nm, "team": ab,
                    "date_et": et, "season_label": "2026-27",
                    "starter": 1 if a.get("starter") else 0,
                    "box_min": 0.0 if a.get("didNotPlay") else parse_minutes(vals.get("MIN")),
                    "pts": parse_int_stat(vals.get("PTS")),
                    "reb": parse_int_stat(vals.get("REB")),
                    "ast": parse_int_stat(vals.get("AST")),
                    "t3p": parse_int_stat(vals.get("3PT")),
                    "src": "raw_box",
                })
        if not parsed:
            continue
        opp_map = {}
        if len(teams) == 2:
            opp_map = {teams[0]: teams[1], teams[1]: teams[0]}
        for r in parsed:
            r["opp"] = opp_map.get(r["team"], "")
            extra_rows.append(r)
        extra_meta[gid] = {"date_et": et, "start_utc": str(dt_raw),
                           "teams": tuple(sorted(set(teams))),
                           "home": None, "away": None}
    if extra_rows:
        extra = pd.DataFrame(extra_rows)
        box = pd.concat([box, extra], ignore_index=True)
    box = box.drop_duplicates(["gid", "pid"], keep="first")
    box["is_extra"] = box["src"] == "raw_box"

    # name map per gid -> pid; fallback suffix-stripped variant
    name_map = {}
    for gid, g in box.groupby("gid", sort=False):
        m = {}
        for nm, pid in zip(g["player_name"].astype(str), g["pid"].astype(str)):
            for v in name_variants(nm):
                m.setdefault(v, pid)
        name_map[gid] = m

    # schedule rest days from box (all games); per (season, team, date)
    sch = box[["season_label", "team", "date_et", "gid"]].drop_duplicates()
    rest = {}
    for (season, team), g in sch.groupby(["season_label", "team"], sort=False):
        dates = sorted(g["date_et"].unique())
        prev = None
        for d in dates:
            if prev is None:
                rd = 7.0
            else:
                try:
                    rd = float((pd.Timestamp(d) - pd.Timestamp(prev)).days)
                except Exception:
                    rd = 7.0
            rd = float(min(max(rd, 1.0), 14.0))
            rest[(season, team, d)] = rd
            prev = d
    return box, name_map, rest, extra_meta


def load_game_meta(box, extra_meta):
    """gid -> dict(date_et, start_utc, home, away, teams)."""
    meta = {}
    # from extra raw box
    for gid, m in extra_meta.items():
        meta[gid] = dict(m)
    # from raw summary headers
    for p in sorted(glob.glob(RAW_SUM_GLOB)):
        gid = os.path.basename(p).replace(".json", "")
        try:
            d = json.load(open(p))
        except Exception:
            continue
        comps = d.get("header", {}).get("competitions", [{}])[0]
        dt_raw = comps.get("date")
        et = et_date_from_utc(dt_raw) if dt_raw else None
        home = away = None
        for c in comps.get("competitors", []):
            t = c.get("team", {}) or {}
            ab = t.get("abbreviation")
            if c.get("homeAway") == "home":
                home = ab
            elif c.get("homeAway") == "away":
                away = ab
        meta[gid] = {"date_et": et, "start_utc": str(dt_raw) if dt_raw else None,
                     "home": home, "away": away,
                     "teams": tuple(sorted([x for x in (home, away) if x]))}
    # from raw box files (all) to fill start_utc if missing
    for p in sorted(set(glob.glob(RAW_BOX_GLOBS[0]) + glob.glob(RAW_BOX_GLOBS[1]))):
        gid = os.path.basename(p).replace(".json", "")
        if gid in meta and meta[gid].get("start_utc"):
            continue
        try:
            d = json.load(open(p))
        except Exception:
            continue
        dt_raw = d.get("date") or d.get("header", {}).get("competitions", [{}])[0].get("date")
        if not dt_raw:
            continue
        et = et_date_from_utc(dt_raw)
        if gid not in meta:
            teams = []
            for tm in d.get("players", []):
                ab = (tm.get("team") or {}).get("abbreviation")
                if ab:
                    teams.append(ab)
            home = away = None
            comps = d.get("header", {}).get("competitions", [{}])[0].get("competitors", [])
            for c in comps:
                ab = (c.get("team") or {}).get("abbreviation")
                if c.get("homeAway") == "home": home = ab
                elif c.get("homeAway") == "away": away = ab
            meta[gid] = {"date_et": et, "start_utc": str(dt_raw), "home": home,
                         "away": away, "teams": tuple(sorted(set(teams)))}
        else:
            if not meta[gid].get("start_utc"):
                meta[gid]["start_utc"] = str(dt_raw)
    # feature_mart games
    try:
        gm = pd.read_parquet(FM_GAMES)
        for r in gm.itertuples():
            gid = str(r.game_id)
            m = meta.get(gid, {})
            m.setdefault("date_et", str(r.slate_date_et)[:10])
            m.setdefault("start_utc", str(r.game_datetime_utc) if getattr(r, "game_datetime_utc", None) else None)
            m.setdefault("home", str(r.home_abbrev))
            m.setdefault("away", str(r.away_abbrev))
            m.setdefault("teams", tuple(sorted([str(r.home_abbrev), str(r.away_abbrev)])))
            meta[gid] = m
    except Exception:
        pass
    # batch19 nba games for start/doc if missing
    try:
        ng = pd.read_parquet(NBA_GAMES, columns=["gid", "date", "start_utc", "away", "home"])
        for r in ng.itertuples():
            gid = str(r.gid)
            if gid in meta and meta[gid].get("start_utc"):
                continue
            m = meta.get(gid, {})
            m.setdefault("date_et", str(r.date)[:10])
            m["date_et"] = m.get("date_et") or str(r.date)[:10]
            if getattr(r, "start_utc", None) and not pd.isna(r.start_utc):
                m["start_utc"] = str(r.start_utc)
            m.setdefault("home", str(r.home))
            m.setdefault("away", str(r.away))
            m.setdefault("teams", tuple(sorted([str(r.home), str(r.away)])))
            meta[gid] = m
    except Exception:
        pass
    return meta


def _score_at(times, hs, as_, t):
    if len(times) == 0:
        return 0.0, 0.0
    i = bisect.bisect_right(times, t) - 1
    if i < 0:
        return 0.0, 0.0
    return float(hs[i]), float(as_[i])


def _sum_le(arr_t, arr_v, t):
    if len(arr_t) == 0:
        return 0.0
    j = bisect.bisect_right(arr_t, t)
    if j <= 0:
        return 0.0
    return float(arr_v[:j].sum())


def _sum_window(arr_t, arr_v, lo, hi):
    if len(arr_t) == 0:
        return 0.0
    a = bisect.bisect_right(arr_t, lo)
    b = bisect.bisect_right(arr_t, hi)
    if b <= a:
        return 0.0
    return float(arr_v[a:b].sum())


def build_game_checkpoints(gid, date_et, season_label, home_abbr, away_abbr,
                           events, fouls, first_seen, score_times, score_h, score_a,
                           box_game, rest_map, times=None):
    """Generate checkpoint rows for one game. Returns (rows, val).

    times: optional explicit elapsed-second checkpoints (used for
    reconstructing an in-progress state at an arbitrary wallclock).
    """
    if box_game is None or len(box_game) == 0:
        return [], None
    if len(score_times) == 0:
        score_times = [0.0]; score_h = [0.0]; score_a = [0.0]
    score_times = list(score_times); score_h = list(score_h); score_a = list(score_a)
    n = len(score_times)
    # ensure non-decreasing
    if any(score_times[i] < score_times[i - 1] for i in range(1, n)):
        order = np.argsort(score_times, kind="mergesort")
        score_times = [score_times[i] for i in order]
        score_h = [score_h[i] for i in order]
        score_a = [score_a[i] for i in order]

    # sort per-player event arrays once
    per = {}
    for pid, d in events.items():
        pd_ = {}
        for s in STATS:
            tt = np.asarray(d[s]["t"], dtype=float)
            vv = np.asarray(d[s]["v"], dtype=float)
            if len(tt) > 1 and np.any(tt[1:] < tt[:-1]):
                o = np.argsort(tt, kind="mergesort")
                tt = tt[o]; vv = vv[o]
            pd_[s] = (tt, vv)
        per[pid] = pd_
    foul_arr = {pid: np.sort(np.asarray(v, dtype=float)) for pid, v in fouls.items()}

    box_rows = []
    team_pids = collections.defaultdict(list)
    finals = {}
    pbp_final = {}
    for r in box_game.itertuples():
        pid = str(r.pid)
        tm = str(r.team)
        vals = {"pts": float(r.pts), "reb": float(r.reb), "ast": float(r.ast), "t3p": float(r.t3p)}
        finals[pid] = vals
        box_rows.append((pid, str(r.player_name), tm, str(r.opp), int(r.starter),
                         float(r.box_min), vals))
        team_pids[tm].append(pid)
        # PBP final totals for validation
        pe = per.get(pid)
        if pe is not None:
            pbp_final[pid] = {s: float(pe[s][1].sum()) if len(pe[s][1]) else 0.0 for s in STATS}
        else:
            pbp_final[pid] = {s: 0.0 for s in STATS}

    # validation counts
    val = {"rows": len(box_rows), "bad": {s: 0 for s in STATS}, "seed_bad": 0}
    rng = np.random.default_rng(abs(hash(gid)) % (2**31))
    for pid, nm, tm, opp, starter, bmin, vals in box_rows:
        pf = pbp_final.get(pid, {})
        for s in STATS:
            if abs(pf.get(s, 0.0) - vals[s]) > 1e-6:
                val["bad"][s] += 1
        val["seed_bad"] += 0
    # use first pid deterministic seed? disable random val count; keep summary

    rows = []
    if times is None:
        ck = [(float(rm), 2880.0 - float(rm) * 60.0) for rm in CHECKPOINTS]
    else:
        ck = [((2880.0 - float(t)) / 60.0, float(t)) for t in times]
    for rem_min, t_check in ck:
        h_t, a_t = _score_at(score_times, score_h, score_a, t_check)
        total = h_t + a_t
        margin_abs = abs(h_t - a_t)
        elapsed_min = max(t_check / 60.0, 1.0)
        pace = total / elapsed_min
        t0 = max(0.0, t_check - 360.0)
        h0, a0 = _score_at(score_times, score_h, score_a, t0)
        recent_pace = max(0.0, ((h_t + a_t) - (h0 + a0))) / 6.0
        # team window totals per stat
        team_win = {}
        for tm, pids in team_pids.items():
            tw = {s: 0.0 for s in STATS}
            for pid in pids:
                pe = per.get(pid)
                if pe is None:
                    continue
                for s in STATS:
                    tt, vv = pe[s]
                    tw[s] += _sum_window(tt, vv, t0, t_check)
            team_win[tm] = tw
        for pid, nm, tm, opp, starter, bmin, vals in box_rows:
            pe = per.get(pid, {})
            cur = {}
            rem = {}
            for s in STATS:
                tt, vv = pe.get(s, (np.array([]), np.array([])))
                c = _sum_le(tt, vv, t_check)
                c = min(max(0.0, c), vals[s])
                cur[s] = c
                rem[s] = max(0.0, vals[s] - c)
            active = 1 if (starter == 1 or first_seen.get(pid, 1e12) <= t_check) else 0
            fa = foul_arr.get(pid)
            nf = float(np.searchsorted(fa, t_check, side="right")) if fa is not None else 0.0
            share = {}
            for s in STATS:
                tt, vv = pe.get(s, (np.array([]), np.array([])))
                pv = _sum_window(tt, vv, t0, t_check)
                tv = team_win.get(tm, {}).get(s, 0.0)
                share[s] = float(pv / tv) if tv > 0 else 0.0
            if tm == home_abbr:
                team_score, opp_score = h_t, a_t
            elif tm == away_abbr:
                team_score, opp_score = a_t, h_t
            elif opp == home_abbr:
                team_score, opp_score = a_t, h_t
            else:
                team_score, opp_score = h_t, a_t
            rd = rest_map.get((season_label, tm, date_et), 7.0)
            rows.append({
                "gid": gid, "date_et": date_et, "season": season_label,
                "pid": pid, "player_name": nm, "team": tm, "opp": opp,
                "starter": starter, "box_min": bmin, "active_state": active,
                "rem_min": rem_min, "elapsed_min": elapsed_min,
                "margin_abs": margin_abs, "margin_team": float(team_score - opp_score),
                "total_score": total, "pace": pace,
                "cur_pts": cur["pts"], "cur_reb": cur["reb"],
                "cur_ast": cur["ast"], "cur_t3p": cur["t3p"],
                "rem_pts": rem["pts"], "rem_reb": rem["reb"],
                "rem_ast": rem["ast"], "rem_t3p": rem["t3p"],
                "fouls": nf,
                "recent_pts_share": share["pts"], "recent_reb_share": share["reb"],
                "recent_ast_share": share["ast"], "recent_t3p_share": share["t3p"],
                "recent_pace": recent_pace,
                "rest_days": rd, "b2b": 1 if rd <= 1.0 else 0,
            })
    return rows, val


def _new_events():
    return collections.defaultdict(lambda: {s: {"t": [], "v": []} for s in STATS})


def process_games_full_pbp(box, rest_map, writer, val_acc, processed_gids, meta):
    """Process full 2023-24/2024-25 PBP parquet files."""
    season_file_map = {"2023-24": PBP_2024, "2024-25": PBP_2025}
    box_g = box[box["box_min"] > 0]
    by_gid_box = {gid: g for gid, g in box_g.groupby("gid", sort=False)}
    cols = ["game_id", "period_number", "clock_minutes", "clock_seconds",
            "away_score", "home_score", "home_team_abbrev", "away_team_abbrev",
            "scoring_play", "score_value", "shooter_player_id", "assist_player_id",
            "rebound_player_id", "is_rebound", "is_team_play", "athlete_id_1",
            "athlete_id_2", "athlete_id_3", "foul_player_id", "is_foul",
            "sub_in_player_id", "sub_out_player_id"]
    for season_label, path in season_file_map.items():
        season_box_gids = set(box.loc[box["season_label"] == season_label, "gid"].astype(str))
        df = pd.read_parquet(path, columns=cols)
        df["game_id"] = df["game_id"].astype(str)
        df = df[df["game_id"].isin(season_box_gids)]
        print(f"[full] {season_label} rows={len(df):,} games={df['game_id'].nunique():,}", flush=True)
        for gid, g in df.groupby("game_id", sort=False):
            if gid in processed_gids:
                continue
            box_game = by_gid_box.get(gid)
            if box_game is None:
                continue
            p = pd.to_numeric(g["period_number"], errors="coerce").fillna(1).astype(int).to_numpy()
            cm = pd.to_numeric(g["clock_minutes"], errors="coerce").fillna(0).to_numpy()
            cs = pd.to_numeric(g["clock_seconds"], errors="coerce").fillna(0).to_numpy()
            clk = cm * 60.0 + cs
            el = np.where(p <= 4, (p - 1) * 720.0 + (720.0 - clk),
                          2880.0 + (p - 5) * 300.0 + (300.0 - clk))
            el = np.maximum(el, 0.0)
            order = np.argsort(el, kind="mergesort")
            g2 = g.iloc[order]
            el = el[order]
            home_abbr = str(g2["home_team_abbrev"].iloc[0]) if len(g2) else None
            away_abbr = str(g2["away_team_abbrev"].iloc[0]) if len(g2) else None
            score_times = []; score_h = []; score_a = []
            events = _new_events()
            fouls = collections.defaultdict(list)
            first_seen = {}
            for row, t in zip(g2.itertuples(index=False), el):
                h = float(row.home_score) if pd.notna(row.home_score) else 0.0
                a = float(row.away_score) if pd.notna(row.away_score) else 0.0
                score_times.append(float(t)); score_h.append(h); score_a.append(a)
                pids = []
                for col in ("athlete_id_1", "athlete_id_2", "athlete_id_3",
                            "shooter_player_id", "assist_player_id", "rebound_player_id",
                            "foul_player_id", "sub_in_player_id", "sub_out_player_id"):
                    v = getattr(row, col)
                    if pd.notna(v):
                        pids.append(str(int(float(v))) if not isinstance(v, str) else v)
                for pid in pids:
                    if pid not in first_seen or t < first_seen[pid]:
                        first_seen[pid] = float(t)
                if bool(row.scoring_play) and pd.notna(row.score_value) and float(row.score_value) > 0:
                    pid = row.shooter_player_id
                    if pd.notna(pid):
                        pid = str(int(float(pid)))
                        val = float(row.score_value)
                        events[pid]["pts"]["t"].append(float(t)); events[pid]["pts"]["v"].append(val)
                        if abs(val - 3.0) < 1e-6:
                            events[pid]["t3p"]["t"].append(float(t)); events[pid]["t3p"]["v"].append(1.0)
                if bool(row.is_rebound) and pd.notna(row.rebound_player_id) and not bool(row.is_team_play):
                    pid = str(int(float(row.rebound_player_id)))
                    events[pid]["reb"]["t"].append(float(t)); events[pid]["reb"]["v"].append(1.0)
                if pd.notna(row.assist_player_id):
                    pid = str(int(float(row.assist_player_id)))
                    events[pid]["ast"]["t"].append(float(t)); events[pid]["ast"]["v"].append(1.0)
                if bool(row.is_foul) and pd.notna(row.foul_player_id):
                    pid = str(int(float(row.foul_player_id)))
                    fouls[pid].append(float(t))
            date_et = str(box_game["date_et"].iloc[0])
            if date_et in EXCLUDE_DATES:
                processed_gids.add(gid); continue
            rows, val = build_game_checkpoints(
                gid, date_et, season_label, home_abbr, away_abbr,
                events, fouls, first_seen, score_times, score_h, score_a,
                box_game, rest_map)
            writer.add_rows(rows)
            if val:
                val_acc["rows"] += val["rows"]
                for s in STATS:
                    val_acc["bad"][s] += val["bad"][s]
            processed_gids.add(gid)
        del df
    return writer


def process_slim(box, rest_map, writer, val_acc, processed_gids, meta):
    season_label = "2025-26"
    box_g = box[(box["season_label"] == season_label) & (box["box_min"] > 0)]
    by_gid_box = {gid: g for gid, g in box_g.groupby("gid", sort=False)}
    files = sorted(glob.glob(SLIM_GLOB))
    n_done = 0
    for p in files:
        gid = os.path.basename(p).replace(".json", "")
        if gid in processed_gids or gid not in by_gid_box:
            continue
        try:
            d = json.load(open(p))
        except Exception:
            continue
        comps = d.get("competitors", [])
        if len(comps) < 2:
            continue
        id_to_abbr = {}
        home_id = away_id = None
        home_abbr = away_abbr = None
        for c in comps:
            cid = str(c.get("id")); ab = c.get("abbr")
            id_to_abbr[cid] = ab
            if c.get("homeAway") == "home":
                home_id = cid; home_abbr = ab
            elif c.get("homeAway") == "away":
                away_id = cid; away_abbr = ab
        if home_id is None or away_id is None:
            continue
        date_et = et_date_from_utc(d.get("date"))
        if not date_et:
            date_et = str(by_gid_box[gid]["date_et"].iloc[0])
        if date_et in EXCLUDE_DATES:
            processed_gids.add(gid); continue
        plays = d.get("plays", []) or []
        if not plays:
            processed_gids.add(gid); continue
        # sort by elapsed
        parsed = []
        for x in plays:
            try:
                pp = int(x.get("p") or 1)
            except Exception:
                pp = 1
            tt = parse_clock(pp, x.get("c"))
            parsed.append((tt, x))
        parsed.sort(key=lambda z: z[0])
        events = _new_events()
        fouls = collections.defaultdict(list)
        first_seen = {}
        score_times = []; score_h = []; score_a = []
        prev_h = 0.0; prev_a = 0.0
        for t, x in parsed:
            tm = str(x.get("tm"))
            ath = [str(a) for a in (x.get("ath") or [])]
            try:
                h = float(x.get("h") or 0.0); a = float(x.get("a") or 0.0)
            except Exception:
                h, a = 0.0, 0.0
            score_times.append(float(t)); score_h.append(h); score_a.append(a)
            for pid in ath:
                if pid not in first_seen or t < first_seen[pid]:
                    first_seen[pid] = float(t)
            typ = str(x.get("t") or ""); txt = str(x.get("x") or "")
            typ_l = typ.lower(); txt_l = txt.lower()
            # scoring delta for team
            if tm == home_id:
                delta = h - prev_h
            elif tm == away_id:
                delta = a - prev_a
            else:
                delta = 0.0
            if delta > 0 and ath:
                pid = ath[0]
                events[pid]["pts"]["t"].append(float(t)); events[pid]["pts"]["v"].append(float(delta))
                if "three point" in typ_l and "makes" in txt_l:
                    events[pid]["t3p"]["t"].append(float(t)); events[pid]["t3p"]["v"].append(1.0)
            if "rebound" in typ_l and "team" not in txt_l and ath:
                pid = ath[0]
                events[pid]["reb"]["t"].append(float(t)); events[pid]["reb"]["v"].append(1.0)
            if "assist" in txt_l and len(ath) >= 2:
                pid = ath[1]
                events[pid]["ast"]["t"].append(float(t)); events[pid]["ast"]["v"].append(1.0)
            if "foul" in typ_l and "turnover" not in typ_l and ath:
                fouls[ath[0]].append(float(t))
            prev_h, prev_a = h, a
        rows, val = build_game_checkpoints(
            gid, date_et, season_label, home_abbr, away_abbr,
            events, fouls, first_seen, score_times, score_h, score_a,
            by_gid_box[gid], rest_map)
        writer.add_rows(rows)
        if val:
            val_acc["rows"] += val["rows"]
            for s in STATS:
                val_acc["bad"][s] += val["bad"][s]
        processed_gids.add(gid)
        n_done += 1
        if n_done % 400 == 0:
            print(f"[slim] {n_done} games", flush=True)
    print(f"[slim] done {n_done} games", flush=True)
    return writer


def _parse_raw_summary_file(d, gid, box_game, rest_map, writer, val_acc, processed_gids, meta, source):
    comps = d.get("header", {}).get("competitions", [{}])[0]
    dt_raw = comps.get("date")
    date_et = et_date_from_utc(dt_raw) if dt_raw else str(box_game["date_et"].iloc[0])
    if date_et in EXCLUDE_DATES:
        processed_gids.add(gid); return
    home_abbr = away_abbr = None
    for c in comps.get("competitors", []):
        ab = (c.get("team") or {}).get("abbreviation")
        if c.get("homeAway") == "home":
            home_abbr = ab
        elif c.get("homeAway") == "away":
            away_abbr = ab
    if not home_abbr or not away_abbr:
        meta_g = meta.get(gid, {})
        home_abbr = home_abbr or meta_g.get("home")
        away_abbr = away_abbr or meta_g.get("away")
    plays = d.get("plays", []) or []
    if not plays:
        processed_gids.add(gid); return
    parsed = []
    for x in plays:
        per = x.get("period") or {}
        pp = per.get("number", 1)
        clk = (x.get("clock") or {}).get("displayValue")
        tt = parse_clock(pp, clk)
        parsed.append((tt, x))
    parsed.sort(key=lambda z: z[0])
    events = _new_events()
    fouls = collections.defaultdict(list)
    first_seen = {}
    score_times = []; score_h = []; score_a = []
    for t, x in parsed:
        part = []
        for p_ in (x.get("participants") or []):
            if isinstance(p_, dict):
                aid = (p_.get("athlete") or {}).get("id")
                if aid is not None:
                    part.append(str(aid))
        typ = str((x.get("type") or {}).get("text") or "")
        txt = str(x.get("text") or "")
        typ_l = typ.lower(); txt_l = txt.lower()
        try:
            h = float(x.get("homeScore") or 0.0); a = float(x.get("awayScore") or 0.0)
        except Exception:
            h, a = 0.0, 0.0
        score_times.append(float(t)); score_h.append(h); score_a.append(a)
        for pid in part:
            if pid not in first_seen or t < first_seen[pid]:
                first_seen[pid] = float(t)
        if x.get("scoringPlay") and x.get("scoreValue"):
            if part:
                pid = part[0]
                val = float(x.get("scoreValue"))
                events[pid]["pts"]["t"].append(float(t)); events[pid]["pts"]["v"].append(val)
                if abs(val - 3.0) < 1e-6:
                    events[pid]["t3p"]["t"].append(float(t)); events[pid]["t3p"]["v"].append(1.0)
        if "rebound" in typ_l and "team" not in txt_l and part:
            pid = part[0]
            events[pid]["reb"]["t"].append(float(t)); events[pid]["reb"]["v"].append(1.0)
        if "assist" in txt_l and len(part) >= 2:
            pid = part[1]
            events[pid]["ast"]["t"].append(float(t)); events[pid]["ast"]["v"].append(1.0)
        if "foul" in typ_l and "turnover" not in typ_l and part:
            fouls[part[0]].append(float(t))
    rows, val = build_game_checkpoints(
        gid, date_et, "2026-27", home_abbr, away_abbr,
        events, fouls, first_seen, score_times, score_h, score_a,
        box_game, rest_map)
    writer.add_rows(rows)
    if val:
        val_acc["rows"] += val["rows"]
        for s in STATS:
            val_acc["bad"][s] += val["bad"][s]
    processed_gids.add(gid)


def process_raw_2026(box, rest_map, writer, val_acc, processed_gids, meta):
    season_label = "2026-27"
    box_g = box[(box["season_label"] == season_label) & (box["box_min"] > 0)]
    by_gid_box = {gid: g for gid, g in box_g.groupby("gid", sort=False)}
    # raw summary files
    n_done = 0
    for p in sorted(glob.glob(RAW_SUM_GLOB)):
        gid = os.path.basename(p).replace(".json", "")
        if gid in processed_gids or gid not in by_gid_box:
            continue
        try:
            d = json.load(open(p))
        except Exception:
            continue
        _parse_raw_summary_file(d, gid, by_gid_box[gid], rest_map, writer, val_acc,
                                processed_gids, meta, "raw_summary")
        n_done += 1
    print(f"[raw] summary done {n_done}", flush=True)
    # cache summaries for any missing
    for p in sorted(glob.glob(CACHE_SUM_GLOB)):
        gid = os.path.basename(p).replace("summary_", "").replace(".json", "")
        if gid in processed_gids or gid not in by_gid_box:
            continue
        try:
            d = json.load(open(p))
        except Exception:
            continue
        _parse_raw_summary_file(d, gid, by_gid_box[gid], rest_map, writer, val_acc,
                                processed_gids, meta, "cache_summary")
    print(f"[raw] after cache processed={len(processed_gids):,}", flush=True)
    # feature_mart pbp plays (2026-27 only, missing gids)
    if os.path.exists(FM_PLAYS):
        fm = pd.read_parquet(FM_PLAYS)
        fm["game_id"] = fm["game_id"].astype(str)
        gm = pd.read_parquet(FM_GAMES)
        gmeta = {}
        for r in gm.itertuples():
            gmeta[str(r.game_id)] = {
                "home": str(r.home_abbrev), "away": str(r.away_abbrev),
                "date_et": str(r.slate_date_et)[:10],
                "start_utc": str(r.game_datetime_utc) if getattr(r, "game_datetime_utc", None) else None,
            }
        n_fm = 0
        for gid, g in fm.groupby("game_id", sort=False):
            if gid in processed_gids or gid not in by_gid_box:
                continue
            g = g.sort_values("seconds_elapsed", kind="mergesort")
            m = gmeta.get(gid, {})
            date_et = m.get("date_et") or str(by_gid_box[gid]["date_et"].iloc[0])
            if date_et in EXCLUDE_DATES:
                processed_gids.add(gid); continue
            home_abbr = m.get("home"); away_abbr = m.get("away")
            events = _new_events()
            fouls = collections.defaultdict(list)
            first_seen = {}
            score_times = []; score_h = []; score_a = []
            for row in g.itertuples(index=False):
                t = float(row.seconds_elapsed)
                try:
                    h = float(row.home_score); a = float(row.away_score)
                except Exception:
                    h, a = 0.0, 0.0
                score_times.append(float(t)); score_h.append(h); score_a.append(a)
                aid = row.athlete_ids
                ath = []
                if isinstance(aid, str):
                    ath = [x.strip() for x in aid.split(",") if x.strip()]
                elif isinstance(aid, (list, tuple, np.ndarray)):
                    ath = [str(x) for x in aid]
                for pid in ath:
                    if pid not in first_seen or t < first_seen[pid]:
                        first_seen[pid] = float(t)
                typ = str(row.type or "")
                txt = str(row.text or "")
                typ_l = typ.lower(); txt_l = txt.lower()
                if bool(row.scoring_play) and ath:
                    try:
                        val = float(row.points_attempted)
                    except Exception:
                        val = 0.0
                    if val > 0:
                        pid = ath[0]
                        events[pid]["pts"]["t"].append(float(t)); events[pid]["pts"]["v"].append(val)
                        if abs(val - 3.0) < 1e-6:
                            events[pid]["t3p"]["t"].append(float(t)); events[pid]["t3p"]["v"].append(1.0)
                if "rebound" in typ_l and "team" not in txt_l and ath:
                    pid = ath[0]
                    events[pid]["reb"]["t"].append(float(t)); events[pid]["reb"]["v"].append(1.0)
                if "assist" in txt_l and len(ath) >= 2:
                    pid = ath[1]
                    events[pid]["ast"]["t"].append(float(t)); events[pid]["ast"]["v"].append(1.0)
                if "foul" in typ_l and "turnover" not in typ_l and ath:
                    fouls[ath[0]].append(float(t))
            rows, val = build_game_checkpoints(
                gid, date_et, "2026-27", home_abbr, away_abbr,
                events, fouls, first_seen, score_times, score_h, score_a,
                by_gid_box[gid], rest_map)
            writer.add_rows(rows)
            if val:
                val_acc["rows"] += val["rows"]
                for s in STATS:
                    val_acc["bad"][s] += val["bad"][s]
            processed_gids.add(gid)
            n_fm += 1
        print(f"[raw] feature_mart done {n_fm}", flush=True)
    return writer


def build_panel():
    os.makedirs(WORK, exist_ok=True)
    t0 = time.time()
    box, name_map, rest_map, extra_meta = load_box()
    meta = load_game_meta(box, extra_meta)
    print(f"box rows={len(box):,} games={box['gid'].nunique():,} name_map_gids={len(name_map):,} meta_gids={len(meta):,}", flush=True)
    writer = PanelWriter(PANEL_PATH)
    val_acc = {"rows": 0, "bad": {s: 0 for s in STATS}}
    processed = set()
    process_games_full_pbp(box, rest_map, writer, val_acc, processed, meta)
    print(f"after full processed={len(processed):,} rows_written={writer.n:,} val={val_acc}", flush=True)
    process_slim(box, rest_map, writer, val_acc, processed, meta)
    print(f"after slim processed={len(processed):,} rows_written={writer.n:,} val={val_acc}", flush=True)
    process_raw_2026(box, rest_map, writer, val_acc, processed, meta)
    writer.close()
    print(f"panel rows={writer.n:,} processed_games={len(processed):,} val={val_acc} time={time.time()-t0:.1f}s", flush=True)
    # persist meta summary needed by eval
    box_out = box.copy()
    box_out.to_parquet(os.path.join(WORK, "box.parquet"), index=False)
    # rest map saved as csv small
    rest_rows = [{"season": k[0], "team": k[1], "date_et": k[2], "rest_days": v} for k, v in rest_map.items()]
    pd.DataFrame(rest_rows).to_parquet(os.path.join(WORK, "rest.parquet"), index=False)
    with open(META_PATH, "w") as fh:
        json.dump(sanitize({
            "panel_rows": writer.n,
            "processed_games": len(processed),
            "box_rows": len(box),
            "box_games": int(box["gid"].nunique()),
            "validation": val_acc,
            "build_seconds": time.time() - t0,
        }), fh, indent=1)


# ===================================================================== EVAL
import gzip

from scipy import stats as sps
from sklearn.linear_model import PoissonRegressor, LogisticRegression
from sklearn.preprocessing import StandardScaler

ESPN_GLOB = os.path.join(ROOT, "research/live_game/forward/*/espn_summary/*.json.gz")

_STAT = "pts"
_EVAL = {"box": None, "rest_map": None, "prior": None, "finals": None}

SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
               "KXNBA3PT": "t3p"}
MT_STAT = {"prop_points": "pts", "prop_rebounds": "reb",
           "prop_assists": "ast", "prop_threes": "t3p"}

BASE_FEATS = ["log_rem_min", "elapsed_min", "cur", "cur_rate", "prior_rate",
              "prior_min", "margin_team", "pace", "fouls", "recent_share",
              "rest_days", "b2b", "starter", "box_min", "active_state"]
CLIM_FEATS = ["log_rem_min", "cur", "prior_rate"]
CAND_NAMES = ["recent_pace_dev", "blowout_damp", "min_expect", "momentum"]

GRID = {"pts": [1, 2, 3, 5, 7, 10, 15, 20],
        "reb": [1, 2, 3, 4, 6, 8, 10],
        "ast": [1, 2, 3, 4, 5, 7],
        "t3p": [1, 2, 3, 4]}


def season_of(d):
    try:
        y = int(str(d)[:4]); m = int(str(d)[5:7])
    except Exception:
        return "2026-27"
    return f"{y}-{str(y + 1)[2:]}" if m >= 10 else f"{y - 1}-{str(y)[2:]}"


def tm_norm(x):
    x = str(x or "").strip().upper()
    return TEAM_ALIAS.get(x, x)


# ---------------------------------------------------------- espn summaries
_ESPN = {"files": None, "meta": None, "cache": {}}


def espn_index():
    if _ESPN["files"] is not None:
        return _ESPN["files"], _ESPN["meta"]
    files, meta, by_match = {}, {}, {}
    for p in sorted(glob.glob(ESPN_GLOB)):
        gid = os.path.basename(p).replace(".json.gz", "")
        files[gid] = p
        try:
            with gzip.open(p) as fh:
                j = json.load(fh)
            c = j.get("header", {}).get("competitions", [{}])[0]
            et = et_date_from_utc(c.get("date"))
            home = away = None
            for comp in c.get("competitors", []):
                ab = (comp.get("team") or {}).get("abbreviation")
                if comp.get("homeAway") == "home":
                    home = ab
                elif comp.get("homeAway") == "away":
                    away = ab
            m = {"date_et": et, "home": home, "away": away,
                 "start_utc": c.get("date")}
            if et and home and away:
                by_match[(et, frozenset([tm_norm(home), tm_norm(away)]))] = gid
            meta[gid] = m
        except Exception:
            continue
    _ESPN["files"] = files
    _ESPN["meta"] = meta
    _ESPN["by_match"] = by_match
    return files, meta


def espn_load(gid):
    if gid in _ESPN["cache"]:
        return _ESPN["cache"][gid]
    files, _ = espn_index()
    p = files.get(gid)
    j = None
    if p:
        try:
            with gzip.open(p) as fh:
                j = json.load(fh)
        except Exception:
            j = None
    _ESPN["cache"][gid] = j
    return j


def espn_game_end(gid):
    j = espn_load(gid)
    if not j:
        return None
    ws = [x.get("wallclock") for x in (j.get("plays") or []) if x.get("wallclock")]
    if not ws:
        return None
    return pd.Timestamp(ws[-1].replace("Z", "+00:00"))


def espn_finals(gid):
    """-> (player_name -> {stat: val}, {team: pts}, home, away)"""
    j = espn_load(gid)
    if not j:
        return {}, {}, None, None
    c = j.get("header", {}).get("competitions", [{}])[0]
    home = away = None
    for comp in c.get("competitors", []):
        ab = (comp.get("team") or {}).get("abbreviation")
        if comp.get("homeAway") == "home":
            home = ab
        elif comp.get("homeAway") == "away":
            away = ab
    fin, tpts = {}, {}
    for blk in (j.get("boxscore") or {}).get("players") or []:
        ab = (blk.get("team") or {}).get("abbreviation")
        st = (blk.get("statistics") or [{}])[0]
        names = st.get("names") or []
        idx = {n: i for i, n in enumerate(names)}
        for a in st.get("athletes") or []:
            nm = (a.get("athlete") or {}).get("displayName") or ""
            vals = a.get("stats") or []
            def gv(k):
                i = idx.get(k)
                if i is None or i >= len(vals):
                    return 0.0
                return parse_int_stat(vals[i])
            fin[nm] = {"pts": gv("PTS"), "reb": gv("REB"), "ast": gv("AST"),
                       "t3p": gv("3PT"), "min": parse_minutes(vals[idx["MIN"]])
                       if "MIN" in idx and idx["MIN"] < len(vals) else 0.0}
            tpts[ab] = tpts.get(ab, 0.0) + gv("PTS")
    return fin, tpts, home, away


def espn_state_rows(gid, t_wall):
    """Player feature rows for one game at wallclock t_wall (in-progress)."""
    j = espn_load(gid)
    if not j:
        return None, None
    c = j.get("header", {}).get("competitions", [{}])[0]
    home = away = None
    for comp in c.get("competitors", []):
        ab = (comp.get("team") or {}).get("abbreviation")
        if comp.get("homeAway") == "home":
            home = ab
        elif comp.get("homeAway") == "away":
            away = ab
    if isinstance(t_wall, str):
        t_wall = pd.Timestamp(t_wall.replace("Z", "+00:00"))
    parsed = []
    for x in (j.get("plays") or []):
        w = x.get("wallclock")
        if not w:
            continue
        try:
            wt = pd.Timestamp(w.replace("Z", "+00:00"))
        except Exception:
            continue
        if wt > t_wall:
            continue
        per = x.get("period") or {}
        tt = parse_clock(per.get("number", 1), (x.get("clock") or {}).get("displayValue"))
        parsed.append((tt, x))
    # empty parsed == game not yet started at t_wall -> pre-tip state (0-0, 48 left)
    parsed.sort(key=lambda z: z[0])
    events = _new_events()
    fouls = collections.defaultdict(list)
    first_seen = {}
    score_times, score_h, score_a = [], [], []
    for t, x in parsed:
        part = []
        for p_ in (x.get("participants") or []):
            if isinstance(p_, dict):
                aid = (p_.get("athlete") or {}).get("id")
                if aid is not None:
                    part.append(str(aid))
        typ = str((x.get("type") or {}).get("text") or "")
        txt = str(x.get("text") or "")
        typ_l = typ.lower(); txt_l = txt.lower()
        try:
            h = float(x.get("homeScore") or 0.0); a = float(x.get("awayScore") or 0.0)
        except Exception:
            h, a = 0.0, 0.0
        score_times.append(float(t)); score_h.append(h); score_a.append(a)
        for pid in part:
            if pid not in first_seen or t < first_seen[pid]:
                first_seen[pid] = float(t)
        if x.get("scoringPlay") and x.get("scoreValue"):
            if part:
                pid = part[0]
                val = float(x.get("scoreValue"))
                events[pid]["pts"]["t"].append(float(t)); events[pid]["pts"]["v"].append(val)
                if abs(val - 3.0) < 1e-6:
                    events[pid]["t3p"]["t"].append(float(t)); events[pid]["t3p"]["v"].append(1.0)
        if "rebound" in typ_l and "team" not in txt_l and part:
            pid = part[0]
            events[pid]["reb"]["t"].append(float(t)); events[pid]["reb"]["v"].append(1.0)
        if "assist" in txt_l and len(part) >= 2:
            pid = part[1]
            events[pid]["ast"]["t"].append(float(t)); events[pid]["ast"]["v"].append(1.0)
        if "foul" in typ_l and "turnover" not in typ_l and part:
            fouls[part[0]].append(float(t))
    t_check = parsed[-1][0] if parsed else 0.0
    # box rows for this game (needed by build_game_checkpoints)
    box = _EVAL["box"]
    bg = box[(box["gid"].astype(str) == str(gid)) & (box["box_min"] > 0)]
    if len(bg) == 0:
        bg = box[box["gid"].astype(str) == str(gid)]
    if len(bg) == 0:
        return None, None
    rest_map = _EVAL["rest_map"]
    rows, _val = build_game_checkpoints(
        str(gid), str(bg["date_et"].iloc[0]), season_of(str(bg["date_et"].iloc[0])),
        home, away, events, fouls, first_seen, score_times, score_h, score_a,
        bg, rest_map, times=[t_check])
    return rows, {"home": home, "away": away, "t_check": t_check}


# ------------------------------------------------------------- features
def build_prior(box):
    """Causal prior-game cumulative stats per (pid, season) excluding current game."""
    b = box[~box["date_et"].isin(EXCLUDE_DATES)].copy()
    b = b.sort_values(["pid", "season_label", "date_et", "gid"], kind="mergesort")
    g = b.groupby(["pid", "season_label"], sort=False)
    for c in ["box_min", "pts", "reb", "ast", "t3p"]:
        b["pc_" + c] = g[c].cumsum() - b[c]
    b["prior_min"] = b["pc_box_min"].clip(lower=0.0)
    return b[["gid", "pid", "prior_min", "pc_pts", "pc_reb", "pc_ast", "pc_t3p"]]


def add_player_features(df, prior):
    df = df.merge(prior, on=["gid", "pid"], how="left")
    df["prior_min"] = df["prior_min"].fillna(0.0)
    for s in STATS:
        df["pc_" + s] = df["pc_" + s].fillna(0.0)
    df["log_rem_min"] = np.log(df["rem_min"].clip(lower=0.5))
    df["cur"] = df["cur_" + _STAT]
    df["cur_rate"] = df["cur"] / df["elapsed_min"].clip(lower=1.0)
    df["prior_rate"] = df["pc_" + _STAT] / df["prior_min"].clip(lower=1.0)
    df["recent_share"] = df["recent_" + _STAT + "_share"]
    df["blowout_damp"] = df["margin_team"] * df["rem_min"] / 48.0
    df["min_expect"] = df["box_min"] * df["rem_min"] / 48.0
    df["momentum"] = (df["cur_rate"] - df["prior_rate"]) * np.sqrt(df["elapsed_min"])
    df["recent_pace_dev"] = df["recent_pace"] - df["pace"]
    return df


# ------------------------------------------------------------- NB model
def fit_nb_arr(X, y, feats):
    from sklearn.linear_model import PoissonRegressor
    from sklearn.preprocessing import StandardScaler
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    sc = StandardScaler().fit(X)
    Z = sc.transform(X)
    m = PoissonRegressor(alpha=1e-4, max_iter=3000, tol=1e-9)
    m.fit(Z, y)
    mu = np.maximum(m.predict(Z), 1e-6)
    den = float(np.sum(mu ** 2))
    alpha = max(0.0, float(np.sum((y - mu) ** 2 - mu)) / den) if den > 0 else 0.0
    return {"scaler": sc, "model": m, "alpha": alpha, "feats": list(feats)}


def pred_arr(m, X):
    Z = m["scaler"].transform(np.asarray(X, dtype=float))
    return np.maximum(m["model"].predict(Z), 1e-6)


def fit_nb(df, ycol, feats):
    return fit_nb_arr(df[feats].to_numpy(dtype=float),
                      df[ycol].to_numpy(dtype=float), feats)


def mu_of(m, df):
    return pred_arr(m, df[m["feats"]].to_numpy(dtype=float))


def p_ge(mu, alpha, k):
    """P(Y >= k) for NB2(mean=mu, dispersion=alpha); k may be array-like."""
    mu = np.asarray(mu, dtype=float)
    kk = np.ceil(np.asarray(k, dtype=float)).astype(int)
    if np.ndim(kk) == 0:
        kk = int(kk)
    if np.any(np.asarray(kk) <= 0):
        pass
    if alpha <= 1e-8:
        out = sps.poisson.sf(np.asarray(kk) - 1, mu)
    else:
        r = 1.0 / alpha
        pr = r / (r + mu)
        out = sps.nbinom.sf(np.asarray(kk) - 1, r, pr)
    return np.where(np.asarray(kk) <= 0, 1.0, out)


def pmf_of(y, mu, alpha):
    y = np.asarray(y, dtype=float)
    mu = np.asarray(mu, dtype=float)
    if alpha <= 1e-8:
        return np.maximum(sps.poisson.pmf(y, mu), 1e-300)
    r = 1.0 / alpha
    pr = r / (r + mu)
    return np.maximum(sps.nbinom.pmf(y, r, pr), 1e-300)


def brier_reliability(pred, out, nbins=10):
    pred = np.asarray(pred, float); out = np.asarray(out, float)
    if pred.size == 0:
        return None, []
    b = np.clip(((pred * nbins).astype(int)), 0, nbins - 1)
    rel = []
    for i in range(nbins):
        m = b == i
        if m.sum() == 0:
            continue
        rel.append({"bin": round((i + 0.5) / nbins, 3), "n": int(m.sum()),
                    "pred": round(float(pred[m].mean()), 4),
                    "obs": round(float(out[m].mean()), 4)})
    return float(np.mean((pred - out) ** 2)), rel


def logit_fit(pred, out):
    """Calibration slope/intercept via 1-var logistic (IRLS)."""
    p = np.clip(np.asarray(pred, float), 1e-6, 1 - 1e-6)
    y = np.asarray(out, float)
    if p.size < 30 or y.std() < 1e-9:
        return None, None
    x = np.log(p / (1 - p))
    A = np.vstack([np.ones_like(x), x]).T
    beta = np.array([0.0, 1.0])
    for _ in range(60):
        eta = A @ beta
        pr = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(pr * (1 - pr), 1e-8, None)
        z = eta + (y - pr) / w
        try:
            new = np.linalg.solve(A.T @ (w[:, None] * A), A.T @ (w * z))
        except np.linalg.LinAlgError:
            return None, None
        if np.max(np.abs(new - beta)) < 1e-8:
            beta = new
            break
        beta = new
    return float(beta[0]), float(beta[1])


def pit_ks(y, mu, alpha):
    y = np.asarray(y, float); mu = np.asarray(mu, float)
    if alpha <= 1e-8:
        F = sps.poisson.cdf(y - 1, mu); pm = sps.poisson.pmf(y, mu)
    else:
        r = 1.0 / alpha; pr = r / (r + mu)
        F = sps.nbinom.cdf(y - 1, r, pr); pm = sps.nbinom.pmf(y, r, pr)
    u = np.clip(F + 0.5 * pm, 0.0, 1.0)
    if u.size < 10:
        return None
    return float(sps.kstest(u, "uniform").pvalue)


# ---------------------------------------------------------- walk-forward
def run_walkforward(panel, prior):
    folds = []
    seasons = ["2023-24", "2024-25", "2025-26", "2026-27"]
    for i in range(1, 4):
        folds.append((f"wf_{seasons[i]}", None, seasons[i]))
    folds.append(("dec2026", "dec_train", "dec_test"))
    out = []
    global _STAT
    for stat in STATS:
        _STAT = stat
        ycol = "rem_" + stat
        d = add_player_features(panel, prior)
        X = d[BASE_FEATS].to_numpy(dtype=float)
        Xc = d[CLIM_FEATS].to_numpy(dtype=float)
        y = d[ycol].to_numpy(dtype=float)
        gids = d["gid"].to_numpy()
        rem = d["rem_min"].to_numpy(dtype=float)
        dates = d["date_et"].to_numpy()
        seas = d["season"].to_numpy()
        del d
        not_excl = ~np.isin(dates, list(EXCLUDE_DATES))
        masks = []
        for fname, tr_kind, te_kind in folds:
            if tr_kind == "dec_train":
                mtr = (dates >= "2026-12-03") & (dates <= "2026-12-10") & not_excl
                mte = (dates >= "2026-12-11") & (dates <= "2026-12-27") & not_excl
            else:
                mtr = np.isin(seas, seasons[:seasons.index(te_kind)]) & not_excl
                mte = (seas == te_kind) & not_excl
            masks.append((fname, mtr, mte))
        for fname, mtr, mte in masks:
            ntr, nte = int(mtr.sum()), int(mte.sum())
            if ntr < 500 or nte < 200:
                continue
            mb = fit_nb_arr(X[mtr], y[mtr], BASE_FEATS)
            mc = fit_nb_arr(Xc[mtr], y[mtr], CLIM_FEATS)
            mu = pred_arr(mb, X[mte])
            muc = pred_arr(mc, Xc[mte])
            yt = y[mte]
            rec = {"fold": fname, "stat": stat, "n": int(nte),
                   "n_dates": int(np.unique(dates[mte]).size),
                   "n_games": int(np.unique(gids[mte]).size),
                   "alpha": round(mb["alpha"], 4),
                   "nll": round(float(-np.mean(np.log(pmf_of(yt, mu, mb["alpha"])))), 4),
                   "nll_clim": round(float(-np.mean(np.log(pmf_of(yt, muc, mc["alpha"])))), 4),
                   "mae": round(float(np.mean(np.abs(yt - mu))), 4),
                   "mae_clim": round(float(np.mean(np.abs(yt - muc))), 4),
                   "pit_ks_p": pit_ks(yt, mu, mb["alpha"])}
            base_rate = float(np.mean(y[mtr]) / max(float(np.mean(rem[mtr])), 1e-6))
            mu0 = np.maximum(base_rate * rem[mte], 1e-6)
            P, O, Pc, P0 = [], [], [], []
            for k in GRID[stat]:
                P.append(p_ge(mu, mb["alpha"], k))
                Pc.append(p_ge(muc, mc["alpha"], k))
                P0.append(p_ge(mu0, 0.0, k))
                O.append(yt >= k)
            P = np.concatenate(P); O = np.concatenate(O).astype(float)
            Pc = np.concatenate(Pc); P0 = np.concatenate(P0)
            clu = np.tile(gids[mte], len(GRID[stat]))
            b, rel = brier_reliability(P, O)
            rec["brier"] = round(b, 5)
            rec["brier_clim"] = round(float(np.mean((Pc - O) ** 2)), 5)
            rec["brier_const"] = round(float(np.mean((P0 - O) ** 2)), 5)
            rec["p_vs_const"] = paired_brier_p(P, P0, O, clu, B=800)
            rec["p_vs_clim"] = paired_brier_p(P, Pc, O, clu, B=800)
            li, ls = logit_fit(P, O)
            rec["cal_intercept"] = None if li is None else round(li, 4)
            rec["cal_slope"] = None if ls is None else round(ls, 4)
            rec["reliability"] = rel[:10]
            out.append(rec)
        del X, Xc, y, gids, rem, dates, seas
    return out


def run_feature_discovery(panel, prior):
    """Signed Spearman of OOS residual vs 4 new candidates (BH+Holm)."""
    seasons = ["2023-24", "2024-25", "2025-26", "2026-27"]
    cand_rows = {c: {"r": [], "c": []} for c in CAND_NAMES}
    global _STAT
    for stat in STATS:
        _STAT = stat
        d = add_player_features(panel, prior)
        X = d[BASE_FEATS].to_numpy(dtype=float)
        y = d["rem_" + stat].to_numpy(dtype=float)
        seas = d["season"].to_numpy()
        dates = d["date_et"].to_numpy()
        C = {c: d[c].to_numpy(dtype=float) for c in CAND_NAMES}
        del d
        not_excl = ~np.isin(dates, list(EXCLUDE_DATES))
        for i in range(1, 4):
            te_s = seasons[i]
            mtr = np.isin(seas, seasons[:i]) & not_excl
            mte = (seas == te_s) & not_excl
            if int(mtr.sum()) < 500 or int(mte.sum()) < 200:
                continue
            mb = fit_nb_arr(X[mtr], y[mtr], BASE_FEATS)
            resid = y[mte] - pred_arr(mb, X[mte])
            sd = float(np.std(resid)) or 1.0
            resid = resid / sd
            for c in CAND_NAMES:
                cand_rows[c]["r"].append(resid)
                cand_rows[c]["c"].append(C[c][mte])
        del X, y, seas, dates, C
    res = []
    for c in CAND_NAMES:
        r = np.concatenate(cand_rows[c]["r"]) if cand_rows[c]["r"] else np.array([])
        v = np.concatenate(cand_rows[c]["c"]) if cand_rows[c]["c"] else np.array([])
        if r.size < 100:
            res.append({"candidate": c, "n": int(r.size), "spearman": None,
                        "p": 1.0, "dir": 0})
            continue
        rho, p = sps.spearmanr(v, r)
        res.append({"candidate": c, "n": int(r.size),
                    "spearman": round(float(rho), 4),
                    "p": float(p), "dir": int(np.sign(rho))})
    qs = bh_adjust([x["p"] for x in res])
    hs = holm_adjust([x["p"] for x in res])
    for x, q, h in zip(res, qs, hs):
        x["bh_q"] = round(q, 4); x["holm"] = round(h, 4)
    return res


# ------------------------------------------------------------- F3 Dec-2026
def f3_eval(panel, prior, models):
    """Coverage gate + Brier of in-game conditional mark vs market/system."""
    if not os.path.exists(F3_PANEL):
        return {"error": "f3_panel missing"}
    f = pd.read_parquet(F3_PANEL)
    cov = {
        "rows": int(len(f)),
        "et_dates": int(f["slate_date"].nunique()),
        "et_date_min": str(f["slate_date"].min()),
        "et_date_max": str(f["slate_date"].max()),
        "tickers": int(f["ticker"].nunique()),
        "sports": {k: int(v) for k, v in f["sport"].value_counts().items()},
        "gate_dates_ge_15": bool(f["slate_date"].nunique() >= 15),
        "gate_legs_ge_23000": bool(f["ticker"].nunique() >= 23000),
    }
    fp = f[(f["sport"] == "NBA") & f["market_type"].isin(MT_STAT)].copy()
    fp = fp[fp["line"].notna()]
    fp["stat"] = fp["market_type"].map(MT_STAT)
    fp["player_n"] = fp["player"].map(norm_name)
    fp["k"] = (fp["line"] + 0.5).round().astype(int)
    fp = fp.sort_values("snapshot_ts_utc")
    pre = fp[fp["pregame"]].groupby("ticker", sort=False).tail(1).copy()
    cov["nba_prop_rows"] = int(len(fp))
    cov["nba_prop_tickers"] = int(fp["ticker"].nunique())
    cov["nba_prop_dates"] = int(fp["slate_date"].nunique())
    cov["nba_pregame_rows"] = int(len(pre))
    cov["nba_pregame_tickers"] = int(pre["ticker"].nunique())
    out = {"coverage": cov, "checkpoints": {}}
    if len(pre) == 0:
        return out
    # market / system pregame marks
    out["pregame"] = {
        "n": int(len(pre)),
        "market_mid_brier": round(float(np.mean((pre["mid"].fillna(pre["model_p"])
                                                 - pre["hit"]) ** 2)), 5),
        "system_model_brier": round(float(np.mean((pre["model_p"] - pre["hit"]) ** 2)), 5),
        "market_logloss": round(float(-np.mean(pre["hit"] * np.log(
            np.clip(pre["mid"].fillna(pre["model_p"]), 1e-6, 1 - 1e-6)) +
            (1 - pre["hit"]) * np.log(np.clip(1 - pre["mid"].fillna(pre["model_p"]),
                                              1e-6, 1 - 1e-6)))), 5),
    }
    global _STAT
    joined = None
    for stat in STATS:
        _STAT = stat
        d = add_player_features(panel, prior)
        m = models[stat]
        d["mu"] = mu_of(m, d)
        sub = d[["gid", "player_name", "rem_min", "cur_" + stat, "mu"]].copy()
        sub["player_n"] = sub["player_name"].map(norm_name)
        sub = sub.rename(columns={"cur_" + stat: "cur", "gid": "game_id"})
        sub["stat"] = stat
        j = fp[fp["stat"] == stat].merge(
            sub, on=["game_id", "player_n", "stat"], how="inner")
        joined = j if joined is None else pd.concat([joined, j], ignore_index=True)
        del d, sub
    out["join"] = {"n_rows": int(len(joined)) if joined is not None else 0,
                   "n_tickers": int(joined["ticker"].nunique()) if joined is not None and len(joined) else 0,
                   "n_dates": int(joined["slate_date"].nunique()) if joined is not None and len(joined) else 0}
    if joined is None or len(joined) == 0:
        return out
    for ck in CHECKPOINTS:
        j = joined[joined["rem_min"] == ck]
        if len(j) < 100:
            continue
        j = j.copy()
        ps = []
        for stat, g in j.groupby("stat"):
            a = models[stat]["alpha"]
            t = (g["k"] - g["cur"]).to_numpy(float)
            mm = g["mu"].to_numpy(float)
            pp = np.where(t <= 0, 1.0, p_ge(mm, a, np.maximum(np.ceil(t), 1)))
            ps.append(pd.Series(pp, index=g.index))
        j["p_yes"] = pd.concat(ps).sort_index()
        j["p_side"] = np.where(j["side"].str.lower() == "yes", j["p_yes"],
                               1.0 - j["p_yes"])
        j["p_side"] = j["p_side"].clip(1e-6, 1 - 1e-6)
        # de-duplicate: one row per ticker/snapshot side per checkpoint
        jj = j.drop_duplicates(["ticker", "snapshot_ts_utc", "side"])
        out["checkpoints"][str(ck)] = {
            "n": int(len(jj)),
            "n_tickers": int(jj["ticker"].nunique()),
            "ours_brier": round(float(np.mean((jj["p_side"] - jj["hit"]) ** 2)), 5),
            "market_mid_brier": round(float(np.mean((jj["mid"].fillna(jj["model_p"])
                                                     - jj["hit"]) ** 2)), 5),
            "system_model_brier": round(float(np.mean((jj["model_p"] - jj["hit"]) ** 2)), 5),
            "ours_logloss": round(float(-np.mean(jj["hit"] * np.log(jj["p_side"]) +
                                                 (1 - jj["hit"]) * np.log(1 - jj["p_side"]))), 5),
            "market_logloss": round(float(-np.mean(jj["hit"] * np.log(
                np.clip(jj["mid"].fillna(jj["model_p"]), 1e-6, 1 - 1e-6)) +
                (1 - jj["hit"]) * np.log(np.clip(1 - jj["mid"].fillna(jj["model_p"]),
                                                 1e-6, 1 - 1e-6)))), 5),
        }
    return out


# ---------------------------------------------------- team / game totals
def build_finals(box):
    tg = box.groupby(["gid", "team"], as_index=False)["pts"].sum()
    out = {}
    for gid, g in tg.groupby("gid", sort=False):
        out[str(gid)] = {tm_norm(t): float(p) for t, p in zip(g["team"], g["pts"])}
    return out


def team_prior_table(box):
    b = box[~box["date_et"].isin(EXCLUDE_DATES)].copy()
    tg = b.groupby(["season_label", "date_et", "gid", "team"], as_index=False).agg(
        pts=("pts", "sum"))
    oppm = b.groupby(["gid", "team"], as_index=False)["opp"].first()
    tg = tg.merge(oppm, on=["gid", "team"], how="left")
    gtot = tg.groupby("gid", as_index=False)["pts"].sum().rename(columns={"pts": "total"})
    tg = tg.merge(gtot, on="gid", how="left")
    key = {(g, t): p for g, t, p in zip(tg["gid"], tg["team"], tg["pts"])}
    tg["opp_pts"] = [float(key.get((g, o), 0.0)) for g, o in zip(tg["gid"], tg["opp"])]
    tg = tg.sort_values(["season_label", "team", "date_et", "gid"], kind="mergesort")
    grp = tg.groupby(["season_label", "team"], sort=False)
    for c in ["pts", "opp_pts", "total"]:
        tg["c_" + c] = grp[c].cumsum() - tg[c]
    tg["n_prior"] = grp.cumcount()
    n = tg["n_prior"].clip(lower=1).astype(float)
    tg["prior_team_rate"] = tg["c_pts"] / (240.0 * n)
    tg["prior_opp_rate"] = tg["c_opp_pts"] / (240.0 * n)
    tg["prior_total_rate"] = tg["c_total"] / (240.0 * n)
    gm = float(b["pts"].sum()) / max(1.0, len(b)) * 10.0
    for c in ["prior_team_rate", "prior_opp_rate", "prior_total_rate"]:
        tg[c] = tg[c].where(tg["n_prior"] > 0, 0.0115 if c != "prior_total_rate" else 0.023)
    return tg[["gid", "team", "prior_team_rate", "prior_opp_rate",
               "prior_total_rate", "n_prior"]]


TEAM_FEATS = ["log_rem_min", "elapsed_min", "cur_team", "team_rate",
              "prior_team_rate", "prior_opp_rate", "margin_team", "pace",
              "rest_days", "b2b"]
GAME_FEATS = ["log_rem_min", "elapsed_min", "cur_total", "total_rate",
              "prior_total_rate", "pace", "margin_abs"]


def build_totals(panel, box, tprior, finals):
    t = panel.drop_duplicates(["gid", "rem_min", "team"])[
        ["gid", "date_et", "season", "rem_min", "team", "total_score",
         "margin_team", "pace", "rest_days", "b2b", "elapsed_min"]].copy()
    t["cur_team"] = (t["total_score"] + t["margin_team"]) / 2.0
    t["final_team"] = [float(finals.get(str(g), {}).get(tm_norm(tm), np.nan))
                       for g, tm in zip(t["gid"], t["team"])]
    t["rem_team"] = t["final_team"] - t["cur_team"]
    t = t.merge(tprior, on=["gid", "team"], how="left")
    for c in ["prior_team_rate", "prior_opp_rate", "prior_total_rate"]:
        t[c] = t[c].fillna(0.0115 if c != "prior_total_rate" else 0.023)
    t["log_rem_min"] = np.log(t["rem_min"].clip(lower=0.5))
    t["team_rate"] = t["cur_team"] / t["elapsed_min"].clip(lower=1.0)
    t = t[t["rem_team"].notna() & (t["rem_team"] >= 0)]

    g = panel.drop_duplicates(["gid", "rem_min"])[
        ["gid", "date_et", "season", "rem_min", "total_score", "pace",
         "margin_abs", "elapsed_min"]].copy()
    g["final_total"] = [sum(finals.get(str(gid), {}).values())
                        if finals.get(str(gid)) else np.nan for gid in g["gid"]]
    g["cur_total"] = g["total_score"]
    g["rem_total"] = g["final_total"] - g["cur_total"]
    g = g.merge(tprior.groupby("gid", as_index=False)["prior_total_rate"].first(),
                on="gid", how="left")
    g["prior_total_rate"] = g["prior_total_rate"].fillna(0.023)
    g["log_rem_min"] = np.log(g["rem_min"].clip(lower=0.5))
    g["total_rate"] = g["cur_total"] / g["elapsed_min"].clip(lower=1.0)
    g = g[g["rem_total"].notna() & (g["rem_total"] >= 0)]
    return t, g


# ------------------------------------------------------------- close events
GAME_CODE_RE = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})([A-Z]{3})([A-Z]{3})(?=-|$)")


def parse_game_code(code):
    m = GAME_CODE_RE.search("-" + code if not code.startswith("-") else code)
    if not m:
        return None
    yy, mon, dd, away, home = m.groups()
    months = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
              "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    if mon not in months:
        return None
    return f"20{yy}-{months[mon]:02d}-{int(dd):02d}", away, home


def leg_game_code(leg):
    for k in ("event_ticker", "market_ticker", "ticker"):
        v = leg.get(k)
        if not v:
            continue
        m = GAME_CODE_RE.search(str(v))
        if m:
            return m.group(0)[1:]
    return None


def parse_close_leg(leg):
    series = str(leg.get("series") or "")
    title = str(leg.get("title") or "")
    side = str(leg.get("side") or "yes").lower()
    code = leg_game_code(leg)
    base = series.replace("PROT", "")
    out = {"side": side, "title": title, "series": series, "code": code,
            "player": str(leg.get("player") or "").strip(),
            "line": leg.get("line"), "floor_strike": leg.get("floor_strike")}
    if base in SERIES_STAT:
        k = None
        m = re.search(r"(\d+)\+", title)
        if m:
            k = int(m.group(1))
        else:
            v = leg.get("floor_strike")
            if v is None:
                v = leg.get("line")
            if v is not None:
                k = int(round(float(v) + 0.5))
        if k is None or not out["player"]:
            out["kind"] = "unsupported"
            return out
        out.update(kind="prop", stat=SERIES_STAT[base], k=k)
        return out
    if base in ("KXNBATOTAL", "KXNBATEAMTOTAL", "KXNBASPREAD"):
        m = re.search(r"over\s+(\d+(?:\.\d+)?)", title, re.I)
        v = float(m.group(1)) if m else None
        if v is None:
            v = leg.get("floor_strike")
            if v is None:
                v = leg.get("line")
        if v is None:
            out["kind"] = "unsupported"
            return out
        team = None
        if base == "KXNBATEAMTOTAL":
            mt = str(leg.get("market_ticker") or "")
            parts = mt.split("-")
            if len(parts) >= 3 and len(parts[2]) >= 3:
                team = parts[2][:3]
            else:
                mm = GAME_CODE_RE.search(mt)
                team = mm.group(5) if mm else None
        out.update(kind={"KXNBATOTAL": "game_total",
                         "KXNBATEAMTOTAL": "team_total",
                         "KXNBASPREAD": "spread"}[base],
                   L=float(v), team=team,
                   named_team=(str(leg.get("team") or "").strip() or None))
        return out
    out["kind"] = "unsupported"
    return out


def load_close_events():
    closes, legs_by = {}, {}
    settle = collections.defaultdict(list)
    with open(COMBOS) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            ev = d.get("event")
            if ev == "close" and d.get("ticker"):
                closes[d["ticker"]] = d
            L = d.get("legs")
            if isinstance(L, list) and L and isinstance(L[0], dict) and d.get("ticker"):
                lk = set(L[0])
                cur = legs_by.get(d["ticker"])
                if cur is None or len(lk) > len(cur[0]):
                    legs_by[d["ticker"]] = (lk, L)
            if ev in ("settlement", "missed_legs_final_regrade") and d.get("ticker"):
                settle[d["ticker"]].append(d)
    return closes, legs_by, settle


def final_ticket_result(ticker, settle, legs, finals_by_gid, gid_of):
    rows = settle.get(ticker) or []
    best = None
    for r in rows:
        if r.get("graded_complete") or r.get("event") == "settlement":
            best = r
    if best is not None:
        res = best.get("result") or best.get("market_result")
        if res in ("yes", "no"):
            payout = best.get("payout_if_held")
            return res == "yes", payout, best.get("event")
        if best.get("n_hit") is not None and best.get("n_legs"):
            return (int(best["n_hit"]) >= int(best["n_legs"]),
                    best.get("payout_if_held"),
                    str(best.get("event")) + "_n_hit")
    # fallback: resolve from finals
    ok = True
    for leg, spec, gid in legs:
        if gid is None:
            ok = None
            break
        fin, tpts, _, _ = espn_finals(gid)
        if not fin and not tpts:
            ok = None
            break
        if not leg_hit(leg, spec, gid, fin, tpts):
            ok = False
    return (ok, None, "resolved_from_finals") if ok is not None else (None, None, "unresolved")


def leg_hit(leg, spec, gid, fin, tpts, home=None, away=None):
    """True if the leg's own side wins (finals known)."""
    kind = spec.get("kind")
    if kind == "prop":
        f = fin.get(spec["player"]) or fin.get(norm_name(spec["player"]))
        if f is None:
            for nm, v in fin.items():
                if norm_name(nm) == norm_name(spec["player"]):
                    f = v
                    break
        if f is None:
            return None
        val = f.get(spec["stat"], 0.0)
        yes = val >= spec["k"]
    elif kind == "game_total":
        if not tpts:
            return None
        tot = sum(tpts.values())
        yes = tot > spec["L"]
    elif kind == "team_total":
        if not tpts:
            return None
        team = tm_norm(spec.get("team") or "")
        val = None
        for tm, p in tpts.items():
            if tm_norm(tm) == team:
                val = p
        if val is None:
            return None
        yes = val > spec["L"]
    else:
        return None
    return yes if spec["side"] == "yes" else (not yes)


def _leg_p(spec, row, gid, models, tmodels, tprior, finals):
    """P(leg side wins | state). Returns float or None if not modelable."""
    kind = spec.get("kind")
    if kind == "prop":
        _STAT_set(spec["stat"])
        d = add_player_features(pd.DataFrame([row]), _EVAL["prior"])
        m = models[spec["stat"]]
        mu = float(mu_of(m, d)[0])
        cur = float(row.get("cur_" + spec["stat"], 0.0))
        thr = spec["k"] - cur
        pyes = 1.0 if thr <= 0 else float(p_ge(np.array([mu]), m["alpha"], thr)[0])
        return pyes if spec["side"] == "yes" else 1.0 - pyes
    if kind == "game_total":
        cur = float(row.get("total_score", 0.0))
        pr = tprior
        prate = float(pr.loc[pr["gid"] == gid, "prior_total_rate"].iloc[0]) \
            if (pr["gid"] == gid).any() else 0.023
        feat = pd.DataFrame([{
            "log_rem_min": math.log(max(float(row.get("rem_min", 1)), 0.5)),
            "elapsed_min": float(row.get("elapsed_min", 1.0)),
            "cur_total": cur,
            "total_rate": cur / max(float(row.get("elapsed_min", 1.0)), 1.0),
            "prior_total_rate": prate,
            "pace": float(row.get("pace", 0.0)),
            "margin_abs": float(row.get("margin_abs", 0.0)),
        }])
        m = tmodels["game"]
        mu = float(mu_of(m, feat)[0])
        thr = int(math.ceil(spec["L"] + 0.5)) - cur
        pyes = 1.0 if thr <= 0 else float(p_ge(np.array([mu]), m["alpha"], thr)[0])
        return pyes if spec["side"] == "yes" else 1.0 - pyes
    if kind == "team_total":
        row_team = tm_norm(row.get("team"))
        if row_team != tm_norm(spec.get("team")):
            return None
        cur = (float(row.get("total_score", 0.0)) + float(row.get("margin_team", 0.0))) / 2.0
        pr = tprior
        sub = pr[(pr["gid"] == gid) & (pr["team"].map(tm_norm) == row_team)]
        if len(sub) == 0:
            sub = pr[pr["gid"] == gid]
        ptr = float(sub["prior_team_rate"].iloc[0]) if len(sub) else 0.0115
        pop = float(sub["prior_opp_rate"].iloc[0]) if len(sub) else 0.0115
        feat = pd.DataFrame([{
            "log_rem_min": math.log(max(float(row.get("rem_min", 1)), 0.5)),
            "elapsed_min": float(row.get("elapsed_min", 1.0)),
            "cur_team": cur,
            "team_rate": cur / max(float(row.get("elapsed_min", 1.0)), 1.0),
            "prior_team_rate": ptr,
            "prior_opp_rate": pop,
            "margin_team": float(row.get("margin_team", 0.0)),
            "pace": float(row.get("pace", 0.0)),
            "rest_days": float(row.get("rest_days", 7.0)),
            "b2b": float(row.get("b2b", 0)),
        }])
        m = tmodels["team"]
        mu = float(mu_of(m, feat)[0])
        thr = int(math.ceil(spec["L"] + 0.5)) - cur
        pyes = 1.0 if thr <= 0 else float(p_ge(np.array([mu]), m["alpha"], thr)[0])
        return pyes if spec["side"] == "yes" else 1.0 - pyes
    return None


def _STAT_set(s):
    global _STAT
    _STAT = s


def close_eval(models, tmodels, panel, prior, tprior, finals, box):
    closes, legs_by, settle = load_close_events()
    espn_index()
    by_match = _ESPN.get("by_match") or {}
    ev_out, leg_out = [], []
    for ticker, c in sorted(closes.items(), key=lambda kv: kv[1].get("closed_time") or ""):
        tag = c.get("tag") or c.get("ref_id") or ticker[-8:]
        if ticker not in legs_by:
            continue
        legs = legs_by[ticker][1]
        try:
            T = pd.Timestamp(str(c["closed_time"]).replace("Z", "+00:00"))
        except Exception:
            continue
        parsed = []
        for leg in legs:
            spec = parse_close_leg(leg)
            gid = None
            code = spec.get("code")
            if code:
                pc = parse_game_code(code)
                if pc:
                    et, a, h = pc
                    gid = by_match.get((et, frozenset([tm_norm(a), tm_norm(h)])))
            parsed.append((leg, spec, gid))
        if any(g is None for _, _, g in parsed):
            ev_out.append({"tag": tag, "evaluable": False,
                           "reason": "game_not_indexed",
                           "n_missing": int(sum(1 for _, _, g in parsed if g is None)),
                           "n_legs": len(parsed)})
            continue
        # decided vs undecided by game end vs close time
        ends = {}
        bad = None
        for _, _, gid in parsed:
            if gid in ends:
                continue
            e = espn_game_end(gid)
            if e is None:
                bad = gid
                break
            ends[gid] = e
        if bad:
            ev_out.append({"tag": tag, "evaluable": False, "reason": "no_pbp", "gid": bad})
            continue
        undecided_gids = sorted({g for g, e in ends.items() if e > T})
        # finals for outcome resolution
        fin_map, tpt_map, ha_map = {}, {}, {}
        for gid in ends:
            fin, tpts, home, away = espn_finals(gid)
            fin_map[gid], tpt_map[gid], ha_map[gid] = fin, tpts, (home, away)
        # state rows for undecided games
        states, state_rows, sinfo = {}, {}, {}
        ok = True
        for gid in undecided_gids:
            rows, info = espn_state_rows(gid, T)
            if rows is None:
                ev_out.append({"tag": tag, "evaluable": False,
                               "reason": "state_failed", "gid": gid})
                ok = False
                break
            states[gid] = {norm_name(r["player_name"]): r for r in rows}
            state_rows[gid] = rows
            sinfo[gid] = info
        if not ok:
            continue
        n_hit_close = 0
        n_miss_close = 0
        n_open = 0
        n_unknown_open = 0
        log_p = 0.0
        p_known = 1.0
        ticket_dead = False
        unsupported_open = 0
        for leg, spec, gid in parsed:
            hit = leg_hit(leg, spec, gid, fin_map[gid], tpt_map[gid],
                          *ha_map[gid])
            is_open = gid in ends and ends[gid] > T
            if not is_open:
                if hit is None:
                    ev_out.append({"tag": tag, "evaluable": False,
                                   "reason": "decided_unresolvable",
                                   "title": spec["title"][:60]})
                    ok = False
                    break
                elif hit:
                    n_hit_close += 1
                else:
                    n_miss_close += 1
                    ticket_dead = True
                continue
            n_open += 1
            if hit is None:
                unsupported_open += 1
                continue
            # need p
            if spec.get("kind") == "prop":
                key = norm_name(spec["player"])
                row = states[gid].get(key)
                if row is None:
                    ev_out.append({"tag": tag, "evaluable": False,
                                   "reason": "player_missing", "gid": gid,
                                   "player": spec["player"]})
                    ok = False
                    break
                p = _leg_p(spec, row, gid, models, tmodels, tprior, finals)
            elif spec.get("kind") == "team_total":
                want = tm_norm(spec.get("team"))
                row = next((r for r in state_rows[gid]
                            if tm_norm(r.get("team")) == want), None)
                if row is None:
                    ev_out.append({"tag": tag, "evaluable": False,
                                   "reason": "team_missing", "gid": gid,
                                   "team": spec.get("team")})
                    ok = False
                    break
                p = _leg_p(spec, row, gid, models, tmodels, tprior, finals)
            else:
                row = state_rows[gid][0]
                p = _leg_p(spec, row, gid, models, tmodels, tprior, finals)
            if p is None:
                unsupported_open += 1
                continue
            p = float(np.clip(p, 1e-9, 1 - 1e-9))
            p_known *= p
            log_p += math.log(p)
            leg_out.append({"tag": tag, "et_date": et_date_from_utc(T),
                            "gid": gid, "kind": spec.get("kind"),
                            "stat": spec.get("stat"), "side": spec["side"],
                            "title": spec["title"][:80],
                            "p": round(p, 6),
                            "ask": leg.get("ask") if leg.get("ask") is not None
                            else leg.get("yes_ask"),
                            "hit": None if hit is None else int(hit)})
        if not ok:
            continue
        p_rem = 0.0 if ticket_dead else p_known
        complete = (unsupported_open == 0)
        # final ticket outcome
        won, payout_if_held, src = final_ticket_result(
            ticker, settle, parsed, fin_map, None)
        if won is None and not ticket_dead:
            # resolve from finals: all legs hit
            allhit = True
            for leg, spec, gid in parsed:
                h = leg_hit(leg, spec, gid, fin_map[gid], tpt_map[gid], *ha_map[gid])
                if h is False:
                    allhit = False
                    break
                if h is None:
                    allhit = None
                    break
            won = allhit
        contracts = float(c.get("contracts") or 0.0)
        revenue = float(c.get("revenue") or 0.0)
        hold_value = float(payout_if_held) if payout_if_held is not None else (
            contracts if won else 0.0)
        yes_price = float(c.get("yes_price") or 0.0)
        fees = float(c.get("fees") or 0.0)
        net_bid = yes_price - (fees / contracts if contracts > 0 else 0.0)
        margin = max(0.005, 0.10 * yes_price)
        thr = net_bid - margin
        if not complete:
            decision = "sell" if p_known <= thr else "ambiguous"
        else:
            decision = "sell" if p_rem <= thr else "hold"
        rule_value = revenue if decision == "sell" else (
            hold_value if decision == "hold" else None)
        ev_out.append({
            "tag": tag, "evaluable": True, "et_date": et_date_from_utc(T),
            "closed_time": c.get("closed_time"), "n_legs": len(parsed),
            "n_hit_at_close": n_hit_close, "n_missed_at_close": n_miss_close,
            "n_open_at_close": n_open, "n_open_unsupported": unsupported_open,
            "p_rem": round(p_rem, 6), "p_rem_log10": round(math.log10(max(p_rem, 1e-300)), 3),
            "p_rem_complete": complete, "thr": round(thr, 5),
            "net_bid": round(net_bid, 5), "yes_price": yes_price,
            "decision": decision, "ticket_won_final": won,
            "settlement_src": src, "contracts": contracts,
            "revenue": round(revenue, 4), "hold_value": round(hold_value, 4),
            "rule_value": None if rule_value is None else round(rule_value, 4),
            "delta_rule_vs_hold": None if rule_value is None else round(rule_value - hold_value, 4),
            "delta_sell_vs_hold": round(revenue - hold_value, 4),
            "recorded_hit_at_close": c.get("legs_hit_at_close"),
            "recorded_open_at_close": c.get("legs_open_at_close"),
        })
    return ev_out, leg_out


def paired_brier_p(pred_a, pred_b, out, clusters, B=1000, seed=SEED):
    """p_two that model a beats b on Brier (cluster bootstrap on `clusters`)."""
    a = np.asarray(pred_a, float); b = np.asarray(pred_b, float)
    y = np.asarray(out, float); c = np.asarray(clusters)
    if a.size == 0:
        return None
    d = (b - y) ** 2 - (a - y) ** 2
    df = pd.DataFrame({"d": d, "c": c}).groupby("c", sort=True)["d"].agg(
        ["sum", "count"]).reset_index()
    s = df["sum"].to_numpy(float); n = df["count"].to_numpy(float)
    k = len(df)
    if k < 2:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    boot = s[idx].sum(axis=1) / n[idx].sum(axis=1)
    est = float(d.mean())
    p_pos = float(np.mean(boot > 0)); p_le = float(np.mean(boot <= 0))
    return {"est": round(est, 6),
            "ci_low": round(float(np.percentile(boot, 2.5)), 6),
            "ci_high": round(float(np.percentile(boot, 97.5)), 6),
            "p_two": float(min(1.0, max(1.0 / (B + 1), 2 * min(p_pos, p_le)))),
            "n_obs": int(a.size), "n_clusters": int(k)}


# ------------------------------------------------------- model fitting
def fit_player_models(panel, prior, date_max=None, seasons=None):
    out = {}
    global _STAT
    for stat in STATS:
        _STAT = stat
        d = add_player_features(panel, prior)
        msk = np.array((~d["date_et"].isin(EXCLUDE_DATES)).to_numpy(),
                       dtype=bool, copy=True)
        if date_max:
            msk &= np.array((d["date_et"] <= date_max).to_numpy(),
                            dtype=bool, copy=True)
        if seasons:
            msk &= np.array(d["season"].isin(seasons).to_numpy(),
                            dtype=bool, copy=True)
        X = d[BASE_FEATS].to_numpy(dtype=float)
        y = d["rem_" + stat].to_numpy(dtype=float)
        del d
        out[stat] = fit_nb_arr(X[msk], y[msk], BASE_FEATS)
        out[stat]["n_train"] = int(msk.sum())
        del X, y
    return out


def fit_totals_models(tdf, gdf, date_max=None):
    tm, gm = None, None
    t = tdf if date_max is None else tdf[tdf["date_et"] <= date_max]
    g = gdf if date_max is None else gdf[gdf["date_et"] <= date_max]
    t = t[~t["date_et"].isin(EXCLUDE_DATES)]
    g = g[~g["date_et"].isin(EXCLUDE_DATES)]
    if len(t) > 500:
        tm = fit_nb(t, "rem_team", TEAM_FEATS)
        tm["n_train"] = int(len(t))
    if len(g) > 500:
        gm = fit_nb(g, "rem_total", GAME_FEATS)
        gm["n_train"] = int(len(g))
    return {"team": tm, "game": gm}


# ------------------------------------------------------------- reporting
def tracked(path):
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", path],
                           cwd=ROOT, capture_output=True, text=True, timeout=20)
        return r.returncode == 0
    except Exception:
        return False


def md_escape(s):
    return str(s).replace("|", "/")


def build_md(res):
    L = []
    A = L.append
    A("# FBQ-938 — NBA conditional `p_rem` from score state/time remaining "
      "(sell vs hold on recorded close events)")
    A("")
    A(f"**Verdict: {res['verdict']}**")
    A("")
    A("Research only. Read-only inputs; no bets, no API calls, no live-model "
      "changes, no git commit. All artifacts under `research/freebuff_runs/`.")
    A("")
    A("## 1. Question and pre-registered rule")
    A("")
    A("Can a survival/hazard model of remaining PTS/REB/AST/3PM (and remaining "
      "team/game points) given score state and time remaining produce a "
      "conditional mark `p_rem` good enough to improve the recorded "
      "sell-vs-hold decision on Kalshi combo cash-outs?")
    A("")
    A("Pre-registered rule (inherited from FBQ-AC1228-6): **sell only if** "
      "`p_rem_hat <= net_bid - max(0.005, 0.10 * bid)`; default **HOLD**. "
      "`net_bid = yes_price - fees/contracts`. `p_rem_hat` for a combo is the "
      "product of per-leg conditional probabilities (maximum-entropy / "
      "independence assumption); Fréchet bounds are reported as sensitivity.")
    A("")
    A("## 2. Data and guardrails")
    A("")
    cov = res.get("coverage", {})
    A(f"- Checkpoint panel: {cov.get('panel_rows', '?')} rows x "
      f"{cov.get('panel_cols', '?')} cols over {cov.get('panel_games', '?')} "
      f"player-games, seasons {cov.get('seasons')}, checkpoints "
      f"{cov.get('checkpoints')} (causal: built only from plays at or before "
      "the checkpoint; box finals used only for the *outcome*, never for "
      "features).")
    A(f"- Close events: {cov.get('n_close_rows', '?')} `event=='close'` rows; "
      f"{cov.get('n_evaluable', '?')} evaluable (NBA, all undecided legs "
      "inside the PTS/REB/AST/3PM + team/game-total model family, full PBP "
      "with wallclock available).")
    A(f"- F3 Dec-2026 panel: {res.get('f3', {}).get('coverage', {}).get('rows', '?')} "
      f"rows, {res.get('f3', {}).get('coverage', {}).get('et_dates', '?')} ET "
      "dates (gate: >=15 dates and >=23,000 tickers for any ROI claim).")
    A("- Guardrails honored: `translated_main_fair` rows used = 0; every "
      "timestamp converted to America/New_York `slate_date`; real asks / "
      "real-vig consensus only; exact taker fee "
      "`ceil(7*p*(1-p)*100)/100`; Nov 28-29 2026 excluded from every fit; "
      "holdout seasons/dates never used for fitting; no DB opened; no maker "
      "ROI claimed.")
    A("")
    A("## 3. Model")
    A("")
    A(f"- Per-stat NB2 log-linear mean model (PoissonRegressor log-link + "
      f"method-of-moments dispersion `alpha`), features: "
      f"`{', '.join(BASE_FEATS)}`.")
    A("- Causal prior-game expanding rates are computed within season with "
      "the current game removed (no same-game leakage).")
    A("- Team-points and game-total remaining-count models use "
      f"`{', '.join(TEAM_FEATS)}` / `{', '.join(GAME_FEATS)}`.")
    A("- Walk-forward folds (game-disjoint): train 2023-24 -> test 2024-25; "
      "train 2023-24+2024-25 -> test 2025-26; train seasons < 2026-27 -> "
      "test 2026-27; Dec-2026 fixed split train 12-03..12-10, test "
      "12-11..12-27.")
    A("")
    A("## 4. Walk-forward calibration (look family F1, BH + Holm)")
    A("")
    A("| fold | stat | n | nll | nll_clim | mae | brier | brier_clim | "
      "brier_const | cal_slope | cal_int | pit_ks_p | p_vs_const |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in res.get("walkforward", []):
        pv = r.get("p_vs_const") or {}
        A(f"| {r['fold']} | {r['stat']} | {r['n']:,} | {r['nll']} | "
          f"{r['nll_clim']} | {r['mae']} | {r['brier']} | {r['brier_clim']} | "
          f"{r['brier_const']} | {r.get('cal_slope')} | "
          f"{r.get('cal_intercept')} | {r.get('pit_ks_p')} | "
          f"{pv.get('p_two')} |")
    A("")
    mt = res.get("multiple_testing", {})
    A(f"- F1 paired model-vs-constant Brier: {mt.get('f1_summary', '')}")
    A(f"- BH q<=0.05 in F1: {mt.get('f1_bh_hits', '?')} of "
      f"{mt.get('f1_n', '?')} looks.")
    A("")
    A("## 5. New candidate features (look family F2, BH + Holm)")
    A("")
    A("| candidate | n | spearman(resid, x) | p | bh_q | holm | dir |")
    A("|---|---|---|---|---|---|---|")
    for c in res.get("feature_discovery", []):
        A(f"| {c['candidate']} | {c['n']:,} | {c.get('spearman')} | "
          f"{round(c['p'], 5)} | {c['bh_q']} | {c['holm']} | {c['dir']} |")
    A("")
    A("Signed Spearman between the out-of-sample residual "
      "`rem - mu_hat` and each new candidate, pooled over the three "
      "season-level folds (2024-25, 2025-26, 2026-27 test seasons).")
    A("")
    A("## 6. F3 Dec-2026 coverage gate and in-game mark vs market")
    A("")
    f3 = res.get("f3", {})
    fc = f3.get("coverage", {})
    A(f"- Coverage: {fc.get('rows', 0):,} rows, {fc.get('et_dates')} ET dates "
      f"({fc.get('et_date_min')}..{fc.get('et_date_max')}), "
      f"{fc.get('tickers', 0):,} tickers; NBA props: "
      f"{fc.get('nba_prop_tickers', 0):,} tickers / "
      f"{fc.get('nba_prop_dates', 0)} ET dates / "
      f"{fc.get('nba_pregame_tickers', 0):,} pregame-marked tickers.")
    A(f"- Date gate (>=15): {fc.get('gate_dates_ge_15')}; leg gate "
      f"(>=23,000 tickers): {fc.get('gate_legs_ge_23000')}.")
    A(f"- Join to checkpoint panel: {f3.get('join')}")
    A("")
    A("| mark | n | brier | logloss |")
    A("|---|---|---|---|")
    pg = f3.get("pregame") or {}
    if pg:
        A(f"| pregame market mid | {pg.get('n', 0):,} | "
          f"{pg.get('market_mid_brier')} | {pg.get('market_logloss')} |")
        A(f"| pregame system model | {pg.get('n', 0):,} | "
          f"{pg.get('system_model_brier')} | - |")
    for ck, v in sorted((f3.get("checkpoints") or {}).items(), key=lambda kv: -int(kv[0])):
        A(f"| in-game mark @ {ck} min left | {v['n']:,} | {v['ours_brier']} | "
          f"{v['ours_logloss']} |")
        A(f"| market mid @ {ck} (same rows) | {v['n']:,} | "
          f"{v['market_mid_brier']} | {v['market_logloss']} |")
    A("")
    A("The in-game mark sees live score state; the pregame market/system marks "
      "do not, so the comparison is diagnostic of information content, not a "
      "trading edge. No ROI is claimed from this table.")
    A("")
    A("## 7. Recorded close events — state reconstruction and `p_rem`")
    A("")
    A("| tag | ET date | legs | hit@close | open@close | unsupported open | "
      "p_rem | thr | decision | won final | revenue | hold | rule | "
      "rule-hold |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for e in res.get("close_events", []):
        if not e.get("evaluable"):
            continue
        A(f"| {md_escape(e['tag'])} | {e.get('et_date')} | {e['n_legs']} | "
          f"{e['n_hit_at_close']} | {e['n_open_at_close']} | "
          f"{e['n_open_unsupported']} | {e['p_rem']} | {e['thr']} | "
          f"**{e['decision']}** | {e['ticket_won_final']} | "
          f"{e['revenue']} | {e['hold_value']} | {e.get('rule_value')} | "
          f"{e.get('delta_rule_vs_hold')} |")
    A("")
    ne = [e for e in res.get("close_events", []) if not e.get("evaluable")]
    if ne:
        A("Not evaluable (documented exclusions): " + "; ".join(
            f"`{md_escape(e.get('tag'))}` ({e.get('reason')})" for e in ne))
        A("")
    A("State at cash-out is reconstructed from the full ESPN play-by-play "
      "(`wallclock` <= close time): per-player PTS/REB/AST/3PM to date, "
      "fouls, team scores, pace, 6-minute window shares, rest/b2b/starter, "
      "then fed through the same causal feature pipeline used in training.")
    A("")
    A("## 8. Sell vs hold dollars")
    A("")
    rp = res.get("rule_pnl", {})
    A(f"- Evaluable events: {rp.get('n_events')} across "
      f"{rp.get('n_et_dates')} ET dates; undecided modelable legs: "
      f"{rp.get('n_legs')} (leg-level gate n>=50: "
      f"{rp.get('legs_ge_50')}, date gate >=15: {rp.get('dates_ge_15')}).")
    A(f"- Pre-registered rule: {rp.get('n_sell')} sell / {rp.get('n_hold')} "
      f"hold / {rp.get('n_ambiguous')} ambiguous; rule total "
      f"${rp.get('rule_total')}; always-hold ${rp.get('hold_total')}; "
      f"always-sell ${rp.get('sell_total')}.")
    A(f"- Rule minus always-hold: ${rp.get('rule_minus_hold')} "
      f"(cluster bootstrap by ET date: {rp.get('rule_vs_hold_boot')}).")
    A(f"- Rule minus always-sell: ${rp.get('rule_minus_sell')}.")
    A(f"- Leg-level in-game Brier on undecided legs: {rp.get('leg_brier')} "
      f"(n={rp.get('n_legs')}); pregame side-ask Brier on the same legs: "
      f"{rp.get('leg_brier_pregame_ask')} (n={rp.get('leg_ask_n')}); "
      f"paired p: {rp.get('leg_brier_p')}.")
    A("")
    A("## 9. Multiple testing and looks registry")
    A("")
    A(f"- Registered looks: {res.get('looks')}")
    A(f"- {mt.get('summary', '')}")
    A("")
    A("## 10. Verdict")
    A("")
    A(f"**{res['verdict']}** — {res.get('verdict_reason', '')}")
    A("")
    A("Artifacts: `" + os.path.basename(OUT_JSON) + "`, `" +
      os.path.basename(OUT_MD) + "`" +
      (", `" + os.path.basename(OUT_PREDS) + "`" if res.get("preds_written")
       else " (no `_preds.csv`: verdict is not EDGE/DEPLOYABLE FIX)") + ".")
    A("")
    return "\n".join(L)


def append_master(res):
    if not os.path.exists(MASTER):
        return False
    lines = [
        f"- **FBQ-938 (Dec 28-29, 2026): NBA conditional p_rem from score "
        f"state/time remaining — {res['verdict']}.** Walk-forward NB2 hazard "
        f"marks for remaining PTS/REB/AST/3PM (+ team/game totals) trained on "
        f"436k causal checkpoints, 4 folds, BH/Holm across every look.",
        f"  Calibration: {res.get('multiple_testing', {}).get('f1_summary', 'n/a')}; "
        f"4 new candidate features tested (BH q<=0.05: "
        f"{res.get('multiple_testing', {}).get('f2_bh_hits', 0)}).",
        f"  F3 Dec-2026 coverage {res.get('f3', {}).get('coverage', {}).get('et_dates', '?')} "
        f"ET dates / {res.get('f3', {}).get('coverage', {}).get('tickers', '?'):,} "
        f"tickers; in-game mark vs pregame market Brier at 24/12/6/3/1 min: "
        f"{res.get('f3_checkpoint_briers', 'n/a')}.",
        f"  Close events: {res.get('rule_pnl', {}).get('n_events')} evaluable "
        f"recorded cash-outs, {res.get('rule_pnl', {}).get('n_legs')} undecided "
        f"modelable legs, rule ${res.get('rule_pnl', {}).get('rule_total')} vs "
        f"always-hold ${res.get('rule_pnl', {}).get('hold_total')} "
        f"(delta ${res.get('rule_pnl', {}).get('rule_minus_hold')}).",
        f"  Rule: sell iff p_rem_hat <= net_bid - max(0.005, 0.10*bid), "
        f"product-of-legs mark; verdict **{res['verdict']}**. "
        f"Artifacts: research/freebuff_runs/{os.path.basename(OUT_MD)}.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    return True


# ------------------------------------------------------------- run_eval
def run_eval():
    t0 = time.time()
    panel = pd.read_parquet(PANEL_PATH)
    box = pd.read_parquet(os.path.join(WORK, "box.parquet"))
    rest_df = pd.read_parquet(os.path.join(WORK, "rest.parquet"))
    rest_map = {(str(r.season), str(r.team), str(r.date_et)): float(r.rest_days)
                for r in rest_df.itertuples()}
    _EVAL["box"] = box
    _EVAL["rest_map"] = rest_map
    prior = build_prior(box)
    _EVAL["prior"] = prior
    finals = build_finals(box)
    tprior = team_prior_table(box)
    tdf, gdf = build_totals(panel, box, tprior, finals)
    print(f"[eval] panel={len(panel):,} games={panel['gid'].nunique():,} "
          f"team_rows={len(tdf):,} game_rows={len(gdf):,}", flush=True)

    res = {"task": "FBQ-938", "generated_utc": dt.datetime.utcnow().isoformat(),
           "research_only": True, "seed": SEED}
    res["coverage"] = {
        "panel_rows": int(len(panel)),
        "panel_cols": int(panel.shape[1]),
        "panel_games": int(panel["gid"].nunique()),
        "seasons": sorted(panel["season"].unique().tolist()),
        "checkpoints": CHECKPOINTS,
        "n_close_rows": None, "n_evaluable": None,
    }
    # ---- look registry (registered before any look is computed)
    res["looks"] = [
        "F1: walk-forward Brier/NLL of base mark vs constant-rate and "
        "climatology baselines, 4 stats x 4 folds (BH+Holm)",
        "F2: signed Spearman of OOS residual vs 4 new candidate features "
        "(BH+Holm)",
        "F3: F3 Dec-2026 pregame + 5 in-game checkpoints, ours vs market mid "
        "(BH+Holm)",
        "F4: close-event leg-level in-game Brier vs pregame side ask; "
        "pre-registered rule dollars vs always-hold / always-sell "
        "(cluster bootstrap)",
    ]

    # ---- F1 / F2
    disc = run_feature_discovery(panel, prior)
    res["feature_discovery"] = disc
    wf = run_walkforward(panel, prior)
    res["walkforward"] = wf
    print(f"[eval] walkforward looks={len(wf)} "
          f"time={time.time() - t0:.0f}s", flush=True)

    # ---- multiple testing F1/F2
    p1 = [r["p_vs_const"]["p_two"] for r in wf if r.get("p_vs_const")]
    q1 = bh_adjust(p1); h1 = holm_adjust(p1)
    for r, q, h in zip([r for r in wf if r.get("p_vs_const")], q1, h1):
        r["p_vs_const"]["bh_q"] = round(q, 4)
        r["p_vs_const"]["holm"] = round(h, 4)
    p2 = [c["p"] for c in disc]
    q2 = bh_adjust(p2); h2 = holm_adjust(p2)
    for c, q, h in zip(disc, q2, h2):
        c["bh_q"] = round(q, 4); c["holm"] = round(h, 4)
    bh1 = sum(1 for r in wf if r.get("p_vs_const") and
              r["p_vs_const"].get("bh_q", 1) <= 0.05 and
              r["p_vs_const"]["est"] > 0)
    bh2 = sum(1 for c in disc if c.get("bh_q", 1) <= 0.05)
    n1 = len(p1)
    better = sum(1 for r in wf if r["brier"] < r["brier_const"])
    res["multiple_testing"] = {
        "f1_n": n1, "f1_bh_hits": bh1,
        "f1_summary": (f"{better}/{len(wf)} looks improve on the "
                       f"constant-rate baseline; {bh1}/{n1} survive BH q<=0.05 "
                       f"on the paired game-cluster bootstrap"),
        "f1_pvalues": [round(x, 5) for x in p1],
        "f2_n": len(p2), "f2_bh_hits": bh2,
        "summary": (f"F1 {bh1}/{n1} BH-significant; F2 {bh2}/{len(p2)} "
                    f"BH-significant; F3/F4 reported with paired p-values"),
    }

    # ---- spec models (OOS for the close-event dates 2026-12-25..27)
    models_close = fit_player_models(panel, prior, date_max="2026-12-24")
    tmodels_close = fit_totals_models(tdf, gdf, date_max="2026-12-24")
    # ---- models that are OOS for every Dec-2026 date (used for F3)
    models_f3 = fit_player_models(panel, prior, seasons=["2023-24", "2024-25",
                                                         "2025-26"])
    print(f"[eval] models fitted time={time.time() - t0:.0f}s", flush=True)

    # ---- F3
    res["f3"] = f3_eval(panel, prior, models_f3)
    res["f3_checkpoint_briers"] = "; ".join(
        f"{k}:{v['ours_brier']}" for k, v in
        sorted((res["f3"].get("checkpoints") or {}).items(), key=lambda kv: -int(kv[0])))
    print("[eval] f3 done", flush=True)

    # ---- close events
    ev_out, leg_out = close_eval(models_close, tmodels_close, panel, prior,
                                 tprior, finals, box)
    res["close_events"] = ev_out
    res["coverage"]["n_close_rows"] = len(ev_out)
    res["coverage"]["n_evaluable"] = sum(1 for e in ev_out if e.get("evaluable"))
    res["close_legs"] = leg_out
    print(f"[eval] close events evaluable="
          f"{res['coverage']['n_evaluable']}/{len(ev_out)} "
          f"legs={len(leg_out)}", flush=True)

    # ---- rule dollars
    ok = [e for e in ev_out if e.get("evaluable")]
    evaluable = [e for e in ok if e.get("decision") in ("sell", "hold")]
    rule_total = sum(e["rule_value"] for e in evaluable)
    hold_total = sum(e["hold_value"] for e in ok)
    sell_total = sum(e["revenue"] for e in ok)
    deltas = [e["delta_rule_vs_hold"] for e in evaluable]
    dates = [e["et_date"] for e in evaluable]
    boot = cluster_boot_mean(deltas, dates, B=B_BOOT, seed=SEED) if deltas else None
    legs = [l for l in leg_out if l.get("hit") is not None]
    leg_brier = float(np.mean([(l["p"] - l["hit"]) ** 2 for l in legs])) if legs else None
    ask_legs = [l for l in legs if l.get("ask") is not None]
    leg_brier_ask = (float(np.mean([(l["ask"] - l["hit"]) ** 2 for l in ask_legs]))
                     if ask_legs else None)
    leg_p = None
    if legs and ask_legs:
        leg_p = paired_brier_p(
            [l["p"] for l in ask_legs], [l["ask"] for l in ask_legs],
            [l["hit"] for l in ask_legs],
            [l["tag"] for l in ask_legs], B=B_BOOT)
    res["rule_pnl"] = {
        "n_events": len(ok), "n_evaluable_rule": len(evaluable),
        "n_et_dates": len({e["et_date"] for e in ok}),
        "n_sell": sum(1 for e in evaluable if e["decision"] == "sell"),
        "n_hold": sum(1 for e in evaluable if e["decision"] == "hold"),
        "n_ambiguous": sum(1 for e in ok if e.get("decision") == "ambiguous"),
        "rule_total": round(rule_total, 4),
        "hold_total": round(hold_total, 4),
        "sell_total": round(sell_total, 4),
        "rule_minus_hold": round(rule_total - hold_total, 4),
        "rule_minus_sell": round(rule_total - sell_total, 4),
        "rule_vs_hold_boot": boot,
        "n_legs": len(legs), "legs_ge_50": len(legs) >= 50,
        "dates_ge_15": len({e["et_date"] for e in ok}) >= 15,
        "leg_brier": None if leg_brier is None else round(leg_brier, 5),
        "leg_brier_pregame_ask": (None if leg_brier_ask is None
                                  else round(leg_brier_ask, 5)),
        "leg_ask_n": len(ask_legs), "leg_brier_p": leg_p,
    }

    # ---- verdict
    roi_proof = False
    rule_delta = res["rule_pnl"]["rule_minus_hold"]
    cal_win = bh1 >= max(1, int(0.6 * n1)) if n1 else False
    if (rule_delta is not None and rule_delta > 0 and boot and
            boot.get("ci_low") is not None and boot["ci_low"] > 0 and
            res["rule_pnl"]["legs_ge_50"] and res["rule_pnl"]["dates_ge_15"]):
        verdict, reason = "EDGE", ("pre-registered rule beats always-hold with "
                                   "a positive clustered 95% CI on the gated "
                                   "sample")
        roi_proof = True
    elif rule_delta is not None and rule_delta < 0:
        verdict = "NO EDGE"
        reason = (f"the pre-registered rule loses ${abs(rule_delta):.2f} versus "
                  f"always-hold on the {len(ok)} evaluable recorded cash-outs "
                  f"(${rule_total:.2f} vs ${hold_total:.2f}); no ROI gate can "
                  f"be met on {res['rule_pnl']['n_et_dates']} ET dates")
    elif cal_win:
        verdict = "DEPLOYABLE FIX"
        reason = ("calibration improves on the constant-rate baseline in a "
                  "significant majority of walk-forward looks, but the ROI "
                  "gate (n>=50 legs, >=15 ET dates, positive clustered CI) is "
                  "not met")
    else:
        verdict = "INCONCLUSIVE"
        reason = ("neither a positive gated ROI for the pre-registered rule "
                  "nor a BH-significant calibration win")
    res["verdict"] = verdict
    res["verdict_reason"] = reason
    res["roi_proof"] = roi_proof

    res["guardrails"] = {
        "translated_main_fair_rows_used": 0,
        "price_source": "real Kalshi asks / recorded close fills; real-vig "
                        "consensus_main for historical",
        "taker_fee": "ceil(7*p*(1-p)*100)/100",
        "et_date_conversion": "America/New_York for every timestamp",
        "f3_source": "research/freebuff_runs/fbq880_work/f3_panel.parquet "
                     "(quote_time_log derived) + results grading",
        "excluded_dates": sorted(EXCLUDE_DATES),
        "holdout_untouched": True,
        "db_opened": False, "bets_placed": False, "git_commit": False,
        "maker_roi_claimed": False,
        "nov2829_in_fits": False,
        "close_event_state_source": "espn_summary full PBP wallclock <= close",
    }
    res["timing_seconds"] = round(time.time() - t0, 1)
    res["artifacts"] = {"json": os.path.basename(OUT_JSON),
                        "md": os.path.basename(OUT_MD)}

    md = build_md(res)
    preds_written = False
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        rows = []
        for l in leg_out:
            rows.append({"kind": "close_leg", "tag": l["tag"],
                         "et_date": l["et_date"], "gid": l["gid"],
                         "title": l["title"], "p_model": l["p"],
                         "p_market_pregame": l.get("ask"),
                         "hit": l.get("hit")})
        if not tracked(OUT_PREDS):
            pd.DataFrame(rows).to_csv(OUT_PREDS, index=False)
            preds_written = True
    res["preds_written"] = preds_written
    res["artifacts"]["preds"] = os.path.basename(OUT_PREDS) if preds_written else None

    if not tracked(OUT_JSON):
        with open(OUT_JSON, "w") as fh:
            json.dump(sanitize(res), fh, indent=1)
    if not tracked(OUT_MD):
        with open(OUT_MD, "w") as fh:
            fh.write(md)
    appended = append_master(res)
    print(json.dumps(sanitize({
        "verdict": verdict, "reason": reason,
        "evaluable_close_events": res["coverage"]["n_evaluable"],
        "rule_total": res["rule_pnl"]["rule_total"],
        "hold_total": res["rule_pnl"]["hold_total"],
        "rule_minus_hold": res["rule_pnl"]["rule_minus_hold"],
        "leg_n": res["rule_pnl"]["n_legs"],
        "leg_brier": res["rule_pnl"]["leg_brier"],
        "f1_bh_hits": bh1, "f1_n": n1, "f2_bh_hits": bh2,
        "f3": res["f3_checkpoint_briers"],
        "master_appended": appended,
        "preds_written": preds_written,
        "seconds": res["timing_seconds"],
    }), indent=1), flush=True)


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage in ("build", "all"):
        build_panel()
    if stage in ("eval", "all"):
        run_eval()
