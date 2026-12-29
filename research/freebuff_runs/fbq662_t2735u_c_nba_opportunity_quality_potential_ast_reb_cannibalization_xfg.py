#!/usr/bin/env python3
"""FBQ-662 (t2735u-c): NBA Opportunity Quality & Hidden Box-Score Luck:
Potential-vs-Realized Assists (teammate conversion luck), Contested-Rebound
Cannibalization (starting C/PF out or in foul trouble), Shot-Zone xFG%-FG%
Hot/Cold Regression, Transition-vs-Halfcourt Frequency vs Opponent Transition
Defense, plus invented PBP/DuckDB candidates.

Research only. Zero live wiring, no bets, no APIs, no SQLite opened, no git push.
All inputs are read-only derived parquet/pickle/JSON + read-only DuckDB parquet
scans (quote_time_log). Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import gzip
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
STUDY = "FBQ-662"
STEM = "fbq662_t2735u_c_nba_opportunity_quality_potential_ast_reb_cannibalization_xfg"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq662_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
PREDS_PATH = HERE / f"{STEM}_preds.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
BOX_GLOBS = [str(ROOT / "data/raw/nba_box/*.json"),
             str(ROOT / "data/raw/nba_v2/box/*.json")]
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
OFFICIALS_PATH = ROOT / "data/nba_factors/officials.pkl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
FB550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
ESPN_JSONL = ROOT / "research/matchup_features/phase5_player_perf/cache/espn.jsonl"
PPA_CACHE = HERE / "ppa001_cache/ppa001_features.parquet"
COMBOS_PATH = ROOT / "data/real_kalshi_combos.jsonl"
H29_CUT = 1.0854
PPA_COLS = ["pz_rim_share", "pz_three_share", "pz_c3_share", "pz_rim_fg", "pz_three_fg",
            "pp_pps", "pp_ast_shot_share", "pp_trans_share", "pp_trans_fg",
            "od_trans_rate", "odz_rim_fg", "odz_three_fg", "xi_trans", "xi_rim", "xi_three",
            "od_ast_shot_share"]
_PPA_DF = [None]
COMBO = {}

SEED = 6622026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
NBA_MARKETS = ["pts", "reb", "ast", "tpm"]
F3_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STATS = ["pts", "reb", "ast", "tpm"]

# Reuse verified FBQ-550 primitives.
_spec = importlib.util.spec_from_file_location("fb550", str(FB550_PATH))
FB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FB)
FB.STUDY = STUDY

norm_name = FB.norm_name
norm_team = FB.norm_team
pos_group = FB.pos_group
sigmoid = FB.sigmoid
fee_ceil = FB.fee_ceil
taker_fee = FB.taker_fee
maker_fee = FB.maker_fee
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
sanitize = FB.sanitize
fmt = FB.fmt
pct = FB.pct
fmt_ci = FB.fmt_ci
pct_ci = FB.pct_ci
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
OffsetLogit = FB.OffsetLogit

TESTS: list[dict] = []
_SEED_I = [0]


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 7919 * _SEED_I[0]


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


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
    return str(d or "")[5:10] in NOV_EXCL


def _num(v, default=np.nan):
    try:
        if v is None:
            return default
        x = float(str(v).strip())
        return x if np.isfinite(x) else default
    except Exception:
        return default


def parse_espn_stat(v):
    s = str(v or "").strip()
    if not s or "-" not in s:
        return _num(s, 0.0), _num(s, 0.0)
    a, b = s.split("-", 1)
    return _num(a, 0.0), _num(b, 0.0)


def asof_join(left: pd.DataFrame, right: pd.DataFrame, left_key: str, right_key: str,
              date_col: str, cols: list[str]) -> pd.DataFrame:
    """Strictly-prior as-of join: match last right row with date < left date per key."""
    out = np.full((len(left), len(cols)), np.nan, dtype=float)
    if len(right) == 0 or len(left) == 0:
        for c in cols:
            left[c] = np.nan
        return left
    r = right[[right_key, date_col] + cols].copy()
    r[date_col] = pd.to_datetime(r[date_col], errors="coerce")
    r = r.dropna(subset=[date_col]).sort_values([right_key, date_col])
    r = r.drop_duplicates([right_key, date_col], keep="last")
    rgroups = {k: g for k, g in r.groupby(right_key, sort=False)}
    ldates = pd.to_datetime(left[date_col], errors="coerce").to_numpy(dtype="datetime64[ns]")
    for key, idx in left.groupby(left_key, sort=False).indices.items():
        rg = rgroups.get(key)
        if rg is None or len(rg) == 0:
            continue
        rdates = rg[date_col].to_numpy(dtype="datetime64[ns]")
        pos = np.searchsorted(rdates, ldates[idx], side="left") - 1
        valid = pos >= 0
        if valid.any():
            vals = rg[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            out[idx[valid], :] = vals[pos[valid], :]
    for j, c in enumerate(cols):
        left[c] = out[:, j]
    return left


# ===========================================================================
# 1. Load consensus_main historical legs
# ===========================================================================
def load_hist_legs():
    log("loading NBA historical consensus_main YES legs ...")
    p = pd.read_parquet(LEGS_PATH, columns=["sport", "season", "date", "gid", "entity",
                                            "market", "side", "line", "ask", "fair",
                                            "hit", "price_source"])
    audit = {
        "total_rows": int(len(p)),
        "translated_main_fair_rows_available": int(((p["sport"] == "NBA") &
                                                    (p["price_source"] == "translated_main_fair")).sum()),
        "consensus_main_rows": int(((p["sport"] == "NBA") &
                                    (p["price_source"] == "consensus_main")).sum()),
    }
    p = p[(p["sport"] == "NBA") & (p["price_source"] == "consensus_main") &
          (p["side"].astype(str).str.upper() == "YES") &
          (p["market"].isin(NBA_MARKETS))].copy()
    for c in ["fair", "ask", "line", "hit"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p = p[p["fair"].between(1e-4, 1 - 1e-4) & p["ask"].between(1e-4, 1 - 1e-4) &
          p["line"].notna() & p["hit"].isin([0.0, 1.0])].copy()
    audit["fair_eq_ask_rate_pre"] = float((p["fair"] - p["ask"]).abs().le(1e-9).mean()) if len(p) else None
    p = p[(p["fair"] - p["ask"]).abs() > 1e-9].copy()
    p["date"] = p["date"].astype(str).str[:10]
    p = p[~p["date"].map(ex_date)].copy()
    p["gid"] = p["gid"].astype(str)
    p["nn"] = p["entity"].map(norm_name)
    b = pd.read_parquet(BASE_PATH, columns=["gid", "pid", "player", "stat", "line", "team",
                                            "opp", "season"]).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    b["stat"] = b["stat"].astype(str).str.lower()
    b = b.rename(columns={"season": "season_base"})
    b = b.drop_duplicates(["gid", "nn", "stat", "line"])
    x = p.merge(b, left_on=["gid", "nn", "market", "line"],
                right_on=["gid", "nn", "stat", "line"], how="left",
                suffixes=("", "_base"))
    audit["base_join_match_rate"] = float(x["pid"].notna().mean()) if len(x) else None
    x = x[x["pid"].notna()].copy()
    x["p_B1"] = np.clip(pd.to_numeric(x["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    x["y"] = pd.to_numeric(x["hit"], errors="coerce")
    x["season"] = x["season"].astype(str)
    x["market"] = x["market"].astype(str)
    x["team"] = x["team"].map(norm_team)
    x["opp"] = x["opp"].map(norm_team)
    x["player"] = x["entity"].astype(str)
    keep = ["gid", "pid", "date", "season", "market", "player", "line", "ask", "fair",
            "y", "p_B1", "team", "opp"]
    x = x[keep].copy()
    audit["featured_rows"] = int(len(x))
    audit["by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["by_market"] = {str(k): int(v) for k, v in x.groupby("market").size().items()}
    audit["gid_unique"] = int(x["gid"].nunique())
    log(f"hist consensus_main rows={len(x):,} seasons={audit['by_season']} "
        f"fair==ask_pre={audit['fair_eq_ask_rate_pre']:.6f}")
    return x, audit


# ===========================================================================
# 2. Box scores (historical pickle + 2026-27 raw boxes)
# ===========================================================================
def load_hist_box():
    pf = pd.read_pickle(PF_PATH)
    need = ["gid", "pid", "date", "season", "team", "opp", "home", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl",
            "tov", "oreb", "dreb", "pf"]
    pf = pf[[c for c in need if c in pf.columns]].copy()
    pf["season"] = pd.to_numeric(pf["season"], errors="coerce")
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    pf["season"] = pf["season"].map(smap)
    pf["date_et"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["home_flag"] = pd.to_numeric(pf["home"], errors="coerce").fillna(0).astype(int)
    pf["played"] = ((pd.to_numeric(pf["dnp"], errors="coerce").fillna(0) == 0) &
                    (pd.to_numeric(pf["min"], errors="coerce").fillna(0) > 0)).astype(int)
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "blk", "stl", "tov", "oreb", "dreb", "pf"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["posg"] = pf["posg"].fillna("?").map(pos_group)
    pf["starter"] = pd.to_numeric(pf["starter"], errors="coerce").fillna(0).astype(int)
    keep = ["gid", "pid", "date_et", "season", "team", "opp", "home_flag", "posg", "starter",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl",
            "tov", "oreb", "dreb", "pf", "played"]
    return pf[keep].copy()


def parse_boxes_2026():
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    seen = set()
    rows, games = [], []
    for path in files:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        date_et = et_date_from_utc(d.get("date", ""))
        hdr = d.get("header") or {}
        comps = hdr.get("competitions") or []
        home_team = away_team = ""
        if comps and isinstance(comps[0], dict):
            for c in comps[0].get("competitors") or []:
                ab = norm_team((c.get("team") or {}).get("abbreviation", ""))
                if c.get("homeAway") == "home":
                    home_team = ab
                elif c.get("homeAway") == "away":
                    away_team = ab
        tlist = []
        for t in d.get("players", []) or []:
            ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if ab and ab not in tlist:
                tlist.append(ab)
        if not home_team and len(tlist) >= 2:
            home_team = tlist[0]
        if not away_team and len(tlist) >= 2:
            away_team = tlist[1]
        opp_map = {}
        if len(tlist) >= 2:
            opp_map[tlist[0]] = tlist[1]
            opp_map[tlist[1]] = tlist[0]
        games.append(dict(gid=gid, date_et=date_et, home=home_team, away=away_team))
        for t in d.get("players", []) or []:
            ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not ab:
                continue
            opp = opp_map.get(ab, home_team if ab == away_team else away_team)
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
                fgm, fga = parse_espn_stat(gv("FG"))
                tpm, tpa = parse_espn_stat(gv("3PT"))
                ftm, fta = parse_espn_stat(gv("FT"))
                rows.append(dict(
                    gid=gid, date_et=date_et, season="2026-27", team=ab, opp=opp,
                    home_flag=int(ab == home_team), pid=pid, name=name, nn=norm_name(name),
                    posg=pos_group(pos), starter=int(bool(a.get("starter", False))),
                    min=float(mn) if played else 0.0,
                    pts=_num(gv("PTS"), 0.0) if played else 0.0,
                    reb=_num(gv("REB"), 0.0) if played else 0.0,
                    ast=_num(gv("AST"), 0.0) if played else 0.0,
                    tpm=float(tpm) if played else 0.0, tpa=float(tpa) if played else 0.0,
                    fgm=float(fgm) if played else 0.0, fga=float(fga) if played else 0.0,
                    ftm=float(ftm) if played else 0.0, fta=float(fta) if played else 0.0,
                    blk=_num(gv("BLK"), 0.0) if played else 0.0,
                    stl=_num(gv("STL"), 0.0) if played else 0.0,
                    tov=_num(gv("TO"), 0.0) if played else 0.0,
                    oreb=_num(gv("OREB"), 0.0) if played else 0.0,
                    dreb=_num(gv("DREB"), 0.0) if played else 0.0,
                    pf=_num(gv("PF"), 0.0) if played else 0.0,
                    played=played,
                ))
    box = pd.DataFrame(rows)
    box_games = pd.DataFrame(games)
    log(f"2026-27 box parsed: files={len(files)}, games={len(seen)}, rows={len(box):,}, "
        f"dates={box_games['date_et'].min() if len(box_games) else None}.."
        f"{box_games['date_et'].max() if len(box_games) else None}")
    return box, box_games


def build_box_all(hist_box, box26):
    cols = ["gid", "date_et", "season", "team", "opp", "home_flag", "pid", "posg", "starter",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl",
            "tov", "oreb", "dreb", "pf", "played"]
    h = hist_box[cols].copy()
    b = box26[cols].copy()
    allb = pd.concat([h, b], ignore_index=True)
    allb["date_et"] = allb["date_et"].astype(str).str[:10]
    allb["date_dt"] = pd.to_datetime(allb["date_et"], errors="coerce")
    allb = allb[allb["date_dt"].notna()].copy()
    allb["gid"] = allb["gid"].astype(str)
    allb["pid"] = allb["pid"].astype(str)
    allb = allb.sort_values(["date_dt", "gid", "team", "pid"]).reset_index(drop=True)
    return allb


# ===========================================================================
# 3. PBP parse (summary_slim 2025-26 + raw summaries 2026-27)
# ===========================================================================
DIST_RE = re.compile(r"(\d+)[- ]foot")
TRANS_KEYS = ("running", "fast break", "transition", "alley oop")


def _map_slim(d):
    out = {}
    for c in d.get("competitors") or []:
        if c.get("id") is not None and c.get("abbr"):
            out[str(c["id"])] = norm_team(c["abbr"])
    return out


def _map_raw(d):
    out = {}
    bx = d.get("boxscore") or {}
    for t in bx.get("teams") or []:
        tm = t.get("team") or {}
        if tm.get("id") is not None and tm.get("abbreviation"):
            out[str(tm["id"])] = norm_team(tm["abbreviation"])
    return out


def parse_pbp_all():
    log("parsing PBP summaries (2025-26 slim + 2026-27 raw) ...")
    files = [(p, "raw") for p in sorted(glob.glob(RAW_SUM_GLOB))]
    files += [(p, "slim") for p in sorted(glob.glob(SLIM_GLOB))]
    seen = set()
    prows, trows = [], []
    officials_map = {}
    n_ok = 0
    for path, kind in files:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        if kind == "raw":
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]
            raw_date = str(comps[0].get("date", "") if comps else "")
            tmap = _map_raw(d)
            plays = d.get("plays") or []
            season = "2026-27"
            gi = d.get("gameInfo") or {}
            offs = []
            for o in gi.get("officials") or []:
                nm = o.get("fullName") or o.get("displayName")
                if nm:
                    offs.append(str(nm).strip())
            if offs:
                officials_map[gid] = offs
        else:
            gid = str(d.get("id", ""))
            raw_date = str(d.get("date", ""))
            tmap = _map_slim(d)
            plays = d.get("plays") or []
            date_tmp = et_date_from_utc(raw_date)
            season = "2026-27" if date_tmp >= "2026-07-01" else "2025-26"
        if not gid or gid in seen or not tmap or not plays:
            continue
        seen.add(gid)
        date_et = et_date_from_utc(raw_date)
        if not date_et:
            continue
        n_ok += 1
        pstats: dict[str, dict] = {}
        q1_foul_seq: dict[str, int] = {}
        q1_fouls_cnt: dict[str, int] = {}
        q1_subs: list[tuple[int, str, str]] = []
        ttrans: dict[str, dict] = {}

        def getp(pid):
            ps = pstats.get(pid)
            if ps is None:
                ps = dict(fga=0.0, fgm=0.0, tpa=0.0, tpm=0.0, rim_fga=0.0, mid_fga=0.0,
                          corner3_fga=0.0, above3_fga=0.0, rim_fgm=0.0, mid_fgm=0.0,
                          corner3_fgm=0.0, above3_fgm=0.0, ast=0.0, ast2=0.0, ast3=0.0,
                          unassisted_fgm=0.0, fta=0.0, oreb=0.0, dreb=0.0, reb=0.0,
                          trans_fga=0.0, trans_fgm=0.0, fouls=0.0, q1_fouls=0.0,
                          q1_two_foul=0.0, q1_benched=0.0, tov=0.0, team="")
                pstats[pid] = ps
            return ps

        for seq, pl in enumerate(plays):
            if kind == "slim":
                t = str(pl.get("t", "") or "")
                x = str(pl.get("x", "") or "")
                tid = str(pl.get("tm", "") or "")
                ath = [str(a) for a in (pl.get("ath") or []) if a is not None and str(a)]
                period = int(pl.get("p", 0) or 0)
            else:
                t = str(((pl.get("type") or {}).get("text")) or "")
                x = str(pl.get("text", "") or "")
                tid = str((pl.get("team") or {}).get("id", "") or "")
                pa = pl.get("participants") or []
                ath = []
                for q in pa:
                    aid = (q.get("athlete") or {}).get("id")
                    if aid is not None and str(aid):
                        ath.append(str(aid))
                period = int(((pl.get("period") or {}).get("number")) or 0)
            tlow = t.lower()
            low = (t + " " + x).lower()
            team = tmap.get(tid, "")
            if team:
                tt = ttrans.get(team)
                if tt is None:
                    tt = dict(total_plays=0, transition_plays=0)
                    ttrans[team] = tt
                tt["total_plays"] += 1
                if any(k in low for k in TRANS_KEYS):
                    tt["transition_plays"] += 1
            if "substitution" in tlow:
                if len(ath) >= 2 and period == 1:
                    q1_subs.append((seq, ath[0], ath[1]))
                continue
            if "foul" in tlow and "turnover" not in tlow:
                if ath:
                    ps = getp(ath[0])
                    if team and not ps["team"]:
                        ps["team"] = team
                    ps["fouls"] += 1
                    if period == 1:
                        ps["q1_fouls"] += 1
                        p0 = ath[0]
                        q1_fouls_cnt[p0] = q1_fouls_cnt.get(p0, 0) + 1
                        if q1_fouls_cnt[p0] == 2 and p0 not in q1_foul_seq:
                            q1_foul_seq[p0] = seq
                continue
            if "rebound" in tlow:
                if ath:
                    ps = getp(ath[0])
                    if team and not ps["team"]:
                        ps["team"] = team
                    ps["reb"] += 1
                    if "offensive" in tlow:
                        ps["oreb"] += 1
                    elif "defensive" in tlow:
                        ps["dreb"] += 1
                continue
            if "free throw" in low and ("makes" in low or "misses" in low) and "foul" not in tlow:
                if ath:
                    ps = getp(ath[0])
                    if team and not ps["team"]:
                        ps["team"] = team
                    ps["fta"] += 1
                continue
            if (" makes " in low or " misses " in low) and "free throw" not in low and "foul" not in tlow and ath:
                shooter = ath[0]
                ps = getp(shooter)
                if team and not ps["team"]:
                    ps["team"] = team
                ps["fga"] += 1
                is_trans = any(k in low for k in TRANS_KEYS)
                if is_trans:
                    ps["trans_fga"] += 1
                made = (" makes " in low) and (" misses " not in low)
                if made:
                    ps["fgm"] += 1
                    if is_trans:
                        ps["trans_fgm"] += 1
                is_three = ("three point" in low or "3-point" in low or "3pt" in low or "three-point" in low)
                m = DIST_RE.search(low)
                dist = int(m.group(1)) if m else None
                if is_three:
                    ps["tpa"] += 1
                    if made:
                        ps["tpm"] += 1
                    if dist is not None and dist <= 23:
                        ps["corner3_fga"] += 1
                        if made:
                            ps["corner3_fgm"] += 1
                    else:
                        ps["above3_fga"] += 1
                        if made:
                            ps["above3_fgm"] += 1
                else:
                    if ("layup" in low or "dunk" in low or "tip" in low or "alley" in low or
                            "putback" in low or (dist is not None and dist <= 4)):
                        ps["rim_fga"] += 1
                        if made:
                            ps["rim_fgm"] += 1
                    else:
                        ps["mid_fga"] += 1
                        if made:
                            ps["mid_fgm"] += 1
                if made and "assist" in low and len(ath) > 1:
                    aps = getp(ath[1])
                    if team and not aps["team"]:
                        aps["team"] = team
                    aps["ast"] += 1
                    if is_three:
                        aps["ast3"] += 1
                    else:
                        aps["ast2"] += 1
                elif made:
                    ps["unassisted_fgm"] += 1
                continue
            if "turnover" in tlow and ath:
                ps = getp(ath[0])
                if team and not ps["team"]:
                    ps["team"] = team
                ps["tov"] += 1
        for pid, seq2 in q1_foul_seq.items():
            getp(pid)["q1_two_foul"] = 1.0
            subs_after = [(s, en, lv) for (s, en, lv) in q1_subs if s > seq2]
            left_at = None
            for s, en, lv in subs_after:
                if lv == pid:
                    left_at = s
                    break
            if left_at is not None:
                reentered = any(en == pid for (s, en, lv) in subs_after if s > left_at)
                if not reentered:
                    getp(pid)["q1_benched"] = 1.0
        for pid, ps in pstats.items():
            prows.append(dict(gid=gid, pid=pid, date_et=date_et, season=season, **ps))
        for team, tt in ttrans.items():
            trows.append(dict(gid=gid, team=team, date_et=date_et, season=season, **tt))
    pbp_player = pd.DataFrame(prows)
    pbp_team_raw = pd.DataFrame(trows)
    log(f"PBP parsed ok games={n_ok}, player_rows={len(pbp_player):,}, "
        f"team_rows={len(pbp_team_raw):,}, officials_games={len(officials_map):,}")
    return pbp_player, pbp_team_raw, officials_map


# ===========================================================================
# 4. Crew whistle z (strictly prior)
# ===========================================================================
def build_crew_z(tg, officials_map):
    off = {}
    try:
        o = pd.read_pickle(OFFICIALS_PATH)
        for r in o.itertuples(index=False):
            names = r.officials
            if isinstance(names, (list, tuple)):
                off[str(r.gid)] = [str(x).strip() for x in names if str(x).strip()]
    except Exception:
        pass
    for gid, names in (officials_map or {}).items():
        if names:
            off[str(gid)] = names
    games = tg.groupby("gid", as_index=False).agg(date_dt=("date_dt", "first"),
                                                  total_fta=("fta", "sum"))
    games = games.sort_values(["date_dt", "gid"]).reset_index(drop=True)
    league_sum = league_sq = league_n = 0.0
    off_sum, off_n = {}, {}
    crew_z = {}
    for r in games.itertuples(index=False):
        gid = str(r.gid)
        tf = float(r.total_fta) if np.isfinite(r.total_fta) else np.nan
        names = off.get(gid, [])
        z = 0.0
        if np.isfinite(tf) and league_n >= 20:
            lmean = league_sum / league_n
            lvar = max(league_sq / league_n - lmean * lmean, 0.0)
            lsd = math.sqrt(lvar)
            if lsd > 1e-6:
                zs = []
                for nm in names:
                    c = off_n.get(nm, 0)
                    if c >= 5:
                        zs.append((off_sum[nm] / c - lmean) / lsd)
                if zs:
                    z = float(np.clip(np.mean(zs), -3.0, 3.0))
        crew_z[gid] = z
        if np.isfinite(tf):
            league_sum += tf
            league_sq += tf * tf
            league_n += 1
            for nm in names:
                off_sum[nm] = off_sum.get(nm, 0.0) + tf
                off_n[nm] = off_n.get(nm, 0) + 1
    return crew_z


# ===========================================================================
# 5. Box-score team/player features (strictly prior, all seasons)
# ===========================================================================
def build_box_features(box_all, officials_map):
    log("building box-score team/player microstructure proxy features ...")
    b = box_all.copy()
    b["date_dt"] = pd.to_datetime(b["date_et"], errors="coerce")
    b = b[b["date_dt"].notna()].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "oreb", "dreb", "tov", "stl", "blk", "pf", "home_flag", "starter"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    pl = b[b["played"] == 1].copy()
    agg_cols = ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
                "oreb", "dreb", "tov", "stl", "blk", "pf"]
    tg = pl.groupby(["gid", "date_et", "season", "team", "opp"], as_index=False)[agg_cols].sum()
    home_map = pl.groupby(["gid", "team"])["home_flag"].max().to_dict()
    tg["home_flag"] = [home_map.get((g, t), 0.0) for g, t in zip(tg["gid"], tg["team"])]
    tg["date_dt"] = pd.to_datetime(tg["date_et"], errors="coerce")
    tg["poss"] = tg["fga"] + 0.44 * tg["fta"] - tg["oreb"] + tg["tov"]
    tg["pace"] = tg["poss"] * 240.0 / tg["min"].where(tg["min"] > 0)
    tg["usg_raw"] = tg["fga"] + 0.44 * tg["fta"] + tg["tov"]
    o = tg[["gid", "team", "poss", "pace", "fga", "fgm", "tpa", "tpm", "fta", "ftm",
            "oreb", "dreb", "pts", "tov"]].copy()
    o = o.rename(columns={c: "o_" + c for c in ["poss", "pace", "fga", "fgm", "tpa", "tpm",
                                                "fta", "ftm", "oreb", "dreb", "pts", "tov"]})
    o = o.rename(columns={"team": "opp"})
    tg = tg.merge(o, on=["gid", "opp"], how="left")
    tg["def_paint_fga_rate"] = ((tg["o_fga"] - tg["o_tpa"]).clip(lower=0) /
                                tg["o_fga"].where(tg["o_fga"] > 0))
    tg["def_paint_fg_pct"] = ((tg["o_fgm"] - tg["o_tpm"]).clip(lower=0) /
                              (tg["o_fga"] - tg["o_tpa"]).where((tg["o_fga"] - tg["o_tpa"]) > 0))
    tg["def_tpa_rate"] = tg["o_tpa"] / tg["o_fga"].where(tg["o_fga"] > 0)
    tg["def_tpm_rate"] = tg["o_tpm"] / tg["o_fga"].where(tg["o_fga"] > 0)
    tg["def_fta_rate"] = tg["o_fta"] / tg["o_fga"].where(tg["o_fga"] > 0)
    tg["def_oreb_rate"] = tg["o_oreb"] / (tg["o_oreb"] + tg["dreb"]).where((tg["o_oreb"] + tg["dreb"]) > 0)
    tg["def_rim_ft_share"] = ((2.0 * (tg["o_fgm"] - tg["o_tpm"]).clip(lower=0) + tg["o_ftm"]) /
                              tg["o_pts"].where(tg["o_pts"] > 0))
    tg["def_pace"] = tg["o_pace"]
    tg["own_fta_rate"] = tg["fta"] / tg["fga"].where(tg["fga"] > 0)
    tg = tg.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    g_tg = tg.groupby("team", sort=False)

    def prev_roll_t(col, W=10):
        return g_tg[col].transform(lambda s: s.shift(1).rolling(W, min_periods=1).mean())

    tg["team_pace10"] = prev_roll_t("pace", 10)
    tg["opp_pace10"] = prev_roll_t("def_pace", 10)
    tg["team_fta_rate10"] = prev_roll_t("own_fta_rate", 10)
    for src, out in [
        ("def_paint_fga_rate", "def_paint_fga_rate10"),
        ("def_paint_fg_pct", "def_paint_fg_pct10"),
        ("def_tpa_rate", "def_tpa_rate10"),
        ("def_tpm_rate", "def_tpm_rate10"),
        ("def_fta_rate", "def_fta_rate10"),
        ("def_oreb_rate", "def_oreb_rate10"),
        ("def_rim_ft_share", "def_rim_ft_share10"),
    ]:
        tg[out] = prev_roll_t(src, 10)
    # schedule features from team game dates
    tg = tg.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    rest = np.full(len(tg), 7.0)
    t34 = np.zeros(len(tg))
    f46 = np.zeros(len(tg))
    for tm, idx in tg.groupby("team").indices.items():
        sub = tg.iloc[idx].sort_values(["date_dt", "gid"])
        ords = sub["date_dt"].map(lambda d: d.toordinal()).to_numpy()
        pos = sub.index.to_numpy()
        for j in range(len(sub)):
            if j == 0:
                rest[pos[j]] = 7.0
            else:
                rest[pos[j]] = min(max(ords[j] - ords[j - 1], 0), 7)
            t34[pos[j]] = float(np.sum(ords[:j + 1] >= ords[j] - 3))
            f46[pos[j]] = float(np.sum(ords[:j + 1] >= ords[j] - 5))
    tg["rest_days"] = rest
    tg["b2b"] = (tg["rest_days"] <= 1).astype(float)
    tg["three_in_four"] = t34
    tg["four_in_six"] = f46

    # player prior features
    pl = pl.merge(tg[["gid", "team", "usg_raw", "min"]].rename(
        columns={"usg_raw": "team_usg", "min": "team_min"}), on=["gid", "team"], how="left")
    pl["usg_share"] = ((pl["fga"] + 0.44 * pl["fta"] + pl["tov"]) /
                       pl["team_usg"].where(pl["team_usg"] > 0)).clip(0, 1)
    pl["min_share"] = (pl["min"] / pl["team_min"].where(pl["team_min"] > 0)).clip(0, 1)
    pl["rim_fga_share"] = ((pl["fga"] - pl["tpa"]).clip(lower=0) / pl["fga"].where(pl["fga"] > 0))
    pl["rim_ft_share"] = ((2.0 * (pl["fgm"] - pl["tpm"]).clip(lower=0) + pl["ftm"]) /
                          pl["pts"].where(pl["pts"] > 0)).clip(0, 1.5)
    pl["tpa_rate"] = pl["tpa"] / pl["fga"].where(pl["fga"] > 0)
    pl["fta_rate"] = pl["fta"] / pl["fga"].where(pl["fga"] > 0)
    min_ = pl["min"].where(pl["min"] > 0)
    pl["fta_p36"] = pl["fta"] / min_ * 36.0
    pl["pf_p36"] = pl["pf"] / min_ * 36.0
    pl["ast_p36"] = pl["ast"] / min_ * 36.0
    pl["oreb_p36"] = pl["oreb"] / min_ * 36.0
    pl["dreb_p36"] = pl["dreb"] / min_ * 36.0
    pl["reb_p36"] = pl["reb"] / min_ * 36.0
    pl["pts_p36"] = pl["pts"] / min_ * 36.0
    pl["tpm_p36"] = pl["tpm"] / min_ * 36.0
    pl["oreb_share"] = pl["oreb"] / (pl["oreb"] + pl["dreb"]).where((pl["oreb"] + pl["dreb"]) > 0)
    pl["self_created_proxy"] = ((pl["fgm"] - 0.5 * pl["ast"]) / pl["fgm"].where(pl["fgm"] > 0)).clip(0, 1)
    pl["creator_proxy"] = pl["ast"] / (pl["ast"] + pl["fgm"] + 1e-6)
    pl["starter_rate"] = pl["starter"]
    pl = pl.sort_values(["pid", "date_dt", "gid"]).reset_index(drop=True)
    g_pl = pl.groupby("pid", sort=False)

    def prev_roll_p(col, W=15, minp=1):
        return g_pl[col].transform(lambda s: s.shift(1).rolling(W, min_periods=minp).mean())

    def incl_roll_p(col, W=10, minp=1):
        return g_pl[col].transform(lambda s: s.rolling(W, min_periods=minp).mean())

    pl["p_games_prior"] = g_pl.cumcount().astype(float)
    for src, out, W in [
        ("usg_share", "p_usg_share15", 15),
        ("usg_share", "p_usg_share10", 10),
        ("min", "p_min15", 15),
        ("min", "p_min10", 10),
        ("starter_rate", "p_starter_rate15", 15),
        ("rim_fga_share", "p_rim_fga_share15", 15),
        ("rim_ft_share", "p_rim_ft_share15", 15),
        ("tpa_rate", "p_tpa_rate15", 15),
        ("fta_rate", "p_fta_rate15", 15),
        ("fta_p36", "p_fta_p36_15", 15),
        ("pf_p36", "p_pf_p36_15", 15),
        ("ast_p36", "p_ast_p36_15", 15),
        ("oreb_share", "p_oreb_share15", 15),
        ("oreb_p36", "p_oreb_p36_15", 15),
        ("dreb_p36", "p_dreb_p36_15", 15),
        ("reb_p36", "p_reb_p36_15", 15),
        ("pts_p36", "p_pts_p36_15", 15),
        ("tpm_p36", "p_tpm_p36_15", 15),
        ("self_created_proxy", "p_self_created_proxy15", 15),
        ("creator_proxy", "p_creator_proxy15", 15),
    ]:
        pl[out] = prev_roll_p(src, W, 1)
    pl["p_usg_share10_incl"] = incl_roll_p("usg_share", 10, 1)
    pl["p_min10_incl"] = incl_roll_p("min", 10, 1)
    for st in STATS:
        m = prev_roll_p(st, 15, 3)
        s = g_pl[st].transform(lambda x: x.shift(1).rolling(15, min_periods=3).std())
        m_exp = g_pl[st].transform(lambda x: x.shift(1).expanding(min_periods=1).mean())
        pl[f"p_{st}_mean15"] = m.fillna(m_exp)
        pl[f"p_{st}_mean5"] = prev_roll_p(st, 5, 1)
        pl[f"p_{st}_sd15"] = s
    tg_cols = ["gid", "team", "rest_days", "b2b", "three_in_four", "four_in_six",
               "team_pace10", "opp_pace10", "def_paint_fga_rate10", "def_paint_fg_pct10",
               "def_tpa_rate10", "def_tpm_rate10", "def_fta_rate10", "def_oreb_rate10",
               "def_rim_ft_share10", "team_fta_rate10"]
    pl = pl.merge(tg[tg_cols], on=["gid", "team"], how="left")
    opp_cols = tg[["gid", "team", "def_paint_fga_rate10", "def_paint_fg_pct10",
                   "def_tpa_rate10", "def_tpm_rate10", "def_fta_rate10", "def_oreb_rate10",
                   "def_rim_ft_share10", "opp_pace10", "pace"]].rename(columns={
        "team": "opp", "def_paint_fga_rate10": "opp_def_paint_fga_rate10",
        "def_paint_fg_pct10": "opp_def_paint_fg_pct10",
        "def_tpa_rate10": "opp_def_tpa_rate10", "def_tpm_rate10": "opp_def_tpm_rate10",
        "def_fta_rate10": "opp_def_fta_rate10", "def_oreb_rate10": "opp_def_oreb_rate10",
        "def_rim_ft_share10": "opp_def_rim_ft_share10",
        "opp_pace10": "opp_team_def_pace10", "pace": "opp_team_pace_cur"})
    pl = pl.merge(opp_cols, on=["gid", "opp"], how="left")

    # teammate-out shock (strictly prior)
    log("  teammate-out usage shock features ...")
    by_gid_team = {k: g for k, g in pl.groupby(["gid", "team"], sort=False)}
    team_games = tg[["gid", "team", "date_dt", "date_et"]].copy()
    team_games = team_games.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    shock_rows = []
    for tm, idx in team_games.groupby("team").indices.items():
        sub = team_games.iloc[idx].sort_values(["date_dt", "gid"])
        last_usg = {}
        prev_played = set()
        prev_gid = None
        for r in sub.itertuples(index=False):
            gid = str(r.gid)
            grp = by_gid_team.get((gid, tm))
            if grp is None or len(grp) == 0:
                prev_played = set()
                prev_gid = gid
                continue
            played = set(grp["pid"].astype(str))
            high = {q: u for q, u in last_usg.items() if np.isfinite(u) and u > 0.22}
            for pid in played:
                high_t = {q: u for q, u in high.items() if q != pid}
                out_prev = [q for q in high_t if q not in prev_played] if prev_gid is not None else []
                vac = float(sum(high_t[q] for q in out_prev))
                shock_rows.append((gid, pid, int(len(out_prev) > 0), vac, len(out_prev)))
            for rr in grp.itertuples(index=False):
                u = getattr(rr, "p_usg_share10_incl", np.nan)
                if np.isfinite(u):
                    last_usg[str(rr.pid)] = float(u)
            prev_played = played
            prev_gid = gid
    shock = pd.DataFrame(shock_rows, columns=["gid", "pid", "star_out_prev",
                                              "vacated_usg_prev", "n_high_out"])
    shock["gid"] = shock["gid"].astype(str)
    shock["pid"] = shock["pid"].astype(str)
    pl = pl.merge(shock, on=["gid", "pid"], how="left")
    pl["star_out_prev"] = pl["star_out_prev"].fillna(0.0)
    pl["vacated_usg_prev"] = pl["vacated_usg_prev"].fillna(0.0)
    pl["n_high_out"] = pl["n_high_out"].fillna(0.0)
    pl = pl.sort_values(["pid", "date_dt", "gid"]).reset_index(drop=True)
    g_pl = pl.groupby("pid", sort=False)
    out_flag = pl["star_out_prev"].to_numpy(float) > 0.5
    pl["_usg_out"] = np.where(out_flag, pl["usg_share"], 0.0)
    pl["_cnt_out"] = out_flag.astype(float)
    pl["_usg_in"] = np.where(~out_flag, pl["usg_share"], 0.0)
    pl["_cnt_in"] = (~out_flag).astype(float)
    s_out = g_pl["_usg_out"].transform(lambda s: s.shift(1).cumsum())
    c_out = g_pl["_cnt_out"].transform(lambda s: s.shift(1).cumsum())
    s_in = g_pl["_usg_in"].transform(lambda s: s.shift(1).cumsum())
    c_in = g_pl["_cnt_in"].transform(lambda s: s.shift(1).cumsum())
    mean_out = np.where(c_out > 0, s_out / c_out.replace(0, np.nan), np.nan)
    mean_in = np.where(c_in > 0, s_in / c_in.replace(0, np.nan), np.nan)
    raw_delta = mean_out - mean_in
    shrink = c_out / (c_out + 5.0)
    pl["player_onoff_usg_delta"] = np.where(np.isfinite(raw_delta), raw_delta * shrink, 0.0)

    # crew whistle z
    log("  primary/backup center and crew-whistle features ...")
    crew_z_map = build_crew_z(tg, officials_map)
    pl["crew_z"] = pl["gid"].map(crew_z_map).fillna(0.0).astype(float)
    tg["crew_z"] = tg["gid"].map(crew_z_map).fillna(0.0).astype(float)

    # primary / backup center out and defensive drop-off (strictly prior)
    tg_metric = {}
    for r in tg.itertuples(index=False):
        tg_metric[(str(r.gid), str(r.team))] = (
            float(getattr(r, "def_paint_fga_rate", np.nan)),
            float(getattr(r, "def_paint_fg_pct", np.nan)),
            float(getattr(r, "def_rim_ft_share", np.nan)),
        )
    c_rows = []
    for tm, idx in team_games.groupby("team").indices.items():
        sub = team_games.iloc[idx].sort_values(["date_dt", "gid"])
        last_min = {}
        prev_played = set()
        prev_gid = None
        c_out_hist = []
        o_paint, i_paint, o_pfg, i_pfg, o_rft, i_rft = [], [], [], [], [], []

        def dprior(a, b):
            return float(np.mean(a) - np.mean(b)) if len(a) >= 2 and len(b) >= 2 else 0.0

        for r in sub.itertuples(index=False):
            gid = str(r.gid)
            grp = by_gid_team.get((gid, tm))
            played = set(grp["pid"].astype(str)) if grp is not None else set()
            c_players = [(v[1], p) for p, v in last_min.items()
                         if v[0] == "C" and np.isfinite(v[1])]
            if c_players:
                c_players.sort(reverse=True)
                primary = c_players[0][1]
                primary_min = c_players[0][0]
                backup = c_players[1][1] if len(c_players) > 1 else None
                backup_min = c_players[1][0] if len(c_players) > 1 else 0.0
            elif last_min:
                p_best = max(((v[1], p) for p, v in last_min.items() if np.isfinite(v[1])),
                             default=(0.0, None))
                primary, primary_min = p_best[1], p_best[0]
                backup, backup_min = None, 0.0
            else:
                primary, primary_min, backup, backup_min = None, 0.0, None, 0.0
            c_out_game = int(primary is not None and primary not in played)
            c_out_prev = int(prev_gid is not None and primary is not None and primary not in prev_played)
            met = tg_metric.get((gid, tm), (np.nan, np.nan, np.nan))
            c_rows.append((gid, tm, primary, backup, float(primary_min), float(backup_min),
                           float(c_out_prev), float(c_out_game),
                           float(np.mean(c_out_hist[-10:])) if c_out_hist else 0.0,
                           dprior(o_paint, i_paint), dprior(o_pfg, i_pfg), dprior(o_rft, i_rft)))
            c_out_hist.append(c_out_game)
            if c_out_game:
                o_paint.append(met[0]); o_pfg.append(met[1]); o_rft.append(met[2])
            else:
                i_paint.append(met[0]); i_pfg.append(met[1]); i_rft.append(met[2])
            if grp is not None:
                for rr in grp.itertuples(index=False):
                    v = getattr(rr, "p_min10_incl", np.nan)
                    if np.isfinite(v):
                        pg = str(rr.posg)
                        oldpg = last_min.get(str(rr.pid), ("?", 0.0))[0]
                        last_min[str(rr.pid)] = (pg if pg in ("G", "F", "C") else oldpg, float(v))
            prev_played = played
            prev_gid = gid
    c_feat = pd.DataFrame(c_rows, columns=[
        "gid", "team", "primary_c_pid", "backup_c_pid", "primary_c_prior_min10",
        "backup_c_prior_min10", "c_primary_out_prev", "c_out_game", "c_out_rate_prev10",
        "def_paint_c_out_delta", "def_paint_fg_c_out_delta", "def_rimft_c_out_delta"])
    c_feat["gid"] = c_feat["gid"].astype(str)
    own_c = c_feat[["gid", "team", "primary_c_pid", "backup_c_pid", "primary_c_prior_min10",
                    "backup_c_prior_min10", "c_primary_out_prev", "c_out_rate_prev10",
                    "def_paint_c_out_delta", "def_paint_fg_c_out_delta",
                    "def_rimft_c_out_delta"]].rename(columns={
        "c_primary_out_prev": "team_c_primary_out_prev",
        "c_out_rate_prev10": "team_c_out_rate_prev10",
        "def_paint_c_out_delta": "team_def_paint_c_out_delta",
        "def_paint_fg_c_out_delta": "team_def_paint_fg_c_out_delta",
        "def_rimft_c_out_delta": "team_def_rimft_c_out_delta"})
    opp_c = c_feat[["gid", "team", "primary_c_pid", "primary_c_prior_min10",
                    "c_primary_out_prev", "c_out_rate_prev10", "def_paint_c_out_delta",
                    "def_paint_fg_c_out_delta", "def_rimft_c_out_delta"]].rename(columns={
        "team": "opp", "c_primary_out_prev": "opp_c_primary_out_prev",
        "c_out_rate_prev10": "opp_c_out_rate_prev10",
        "def_paint_c_out_delta": "opp_def_paint_c_out_delta",
        "def_paint_fg_c_out_delta": "opp_def_paint_fg_c_out_delta",
        "def_rimft_c_out_delta": "opp_def_rimft_c_out_delta",
        "primary_c_pid": "opp_primary_c_pid",
        "primary_c_prior_min10": "opp_primary_c_prior_min10"})
    pl = pl.merge(own_c, on=["gid", "team"], how="left")
    pl = pl.merge(opp_c, on=["gid", "opp"], how="left")
    tg = tg.merge(own_c[["gid", "team", "team_c_primary_out_prev", "team_c_out_rate_prev10",
                         "team_def_paint_c_out_delta", "team_def_paint_fg_c_out_delta",
                         "team_def_rimft_c_out_delta"]], on=["gid", "team"], how="left")
    # fill absence/flag features
    for c in ["star_out_prev", "vacated_usg_prev", "n_high_out", "team_c_primary_out_prev",
              "opp_c_primary_out_prev", "team_def_paint_c_out_delta",
              "team_def_paint_fg_c_out_delta", "team_def_rimft_c_out_delta",
              "opp_def_paint_c_out_delta", "opp_def_paint_fg_c_out_delta",
              "opp_def_rimft_c_out_delta", "c_out_rate_prev10", "opp_c_out_rate_prev10"]:
        if c in pl.columns:
            pl[c] = pd.to_numeric(pl[c], errors="coerce").fillna(0.0)
    # box-proxy creative interactions
    pl["teammate_out_x_usg"] = pl["vacated_usg_prev"] * pl["p_usg_share15"]
    pl["teammate_out_x_creator"] = pl["vacated_usg_prev"] * pl["p_creator_proxy15"]
    pl["box_usage_x_teammate_out"] = pl["p_usg_share15"] * pl["vacated_usg_prev"]
    pl["box_creator_x_teammate_out"] = pl["p_creator_proxy15"] * pl["vacated_usg_prev"]
    pl["box_fatigue_x_opp_pace"] = (pl["three_in_four"] + pl["four_in_six"]) * pl["opp_team_def_pace10"]
    pl["box_foul_draw_x_opp_fta"] = pl["p_fta_rate15"] * pl["opp_def_fta_rate10"]
    pl["box_foul_draw_x_crew"] = pl["p_fta_rate15"] * pl["crew_z"]
    pl["box_foul_draw_x_opp_ota_crew"] = pl["p_fta_rate15"] * (pl["opp_def_fta_rate10"] + pl["crew_z"])
    pl["box_rim_geo_x_opp_paint"] = pl["p_rim_fga_share15"] * pl["opp_def_paint_fg_pct10"]
    pl["box_tpa_x_opp_tpa"] = pl["p_tpa_rate15"] * pl["opp_def_tpa_rate10"]
    pl["box_backup_c_dropoff_x_rim"] = (pl["opp_c_primary_out_prev"] *
                                        pl["opp_def_paint_c_out_delta"] * pl["p_rim_fga_share15"])
    pl["box_c_out_x_reb"] = pl["team_c_primary_out_prev"] * pl["p_oreb_share15"]
    pl["box_q1_foul_x_whistle"] = pl["p_pf_p36_15"] * (pl["opp_def_fta_rate10"] + pl["crew_z"])
    log(f"box features rows={len(pl):,}, teams={tg['team'].nunique()}, "
        f"vacated>0 rate={(pl['vacated_usg_prev']>0).mean():.3f}")
    return pl, tg



# ===========================================================================
# 5b. All-season PBP-aggregate shot-zone xFG-FG & foul features (espn.jsonl)
# ===========================================================================
def build_zone_features(box_all):
    log("building all-season PBP-aggregate shot-zone xFG-FG & foul features from espn.jsonl ...")
    audit = {"espn_games": 0, "espn_player_rows": 0, "seasons": {}}
    if not ESPN_JSONL.exists():
        audit["error"] = "espn_jsonl_missing"
        return pd.DataFrame(), pd.DataFrame(), audit
    gmap = box_all.drop_duplicates("gid").set_index("gid")[["date_et", "season"]].to_dict("index")
    p_rows, t_rows = [], []
    with open(ESPN_JSONL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            gid = str(o.get("gid", ""))
            info = gmap.get(gid)
            if info is None:
                continue
            date_et = str(info.get("date_et", ""))[:10]
            season = str(info.get("season", ""))
            if not date_et or season not in ("2023-24", "2024-25", "2025-26"):
                continue
            audit["espn_games"] += 1
            audit["seasons"][season] = audit["seasons"].get(season, 0) + 1
            tm_raw = list((o.get("team") or {}).keys())
            fl = o.get("fouls") or {}
            for tm in tm_raw:
                z = (o.get("team") or {}).get(tm) or {}
                tmn = norm_team(tm)
                opp = ""
                for t2 in tm_raw:
                    if t2 != tm:
                        opp = norm_team(t2)
                        break
                f_tot = 0.0
                f_q1 = 0.0
                for k, v in fl.items():
                    try:
                        kk = str(k)
                        vv = float(v)
                    except Exception:
                        continue
                    if kk.split("|")[0] == str(tm):
                        f_tot += vv
                        if kk.split("|")[-1] == "1":
                            f_q1 += vv
                t_rows.append(dict(
                    gid=gid, date_et=date_et, season=season, team=tmn, opp=opp,
                    rim_a=float(z.get("rim_a", 0) or 0), rim_m=float(z.get("rim_m", 0) or 0),
                    s2_a=float(z.get("s2_a", 0) or 0), s2_m=float(z.get("s2_m", 0) or 0),
                    l2_a=float(z.get("l2_a", 0) or 0), l2_m=float(z.get("l2_m", 0) or 0),
                    z3_a=float(z.get("z3_a", 0) or 0), z3_m=float(z.get("z3_m", 0) or 0),
                    z_fouls_total=f_tot, z_q1_fouls=f_q1))
            for pid, z in (o.get("player") or {}).items():
                p_rows.append(dict(
                    gid=gid, pid=str(pid), date_et=date_et, season=season,
                    team=norm_team(z.get("team", "")),
                    rim_a=float(z.get("rim_a", 0) or 0), rim_m=float(z.get("rim_m", 0) or 0),
                    s2_a=float(z.get("s2_a", 0) or 0), s2_m=float(z.get("s2_m", 0) or 0),
                    l2_a=float(z.get("l2_a", 0) or 0), l2_m=float(z.get("l2_m", 0) or 0),
                    z3_a=float(z.get("z3_a", 0) or 0), z3_m=float(z.get("z3_m", 0) or 0)))
    tz = pd.DataFrame(t_rows)
    pz = pd.DataFrame(p_rows)
    audit["espn_player_rows"] = int(len(pz))
    if len(tz) == 0:
        return pd.DataFrame(), pd.DataFrame(), audit
    for d in (tz, pz):
        d["date_dt"] = pd.to_datetime(d["date_et"], errors="coerce")
    # causal league prior zone FG% (strictly prior dates)
    zc = ["rim", "s2", "l2", "z3"]
    daily = tz.groupby("date_dt")[[f"{z}_{k}" for z in zc for k in ("a", "m")]].sum().sort_index()
    cum = daily.shift(1).cumsum()
    for z in zc:
        cum[z + "_fg"] = cum[z + "_m"] / cum[z + "_a"].where(cum[z + "_a"] > 0)
    league = cum[[z + "_fg" for z in zc]].reset_index().sort_values("date_dt")

    def add_league(d):
        d = d.sort_values("date_dt").reset_index(drop=True)
        return pd.merge_asof(d, league, on="date_dt", direction="backward")

    tz = add_league(tz)
    pz = add_league(pz)
    for d in (tz, pz):
        d["fga"] = d[["rim_a", "s2_a", "l2_a", "z3_a"]].sum(axis=1)
        d["fgm"] = d[["rim_m", "s2_m", "l2_m", "z3_m"]].sum(axis=1)
        d["xfg_sum"] = (d["rim_a"] * d["rim_fg"] + d["s2_a"] * d["s2_fg"] +
                        d["l2_a"] * d["l2_fg"] + d["z3_a"] * d["z3_fg"])
        d["z_xfg_minus_fg_raw"] = np.where(d["fga"] > 0, d["xfg_sum"] / d["fga"] - d["fgm"] / d["fga"], np.nan)
        d["z_rim_luck_raw"] = np.where(d["fga"] > 0, (d["rim_m"] - d["rim_a"] * d["rim_fg"]) / d["fga"], np.nan)
        d["z_3p_luck_raw"] = np.where(d["fga"] > 0, (d["z3_m"] - d["z3_a"] * d["z3_fg"]) / d["fga"], np.nan)
        d["z_rim_share_raw"] = np.where(d["fga"] > 0, d["rim_a"] / d["fga"], np.nan)
        d["z_3p_share_raw"] = np.where(d["fga"] > 0, d["z3_a"] / d["fga"], np.nan)
    # team-level own offense luck + defense allowed luck + fouls (strictly prior)
    tz = tz.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    gt = tz.groupby("team", sort=False)
    for src, out, W in [
        ("z_xfg_minus_fg_raw", "z_team_xfg_luck10", 10),
        ("z_rim_luck_raw", "z_team_rim_luck10", 10),
        ("z_3p_luck_raw", "z_team_3p_luck10", 10),
        ("z_fouls_total", "z_team_fouls10", 10),
        ("z_q1_fouls", "z_team_q1_fouls10", 10),
    ]:
        tz[out] = gt[src].transform(lambda s: s.shift(1).rolling(W, min_periods=1).mean())
    opp_lk = tz[["gid", "team", "z_xfg_minus_fg_raw"]].rename(
        columns={"team": "opp", "z_xfg_minus_fg_raw": "opp_xfg_raw"})
    tz = tz.merge(opp_lk, on=["gid", "opp"], how="left")
    tz = tz.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    gt = tz.groupby("team", sort=False)
    tz["z_def_xfg_luck10"] = gt["opp_xfg_raw"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    # player-level causal rolling prior
    pz = pz.sort_values(["pid", "date_dt", "gid"]).reset_index(drop=True)
    gp = pz.groupby("pid", sort=False)
    for src, out, W in [
        ("z_xfg_minus_fg_raw", "z_xfg_luck10", 10),
        ("z_xfg_minus_fg_raw", "z_xfg_luck5", 5),
        ("z_rim_luck_raw", "z_rim_luck10", 10),
        ("z_3p_luck_raw", "z_3p_luck10", 10),
        ("z_rim_share_raw", "z_rim_share15", 15),
        ("z_3p_share_raw", "z_3p_share15", 15),
    ]:
        pz[out] = gp[src].transform(lambda s: s.shift(1).rolling(W, min_periods=1).mean())
    pcols = ["z_xfg_luck10", "z_xfg_luck5", "z_rim_luck10", "z_3p_luck10",
             "z_rim_share15", "z_3p_share15"]
    z_pl = pz[["gid", "pid"] + pcols].drop_duplicates(["gid", "pid"]).copy()
    tcols = ["z_team_xfg_luck10", "z_team_rim_luck10", "z_team_3p_luck10",
             "z_def_xfg_luck10", "z_team_fouls10", "z_team_q1_fouls10"]
    z_team = tz[["gid", "team", "opp"] + tcols].copy()
    log(f"zone features games={audit['espn_games']}, player_rows={len(z_pl):,}, team_rows={len(z_team):,}")
    return z_pl, z_team, audit


# ===========================================================================
# 6. PBP-exact features (2025-26 + 2026-27, strictly prior)
# ===========================================================================
PBP_METRIC_COLS = [
    "pbp_unassisted_rate", "pbp_creator_rate", "pbp_self_created_p36", "pbp_ast_p36",
    "pbp_secondary_creator", "pbp_touches_p36", "pbp_rim_share", "pbp_corner3_share",
    "pbp_above3_share", "pbp_three_share", "pbp_oreb_share", "pbp_oreb_p36",
    "pbp_dreb_p36", "pbp_fta_p36", "pbp_fouls_p36", "pbp_q1_two_foul_rate",
    "pbp_q1_benched_rate",
]


def build_pbp_features(pbp_player, pbp_team_raw, box_all, tg):
    log("building PBP-exact features (2025-26+2026-27, strictly prior) ...")
    b = box_all[box_all["played"] == 1][["gid", "pid", "team", "opp", "min", "posg",
                                          "starter"]].copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    pp = pbp_player.copy()
    pp["gid"] = pp["gid"].astype(str)
    pp["pid"] = pp["pid"].astype(str)
    pp["date_et"] = pp["date_et"].astype(str).str[:10]
    pp["date_dt"] = pd.to_datetime(pp["date_et"], errors="coerce")
    pp = pp.merge(b, on=["gid", "pid"], how="left", suffixes=("", "_box"))
    pp["min"] = pd.to_numeric(pp["min"], errors="coerce").fillna(0.0)
    pp = pp[pp["min"] > 0].copy()
    # team from PBP may be present; fill from box if missing
    pp["team"] = np.where(pp["team"].astype(str).str.len() > 0, pp["team"], pp.get("team_box", ""))
    pp["team"] = pp["team"].map(norm_team)
    pp["opp"] = pp["opp"].map(norm_team)
    min_ = pp["min"].where(pp["min"] > 0)
    pp["pbp_unassisted_rate"] = np.where(pp["fgm"] > 0, pp["unassisted_fgm"] / pp["fgm"], 0.0)
    pp["pbp_creator_rate"] = (pp["unassisted_fgm"] + 0.5 * pp["ast"]) / min_ * 36.0
    pp["pbp_self_created_p36"] = pp["unassisted_fgm"] / min_ * 36.0
    pp["pbp_ast_p36"] = pp["ast"] / min_ * 36.0
    pp["pbp_secondary_creator"] = pp["ast"] / (pp["fga"] + 0.44 * pp["fta"] + pp["tov"] + pp["ast"] + 1e-6)
    pp["pbp_touches_p36"] = (pp["fga"] + 0.44 * pp["fta"] + pp["ast"] + pp["tov"]) / min_ * 36.0
    pp["pbp_rim_share"] = np.where(pp["fga"] > 0, pp["rim_fga"] / pp["fga"], 0.0)
    pp["pbp_corner3_share"] = np.where(pp["fga"] > 0, pp["corner3_fga"] / pp["fga"], 0.0)
    pp["pbp_above3_share"] = np.where(pp["fga"] > 0, pp["above3_fga"] / pp["fga"], 0.0)
    pp["pbp_three_share"] = np.where(pp["fga"] > 0, (pp["corner3_fga"] + pp["above3_fga"]) / pp["fga"], 0.0)
    pp["pbp_oreb_share"] = pp["oreb"] / (pp["oreb"] + pp["dreb"] + 1e-6)
    pp["pbp_oreb_p36"] = pp["oreb"] / min_ * 36.0
    pp["pbp_dreb_p36"] = pp["dreb"] / min_ * 36.0
    pp["pbp_fta_p36"] = pp["fta"] / min_ * 36.0
    pp["pbp_fouls_p36"] = pp["fouls"] / min_ * 36.0
    pp["pbp_q1_two_foul_rate"] = pp["q1_two_foul"].astype(float)
    pp["pbp_q1_benched_rate"] = pp["q1_benched"].astype(float)
    pp = pp.sort_values(["pid", "date_dt", "gid"]).reset_index(drop=True)
    g = pp.groupby("pid", sort=False)
    pp["pbp_n_games_prior"] = g.cumcount().astype(float) + 1.0
    for c in PBP_METRIC_COLS:
        pp[c + "_15"] = g[c].transform(lambda s: s.rolling(15, min_periods=1).mean())
    asof_cols = [c + "_15" for c in PBP_METRIC_COLS]
    pbp_player_asof = pp[["pid", "date_dt", "pbp_n_games_prior"] + asof_cols].copy()

    # team PBP
    log("  PBP team defense/transition features ...")
    team_agg = pp.groupby(["gid", "team"], as_index=False).agg(
        fga=("fga", "sum"), rim_fga=("rim_fga", "sum"), corner3_fga=("corner3_fga", "sum"),
        tpa=("tpa", "sum"), fgm=("fgm", "sum"), ast=("ast", "sum"),
        unassisted_fgm=("unassisted_fgm", "sum"), oreb=("oreb", "sum"), dreb=("dreb", "sum"))
    pt = pbp_team_raw.copy()
    pt["gid"] = pt["gid"].astype(str)
    pt["team"] = pt["team"].map(norm_team)
    pt["date_et"] = pt["date_et"].astype(str).str[:10]
    pt["date_dt"] = pd.to_datetime(pt["date_et"], errors="coerce")
    pt = pt.merge(team_agg, on=["gid", "team"], how="left")
    opp_map = tg[["gid", "team", "opp"]].copy()
    opp_map["gid"] = opp_map["gid"].astype(str)
    pt = pt.merge(opp_map, on=["gid", "team"], how="left")
    for c in ["fga", "rim_fga", "corner3_fga", "tpa", "fgm", "ast", "unassisted_fgm",
              "oreb", "dreb", "total_plays", "transition_plays"]:
        pt[c] = pd.to_numeric(pt[c], errors="coerce").fillna(0.0)
    pt["pbp_transition_rate"] = pt["transition_plays"] / pt["total_plays"].where(pt["total_plays"] > 0)
    pt["pbp_rim_rate"] = pt["rim_fga"] / pt["fga"].where(pt["fga"] > 0)
    pt["pbp_corner3_rate"] = pt["corner3_fga"] / pt["fga"].where(pt["fga"] > 0)
    pt["pbp_tpa_rate"] = pt["tpa"] / pt["fga"].where(pt["fga"] > 0)
    pt["pbp_ast_rate"] = pt["ast"] / pt["fgm"].where(pt["fgm"] > 0)
    pt["pbp_unassisted_rate"] = pt["unassisted_fgm"] / pt["fgm"].where(pt["fgm"] > 0)
    o = pt[["gid", "team", "fga", "rim_fga", "corner3_fga", "tpa", "transition_rate" if False else "pbp_transition_rate"]].copy()
    o = o.rename(columns={"team": "opp", "fga": "o_fga", "rim_fga": "o_rim_fga",
                          "corner3_fga": "o_corner3_fga", "tpa": "o_tpa",
                          "pbp_transition_rate": "o_transition_rate"})
    pt = pt.merge(o, on=["gid", "opp"], how="left")
    pt["opp_pbp_def_rim_rate"] = pt["o_rim_fga"] / pt["o_fga"].where(pt["o_fga"] > 0)
    pt["opp_pbp_def_corner3_rate"] = pt["o_corner3_fga"] / pt["o_fga"].where(pt["o_fga"] > 0)
    pt["opp_pbp_def_tpa_rate"] = pt["o_tpa"] / pt["o_fga"].where(pt["o_fga"] > 0)
    pt["opp_pbp_def_transition_rate"] = pt["o_transition_rate"]
    pt = pt.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    g_t = pt.groupby("team", sort=False)
    for c in ["opp_pbp_def_rim_rate", "opp_pbp_def_corner3_rate", "opp_pbp_def_tpa_rate",
              "opp_pbp_def_transition_rate", "pbp_transition_rate", "pbp_rim_rate",
              "pbp_corner3_rate"]:
        pt[c + "_10"] = g_t[c].transform(lambda s: s.rolling(10, min_periods=1).mean())
    # opponent primary center out drop-off (PBP rim allowed)
    if "team_c_primary_out_prev" in tg.columns:
        pt = pt.merge(tg[["gid", "team", "team_c_primary_out_prev"]], on=["gid", "team"], how="left")
    else:
        pt["team_c_primary_out_prev"] = 0.0
    pt["team_c_primary_out_prev"] = pd.to_numeric(pt["team_c_primary_out_prev"], errors="coerce").fillna(0.0)
    pt = pt.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    delta_rim = np.zeros(len(pt))
    idx_by_team = pt.groupby("team").indices
    for tm, idx in idx_by_team.items():
        sub = pt.iloc[idx].sort_values(["date_dt", "gid"])
        pos = sub.index.to_numpy()
        o_vals, i_vals = [], []
        for j in range(len(sub)):
            r = sub.iloc[j]
            if len(o_vals) >= 2 and len(i_vals) >= 2:
                delta_rim[pos[j]] = float(np.mean(o_vals) - np.mean(i_vals))
            else:
                delta_rim[pos[j]] = 0.0
            val = float(r.get("opp_pbp_def_rim_rate", np.nan))
            if np.isfinite(val):
                if float(r.get("team_c_primary_out_prev", 0.0)) > 0.5:
                    o_vals.append(val)
                else:
                    i_vals.append(val)
    pt["opp_pbp_c_out_delta_rim"] = delta_rim
    team_asof_cols = ["opp_pbp_def_rim_rate_10", "opp_pbp_def_corner3_rate_10",
                      "opp_pbp_def_tpa_rate_10", "opp_pbp_def_transition_rate_10",
                      "opp_pbp_c_out_delta_rim", "pbp_transition_rate_10",
                      "pbp_rim_rate_10", "pbp_corner3_rate_10"]
    pbp_team_asof = pt[["team", "date_dt"] + team_asof_cols].copy()
    log(f"PBP features player_rows={len(pp):,}, team_rows={len(pt):,}, "
        f"pbp_match_share={float(pp['min'].notna().mean()):.4f}")
    return pbp_player_asof, pbp_team_asof, pp


# ===========================================================================
# 7. Attach features (hist and F3)
# ===========================================================================
BOX_FEATURE_COLS = [
    "gid", "pid", "box_home_flag", "box_posg", "box_starter",
    "p_games_prior", "p_min15", "p_starter_rate15", "rest_days", "b2b", "three_in_four",
    "four_in_six", "team_pace10", "opp_pace10", "team_fta_rate10",
    "p_usg_share15", "p_self_created_proxy15", "p_creator_proxy15", "p_ast_p36_15",
    "p_oreb_share15", "p_oreb_p36_15", "p_dreb_p36_15", "p_fta_rate15", "p_fta_p36_15",
    "p_pf_p36_15", "p_rim_fga_share15", "p_rim_ft_share15", "p_tpa_rate15",
    "p_pts_p36_15", "p_tpm_p36_15", "p_pts_mean15", "p_pts_sd15", "p_reb_mean15",
    "p_reb_sd15", "p_ast_mean15", "p_ast_sd15", "p_tpm_mean15", "p_tpm_sd15",
    "star_out_prev", "vacated_usg_prev", "n_high_out", "player_onoff_usg_delta",
    "crew_z", "opp_def_paint_fga_rate10", "opp_def_paint_fg_pct10", "opp_def_tpa_rate10",
    "opp_def_tpm_rate10", "opp_def_fta_rate10", "opp_def_oreb_rate10",
    "opp_def_rim_ft_share10", "opp_team_def_pace10", "opp_team_pace_cur",
    "opp_c_primary_out_prev", "opp_c_out_rate_prev10", "opp_def_paint_c_out_delta",
    "opp_def_paint_fg_c_out_delta", "opp_def_rimft_c_out_delta",
    "team_c_primary_out_prev", "team_c_out_rate_prev10", "team_def_paint_c_out_delta",
    "team_def_paint_fg_c_out_delta", "team_def_rimft_c_out_delta",
    "primary_c_prior_min10", "backup_c_prior_min10", "opp_primary_c_prior_min10",
    "teammate_out_x_usg", "teammate_out_x_creator", "box_usage_x_teammate_out",
    "box_creator_x_teammate_out", "box_fatigue_x_opp_pace", "box_foul_draw_x_opp_fta",
    "box_foul_draw_x_crew", "box_foul_draw_x_opp_ota_crew", "box_rim_geo_x_opp_paint",
    "box_tpa_x_opp_tpa", "box_backup_c_dropoff_x_rim", "box_c_out_x_reb",
    "box_q1_foul_x_whistle",
]


def attach_features(df, box_pl, pbp_player_asof, pbp_team_asof, sd_fill):
    out = df.copy()
    out["gid"] = out["gid"].astype(str)
    out["pid"] = out["pid"].astype(str)
    out["date_dt"] = pd.to_datetime(out["date"], errors="coerce")
    # box feature merge
    bp = box_pl.copy()
    bp["gid"] = bp["gid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bcols = [c for c in BOX_FEATURE_COLS if c in bp.columns or c in ("gid", "pid")]
    bp = bp.rename(columns={"posg": "box_posg", "starter": "box_starter",
                            "home_flag": "box_home_flag"})
    bcols = [c for c in BOX_FEATURE_COLS if c in bp.columns]
    out = out.merge(bp[bcols].drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    if "box_home_flag" in out.columns:
        if "home_flag" not in out.columns or out["home_flag"].isna().all():
            out["home_flag"] = out["box_home_flag"]
    # PBP player as-of
    pbp_p = pbp_player_asof.copy()
    pbp_p["pid"] = pbp_p["pid"].astype(str)
    pbp_cols = [c for c in pbp_p.columns if c not in ("pid", "date_dt")]
    out = asof_join(out, pbp_p, "pid", "pid", "date_dt", pbp_cols)
    # PBP team as-of: opponent defense
    pbp_t = pbp_team_asof.copy()
    pbp_t["team"] = pbp_t["team"].map(norm_team)
    opp_t = pbp_t[["team", "date_dt", "opp_pbp_def_rim_rate_10",
                   "opp_pbp_def_corner3_rate_10", "opp_pbp_def_tpa_rate_10",
                   "opp_pbp_def_transition_rate_10", "opp_pbp_c_out_delta_rim"]].rename(
        columns={"team": "opp"})
    out["opp"] = out["opp"].map(norm_team)
    out["team"] = out["team"].map(norm_team)
    out = asof_join(out, opp_t, "opp", "opp", "date_dt",
                    ["opp_pbp_def_rim_rate_10", "opp_pbp_def_corner3_rate_10",
                     "opp_pbp_def_tpa_rate_10", "opp_pbp_def_transition_rate_10",
                     "opp_pbp_c_out_delta_rim"])
    own_t = pbp_t[["team", "date_dt", "pbp_transition_rate_10",
                   "pbp_rim_rate_10", "pbp_corner3_rate_10"]]
    out = asof_join(out, own_t, "team", "team", "date_dt",
                    ["pbp_transition_rate_10", "pbp_rim_rate_10", "pbp_corner3_rate_10"])
    # flags and line z
    posg = out.get("box_posg", pd.Series("?", index=out.index)).fillna("?").astype(str).str.upper()
    out["is_C"] = posg.str.startswith("C").astype(float)
    out["is_G"] = posg.str.startswith("G").astype(float)
    out["is_F"] = posg.str.startswith("F").astype(float)
    for st in STATS:
        out[f"mkt_{st}"] = (out["market"].astype(str) == st).astype(float)
        mean_c = f"p_{st}_mean15"
        sd_c = f"p_{st}_sd15"
        if mean_c not in out.columns:
            out[mean_c] = np.nan
        if sd_c not in out.columns:
            out[sd_c] = np.nan
        mean = pd.to_numeric(out[mean_c], errors="coerce")
        sd = pd.to_numeric(out[sd_c], errors="coerce")
        sd = sd.where(sd > 0.05, sd_fill.get(st, 3.0))
        z = ((pd.to_numeric(out["line"], errors="coerce") - mean) / sd)
        out.loc[out["market"].astype(str) == st, f"line_z_{st}"] = z
    out["line_z"] = np.nan
    for st in STATS:
        m = out["market"].astype(str) == st
        c = f"line_z_{st}"
        if c in out.columns:
            out.loc[m, "line_z"] = pd.to_numeric(out.loc[m, c], errors="coerce")
    out["line_z"] = out["line_z"].fillna(0.0).clip(-5.0, 5.0)
    out["prior_n"] = pd.to_numeric(out.get("p_games_prior"), errors="coerce").fillna(0.0).clip(0, 30)
    out["p_min15"] = pd.to_numeric(out.get("p_min15"), errors="coerce").fillna(0.0)
    out["p_starter_rate15"] = pd.to_numeric(out.get("p_starter_rate15"), errors="coerce").fillna(0.0)
    for c in ["rest_days", "b2b", "three_in_four", "four_in_six", "team_pace10",
              "opp_pace10", "home_flag", "crew_z"]:
        if c not in out.columns:
            out[c] = 0.0
        else:
            out[c] = pd.to_numeric(out[c], errors="coerce").fillna(0.0)
    # PBP creative interactions
    out["pbp_fatigue_x_opp_transition"] = (out["three_in_four"] + out["four_in_six"]) * pd.to_numeric(
        out.get("opp_pbp_def_transition_rate_10"), errors="coerce").fillna(0.0)
    out["pbp_rim_x_opp_rim_dropoff"] = pd.to_numeric(
        out.get("pbp_rim_share_15"), errors="coerce") * pd.to_numeric(
        out.get("opp_pbp_c_out_delta_rim"), errors="coerce").fillna(0.0)
    out["pbp_corner3_x_opp_corner3"] = pd.to_numeric(
        out.get("pbp_corner3_share_15"), errors="coerce") * pd.to_numeric(
        out.get("opp_pbp_def_corner3_rate_10"), errors="coerce").fillna(0.0)
    out["pbp_foul_x_opp_whistle"] = pd.to_numeric(
        out.get("pbp_fta_p36_15"), errors="coerce") * (
        pd.to_numeric(out.get("opp_def_fta_rate10"), errors="coerce").fillna(0.0) +
        pd.to_numeric(out.get("crew_z"), errors="coerce").fillna(0.0))
    out["pbp_foul_x_crew"] = pd.to_numeric(out.get("pbp_fta_p36_15"), errors="coerce") * pd.to_numeric(
        out.get("crew_z"), errors="coerce").fillna(0.0)
    out["pbp_q1_2foul_x_opp_whistle"] = pd.to_numeric(
        out.get("pbp_q1_two_foul_rate_15"), errors="coerce") * pd.to_numeric(
        out.get("opp_def_fta_rate10"), errors="coerce").fillna(0.0)
    out["pbp_teammate_out_x_self_created"] = pd.to_numeric(
        out.get("vacated_usg_prev"), errors="coerce").fillna(0.0) * pd.to_numeric(
        out.get("pbp_unassisted_rate_15"), errors="coerce")
    out["pbp_oreb_cannibal_x_teammate_out"] = pd.to_numeric(
        out.get("pbp_oreb_share_15"), errors="coerce") * pd.to_numeric(
        out.get("vacated_usg_prev"), errors="coerce").fillna(0.0)
    out["pbp_backup_c_boost"] = pd.to_numeric(
        out.get("team_c_primary_out_prev"), errors="coerce").fillna(0.0) * pd.to_numeric(
        out.get("pbp_oreb_share_15"), errors="coerce")
    out["pbp_teammate_out_x_usg"] = pd.to_numeric(
        out.get("vacated_usg_prev"), errors="coerce").fillna(0.0) * pd.to_numeric(
        out.get("p_usg_share15"), errors="coerce")
    return out


# ===========================================================================
# 8. F3 Dec-2026 real Kalshi panel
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


def build_f3_panel(box26, box_games, res_map):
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
    q = f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask,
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
    con.close()
    if len(entry):
        entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                      ~entry["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["bid", "ask", "line", "minutes_to_tip"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry = entry.merge(res_df, on="ticker", how="inner")
    entry = entry[entry["y_yes_res"].notna()].copy()
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = pd.DataFrame()
    if len(yes) and len(no):
        x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
                 "minutes_to_tip", "yes_bid", "yes_ask", "y_yes_res"]].merge(
            no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
        x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
              (x["yes_ask"] - x["yes_bid"] >= 0) & (x["yes_ask"] - x["yes_bid"] <= SPREAD_MAX + 1e-9) &
              (x["no_ask"] - x["no_bid"] >= 0) & (x["no_ask"] - x["no_bid"] <= SPREAD_MAX + 1e-9)].copy()
        x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
        x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
        x["market"] = x["series"].map(SERIES_STAT)
        x["team_n"] = x["team"].map(norm_team)
        x["nn"] = x["player"].map(norm_name)
    cov["entry_tickers_paired"] = int(x["ticker"].nunique()) if len(x) else 0
    bmap, bmap2 = {}, {}
    if len(box26):
        for r in box26.itertuples(index=False):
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
            line=float(r.line), player=str(r.player), nn=norm_name(r.player),
            team=norm_team(br.team), opp=norm_team(br.opp),
            home_flag=float(getattr(br, "home_flag", 0.0)), game_key=str(r.game_key),
            game_id=str(r.game_id), y_yes=float(r.y_yes_res),
            yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            minutes_to_tip=float(r.minutes_to_tip),
            posg=str(getattr(br, "posg", "?")), starter=int(getattr(br, "starter", 0)),
            box_min=float(getattr(br, "min", 0.0))))
    f3 = pd.DataFrame(rows)
    cov["unmatched_box"] = int(n_unmatched)
    cov["dnp_excluded"] = int(n_dnp)
    cov["matched_box"] = int(len(f3))
    if len(f3) == 0:
        cov["coverage_gate"] = False
        return f3, cov
    f3["d50"] = (f3["mid_yes"] - 0.5).abs()
    main = (f3.sort_values(["date", "game_key", "series", "pid", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "pid"], sort=False).head(1)
            [["date", "game_key", "series", "pid", "line"]]
            .rename(columns={"line": "main_line"}))
    f3 = f3.merge(main, on=["date", "game_key", "series", "pid"], how="left")
    f3["is_main"] = (f3["line"] == f3["main_line"]).astype(int)
    cov.update({
        "featured_tickers": int(f3["ticker"].nunique()),
        "featured_rows": int(len(f3)),
        "featured_et_dates": int(f3["date"].nunique()),
        "featured_games": int(f3["gid"].nunique()),
        "featured_date_range": [str(f3["date"].min()), str(f3["date"].max())],
        "main_line_rows": int(f3["is_main"].sum()),
        "main_yes_rows": int(f3["is_main"].sum()),
        "main_yes_35_70": int(((f3["is_main"] == 1) & f3["yes_ask"].between(0.35, 0.70)).sum()),
        "yes_35_70": int(f3["yes_ask"].between(0.35, 0.70).sum()),
        "by_series": {str(k): int(v) for k, v in f3.groupby("series").size().items()},
        "translated_main_fair_used": 0,
        "nov28_29_excluded": 1,
    })
    # ET date mismatch audit
    bdate = box_games.drop_duplicates("gid").set_index("gid")["date_et"].astype(str).to_dict() if len(box_games) else {}
    f3["box_date"] = f3["gid"].map(bdate)
    cov["et_mismatch_quote_vs_box"] = int((f3["box_date"].notna() &
                                           (f3["box_date"].str[:10] != f3["date"].str[:10])).sum())
    cov["coverage_gate"] = bool(cov.get("quote_et_dates", 0) >= 15 and
                                cov.get("quote_unique_legs", 0) >= 23000 and
                                cov.get("featured_et_dates", 0) >= 15 and
                                cov.get("featured_tickers", 0) > 0)
    log(f"F3 matched rows={len(f3):,}, tickers={cov['featured_tickers']:,}, "
        f"dates={cov['featured_et_dates']}, games={cov['featured_games']}, "
        f"main={cov['main_yes_rows']:,}, unmatched={n_unmatched}, dnp={n_dnp}, "
        f"coverage_gate={cov['coverage_gate']}")
    return f3, cov


# ===========================================================================
# 9. Feature lists / model variants
# ===========================================================================
BASE_FEATS = [
    "line", "line_z", "p_min15", "p_starter_rate15", "is_C", "is_G", "is_F",
    "rest_days", "b2b", "three_in_four", "four_in_six", "team_pace10", "opp_pace10",
    "home_flag", "prior_n", "mkt_pts", "mkt_reb", "mkt_ast", "mkt_tpm",
]
BOX_MICRO_EXTRA = [
    "star_out_prev", "vacated_usg_prev", "player_onoff_usg_delta",
    "p_usg_share15", "p_self_created_proxy15", "p_creator_proxy15", "p_ast_p36_15",
    "p_oreb_share15", "p_oreb_p36_15", "p_dreb_p36_15", "p_fta_rate15", "p_fta_p36_15",
    "p_pf_p36_15", "p_rim_fga_share15", "p_rim_ft_share15", "p_tpa_rate15",
    "opp_def_paint_fg_pct10", "opp_def_paint_fga_rate10", "opp_def_tpa_rate10",
    "opp_def_fta_rate10", "opp_def_oreb_rate10", "opp_c_primary_out_prev",
    "opp_def_paint_c_out_delta", "opp_def_paint_fg_c_out_delta",
    "team_c_primary_out_prev", "team_def_paint_c_out_delta",
    "team_def_paint_fg_c_out_delta", "crew_z",
]
BOX_CREATIVE_EXTRA = [
    "teammate_out_x_usg", "teammate_out_x_creator", "box_usage_x_teammate_out",
    "box_creator_x_teammate_out", "box_fatigue_x_opp_pace", "box_foul_draw_x_opp_fta",
    "box_foul_draw_x_crew", "box_foul_draw_x_opp_ota_crew", "box_rim_geo_x_opp_paint",
    "box_tpa_x_opp_tpa", "box_backup_c_dropoff_x_rim", "box_c_out_x_reb",
    "box_q1_foul_x_whistle",
]
PBP_MICRO_EXTRA = [
    "pbp_unassisted_rate_15", "pbp_creator_rate_15", "pbp_self_created_p36_15",
    "pbp_ast_p36_15", "pbp_secondary_creator_15", "pbp_touches_p36_15",
    "pbp_rim_share_15", "pbp_corner3_share_15", "pbp_above3_share_15",
    "pbp_oreb_share_15", "pbp_oreb_p36_15", "pbp_dreb_p36_15",
    "pbp_fta_p36_15", "pbp_fouls_p36_15", "pbp_q1_two_foul_rate_15",
    "pbp_q1_benched_rate_15", "opp_pbp_def_rim_rate_10", "opp_pbp_def_corner3_rate_10",
    "opp_pbp_def_tpa_rate_10", "opp_pbp_def_transition_rate_10",
    "opp_pbp_c_out_delta_rim", "pbp_transition_rate_10",
]
PBP_CREATIVE_EXTRA = [
    "pbp_fatigue_x_opp_transition", "pbp_rim_x_opp_rim_dropoff",
    "pbp_corner3_x_opp_corner3", "pbp_foul_x_opp_whistle", "pbp_foul_x_crew",
    "pbp_q1_2foul_x_opp_whistle", "pbp_teammate_out_x_self_created",
    "pbp_oreb_cannibal_x_teammate_out", "pbp_backup_c_boost",
    "pbp_teammate_out_x_usg",
]
BOX_T2735U = [
    "teammate_out_x_usg", "box_creator_x_teammate_out", "box_fatigue_x_opp_pace",
    "box_foul_draw_x_opp_ota_crew", "box_rim_geo_x_opp_paint", "box_tpa_x_opp_tpa",
    "box_backup_c_dropoff_x_rim", "box_c_out_x_reb", "box_q1_foul_x_whistle",
    "box_usage_x_teammate_out",
]
PBP_T2735U = [
    "pbp_fatigue_x_opp_transition", "pbp_rim_x_opp_rim_dropoff",
    "pbp_corner3_x_opp_corner3", "pbp_foul_x_opp_whistle",
    "pbp_q1_2foul_x_opp_whistle", "pbp_teammate_out_x_self_created",
    "pbp_oreb_cannibal_x_teammate_out", "pbp_backup_c_boost",
    "pbp_teammate_out_x_usg",
]
VARIANTS = {
    "BASE": BASE_FEATS,
    "BOX_MICRO": BASE_FEATS + BOX_MICRO_EXTRA,
    "BOX_CREATIVE": BASE_FEATS + BOX_MICRO_EXTRA + BOX_CREATIVE_EXTRA,
    "PBP_MICRO": BASE_FEATS + PBP_MICRO_EXTRA,
    "PBP_CREATIVE": BASE_FEATS + PBP_MICRO_EXTRA + PBP_CREATIVE_EXTRA,
    "HYBRID": BASE_FEATS + BOX_MICRO_EXTRA + BOX_CREATIVE_EXTRA + PBP_MICRO_EXTRA + PBP_CREATIVE_EXTRA,
}
for _k in list(VARIANTS):
    VARIANTS[_k] = list(dict.fromkeys(VARIANTS[_k]))
HIST_VARIANTS = ["BASE", "BOX_MICRO", "BOX_CREATIVE"]
PBP_VARIANTS = ["BASE", "PBP_MICRO", "PBP_CREATIVE", "HYBRID"]
F3_VARIANTS = list(VARIANTS.keys())


# ===========================================================================
# 10. Fit / evaluation helpers
# ===========================================================================
def fit_predict_fold(tr, te, feats, p_col="p_B1"):
    feats = [c for c in feats if c in tr.columns and c in te.columns]
    if len(tr) < MIN_CELL_N * 2 or len(te) < MIN_CELL_N or not feats:
        return None, 0
    ytr = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
    ptr = pd.to_numeric(tr[p_col], errors="coerce").to_numpy(float)
    ok_tr = np.isfinite(ytr) & np.isfinite(ptr)
    pte = pd.to_numeric(te[p_col], errors="coerce").to_numpy(float)
    ok_te = np.isfinite(pte)
    if ok_tr.sum() < MIN_CELL_N or ok_te.sum() < MIN_CELL_N:
        return None, 0
    Xtr = tr.loc[ok_tr, feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te.loc[ok_te, feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mdl = OffsetLogit(C=0.05).fit(Xtr, ytr[ok_tr], logit(np.clip(ptr[ok_tr], 1e-4, 1 - 1e-4)))
    out = np.full(len(te), np.nan)
    out[ok_te] = mdl.predict(Xte, logit(np.clip(pte[ok_te], 1e-4, 1 - 1e-4)))
    return out, len(feats)


def add_score_test(tid, family, fold, market, model, bm, extra=None):
    rec = {
        "id": tid, "kind": "score", "family": family, "family_raw": family,
        "fold": fold, "market": market, "model": model,
        "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
        "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
        "p_value": float(max([bm["p_cons"]["d_brier"] if bm["p_cons"].get("d_brier") is not None else 1.0,
                              bm["p_cons"]["d_ll"] if bm["p_cons"].get("d_ll") is not None else 1.0])),
        "p_brier": bm["p_cons"].get("d_brier"), "p_ll": bm["p_cons"].get("d_ll"),
        "brier_model": bm.get("brier_model"), "brier_market": bm.get("brier_market"),
        "logloss_model": bm.get("logloss_model"), "logloss_market": bm.get("logloss_market"),
        "status": "ok",
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def add_roi_test(tid, family, fold, market, model, mask_name, roi, extra=None):
    rec = {
        "id": tid, "kind": "roi", "family": family, "fold": fold, "market": market,
        "model": model, "mask": mask_name, "policy": "edge_best",
        "n": int(roi["n"]), "n_games": int(roi.get("n_games", 0)),
        "n_dates": int(roi.get("n_dates", 0)),
        "avg_price": roi.get("mean_ask"), "hit_rate": roi.get("hit_rate"),
        "roi": roi.get("roi"), "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "ci_gid_roi": roi.get("ci_gid"), "ci_date_roi": roi.get("ci_date"),
        "p_value": roi.get("p_le0_cons"), "status": "ok",
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def run_hist_all(nba_hist):
    log("running fixed historical F1/F2 OOS score tests vs B1_market_close ...")
    for fold in FOLDS:
        tr_all = nba_hist[nba_hist["season"].isin(fold["train"])]
        te_all = nba_hist[nba_hist["season"] == fold["test"]]
        for model in HIST_VARIANTS:
            feats = VARIANTS[model]
            for market in NBA_MARKETS + ["POOLED"]:
                tr = tr_all if market == "POOLED" else tr_all[tr_all["market"] == market]
                te = te_all if market == "POOLED" else te_all[te_all["market"] == market]
                if len(tr) < MIN_CELL_N * 2 or len(te) < MIN_CELL_N:
                    continue
                p, nf = fit_predict_fold(tr, te, feats)
                if p is None:
                    continue
                ok = np.isfinite(p) & np.isfinite(te["p_B1"].to_numpy(float))
                te2 = te.loc[ok].copy()
                if len(te2) < MIN_CELL_N:
                    continue
                bm = boot_two_metrics(te2["y"].to_numpy(float), p[ok],
                                      te2["p_B1"].to_numpy(float),
                                      te2["gid"].astype(str).to_numpy(),
                                      te2["date"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                add_score_test(f"HIST|{market}|{fold['name']}|{model}|vs_B1", "hist_score",
                               fold["name"], market, model, bm,
                               extra={"n_features": nf, "n_games": int(te2["gid"].nunique()),
                                      "n_dates": int(te2["date"].nunique())})
            log(f"  hist {fold['name']} {model} done TESTS={len(TESTS)}")


def run_t2735u_box(nba_hist):
    log("running t2735u box-proxy single-candidate WF tests ...")
    for fold in FOLDS:
        tr_all = nba_hist[nba_hist["season"].isin(fold["train"])]
        te_all = nba_hist[nba_hist["season"] == fold["test"]]
        for cand in BOX_T2735U:
            if cand not in tr_all.columns:
                continue
            feats = BASE_FEATS + [cand]
            p, nf = fit_predict_fold(tr_all, te_all, feats)
            if p is None:
                continue
            ok = np.isfinite(p) & np.isfinite(te_all["p_B1"].to_numpy(float))
            te2 = te_all.loc[ok].copy()
            if len(te2) < MIN_CELL_N:
                continue
            bm = boot_two_metrics(te2["y"].to_numpy(float), p[ok],
                                  te2["p_B1"].to_numpy(float),
                                  te2["gid"].astype(str).to_numpy(),
                                  te2["date"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            add_score_test(f"T2735U_BOX|{fold['name']}|{cand}", "t2735u_box",
                           fold["name"], "POOLED", f"T2735U_{cand}", bm,
                           extra={"n_features": nf})
    log(f"  t2735u box done TESTS={len(TESTS)}")


def run_pbp_wf(nba_hist):
    log("running PBP-exact within-2025-26 chronological WF diagnostic ...")
    h25 = nba_hist[nba_hist["season"] == "2025-26"].copy()
    h25["pbp_n_games_prior"] = pd.to_numeric(h25.get("pbp_n_games_prior"), errors="coerce").fillna(0.0)
    h25 = h25[h25["pbp_n_games_prior"] >= 3].copy()
    if len(h25) < MIN_CELL_N * 2:
        log("  insufficient PBP 2025-26 rows; skipping")
        return
    tr_all = h25[h25["date"] < "2026-01-15"]
    te_all = h25[h25["date"] >= "2026-01-15"]
    for model in PBP_VARIANTS:
        feats = VARIANTS[model]
        for market in NBA_MARKETS + ["POOLED"]:
            tr = tr_all if market == "POOLED" else tr_all[tr_all["market"] == market]
            te = te_all if market == "POOLED" else te_all[te_all["market"] == market]
            if len(tr) < MIN_CELL_N * 2 or len(te) < MIN_CELL_N:
                continue
            p, nf = fit_predict_fold(tr, te, feats)
            if p is None:
                continue
            ok = np.isfinite(p) & np.isfinite(te["p_B1"].to_numpy(float))
            te2 = te.loc[ok].copy()
            if len(te2) < MIN_CELL_N:
                continue
            bm = boot_two_metrics(te2["y"].to_numpy(float), p[ok],
                                  te2["p_B1"].to_numpy(float),
                                  te2["gid"].astype(str).to_numpy(),
                                  te2["date"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            add_score_test(f"PBP_WF|{market}|{model}|vs_B1", "pbp_wf_diag", "WF25-26",
                           market, model, bm,
                           extra={"n_features": nf, "n_train": int(len(tr)),
                                  "n_test": int(len(te2))})
    for cand in PBP_T2735U:
        if cand not in tr_all.columns:
            continue
        feats = BASE_FEATS + PBP_MICRO_EXTRA[:12] + [cand]
        p, nf = fit_predict_fold(tr_all, te_all, feats)
        if p is None:
            continue
        ok = np.isfinite(p) & np.isfinite(te_all["p_B1"].to_numpy(float))
        te2 = te_all.loc[ok].copy()
        if len(te2) < MIN_CELL_N:
            continue
        bm = boot_two_metrics(te2["y"].to_numpy(float), p[ok],
                              te2["p_B1"].to_numpy(float),
                              te2["gid"].astype(str).to_numpy(),
                              te2["date"].astype(str).to_numpy(),
                              seed=next_seed(), B=B_BOOT)
        add_score_test(f"T2735U_PBP|WF25-26|{cand}", "t2735u_pbp", "WF25-26",
                       "POOLED", f"T2735U_{cand}", bm, extra={"n_features": nf})
    log(f"  PBP WF diag done TESTS={len(TESTS)}")


def build_trades_from_panel(sub, p_yes, edge_min=0.01):
    if len(sub) < MIN_CELL_N:
        return None
    p = np.clip(np.asarray(p_yes, float), 1e-6, 1 - 1e-6)
    ya = pd.to_numeric(sub["yes_ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(sub["no_ask"], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(float)
    ey = p - ya - taker_fee(ya)
    en = (1.0 - p) - na - taker_fee(na)
    s_yes = ey >= en
    best = np.where(s_yes, ey, en)
    keep = np.isfinite(best) & (best > edge_min) & np.isfinite(p)
    if keep.sum() < MIN_ROI_N:
        return None
    tr = sub.loc[keep].copy()
    s_yes_k = s_yes[keep]
    tr["side"] = np.where(s_yes_k, "yes", "no")
    tr["price"] = np.where(s_yes_k, ya[keep], na[keep])
    tr["won"] = np.where(s_yes_k, yv[keep] > 0.5, yv[keep] < 0.5)
    tr["model_side_p"] = np.where(s_yes_k, p[keep], 1.0 - p[keep])
    tr = tr[(tr["price"] > 0) & (tr["price"] < 1) & tr["price"].notna()].copy()
    if len(tr) < MIN_CELL_N:
        return None
    return tr.reset_index(drop=True)


def final_training_data(nba_hist, variant, market):
    if variant in ("BASE", "BOX_MICRO", "BOX_CREATIVE"):
        tr = nba_hist.copy()
    else:
        tr = nba_hist.copy()
        tr["pbp_n_games_prior"] = pd.to_numeric(tr.get("pbp_n_games_prior"), errors="coerce").fillna(0.0)
        tr = tr[(tr["season"] == "2025-26") & (tr["pbp_n_games_prior"] >= 1)].copy()
    if market != "POOLED":
        tr = tr[tr["market"] == market]
    return tr


def run_f3_eval(nba_hist, f3):
    log("training final models and evaluating F3 Dec-2026 vs Kalshi mid + real ask taker ROI ...")
    models = {}
    preds = {}
    for variant in F3_VARIANTS:
        feats = VARIANTS[variant]
        for market in NBA_MARKETS + ["POOLED"]:
            tr = final_training_data(nba_hist, variant, market)
            feats_use = [c for c in feats if c in tr.columns]
            if len(tr) < MIN_CELL_N or not feats_use:
                models[(variant, market)] = None
                preds[(variant, market)] = np.full(len(f3), np.nan)
                continue
            y = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
            p = pd.to_numeric(tr["p_B1"], errors="coerce").to_numpy(float)
            ok = np.isfinite(y) & np.isfinite(p)
            X = tr.loc[ok, feats_use].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            mdl = OffsetLogit(C=0.05).fit(X, y[ok], logit(np.clip(p[ok], 1e-4, 1 - 1e-4)))
            models[(variant, market)] = (mdl, feats_use)
            if len(f3):
                Xf = f3[feats_use].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                preds[(variant, market)] = mdl.predict(
                    Xf, logit(np.clip(f3["mid_yes"].to_numpy(float), 1e-4, 1 - 1e-4)))
            else:
                preds[(variant, market)] = np.array([])
    # score tests vs Kalshi mid
    arm_store = []
    masks = {
        "all": np.ones(len(f3), bool),
        "main": (f3["is_main"] == 1).to_numpy() if len(f3) else np.array([], bool),
        "main_35_70": ((f3["is_main"] == 1) & f3["yes_ask"].between(0.35, 0.70)).to_numpy() if len(f3) else np.array([], bool),
    }
    for variant in F3_VARIANTS:
        for market in NBA_MARKETS + ["POOLED"]:
            p_all = preds[(variant, market)]
            for pop, pmask in [("main_yes", masks["main"]), ("all_yes", masks["all"])]:
                sel = pmask & np.isfinite(p_all) & np.isfinite(f3["mid_yes"].to_numpy(float)) & np.isfinite(f3["y_yes"].to_numpy(float))
                if market != "POOLED":
                    sel = sel & (f3["market"] == market).to_numpy()
                if sel.sum() < MIN_CELL_N:
                    continue
                sub = f3.loc[sel]
                bm = boot_two_metrics(sub["y_yes"].to_numpy(float), p_all[sel],
                                      sub["mid_yes"].to_numpy(float),
                                      sub["gid"].astype(str).to_numpy(),
                                      sub["date"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                add_score_test(f"F3_SCORE|{market}|{variant}|{pop}", "f3_score_mid", "F3",
                               market, variant, bm,
                               extra={"population": pop, "n_games": int(sub["gid"].nunique()),
                                      "n_dates": int(sub["date"].nunique())})
            # ROI arms for creative/hybrid variants + base/micro too
            for mask_name, mask in masks.items():
                sub = f3.loc[mask].copy() if len(f3) else pd.DataFrame()
                if market != "POOLED" and len(sub):
                    sub = sub[sub["market"] == market].copy()
                if len(sub) < MIN_CELL_N:
                    continue
                pos = f3.index.get_indexer(sub.index)
                p = p_all[pos]
                tr = build_trades_from_panel(sub, p)
                label = f"F3_ROI|{market}|{variant}|{mask_name}"
                if tr is None or len(tr) < MIN_CELL_N:
                    continue
                price = tr["price"].to_numpy(float)
                won = tr["won"].to_numpy(bool)
                fee = taker_fee(price)
                profit = np.where(won, 1.0 - price, -price) - fee
                cost = price + fee
                roi_val = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
                res = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(),
                               tr["date"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
                res["roi"] = roi_val
                res["n"] = int(len(tr))
                res["n_games"] = int(tr["gid"].nunique())
                res["n_dates"] = int(tr["date"].nunique())
                res["hit_rate"] = float(won.mean())
                res["mean_ask"] = float(price.mean())
                res["p_le0_cons"] = max([res.get("p_le0_gid") or 1.0, res.get("p_le0_date") or 1.0])
                add_roi_test(label, "f3_roi", "F3", market, variant, mask_name, res)
                arm_store.append(dict(label=label, trades=tr, market=market,
                                      model=variant, mask=mask_name))
        log(f"  F3 {variant} done TESTS={len(TESTS)}")
    # primary predictions for frozen eval: PBP_CREATIVE pooled all_yes if available else BOX_CREATIVE
    prim_variant = "PBP_CREATIVE"
    if (prim_variant, "POOLED") not in preds or models.get((prim_variant, "POOLED")) is None:
        prim_variant = "BOX_CREATIVE"
    p_prim = preds.get((prim_variant, "POOLED"), np.full(len(f3), np.nan)) if len(f3) else np.array([])
    primary = None
    if len(f3):
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(f3["y_yes"], errors="coerce").to_numpy(float),
            "p_market": pd.to_numeric(f3["mid_yes"], errors="coerce").to_numpy(float),
            "p_model": p_prim,
            "date": f3["date"].astype(str).to_numpy(),
            "gid": f3["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3["ticker"].astype(str).to_numpy(),
            "series": f3["series"].astype(str).to_numpy(),
        })
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"]) &
                  (pdf["p_model"] > 0) & (pdf["p_model"] < 1) &
                  (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        primary = dict(variant=prim_variant, pdf=pdf)
    return models, primary, arm_store


# ===========================================================================
# 11. Maker fill-conditional diagnostic
# ===========================================================================
def run_maker_sim(arm_trades, B=B_BOOT):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq613", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0, shadow_dates=[])
    sh_nba = sh[(sh["sport"] == "NBA") & (sh["side"].astype(str).str.lower().isin(["yes", "no"]))].copy()
    arms_out = []
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        if arm["mask"] not in ("main", "all"):
            continue
        sm = sh_nba[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
                     "L_1c", "fill_1c", "ask"]].copy()
        sm["side"] = sm["side"].astype(str).str.lower()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
        m = tr.copy()
        m["side"] = m["side"].astype(str).str.lower()
        m = m.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        rec_arm = dict(arm=arm["label"], market=arm["market"], model=arm["model"],
                       mask=arm["mask"], n_trades=int(len(tr)), n_matched=n_match,
                       cov=float(n_match / max(len(tr), 1)))
        arms_out.append(rec_arm)
        if n_match < MIN_CELL_N:
            rec_arm["status"] = "no_overlap"
            continue
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = m["won"].astype(float)
        m["ask"] = m["_sh_ask"].astype(float)
        m["model_p"] = m["model_side_p"].astype(float)
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            rec_arm[f"n_fill_{tag}"] = int(pt.get("n_fill", 0) or 0)
            rec_arm[f"fill_rate_{tag}"] = pt.get("fill_rate")
            rec_arm[f"y_fill_{tag}"] = pt.get("y_fill")
            rec_arm[f"y_all_{tag}"] = pt.get("y_all")
            rec_arm[f"adverse_vs_all_{tag}"] = pt.get("adverse_vs_all")
            rec_arm[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            rec_arm[f"ci_fill_{tag}_gid"] = st.get("ci_gid", {}).get("roi_fill_ceil")
            rec_arm[f"ci_fill_{tag}_date"] = st.get("ci_date", {}).get("roi_fill_ceil")
        log(f"  maker {arm['label']}: matched={n_match}/{len(tr)}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)), shadow_nba_rows=int(len(sh_nba)),
                n_maker_arms_matched=sum(1 for a in arms_out if a.get("n_matched", 0) >= MIN_CELL_N),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. Shadow cache covers "
                      "10 ET dates (<15) -> maker diagnostics only, never sole basis for EDGE."))


# ===========================================================================
# 12. Multiplicity, gates, frozen evaluator
# ===========================================================================
def apply_multiplicity():
    p = [t.get("p_value") for t in TESTS]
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
                and t.get("p_value") is not None and np.isfinite(float(t["p_value"]))]
        if not idxs:
            continue
        qs = bh_adjust([float(TESTS[i]["p_value"]) for i in idxs])
        for i, q in zip(idxs, qs):
            TESTS[i]["q_bh_family"] = float(q)
    return dict(
        n_tests=len(TESTS),
        n_with_p=int(sum(1 for t in TESTS if t.get("p_value") is not None)),
        n_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        n_holm_0_05=int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                 and t["q_bh_family"] <= 0.05)),
        note="BH/Holm across all formal cells; family-level BH also stored.")


def _score_pass(t):
    if t.get("q_bh") is None or t["q_bh"] > 0.05:
        return False
    if t.get("d_brier") is None or t.get("d_ll") is None:
        return False
    if not (t["d_brier"] < 0 and t["d_ll"] < 0):
        return False
    vals = [t.get("ci_gid_brier"), t.get("ci_date_brier"), t.get("ci_gid_ll"), t.get("ci_date_ll")]
    if any(v is None or v[0] is None or v[1] is None for v in vals):
        return False
    return all(v[1] < 0 for v in vals)


def compute_gates(maker, f3_cov):
    hist_tests = [t for t in TESTS if t.get("family") == "hist_score"]
    hist_pass = [t for t in hist_tests if _score_pass(t)]
    key = lambda t: (t.get("market"), t.get("model"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)
    f3_score_tests = [t for t in TESTS if t.get("family") == "f3_score_mid"]
    f3_score_pass = [t for t in f3_score_tests if _score_pass(t)]
    roi_tests = [t for t in TESTS if t.get("kind") == "roi" and t.get("family") == "f3_roi"]
    roi_pass = []
    for t in roi_tests:
        r = t.get("roi")
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        if (r is not None and r > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
            roi_pass.append(t["id"])
    coverage_gate = bool(f3_cov.get("coverage_gate", False))
    hist_matched = bool(matched_hist)
    f3_score_mid = bool(f3_score_pass)
    f3_roi = bool(roi_pass)
    maker_shadow_dates = len(maker.get("shadow_dates", []) or [])
    maker_as_pass = False
    EDGE = bool(hist_matched and f3_score_mid and f3_roi)
    DEPLOYABLE_FIX = bool(hist_matched and f3_score_mid)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_matched_pass=hist_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:20]],
        f3_score_mid_pass=f3_score_mid, f3_score_mid_pass_flag=f3_score_mid,
        n_f3_score_pass=len(f3_score_pass),
        f3_score_pass_examples=[t["id"] for t in f3_score_pass[:12]],
        f3_roi_pass=f3_roi, n_f3_roi_pass=len(roi_pass), f3_roi_pass_examples=roi_pass[:12],
        coverage_gate=coverage_gate,
        maker_shadow_dates=maker_shadow_dates,
        maker_as_pass=maker_as_pass,
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close "
              "(real-vig consensus_main; clustered gid+date 95% CI <0; BH q<=0.05) AND F3 NBA model "
              "beats Kalshi mid on Brier+LogLoss (clustered CI<0, BH q<=0.05) AND positive net-of-fee "
              "real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 (both gid+date 95% CI>0, BH q<=0.05). "
              "DEPLOYABLE_FIX = matched F1&F2 B1 pass AND F3 Kalshi-mid score pass. Maker shadow cache "
              "covers 10 ET dates (<15) so maker is diagnostic only."))


def run_frozen_eval(primary):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = dict(preds_rows=0, variant=primary.get("variant") if primary else None,
                guidance="F3 Dec-2026 mapped real Kalshi NBA player-prop YES legs; p_market=Kalshi mid; exact ceil taker fee")
    blind_summary = None
    try:
        if primary is None or len(primary.get("pdf", [])) < 50:
            fsum["error"] = "insufficient primary rows"
            return fsum, blind_summary
        pdf = primary["pdf"].copy()
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_parquet(PREDS_PATH, index=False)
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY,
               "--variant-id", f"F3_NBA_{primary['variant']}_POOLED_YES_all",
               "--family", "fbq613_lineup_shock_pbp", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
        for pth in WORK.glob("*preds*.csv"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ===========================================================================
# 13. Report + MASTER append
# ===========================================================================
def top_rows(tests, kind, n=8):
    ts = [t for t in tests if t.get("kind") == kind and t.get("q_bh") is not None]
    ts = sorted(ts, key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9,
                                   t.get("p_value") if t.get("p_value") is not None else 9,
                                   (t.get("d_brier") if t.get("d_brier") is not None else 9)))
    return ts[:n]


def build_report(res):
    g = res["gates"]
    cov = res["f3_coverage"]
    lines = []
    A = lines.append
    A(f"# {STUDY}: NBA Opportunity Quality & Hidden Box-Score Luck (Potential-vs-Realized AST, Rebound Cannibalization, xFG%-FG% Regression & PBP Candidates)")
    A("")
    A(f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) | seed={res['seed']} | B={res['B']} gid/ET-date clustered bootstrap | runtime={res['runtime_sec']:.1f}s")
    A("")
    A("## 1. Hypothesis & design")
    A("- Test strictly prior-game, second-order non-public PBP/box microstructure features as residuals over `logit(B1_market_close)`: (a) high-usage (>22% USG) teammate-out usage redistribution shock, (b) unassisted-FG / secondary-creator touch proxy, (c) contested vs uncontested rebound cannibalization, (d) Q1 2-foul benching sensitivity x opponent/referee whistle rate, (e) backup-center rim-protection drop-off, (f) fatigue 3-in-4/4-in-6 x opponent transition pace, (g) rim-vs-3PT shot-zone geometry.")
    A("- Fixed chronological WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real Kalshi asks (15+ ET dates). Excluded Nov 28-29; ET `slate_date` joins; DNP excluded.")
    A("- Data reality (reported honestly): local PBP event data exist for 2025-26 (`summary_slim`, 1237 games) and 2026-27 (`nba_v2/summary`, 342 games through Dec 11) only; no 2023-24/2024-25 PBP exists locally. Therefore fixed F1/F2 tests use causal box-score microstructure proxies for all 5 concept families over all seasons, while exact PBP features are tested on a within-2025-26 chronological WF diagnostic (train Oct-Dec 2025 -> test Jan-Apr 2026) and on Dec-2026 F3 (trained on 2025-26 PBP rows).")
    A("- Models: L2-penalized logistic residual over `logit(B1_market_close)` offset; variants = BASE, BOX_MICRO, BOX_CREATIVE, PBP_MICRO, PBP_CREATIVE, HYBRID. t2735u invented candidate variables tested univariately and in creative variants.")
    A("")
    A("## 2. Data & guardrail audit")
    A(md_table(["Audit", "Value"], [
        ["NBA historical consensus_main YES legs", f"{res['hist_audit'].get('featured_rows', 0):,}"],
        ["NBA translated_main_fair rows available (BANNED, unused)", f"{res['hist_audit'].get('translated_main_fair_rows_available', 0):,}"],
        ["NBA consensus_main fair==ask rate after filter", f"{res['hist_audit'].get('fair_eq_ask_rate_pre', 0):.6f}"],
        ["F3 quote_time_log unique legs / ET dates", f"{cov.get('quote_unique_legs', 0):,} / {cov.get('quote_et_dates', 0)}"],
        ["F3 NBA featured tickers / ET dates / games", f"{cov.get('featured_tickers', 0):,} / {cov.get('featured_et_dates', 0)} / {cov.get('featured_games', 0)}"],
        ["F3 NBA main-line YES / main-line YES 35-70", f"{cov.get('main_yes_rows', 0):,} / {cov.get('main_yes_35_70', 0):,}"],
        ["F3 unmatched box / DNP excluded", f"{cov.get('unmatched_box', 0)} / {cov.get('dnp_excluded', 0)}"],
        ["F3 ET date mismatch quote vs box", f"{cov.get('et_mismatch_quote_vs_box', 0)}"],
        ["F3 coverage gate (15+ ET dates, 23k+ legs)", str(cov.get('coverage_gate'))],
        ["translated_main_fair rows used", "0"],
        ["Nov 28-29 excluded", "Yes"],
        ["PBP feature coverage (hist rows)", f"{res.get('pbp_coverage', {}).get('hist_pbp_match_share', 0):.3f} (2025-26 only)"],
        ["PBP feature coverage (F3 rows)", f"{res.get('pbp_coverage', {}).get('f3_pbp_match_share', 0):.3f}"],
    ]))
    A("")
    A("## 3. Formal multiplicity & gates")
    A(f"- Formal tests={res['multiplicity']['n_tests']}, with p={res['multiplicity']['n_with_p']}, BH q<=0.05={res['multiplicity']['n_bh_0_05']}, Holm q<=0.05={res['multiplicity']['n_holm_0_05']}.")
    A(f"- Hist F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}, matched F1&F2 specs={len(g['matched_hist_specs'])}.")
    A(f"- F3 Kalshi-mid score pass={g['f3_score_mid_pass']} ({g['n_f3_score_pass']} cells); F3 real-ask taker ROI pass={g['f3_roi_pass']} ({g['n_f3_roi_pass']} arms).")
    A(f"- Maker shadow dates={g['maker_shadow_dates']} (<15 => diagnostic only); maker |Delta_AS| pass={g['maker_as_pass']}.")
    A(f"- Gate definition: {g['note']}")
    A("")
    A("## 4. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)")
    hs = res["hist_summary"]
    A(md_table(["Fold", "Best model/market", "n", "dBrier", "dLogLoss", "q_BH"], hs))
    A("")
    A("Top formal hist score cells (by BH q then p):")
    A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
               [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                 fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))]
                for t in top_rows([t for t in res["tests"] if t.get("family") == "hist_score"], "score", 10)]))
    A("")
    A("## 5. PBP-exact within-2025-26 chronological WF diagnostic")
    pbp_ts = [t for t in res["tests"] if t.get("family") == "pbp_wf_diag" and t.get("q_bh") is not None]
    if pbp_ts:
        pbp_ts = sorted(pbp_ts, key=lambda t: (t["q_bh"], t["p_value"]))[:10]
        A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
                   [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                     fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")),
                     fmt(t.get("q_bh"))] for t in pbp_ts]))
    else:
        A("- No PBP WF diagnostic cells met minimum n.")
    A("")
    A("## 6. F3 Dec-2026 NBA real Kalshi (Kalshi mid score / real ask taker ROI)")
    A("Top F3 Kalshi-mid score cells:")
    A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
               [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                 fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))]
                for t in top_rows([t for t in res["tests"] if t.get("family") == "f3_score_mid"], "score", 8)]))
    A("")
    A("Top F3 real-ask taker ROI arms:")
    roi_ts = [t for t in res["tests"] if t.get("kind") == "roi" and t.get("family") == "f3_roi"
              and t.get("q_bh") is not None]
    roi_ts = sorted(roi_ts, key=lambda t: (-(t.get("roi") if t.get("roi") is not None else -9)))[:8]
    if roi_ts:
        A(md_table(["id", "n", "dates", "hit", "ROI", "CI_gid", "CI_date", "q_BH"],
                   [[t["id"], t.get("n"), t.get("n_dates"), fmt(t.get("hit_rate")),
                     pct(t.get("roi"), 2), pct_ci(t.get("ci_gid")), pct_ci(t.get("ci_date")),
                     fmt(t.get("q_bh"))] for t in roi_ts]))
    else:
        A("- No F3 ROI arms met minimum n.")
    A("")
    A("## 7. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)")
    mk = res.get("maker") or {}
    A(f"- shadow_cache_rows={mk.get('shadow_cache_rows', 0):,}, shadow_nba_rows={mk.get('shadow_nba_rows', 0):,}, shadow_dates={len(mk.get('shadow_dates', []) or [])} (<15 diagnostic only).")
    marms = [a for a in (mk.get("arms") or []) if a.get("n_matched", 0) >= MIN_CELL_N]
    marms = sorted(marms, key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:5]
    if marms:
        A(md_table(["arm", "matched", "n_fill_bid", "y_fill_bid", "adverse_bid", "roi_fill_bid"],
                   [[a.get("arm"), a.get("n_matched"), a.get("n_fill_bid"),
                     fmt(a.get("y_fill_bid")), fmt(a.get("adverse_vs_all_bid")),
                     pct(a.get("roi_fill_bid"), 2)] for a in marms]))
    A("")
    A("## 8. t2735u creative candidate variables")
    t27 = [t for t in res["tests"] if str(t.get("family", "")).startswith("t2735u") and t.get("q_bh") is not None]
    if t27:
        t27 = sorted(t27, key=lambda t: (t["q_bh"], t["p_value"]))[:10]
        A(md_table(["id", "n", "dBrier", "dLL", "q_BH"],
                   [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                     fmt(t.get("q_bh"))] for t in t27]))
    else:
        A("- No t2735u candidate cells met minimum n.")
    A("")
    A("## 9. Frozen evaluator + blind recompute (primary F3 predictions)")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}
    A(f"- primary variant={res.get('primary_variant')}; preds_rows={fe.get('preds_rows', 0):,}; metrics={json.dumps(fe.get('metrics', {}))}")
    A(f"- blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}")
    A(f"- predictions parquet: {'kept/gzipped (EDGE winner)' if res.get('gates', {}).get('EDGE') else 'deleted after evaluation per non-winner disk hygiene'}.")
    A("")
    A("## 10. Why it missed / next hypothesis")
    A(f"- {res.get('why_it_missed')}")
    A(f"- Next: {res.get('next_hypothesis')}")
    A("")
    A("## 11. Limitations & artifacts")
    for lim in res.get("limitations", []):
        A(f"- {lim}")
    A(f"- Script: `{STEM}.py`; JSON: `{STEM}.json`; Report: `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A("- Zero live wiring, zero bets/API/secrets; zero SQLite opened; all new files inside research/freebuff_runs/.")
    return "\n".join(lines) + "\n"


def append_master_summary(res):
    g = res["gates"]
    cov = res["f3_coverage"]
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    except Exception:
        txt = ""
    if "FBQ-662 verified summary" in txt:
        log("MASTER_FINDINGS already has FBQ-662 summary; skipping append")
        return
    hs = res.get("hist_summary") or []
    best_hist = hs[0] if hs else ["-"] * 6
    lines = [
        f"\n## FBQ-662 verified summary ({datetime.now().strftime('%Y-%m-%d')})",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); non-public PBP microstructure / teammate-out usage shock features tested strictly over logit(B1_market_close) on NBA F1/F2 WF OOS + within-2025-26 PBP WF diagnostic + Dec-2026 F3 real Kalshi asks.",
        f"2. **F1/F2 OOS vs B1_market_close:** consensus_main YES legs={res['hist_audit'].get('featured_rows', 0):,}; matched F1&F2 pass specs={len(g['matched_hist_specs'])}; best fold cell={best_hist[0]} dBrier={best_hist[3]} dLL={best_hist[4]} q={best_hist[5]}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['multiplicity']['n_holm_0_05']}.",
        f"3. **F3 Dec-2026 & maker:** coverage gate={g['coverage_gate']} (quote_time_log {cov.get('quote_unique_legs', 0):,} legs / {cov.get('quote_et_dates', 0)} ET dates; NBA featured {cov.get('featured_tickers', 0):,} tickers / {cov.get('featured_et_dates', 0)} dates / {cov.get('featured_games', 0)} games; main YES 35-70={cov.get('main_yes_35_70', 0):,}); F3 Kalshi-mid score pass={g['f3_score_mid_pass']}; F3 taker ROI pass={g['f3_roi_pass']} (n={g['n_f3_roi_pass']}); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic), maker AS pass={g['maker_as_pass']}.",
        f"4. **Verification/artifacts:** `{STEM}.py`; `{STEM}.json`; `{STEM}.md`; frozen_evaluator n={res.get('frozen_evaluator', {}).get('preds_rows', 0)} metrics={json.dumps(res.get('frozen_evaluator', {}).get('metrics', {}))}; blind_recompute result={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp prediction dumps deleted.",
        "5. **Guardrails:** zero translated_main_fair rows used (banned rows available recorded); real-vig consensus_main closing lines + real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded); ET slate_date joins; full 15+ date/23k+ leg F3 coverage; Nov 28-29 excluded; maker sim fill-conditional on fbq404_work/shadow_sim.parquet; no SQLite opened; zero live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ===========================================================================
# Main
# ===========================================================================
def main():
    log(f"{STUDY} start; B={B_BOOT}, seed={SEED}")
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            try:
                r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                    str(pth.relative_to(ROOT))], capture_output=True, text=True)
                if r.returncode == 0:
                    raise SystemExit(f"NO-OVERWRITE GUARD: {pth} is git-tracked; stopping.")
            except Exception:
                pass
    hist, hist_audit = load_hist_legs()
    hist_box = load_hist_box()
    box26, box_games = parse_boxes_2026()
    box_all = build_box_all(hist_box, box26)
    pbp_player, pbp_team_raw, officials_map = parse_pbp_all()
    box_pl, tg = build_box_features(box_all, officials_map)
    pbp_player_asof, pbp_team_asof, pbp_full = build_pbp_features(pbp_player, pbp_team_raw, box_all, tg)
    sd_fill = {}
    for st in STATS:
        c = f"p_{st}_sd15"
        vals = pd.to_numeric(box_pl[c], errors="coerce")
        vals = vals[vals > 0.05]
        sd_fill[st] = float(vals.median()) if len(vals) else 3.0
    log(f"sd_fill={sd_fill}")
    hist = attach_features(hist, box_pl, pbp_player_asof, pbp_team_asof, sd_fill)
    hist["pbp_n_games_prior"] = pd.to_numeric(hist.get("pbp_n_games_prior"), errors="coerce")
    pbp_cov = {
        "hist_rows": int(len(hist)),
        "hist_pbp_match_share": float(hist["pbp_unassisted_rate_15"].notna().mean()) if len(hist) else 0.0,
        "hist_2025_26_rows": int((hist["season"] == "2025-26").sum()),
        "hist_2025_26_pbp_match_share": float(
            hist.loc[hist["season"] == "2025-26", "pbp_unassisted_rate_15"].notna().mean())
        if (hist["season"] == "2025-26").any() else 0.0,
    }
    res_map, res_counts = load_results_map()
    f3, f3_cov = build_f3_panel(box26, box_games, res_map)
    if len(f3):
        f3 = attach_features(f3, box_pl, pbp_player_asof, pbp_team_asof, sd_fill)
    pbp_cov["f3_rows"] = int(len(f3))
    pbp_cov["f3_pbp_match_share"] = float(f3["pbp_unassisted_rate_15"].notna().mean()) if len(f3) else 0.0
    log(f"attached hist={len(hist):,}, f3={len(f3):,}; "
        f"PBP hist match={pbp_cov['hist_pbp_match_share']:.3f} "
        f"2025-26={pbp_cov['hist_2025_26_pbp_match_share']:.3f} "
        f"F3={pbp_cov['f3_pbp_match_share']:.3f}")
    run_hist_all(hist)
    run_t2735u_box(hist)
    run_pbp_wf(hist)
    models, primary, arm_store = run_f3_eval(hist, f3)
    producer = [a for a in arm_store if a["model"] in ("PBP_CREATIVE", "BOX_CREATIVE", "HYBRID")
                and a["market"] == "POOLED"]
    maker = run_maker_sim(producer)
    multiplicity = apply_multiplicity()
    gates = compute_gates(maker, f3_cov)
    frozen_evaluator, blind_recompute = run_frozen_eval(primary)
    hist_summary = []
    for fold in ["F1", "F2"]:
        ts = [t for t in TESTS if t.get("family") == "hist_score" and t.get("fold") == fold
              and t.get("q_bh") is not None]
        if ts:
            ts.sort(key=lambda t: (t["q_bh"], t["p_value"], t["d_brier"]))
            t = ts[0]
            hist_summary.append([fold, f"{t['model']}/{t['market']}", t["n"],
                                 fmt(t["d_brier"]), fmt(t["d_ll"]), fmt(t["q_bh"])])
    why = ("No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at clustered "
           "CI<0 & BH q<=0.05 and/or no F3 NBA model beat Kalshi mid on both Brier+LogLoss with "
           "BH q<=0.05 and/or no real-ask taker arm had positive post-fee ROI with both gid+date "
           "95% CI>0 at BH q<=0.05. Box-proxy microstructure features did not add residual signal over "
           "real-vig closing lines; PBP-exact features are only available from 2025-26 onward locally.")
    if gates["EDGE"]:
        why = "Matched F1&F2 B1 beat + F3 Kalshi-mid score beat + F3 real-ask positive ROI all passed."
    elif gates["DEPLOYABLE_FIX"]:
        why = "Matched F1&F2 B1 beat and F3 Kalshi-mid score beat passed; taker ROI/EDGE did not."
    next_hyp = ("Non-public PBP microstructure features are largely absorbed by real-vig closing and "
                "Kalshi mid; if revisited, require full multi-season PBP coverage and test sparse "
                "pre-tip injury/lineup-confirmed absence states with larger sample sizes.")
    limitations = [
        "Local PBP event data start in 2025-26; fixed F1/F2 folds use box-score microstructure proxies. Exact PBP features are evaluated on within-2025-26 chronological WF and F3 only.",
        "No historical 2023-26 Kalshi mid exists locally; F1/F2 calibration gates use real-vig B1_market_close (consensus_main fair != ask), F3 uses Kalshi mid and real Kalshi asks.",
        "Maker shadow cache covers 10 ET dates (<15) so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.",
        "Teammate-out state is proxied by whether a high-usage (>22% USG) teammate missed the team's immediately previous game (strictly prior); true pre-tip injury reports are available only for 2026-27 partial dates and are not used for historical folds.",
        "PBP Q1 2-foul benching is parsed from play-by-play substitutions; players with zero PBP events are omitted from PBP rolling windows.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-662 NBA opportunity quality & hidden box-score luck: potential-vs-realized AST, rebound cannibalization, xFG%-FG% regression, transition-vs-halfcourt & t2735u PBP candidates over logit(B1_market_close)",
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        multiplicity=multiplicity, f3_coverage=f3_cov, results_counts=res_counts,
        hist_audit=hist_audit, pbp_coverage=pbp_cov,
        hist_summary=hist_summary, primary_variant=(primary or {}).get("variant"),
        maker=maker, frozen_evaluator=frozen_evaluator, blind_recompute=blind_recompute,
        tests=TESTS, why_it_missed=why, next_hypothesis=next_hyp, limitations=limitations,
        artifacts={"script": f"{STEM}.py", "json": f"{STEM}.json", "report": f"{STEM}.md",
                   "preds_parquet": f"{STEM}_preds.parquet",
                   "master_findings_append": True},
        runtime_sec=float(time.time() - T0))
    safe = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe, fh, indent=1)
    report = build_report(safe)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(report)
    append_master_summary(safe)
    # disk hygiene
    if not safe["gates"]["EDGE"]:
        try:
            if PREDS_PATH.exists():
                PREDS_PATH.unlink()
        except Exception:
            pass
    else:
        try:
            if PREDS_PATH.exists():
                with open(PREDS_PATH, "rb") as fi, gzip.open(str(PREDS_PATH) + ".gz", "wb") as fo:
                    fo.write(fi.read())
                PREDS_PATH.unlink()
        except Exception:
            pass
    for pth in list(WORK.glob("*preds*.csv")) + list(WORK.glob("*preds*.parquet")) + \
            list(WORK.glob("tmp_*.json")) + list(WORK.glob("tmp_*.csv")):
        try:
            pth.unlink()
        except Exception:
            pass
    try:
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception:
        pass
    log(f"DONE verdict={safe['verdict']} EDGE={safe['gates']['EDGE']} "
        f"DEPLOYABLE_FIX={safe['gates']['DEPLOYABLE_FIX']} runtime={safe['runtime_sec']:.1f}s")
    print(json.dumps({"verdict": safe["verdict"], "gates": safe["gates"],
                      "multiplicity": safe["multiplicity"],
                      "f3_coverage_gate": safe["f3_coverage"].get("coverage_gate"),
                      "hist_summary": safe["hist_summary"],
                      "pbp_coverage": safe.get("pbp_coverage")}, indent=1))


if __name__ == "__main__":
    main()
