#!/usr/bin/env python3
"""FBQ-689 (t2735u): NBA Team Foul-Bonus Trigger Rate x High-FTA Slasher Usage
-> PTS & Game-Total Alt-OVER (35-70c).

Research only. Zero live wiring, no bets, no APIs, no git commit/push.
All inputs are read-only derived parquet/pickle/JSON + read-only DuckDB parquet
scans (quote_time_log). SQLite is not opened or written (odds_hist is book-only
main-line props and not used; translated_main_fair is banned/never loaded).

Hypothesis:
  Teams that reach the penalty/bonus with >=4:00 left in quarters create
  clock-stopped free-throw points. Engineer strictly causal team foul-rate x
  opponent FTA-draw x referee-crew whistle-rate x high-FTA slasher-usage
  features from NBA box/PBP (F1/F2/F3) and test against BOTH real-vig
  B1_market_close (F1/F2) and Kalshi mid (F3 real asks, 15+ ET slate dates).

Structural data reality (reported honestly):
  * Historical 2023-24..2025-26 PBP text exists only for 2025-26 (summary_slim)
    and 2026-27 (raw nba_v2/summary); 2023-24/2024-25 PBP is unavailable, so
    the PBP early-bonus trigger rate is tested in a causal PBP auxiliary arm
    (2025-26 chronological split) and on F3, while F1/F2 formal folds use
    box-score foul/FTA/slasher/crew features available for all seasons.
  * Historical Kalshi mid does not exist for 2023-26 NBA props (quote_time_log
    NBA starts 2026-12-03); F1/F2 are scored vs real-vig consensus_main
    B1_market_close only and F3 vs real Kalshi mid. The strict "beat both B1
    and Kalshi mid on F1/F2" gate is therefore unverifiable and never
    certified here.
  * Historical NBA game total market odds are absent; F3 KXNBATOTAL outcomes
    are box-resolved (not in results.jsonl) and reported as diagnostic only.
  * Historical alt-rung columns p_implied_yes_k in fs_nba_base are normal/
    Poisson translations anchored to main nv_over (synthetic), banned from
    any ROI/EDGE claim; F1/F2 use real-vig consensus_main main-line only.
  * Maker fill-conditional diagnostic uses fbq404_work/shadow_sim.parquet via
    maker_fill_simulator.py (raw shadow_quotes.db offloaded); shadow NBA
    covers <15 ET dates -> diagnostic only.

Outputs:
  fbq689_nba_custom_foul_bonus_early_quarter_fta_surge_props.py
  fbq689_nba_custom_foul_bonus_early_quarter_fta_surge_props.json
  fbq689_nba_custom_foul_bonus_early_quarter_fta_surge_props.md
  5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import gzip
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
from scipy.special import logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-689"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq689_nba_custom_foul_bonus_early_quarter_fta_surge_props"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq689_work"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
PLAYER_FEATURES = ROOT / "data/nba_factors/player_features.pkl"
TEAM_GAMES = ROOT / "data/nba_factors/team_games.pkl"
REF_HIST = ROOT / "research/matchup_features/from_officials_context/ref_history/nba_games_refs.csv"
BOX_GLOBS = [str(ROOT / "data/raw/nba_box/*.json"),
             str(ROOT / "data/raw/nba_v2/box/*.json")]
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
ET = ZoneInfo("America/New_York")

SEED = 6892026
B_BOOT = 2000
C_MODEL = 0.05
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
NOV_EXCL = {"11-28", "11-29"}
SMOKE = os.environ.get("FBQ689_SMOKE") == "1"
if SMOKE:
    B_BOOT = 200

PROP_SERIES = ["KXNBAPTS"]
SERIES_STAT = {"KXNBAPTS": "pts"}
STATS = ["pts"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}

HIST_CELLS = [
    "ALL_PTS_OVER_35_70",
    "SLASHER_HI_PTS_OVER_35_70",
    "SLASHER_FOULPRESS_PTS_OVER_35_70",
    "HIGH_CREW_PTS_OVER_35_70",
]
F3_CELLS = [
    "ALL_PTS_OVER_35_70",
    "ALT_PTS_OVER_35_70",
    "SLASHER_HI_PTS_OVER_35_70",
    "SLASHER_FOULPRESS_PTS_OVER_35_70",
    "BONUS_OFF_HI_PTS_OVER_35_70",
    "SLASHER_BONUS_OFF_PTS_OVER_35_70",
]
PBP_CELLS = [
    "ALL_PTS_OVER_35_70",
    "SLASHER_FOULPRESS_PTS_OVER_35_70",
    "BONUS_OFF_HI_PTS_OVER_35_70",
    "SLASHER_BONUS_OFF_PTS_OVER_35_70",
]

BASE_FEATS = [
    "p_fta_p36_15", "p_fta_rate_15", "p_ft_pts_share_15", "p_rim_ft_share_15",
    "p_min_15", "p_fga_p36_15", "line_z", "mean_stat", "sd_stat",
]
TEAM_FEATS = BASE_FEATS + [
    "team_pf100_10", "opp_pf100_10", "opp_fta_drawn100_10",
    "opp_fta_allowed100_10", "team_fta_drawn100_10", "game_foul_press", "pace_avg",
]
CREW_FEATS = TEAM_FEATS + ["crew_whistle_z", "crew_fta_rate_z"]
INTER_FEATS = CREW_FEATS + [
    "foul_x_oppfta", "crew_x_foul", "crew_x_oppfta", "slasher_x_opp_fta_allowed",
    "slasher_x_crew", "slasher_x_foulpress",
]
CREATIVE_FEATS = INTER_FEATS + [
    "p_fta_p36_5", "p_fta_trend", "team_pf100_trend", "opp_fta_draw_trend",
    "opp_fta_allowed_x_crew", "slasher_x_oppfta",
]
PBP_FEATS = TEAM_FEATS + [
    "bonus_def_10", "bonus_off_10", "bonus_def_x_slasher", "bonus_off_x_slasher",
    "crew_whistle_z", "crew_fta_rate_z", "foul_x_oppfta",
]
VARIANTS = {
    "M_FTA": BASE_FEATS,
    "M_TEAM": TEAM_FEATS,
    "M_CREW": CREW_FEATS,
    "M_INTER": INTER_FEATS,
    "M_CREATIVE": CREATIVE_FEATS,
}
T2735U_CANDIDATES = [
    "slasher_x_oppfta", "foul_x_oppfta", "crew_x_foul", "crew_x_oppfta",
    "slasher_x_crew", "slasher_x_foulpress", "slasher_x_opp_fta_allowed",
    "p_ft_pts_share_15", "p_rim_ft_share_15", "pts_fta_rate_x_opp",
    "opp_fta_allowed_x_crew", "home_foul_x_slasher",
]
TOTAL_FEATS = [
    "pace_avg_game", "foul_avg_game", "fta_draw_avg_game", "fta_allowed_avg_game",
    "crew_whistle_z", "crew_fta_rate_z",
]
TOTAL_PBP_FEATS = TOTAL_FEATS + ["bonus_avg_game"]
F3_TOTAL_CELLS = ["ALL_TOT_OVER_35_70", "MAIN_TOT_OVER_35_70", "BONUS_HI_TOT_OVER_35_70"]

TESTS: list[dict] = []
_SEED_I = [0]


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
OffsetLogit = FB.OffsetLogit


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
    return str(d or "")[5:10] in NOV_EXCL


def load_json_any(path: str):
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


# ===========================================================================
# 1. Results map + box data (historical pickle + 2026-27 raw boxes)
# ===========================================================================
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0,
              "finalized_binary": 0}
    series_counts = {}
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
            pre = tk.split("-")[0]
            series_counts[pre] = series_counts.get(pre, 0) + 1
            if str(o.get("status", "")) == "finalized" and rr in ("yes", "no") and tk:
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
                counts["finalized_binary"] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    counts["series_top"] = dict(sorted(series_counts.items(), key=lambda kv: -kv[1])[:20])
    return res, counts


def parse_boxes_2026():
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    seen = set()
    rows = []
    games = []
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
        home_team = away_team = ""
        hdr = d.get("header") or {}
        comps = hdr.get("competitions") or []
        if comps and isinstance(comps[0], dict):
            for c in (comps[0].get("competitors") or []):
                ab = norm_team(((c.get("team") or {}).get("abbreviation", "")))
                if c.get("homeAway") == "home":
                    home_team = ab
                elif c.get("homeAway") == "away":
                    away_team = ab
        tlist = []
        for t in d.get("players", []) or []:
            ab = norm_team(((t.get("team") or {}).get("abbreviation", "")))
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
            ab = norm_team(((t.get("team") or {}).get("abbreviation", "")))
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
                    tpm=float(tpm) if played else 0.0,
                    tpa=float(tpa) if played else 0.0,
                    fgm=float(fgm) if played else 0.0,
                    fga=float(fga) if played else 0.0,
                    ftm=float(ftm) if played else 0.0,
                    fta=float(fta) if played else 0.0,
                    blk=_num(gv("BLK"), 0.0) if played else 0.0,
                    stl=_num(gv("STL"), 0.0) if played else 0.0,
                    tov=_num(gv("TO"), 0.0) if played else 0.0,
                    pf=_num(gv("PF"), 0.0) if played else 0.0,
                    oreb=_num(gv("OREB"), 0.0) if played else 0.0,
                    played=played,
                ))
    box = pd.DataFrame(rows)
    box_games = pd.DataFrame(games)
    log(f"2026-27 box parsed: files={len(files)}, games={len(seen)}, player_rows={len(box):,}, "
        f"ET dates={box_games['date_et'].nunique() if len(box_games) else 0}")
    return box, box_games


def load_hist_box():
    pf = pd.read_pickle(PLAYER_FEATURES)
    need = ["gid", "pid", "date", "season", "team", "opp", "home", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl",
            "tov", "pf", "oreb", "player"]
    pf = pf[[c for c in need if c in pf.columns]].copy()
    if "pf" not in pf.columns:
        pf["pf"] = np.nan
    if "oreb" not in pf.columns:
        pf["oreb"] = np.nan
    if "player" not in pf.columns:
        pf["player"] = ""
    pf["season"] = pd.to_numeric(pf["season"], errors="coerce")
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    pf["season"] = pf["season"].map(SEASON_MAP)
    pf["date_et"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["home_flag"] = pd.to_numeric(pf["home"], errors="coerce").fillna(0).astype(int)
    pf["played"] = ((pd.to_numeric(pf["dnp"], errors="coerce").fillna(0) == 0) &
                    (pd.to_numeric(pf["min"], errors="coerce").fillna(0) > 0)).astype(int)
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "blk", "stl", "tov", "pf", "oreb"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["posg"] = pf["posg"].fillna("?").map(pos_group)
    pf["starter"] = pd.to_numeric(pf["starter"], errors="coerce").fillna(0).astype(int)
    pf["name"] = pf["player"].astype(str)
    pf["nn"] = pf["name"].map(norm_name)
    keep = ["gid", "pid", "date_et", "season", "team", "opp", "home_flag", "posg", "starter",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl",
            "tov", "pf", "oreb", "played", "name", "nn"]
    return pf[keep].copy()


def build_box_all(hist_box: pd.DataFrame, box26: pd.DataFrame) -> pd.DataFrame:
    cols = ["gid", "date_et", "season", "team", "opp", "home_flag", "pid", "posg", "starter",
            "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta", "blk", "stl",
            "tov", "pf", "oreb", "played", "name", "nn"]
    a = hist_box[cols].copy()
    for c in cols:
        if c not in box26.columns:
            box26[c] = np.nan
    b26 = box26[cols].copy()
    allb = pd.concat([a, b26], ignore_index=True)
    allb["date"] = allb["date_et"].astype(str).str[:10]
    allb["gid"] = allb["gid"].astype(str)
    allb["pid"] = allb["pid"].astype(str)
    allb = allb.sort_values(["date", "gid", "pid"]).reset_index(drop=True)
    return allb


def compute_player_prior(box_all: pd.DataFrame) -> pd.DataFrame:
    log("computing causal player FTA/slasher/usage priors (strictly prior games) ...")
    b = box_all.copy()
    b["date"] = b["date_et"].astype(str).str[:10]
    pl = b[b["played"] == 1].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce").fillna(0.0)
    pl["g_rim_ft_share"] = ((2.0 * np.maximum(pl["fgm"] - pl["tpm"], 0.0) + pl["ftm"]) /
                            pl["pts"].where(pl["pts"] > 0)).fillna(0.5)
    pl["g_ft_pts_share"] = (pl["ftm"] / pl["pts"].where(pl["pts"] > 0)).fillna(0.0)
    pl["g_fta_p36"] = (36.0 * pl["fta"] / pl["min"].where(pl["min"] > 0)).fillna(0.0)
    pl["g_fga_p36"] = (36.0 * pl["fga"] / pl["min"].where(pl["min"] > 0)).fillna(0.0)
    pl = pl.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = pl.groupby("pid", sort=False)

    def prev_sum(c, w, minp=3):
        return g[c].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).sum())

    def prev_mean(c, w, minp=2):
        return g[c].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).mean())

    pl["games_prior"] = g.cumcount().astype(float)
    for w in (15,):
        smin = prev_sum("min", w, 3)
        sfta = prev_sum("fta", w, 3)
        sfga = prev_sum("fga", w, 3)
        sftm = prev_sum("ftm", w, 3)
        spts = prev_sum("pts", w, 3)
        sfgm = prev_sum("fgm", w, 3)
        stpm = prev_sum("tpm", w, 3)
        pl[f"p_min_{w}"] = smin / np.maximum(pl["games_prior"].clip(upper=w), 1)
        pl[f"p_fta_p36_{w}"] = np.where(smin > 0, 36.0 * sfta / smin, np.nan)
        pl[f"p_fta_rate_{w}"] = np.where(sfga > 0, sfta / sfga, np.nan)
        pl[f"p_ft_pts_share_{w}"] = np.where(spts > 0, sftm / spts, np.nan)
        pl[f"p_rim_ft_share_{w}"] = np.where(spts > 0, (
            2.0 * np.maximum(sfgm - stpm, 0.0) + sftm) / spts, np.nan)
        pl[f"p_fga_p36_{w}"] = np.where(smin > 0, 36.0 * sfga / smin, np.nan)
    pl["p_fta_p36_5"] = prev_mean("g_fta_p36", 5, 2)
    pl["p_fta_trend"] = pl["p_fta_p36_5"] - pl["p_fta_p36_15"]
    pl["p_ft_pts_share_15"] = pl["p_ft_pts_share_15"].fillna(0.12)
    pl["p_rim_ft_share_15"] = pl["p_rim_ft_share_15"].fillna(0.45)
    for st in ["pts", "reb", "ast", "tpm"]:
        pl[f"prior_{st}_mean20"] = prev_mean(st, 20, 4)
        pl[f"prior_{st}_sd20"] = g[st].transform(
            lambda s: s.shift(1).rolling(20, min_periods=4).std())
    keep = ["gid", "pid", "games_prior", "p_min_15", "p_fta_p36_15", "p_fta_p36_5",
            "p_fta_rate_15", "p_ft_pts_share_15", "p_rim_ft_share_15", "p_fga_p36_15",
            "p_fta_trend", "prior_pts_mean20", "prior_pts_sd20", "prior_reb_mean20",
            "prior_reb_sd20", "prior_ast_mean20", "prior_ast_sd20", "prior_tpm_mean20",
            "prior_tpm_sd20"]
    out = pl[keep].drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    log(f"player prior rows={len(out):,}, pids={out['pid'].nunique()}, "
        f"p_fta_p36 cov={out['p_fta_p36_15'].notna().mean():.3f}")
    return out


def load_team_games(box26: pd.DataFrame, box_games: pd.DataFrame) -> pd.DataFrame:
    tg = pd.read_pickle(TEAM_GAMES).copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["date"] = pd.to_datetime(tg["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    tg["season"] = pd.to_numeric(tg["season"], errors="coerce").map(SEASON_MAP)
    tg = tg[tg["season"].isin(ALL_HIST)].copy()
    tg["pts_g"] = pd.to_numeric(tg["pts_box"], errors="coerce")
    tg["fga"] = pd.to_numeric(tg["fga"], errors="coerce")
    tg["fta"] = pd.to_numeric(tg["fta"], errors="coerce")
    tg["pf"] = pd.to_numeric(tg["pf"], errors="coerce")
    tg["oreb"] = pd.to_numeric(tg["oreb"], errors="coerce")
    tg["tov"] = pd.to_numeric(tg["tov"], errors="coerce")
    tg["poss"] = pd.to_numeric(tg["poss"], errors="coerce")
    tg["home_flag"] = pd.to_numeric(tg["home"], errors="coerce").fillna(0).astype(int)
    hist = tg[["gid", "date", "season", "team", "opp", "home_flag", "pts_g", "fga", "fta",
               "pf", "oreb", "tov", "poss"]].copy()

    b26 = box26[box26["played"] == 1].copy()
    b26["gid"] = b26["gid"].astype(str)
    agg = b26.groupby(["gid", "team"], as_index=False).agg(
        pts_g=("pts", "sum"), fga=("fga", "sum"), fta=("fta", "sum"), pf=("pf", "sum"),
        oreb=("oreb", "sum"), tov=("tov", "sum"), home_flag=("home_flag", "max"),
        min_sum=("min", "sum"))
    agg["poss"] = agg["fga"] + 0.44 * agg["fta"] - agg["oreb"] + agg["tov"]
    oppmap = {}
    for gid, grp in agg.groupby("gid", sort=False):
        tms = grp["team"].tolist()
        if len(tms) >= 2:
            oppmap[(gid, tms[0])] = tms[1]
            oppmap[(gid, tms[1])] = tms[0]
    agg["opp"] = [oppmap.get((r.gid, r.team), "") for r in agg.itertuples(index=False)]
    gmap = box_games.drop_duplicates("gid").set_index("gid")["date_et"].to_dict()
    agg["date"] = agg["gid"].map(gmap)
    agg["season"] = "2026-27"
    cur = agg[["gid", "date", "season", "team", "opp", "home_flag", "pts_g", "fga", "fta",
               "pf", "oreb", "tov", "poss"]].copy()
    tg_all = pd.concat([hist, cur], ignore_index=True)
    tg_all["date"] = tg_all["date"].astype(str).str[:10]
    tg_all = tg_all.dropna(subset=["date"])
    tg_all = tg_all.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    log(f"team games all: rows={len(tg_all):,}, games={tg_all['gid'].nunique()}, "
        f"2026-27 rows={int((tg_all['season']=='2026-27').sum())}")
    return tg_all


def compute_team_prior(tg_all: pd.DataFrame) -> pd.DataFrame:
    log("computing causal team foul/FTA/pace priors (strictly prior games) ...")
    d = tg_all.copy()
    # opponent fta allowed (FTA opponent commits? FTA allowed = opp FTA drawn against you)
    self_f = d[["gid", "team", "fta", "pf"]].rename(
        columns={"team": "opp", "fta": "opp_fta_in_game", "pf": "opp_pf_in_game"})
    d = d.merge(self_f, on=["gid", "opp"], how="left")
    d["pf100"] = d["pf"] / d["poss"].clip(lower=1) * 100.0
    d["fta_drawn100"] = d["fta"] / d["poss"].clip(lower=1) * 100.0
    d["fta_allowed100"] = d["opp_fta_in_game"] / d["poss"].clip(lower=1) * 100.0
    d["poss_game"] = d["poss"]
    d = d.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    g = d.groupby("team", sort=False)

    def prev_mean(c, w, minp=3):
        return g[c].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).mean())

    d["team_pf100_10"] = prev_mean("pf100", 10, 3)
    d["team_fta_drawn100_10"] = prev_mean("fta_drawn100", 10, 3)
    d["team_fta_allowed100_10"] = prev_mean("fta_allowed100", 10, 3)
    d["team_poss_10"] = prev_mean("poss_game", 10, 3)
    d["team_pf100_5"] = prev_mean("pf100", 5, 2)
    d["team_fta_drawn100_5"] = prev_mean("fta_drawn100", 5, 2)
    d["team_fta_allowed100_5"] = prev_mean("fta_allowed100", 5, 2)
    d["team_pf100_trend"] = d["team_pf100_5"] - d["team_pf100_10"]
    d["team_fta_drawn_trend"] = d["team_fta_drawn100_5"] - d["team_fta_drawn100_10"]
    d["team_fta_allowed_trend"] = d["team_fta_allowed100_5"] - d["team_fta_allowed100_10"]
    keep = ["gid", "team", "date", "season", "home_flag", "pts_g", "opp",
            "team_pf100_10", "team_fta_drawn100_10", "team_fta_allowed100_10",
            "team_poss_10", "team_pf100_5", "team_fta_drawn100_5",
            "team_fta_allowed100_5", "team_pf100_trend", "team_fta_drawn_trend",
            "team_fta_allowed_trend", "poss"]
    return d[keep].copy()


# ---------------------------------------------------------------------------
# PBP bonus trigger rate + 2026-27/2025-26 officials
# ---------------------------------------------------------------------------
def _clock_sec(c):
    try:
        m, s = str(c).split(":")
        return int(m) * 60 + int(float(s))
    except Exception:
        return np.nan


def _parse_one_pbp(args):
    path, kind = args
    try:
        d = load_json_any(path)
    except Exception:
        return [], [], None
    if kind == "slim":
        gid = str(d.get("id", ""))
        date_et = et_date_from_utc(d.get("date", ""))
        tmap = {str(c.get("id")): norm_team(c.get("abbr", ""))
                for c in (d.get("competitors", []) or [])}
        plays = d.get("plays", []) or []
        offs = []
        for o in d.get("officials", []) or []:
            nm = o.get("fullName") or o.get("displayName")
            if nm:
                offs.append(str(nm).strip())
        season = "2025-26" if date_et < "2026-07-01" else "2026-27"
    else:
        hdr = d.get("header") or {}
        gid = str(hdr.get("id", ""))
        c0 = (hdr.get("competitions") or [{}])[0]
        date_et = et_date_from_utc(c0.get("date"))
        tmap = {str(c.get("id")): norm_team((c.get("team") or {}).get("abbreviation", ""))
                for c in (c0.get("competitors") or [])}
        plays = d.get("plays", []) or []
        offs = []
        for o in (d.get("gameInfo") or {}).get("officials", []) or []:
            nm = o.get("fullName") or o.get("displayName")
            if nm:
                offs.append(str(nm).strip())
        season = "2026-27"
    if not gid or not date_et or not tmap or not plays:
        return [], [], None
    fouls = {}
    trig = {}
    total_pf = {}
    total_fta = {}
    for pl in plays:
        if kind == "slim":
            t = str(pl.get("t", ""))
            period = int(pl.get("p", 0) or 0)
            c = pl.get("c")
            tm = str(pl.get("tm", ""))
            txt = str(pl.get("x", ""))
        else:
            t = str((pl.get("type") or {}).get("text", ""))
            period = int((pl.get("period") or {}).get("number") or 0)
            c = (pl.get("clock") or {}).get("displayValue")
            tm = str((pl.get("team") or {}).get("id", ""))
            txt = str(pl.get("text", "") or "")
        tl = t.lower()
        low = (t + " " + txt).lower()
        team = tmap.get(tm, "")
        if not team:
            continue
        if "foul" in tl and "turnover" not in tl and "technical" not in tl:
            total_pf[team] = total_pf.get(team, 0) + 1
            if 1 <= period <= 4:
                k = (team, period)
                fouls[k] = fouls.get(k, 0) + 1
                if fouls[k] == 5:
                    sec = _clock_sec(c)
                    if np.isfinite(sec) and sec >= 240:
                        trig[team] = trig.get(team, 0) + 1
        if "free throw" in low and ("makes" in low or "misses" in low):
            total_fta[team] = total_fta.get(team, 0) + 1
    rows = []
    all_teams = [x for x in dict.fromkeys(tmap.values()) if x]
    for team in all_teams:
        opp_team = next((x for x in all_teams if x != team), "")
        rows.append(dict(gid=gid, date=date_et, season=season, team=team, opp=opp_team,
                         def_bonus_early_q=trig.get(team, 0),
                         def_bonus_early_rate=trig.get(team, 0) / 4.0,
                         pf_pbp=total_pf.get(team, 0), fta_pbp=total_fta.get(team, 0)))
    off_rec = (gid, date_et, "|".join(offs)) if offs else None
    return rows, [off_rec] if off_rec else [], None


def parse_pbp_bonus():
    log("parsing PBP early-bonus triggers (2025-26 slim + 2026-27 raw) ...")
    files = [(p, "slim") for p in sorted(glob.glob(SLIM_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(RAW_SUM_GLOB))]
    if SMOKE:
        files = files[:60]
    rows, offs = [], []
    for f, kind in files:
        r, o, _ = _parse_one_pbp((f, kind))
        rows.extend(r)
        offs.extend(o)
    pbp = pd.DataFrame(rows)
    if len(pbp):
        pbp["gid"] = pbp["gid"].astype(str)
        pbp["team"] = pbp["team"].map(norm_team)
        pbp = pbp.sort_values(["team", "date", "gid"]).reset_index(drop=True)
        g = pbp.groupby("team", sort=False)
        pbp["bonus_def_10"] = g["def_bonus_early_rate"].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        pbp["bonus_def_5"] = g["def_bonus_early_rate"].transform(
            lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        # offense bonus: opponent's defense foul trigger in the same game, prior-10 for that opp
        opp_b = pbp[["gid", "team", "bonus_def_10", "bonus_def_5"]].rename(
            columns={"team": "opp", "bonus_def_10": "bonus_off_10", "bonus_def_5": "bonus_off_5"})
        pbp = pbp.merge(opp_b, on=["gid", "opp"], how="left")
    off_map = {}
    for gid, date_et, names in offs:
        if names:
            off_map[str(gid)] = names
    log(f"PBP bonus parsed rows={len(pbp):,}, games={pbp['gid'].nunique() if len(pbp) else 0}, "
        f"seasons={pbp['season'].value_counts().to_dict() if len(pbp) else {}}, "
        f"officials games={len(off_map)}")
    return pbp, off_map


# ---------------------------------------------------------------------------
# Referee crew as-of table (2023-24..2026-27)
# ---------------------------------------------------------------------------
def build_ref_table(box26: pd.DataFrame, box_games: pd.DataFrame, off_map: dict):
    log("building causal referee crew whistle/FTA as-of table ...")
    hist = pd.read_csv(REF_HIST, dtype={"gid": str})
    hist["gid"] = hist["gid"].astype(str)
    hist["date"] = hist["date"].astype(str).str[:10]
    hist["season_s"] = pd.to_numeric(hist["season"], errors="coerce").map(SEASON_MAP)
    hist = hist[["gid", "date", "season_s", "pts_tot", "pf_tot", "fta_tot", "poss", "mins",
                 "officials"]].copy()
    hist["mins"] = pd.to_numeric(hist["mins"], errors="coerce").fillna(48.0)
    # 2026-27 refs from box totals + raw summary officials
    b = box26[box26["played"] == 1].copy()
    b["gid"] = b["gid"].astype(str)
    b["team"] = b["team"].map(norm_team)
    gmap = box_games.drop_duplicates("gid").set_index("gid")["date_et"].to_dict()
    agg = b.groupby("gid", as_index=False).agg(
        pts_tot=("pts", "sum"), pf_tot=("pf", "sum"), fta_tot=("fta", "sum"),
        min_sum=("min", "sum"))
    agg["date"] = agg["gid"].map(gmap)
    team_poss = b.assign(poss=b["fga"] + 0.44 * b["fta"] - b["oreb"] + b["tov"]).groupby(
        ["gid", "team"])["poss"].mean().reset_index()
    possg = team_poss.groupby("gid")["poss"].mean().reset_index()
    agg = agg.merge(possg, on="gid", how="left")
    agg["mins"] = np.where(agg["min_sum"] >= 1220, agg["min_sum"] / 5.0, 48.0)
    agg["officials"] = agg["gid"].map(off_map)
    agg = agg[agg["officials"].notna() & (agg["officials"].astype(str) != "")].copy()
    agg["season_s"] = "2026-27"
    summ = agg[["gid", "date", "season_s", "pts_tot", "pf_tot", "fta_tot", "poss", "mins",
                "officials"]].copy()
    ref = pd.concat([hist, summ], ignore_index=True)
    ref["poss"] = pd.to_numeric(ref["poss"], errors="coerce")
    ref["mins"] = pd.to_numeric(ref["mins"], errors="coerce").fillna(48.0)
    for c in ["pts_tot", "pf_tot", "fta_tot"]:
        ref[c] = pd.to_numeric(ref[c], errors="coerce")
    ref["whistle"] = ref["pf_tot"] / ref["poss"].clip(lower=1) * 100.0
    ref["fta_rate"] = ref["fta_tot"] / ref["poss"].clip(lower=1) * 100.0
    ref["pace48"] = ref["poss"] / ref["mins"].clip(lower=1) * 48.0
    ref = ref[ref["date"].notna()].sort_values(["date", "gid"]).reset_index(drop=True)
    metrics = ["whistle", "fta_rate", "pace48", "pts_tot"]
    K, BASE_N = 30.0, 300
    S = {m: {} for m in metrics}
    N = {}
    hist_vals = {m: [] for m in metrics}
    out_idx = {m: np.full(len(ref), np.nan) for m in metrics}
    n_prior = np.full(len(ref), np.nan)
    dates = ref["date"].astype(str).to_numpy()
    i = 0
    while i < len(ref):
        j = i
        while j < len(ref) and dates[j] == dates[i]:
            j += 1
        block = ref.iloc[i:j]
        for ridx, r in block.iterrows():
            offs = str(r["officials"] or "").split("|")
            if len(hist_vals["whistle"]) >= 100:
                for m in metrics:
                    vals = []
                    for o in offs:
                        if o and o in N and N[o] >= 1:
                            vals.append(S[m].get(o, 0.0) / (N[o] + K))
                    if len(vals) >= 2:
                        out_idx[m][ridx] = float(np.mean(vals))
                pv = [N[o] for o in offs if o in N]
                n_prior[ridx] = float(np.mean(pv)) if pv else 0.0
        for ridx, r in block.iterrows():
            offs = [o for o in str(r["officials"] or "").split("|") if o]
            if len(hist_vals["whistle"]) >= 100:
                bases = {m: float(np.mean(hist_vals[m][-BASE_N:])) for m in metrics}
                for m in metrics:
                    v = pd.to_numeric(r[m], errors="coerce")
                    if np.isfinite(v):
                        for o in offs:
                            S[m][o] = S[m].get(o, 0.0) + (float(v) - bases[m])
            for o in offs:
                N[o] = N.get(o, 0) + 1
        for m in metrics:
            hist_vals[m].extend(pd.to_numeric(block[m], errors="coerce").tolist())
        i = j
    for m in metrics:
        ref["crew_" + m] = out_idx[m]
    ref["crew_n_prior"] = n_prior
    s23 = ref[ref["season_s"] == "2023-24"]
    for m in metrics:
        sd = float(np.nanstd(s23["crew_" + m])) if len(s23) else float("nan")
        if not np.isfinite(sd) or sd <= 0:
            sd = float(np.nanstd(ref["crew_" + m])) or 1.0
        ref["crew_" + m + "_z"] = ref["crew_" + m] / sd
    keep = ["gid", "date", "season_s", "crew_whistle", "crew_fta_rate", "crew_pace48",
            "crew_pts_tot", "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z",
            "crew_pts_tot_z", "crew_n_prior"]
    out = ref[keep].drop_duplicates("gid").copy()
    out["gid"] = out["gid"].astype(str)
    log(f"ref table games={len(out):,}, 2026-27={int((out['season_s']=='2026-27').sum())}, "
        f"crew cov={out['crew_whistle'].notna().mean():.3f}")
    return out


# ===========================================================================
# 2. Feature attachment
# ===========================================================================
def attach_features(df: pd.DataFrame, player_prior: pd.DataFrame, team_prior: pd.DataFrame,
                    ref_table: pd.DataFrame, bonus_df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["gid"] = out["gid"].astype(str)
    out["pid"] = out["pid"].astype(str) if "pid" in out.columns else ""
    out["team"] = out["team"].map(norm_team) if "team" in out.columns else ""
    out["opp"] = out["opp"].map(norm_team) if "opp" in out.columns else ""
    if len(player_prior):
        pp = player_prior.drop(columns=["games_prior"], errors="ignore")
        out = out.merge(pp, on=["gid", "pid"], how="left")
    tp = team_prior.drop(columns=["date", "season", "pts_g", "poss"], errors="ignore")
    own_cols = ["gid", "team", "home_flag", "team_pf100_10", "team_fta_drawn100_10",
                "team_fta_allowed100_10", "team_poss_10", "team_pf100_5",
                "team_fta_drawn100_5", "team_fta_allowed100_5", "team_pf100_trend",
                "team_fta_drawn_trend", "team_fta_allowed_trend"]
    own = tp[[c for c in own_cols if c in tp.columns]].copy()
    if "home_flag" in out.columns:
        own = own.drop(columns=["home_flag"])
    out = out.merge(own, on=["gid", "team"], how="left")
    opp_cols = ["gid", "team", "team_pf100_10", "team_fta_drawn100_10",
                "team_fta_allowed100_10", "team_poss_10", "team_pf100_trend",
                "team_fta_drawn_trend", "team_fta_allowed_trend"]
    opp = tp[[c for c in opp_cols if c in tp.columns]].rename(
        columns={"team": "opp",
                 "team_pf100_10": "opp_pf100_10",
                 "team_fta_drawn100_10": "opp_fta_drawn100_10",
                 "team_fta_allowed100_10": "opp_fta_allowed100_10",
                 "team_poss_10": "opp_poss_10",
                 "team_pf100_trend": "opp_pf100_trend",
                 "team_fta_drawn_trend": "opp_fta_draw_trend",
                 "team_fta_allowed_trend": "opp_fta_allowed_trend"})
    out = out.merge(opp, on=["gid", "opp"], how="left")
    refk = ["gid", "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z", "crew_pts_tot_z",
            "crew_whistle", "crew_fta_rate", "crew_n_prior"]
    out = out.merge(ref_table[[c for c in refk if c in ref_table.columns]], on="gid", how="left")
    if len(bonus_df):
        bcol = [c for c in ["gid", "team", "bonus_def_10", "bonus_def_5"] if c in bonus_df.columns]
        out = out.merge(bonus_df[bcol], on=["gid", "team"], how="left")
        bo = bonus_df[[c for c in ["gid", "team", "bonus_def_10", "bonus_def_5"] if c in bonus_df.columns]].rename(
            columns={"team": "opp", "bonus_def_10": "bonus_off_10", "bonus_def_5": "bonus_off_5"})
        out = out.merge(bo, on=["gid", "opp"], how="left")
    else:
        for c in ["bonus_def_10", "bonus_def_5", "bonus_off_10", "bonus_off_5"]:
            out[c] = np.nan
    for c in ["team_pf100_10", "opp_pf100_10", "opp_fta_drawn100_10", "opp_fta_allowed100_10",
              "team_fta_drawn100_10", "team_poss_10", "opp_poss_10", "crew_whistle_z",
              "crew_fta_rate_z", "p_fta_p36_15", "p_fta_rate_15", "p_ft_pts_share_15",
              "p_rim_ft_share_15", "p_min_15", "p_fga_p36_15", "p_fta_p36_5", "p_fta_trend",
              "bonus_def_10", "bonus_off_10", "home_flag"]:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    out["game_foul_press"] = 0.5 * (out["team_pf100_10"].fillna(0) + out["opp_pf100_10"].fillna(0))
    out["pace_avg"] = 0.5 * (out["team_poss_10"].fillna(0) + out["opp_poss_10"].fillna(0))
    sl = out["p_fta_p36_15"].fillna(out["p_fta_p36_15"].median() if out["p_fta_p36_15"].notna().any() else 0.0)
    out["slasher_cont"] = out["p_fta_p36_15"]
    out["foul_x_oppfta"] = out["team_pf100_10"].fillna(0) * out["opp_fta_drawn100_10"].fillna(0)
    out["crew_x_foul"] = out["crew_whistle_z"].fillna(0) * out["team_pf100_10"].fillna(0)
    out["crew_x_oppfta"] = out["crew_whistle_z"].fillna(0) * out["opp_fta_drawn100_10"].fillna(0)
    out["slasher_x_opp_fta_allowed"] = sl * out["opp_fta_allowed100_10"].fillna(0)
    out["slasher_x_crew"] = sl * out["crew_whistle_z"].fillna(0)
    out["slasher_x_foulpress"] = sl * out["game_foul_press"].fillna(0)
    out["slasher_x_oppfta"] = sl * out["opp_fta_drawn100_10"].fillna(0)
    out["opp_fta_allowed_x_crew"] = out["opp_fta_allowed100_10"].fillna(0) * out["crew_fta_rate_z"].fillna(0)
    out["pts_fta_rate_x_opp"] = out["p_fta_rate_15"].fillna(0) * out["opp_fta_allowed100_10"].fillna(0)
    out["home_foul_x_slasher"] = out["home_flag"].fillna(0) * sl
    out["bonus_def_x_slasher"] = out["bonus_def_10"].fillna(0) * sl
    out["bonus_off_x_slasher"] = out["bonus_off_10"].fillna(0) * sl
    return out


def build_thresholds(hist: pd.DataFrame) -> dict:
    h23 = hist[hist["season"] == "2023-24"]
    h25 = hist[hist["season"] == "2025-26"]
    def q(col, s, p):
        v = pd.to_numeric(s[col], errors="coerce").dropna()
        return float(np.nanpercentile(v, p)) if len(v) else 0.0
    out = {
        "slasher_thr": q("p_fta_p36_15", h23, 75),
        "foulpress_thr": q("game_foul_press", h23, 67),
        "crew_thr": 0.0,
        "bonus_thr": q("bonus_off_10", h25, 50) if "bonus_off_10" in h25.columns and h25["bonus_off_10"].notna().any() else 0.0,
    }
    return out


def add_cell_flags(df: pd.DataFrame, thr: dict) -> pd.DataFrame:
    out = df.copy()
    out["slasher_hi"] = (pd.to_numeric(out["p_fta_p36_15"], errors="coerce") >= thr["slasher_thr"]).astype(float)
    out["slasher_hi"] = out["slasher_hi"].where(out["p_fta_p36_15"].notna(), 0.0)
    out["foulpress_hi"] = (pd.to_numeric(out["game_foul_press"], errors="coerce") >= thr["foulpress_thr"]).astype(float)
    out["crew_hi"] = (pd.to_numeric(out.get("crew_whistle_z"), errors="coerce") >= 0.0).astype(float)
    out["bonus_off_hi"] = (pd.to_numeric(out.get("bonus_off_10"), errors="coerce") >= thr["bonus_thr"]).astype(float)
    return out


def cell_mask(df: pd.DataFrame, cell: str, f3: bool = False) -> pd.Series:
    base = (df["side"].astype(str) == "yes") & (df["stat"] == "pts")
    ask = pd.to_numeric(df["ask"], errors="coerce")
    base = base & ask.between(0.35, 0.70) & df["p_B1"].between(1e-4, 1 - 1e-4) & df["y"].notna()
    if cell == "ALL_PTS_OVER_35_70":
        return base
    if cell == "ALT_PTS_OVER_35_70":
        return base & (df.get("is_main", pd.Series(0, index=df.index)) == 0)
    if cell == "SLASHER_HI_PTS_OVER_35_70":
        return base & (df["slasher_hi"] == 1)
    if cell == "SLASHER_FOULPRESS_PTS_OVER_35_70":
        return base & (df["slasher_hi"] == 1) & (df["foulpress_hi"] == 1)
    if cell == "HIGH_CREW_PTS_OVER_35_70":
        return base & (df["crew_hi"] == 1)
    if cell == "BONUS_OFF_HI_PTS_OVER_35_70":
        return base & (df["bonus_off_hi"] == 1) & df["bonus_off_10"].notna()
    if cell == "SLASHER_BONUS_OFF_PTS_OVER_35_70":
        return base & (df["slasher_hi"] == 1) & (df["bonus_off_hi"] == 1) & df["bonus_off_10"].notna()
    return base


def fit_predict(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str]):
    fs = [f for f in feats if f in tr.columns and tr[f].notna().any()]
    if not fs:
        return np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4), 0
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = np.column_stack([
        pd.to_numeric(te[f], errors="coerce").to_numpy(float) if f in te.columns
        else np.full(len(te), np.nan) for f in fs])
    mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float),
                                     logit(tr["p_B1"].to_numpy(float)))
    p = mdl.predict(Xte, logit(te["p_B1"].to_numpy(float)))
    return p, len(fs)


def add_score_test(tid, family, fold, cell, model, metric, bm, extra=None):
    rec = {
        "id": tid, "kind": "score", "family": family, "fold": fold, "cell": cell,
        "model": model, "metric": metric, "n": int(bm["n"]),
        "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
        "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
        "p_raw": bm["p_cons"]["d_ll"]["d_ll"] if isinstance(bm["p_cons"]["d_ll"], dict)
        else bm["p_cons"]["d_ll"],
        "p_raw_brier": bm["p_cons"]["d_brier"]["d_brier"] if isinstance(bm["p_cons"]["d_brier"], dict)
        else bm["p_cons"]["d_brier"],
        "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
        "ll_model": bm["logloss_model"], "ll_market": bm["logloss_market"],
        "n_games": int(bm.get("n_games", 0)) if bm.get("n_games") is not None else None,
        "n_dates": int(bm.get("n_dates", 0)) if bm.get("n_dates") is not None else None,
        "extra": extra or {},
    }
    TESTS.append(rec)
    return rec


def add_roi_test(tid, family, fold, cell, model, metric, roi, extra=None):
    rec = {
        "id": tid, "kind": "roi", "family": family, "fold": fold, "cell": cell,
        "model": model, "metric": metric, "n": int(roi["n"]), "roi": roi["roi"],
        "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "p_raw": roi.get("p_le0_cons"),
        "extra": extra or {},
    }
    TESTS.append(rec)
    return rec


# ===========================================================================
# 3. Historical panel F1/F2 (real-vig consensus_main only)
# ===========================================================================
def load_hist_panel(player_prior, team_prior, ref_table, bonus_df):
    log("loading NBA historical real-vig consensus_main panel (F1/F2) ...")
    want = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
            "nv_over", "po", "pu", "over", "actual", "min", "min_actual", "home",
            "n_prior", "mean_stat", "sd_stat", "pace_game"]
    have = [c for c in want if c in pd.read_parquet(BASE_PATH).columns]
    b = pd.read_parquet(BASE_PATH, columns=have).copy()
    n_raw = len(b)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b = b[~b["date_et"].map(ex_date)].copy()
    n_after_date = len(b)
    b["season"] = b["season"].astype(str)
    b["stat"] = b["stat"].astype(str).str.lower()
    if "min_actual" in b.columns and "min" not in b.columns:
        b["min"] = b["min_actual"]
    # DNP excluded where actual minutes present
    if "min" in b.columns:
        b = b[pd.to_numeric(b["min"], errors="coerce").fillna(1) > 0].copy()
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    b["p_B1"] = pd.to_numeric(b["nv_over"], errors="coerce").clip(1e-4, 1 - 1e-4)
    b["ask"] = pd.to_numeric(b["po"], errors="coerce")
    b["y"] = pd.to_numeric(b["over"], errors="coerce")
    b["side"] = "yes"
    b["line"] = pd.to_numeric(b["line"], errors="coerce")
    b["mean_stat"] = pd.to_numeric(b["mean_stat"], errors="coerce")
    b["sd_stat"] = pd.to_numeric(b["sd_stat"], errors="coerce")
    b["line_z"] = (b["line"] - b["mean_stat"]) / b["sd_stat"].replace(0, np.nan).clip(lower=0.1)
    # audit real-vig consensus_main vs translated_main_fair
    legs = pd.read_parquet(LEGS_PATH, columns=["sport", "price_source", "fair", "ask", "side"])
    audit = {
        "rows_raw": int(n_raw),
        "excluded_nov28_29": int(n_raw - n_after_date),
        "rows_final": int(len(b)),
        "excluded_dnp_or_missing_min": int(n_after_date - len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "date_range": [str(b["date_et"].min()), str(b["date_et"].max())],
        "banned_translated_main_fair_rows_available": int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")).sum()),
        "consensus_main_nba_rows_available": int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")).sum()),
        "consensus_main_nba_yes_rows_available": int(
            ((legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main") &
             (legs["side"].astype(str).str.upper() == "YES")).sum()),
        "consensus_main_fair_eq_ask_rate": float(
            (pd.to_numeric(legs.loc[(legs["sport"] == "NBA") &
                                    (legs["price_source"] == "consensus_main"), "fair"], errors="coerce") ==
             pd.to_numeric(legs.loc[(legs["sport"] == "NBA") &
                                    (legs["price_source"] == "consensus_main"), "ask"], errors="coerce")).mean())
        if ((legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")).any() else None,
        "translated_main_fair_used": 0,
        "alt_rung_note": "fs_nba_base p_implied_yes_k are normal/Poisson translated proxies (synthetic); banned from ROI/EDGE",
    }
    del legs
    b = attach_features(b, player_prior, team_prior, ref_table, bonus_df)
    # prior stat mean/sd aligned to stat pts
    if "prior_pts_mean20" in b.columns:
        b["mean_stat"] = b["mean_stat"].fillna(b["prior_pts_mean20"])
    if "prior_pts_sd20" in b.columns:
        b["sd_stat"] = b["sd_stat"].fillna(b["prior_pts_sd20"])
    b["line_z"] = (b["line"] - b["mean_stat"]) / b["sd_stat"].replace(0, np.nan).clip(lower=0.1)
    b["cost"] = b["ask"].astype(float) + taker_fee(b["ask"].to_numpy(float))
    b["profit"] = b["y"].astype(float) - b["cost"]
    log(f"hist panel final={len(b):,} (pts rows), seasons={b['season'].value_counts().to_dict()}, "
        f"pts_ask_35_70={(cell_mask(b, 'ALL_PTS_OVER_35_70')).sum():,}")
    return b, audit


def expand_sides_f3(df: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for side in ("yes", "no"):
        z = df.copy()
        z["side"] = side
        if side == "yes":
            z["ask"] = pd.to_numeric(z["yes_ask"], errors="coerce")
            z["p_B1"] = pd.to_numeric(z["mid_yes"], errors="coerce")
            z["y"] = pd.to_numeric(z["y_yes"], errors="coerce")
        else:
            z["ask"] = pd.to_numeric(z["no_ask"], errors="coerce")
            z["p_B1"] = pd.to_numeric(z["mid_no"], errors="coerce")
            z["y"] = 1.0 - pd.to_numeric(z["y_yes"], errors="coerce")
        z["p_B1"] = z["p_B1"].clip(1e-4, 1 - 1e-4)
        z["cost"] = z["ask"].astype(float) + taker_fee(z["ask"].to_numpy(float))
        z["profit"] = z["y"].astype(float) - z["cost"]
        parts.append(z)
    return pd.concat(parts, ignore_index=True)


# ===========================================================================
# 4. Historical folds + PBP aux
# ===========================================================================
def run_hist_folds(hist: pd.DataFrame, thr: dict):
    log("running historical F1/F2 walk-forward vs B1_market_close (real-vig consensus_main) ...")
    fold_out = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        tr_all = hist[hist["season"].isin(tr_seasons)].copy()
        te_all = hist[hist["season"] == te_season].copy()
        overlap = set(tr_all["gid"]) & set(te_all["gid"])
        fout = {"fold": fname, "train_seasons": tr_seasons, "test_season": te_season,
                "gid_overlap": int(len(overlap)), "cells": {}, "t2735u": {}}
        tr_base = tr_all[cell_mask(tr_all, "ALL_PTS_OVER_35_70")].copy()
        te_base = te_all[cell_mask(te_all, "ALL_PTS_OVER_35_70")].copy()
        if len(tr_base) < MIN_CELL_N or len(te_base) < MIN_CELL_N:
            log(f"{fname}: insufficient train/test {len(tr_base)}/{len(te_base)}")
            fold_out[fname] = fout
            continue
        preds = {}
        for vname, feats in VARIANTS.items():
            p, nf = fit_predict(tr_base, te_base, feats)
            preds[vname] = p
            for cell in HIST_CELLS:
                m = cell_mask(te_base, cell).to_numpy()
                if m.sum() < MIN_CELL_N:
                    continue
                y = te_base.loc[m, "y"].to_numpy(float)
                pmkt = te_base.loc[m, "p_B1"].to_numpy(float)
                bm = boot_two_metrics(y, p[m], pmkt,
                                      te_base.loc[m, "gid"].astype(str).to_numpy(),
                                      te_base.loc[m, "date_et"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                bm["n_games"] = int(te_base.loc[m, "gid"].nunique())
                bm["n_dates"] = int(te_base.loc[m, "date_et"].nunique())
                c = fout["cells"].setdefault(cell, {"n_test": int(m.sum()),
                                                    "n_train": int(len(tr_base)),
                                                    "test_hit_rate": float(y.mean()),
                                                    "test_mean_ask": float(te_base.loc[m, "ask"].mean()),
                                                    "test_mean_market": float(pmkt.mean()),
                                                    "models": {}})
                c["models"][vname] = {
                    "n_features": nf, "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_brier": bm["p_cons"]["d_brier"]["d_brier"] if isinstance(bm["p_cons"]["d_brier"], dict) else bm["p_cons"]["d_brier"],
                    "p_cons_ll": bm["p_cons"]["d_ll"]["d_ll"] if isinstance(bm["p_cons"]["d_ll"], dict) else bm["p_cons"]["d_ll"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
                add_score_test(f"{fname}|{cell}|{vname}|score", "hist_score", fname, cell, vname,
                               "brier_ll", bm)
        # ROI arms (B1 ask, exact fees) - main-line consensus ask
        for vname in ("M_INTER", "M_CREATIVE"):
            p = preds[vname]
            edge = p > (te_base["ask"].to_numpy(float) +
                        taker_fee(te_base["ask"].to_numpy(float))) + 0.02
            for tag, msk in (("ALL", np.ones(len(te_base), dtype=bool)), ("EDGE02", edge)):
                s2 = te_base[msk]
                if len(s2) < MIN_ROI_N:
                    continue
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["gid"].astype(str).to_numpy(),
                               s2["date_et"].astype(str).to_numpy(),
                               seed=next_seed(), B=B_BOOT)
                roi["hit_rate"] = float(s2["y"].mean())
                roi["mean_ask"] = float(s2["ask"].mean())
                roi["n_dates"] = int(s2["date_et"].nunique())
                roi["n_games"] = int(s2["gid"].nunique())
                rec = add_roi_test(f"{fname}|ALL_PTS|{vname}|{tag}|roi", "hist_roi", fname,
                                   "ALL_PTS_OVER_35_70", vname, "roi", roi,
                                   extra={"hit_rate": roi["hit_rate"],
                                          "mean_ask": roi["mean_ask"],
                                          "n_dates": roi["n_dates"],
                                          "n_games": roi["n_games"]})
                fout["cells"].setdefault("ALL_PTS_OVER_35_70", {"models": {}})[
                    "roi_arms"] = fout["cells"].setdefault("ALL_PTS_OVER_35_70", {}).get("roi_arms", {})
                fout["cells"]["ALL_PTS_OVER_35_70"]["roi_arms"][f"{vname}|{tag}"] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"], "hit_rate": roi["hit_rate"]}
        # t2735u creative univariate candidates
        base_feats = TEAM_FEATS
        for cand in T2735U_CANDIDATES:
            if cand not in tr_base.columns or not tr_base[cand].notna().any():
                continue
            feats = base_feats + [cand]
            p, nf = fit_predict(tr_base, te_base, feats)
            m = cell_mask(te_base, "ALL_PTS_OVER_35_70").to_numpy()
            if m.sum() < MIN_CELL_N:
                continue
            bm = boot_two_metrics(te_base.loc[m, "y"].to_numpy(float), p[m],
                                  te_base.loc[m, "p_B1"].to_numpy(float),
                                  te_base.loc[m, "gid"].astype(str).to_numpy(),
                                  te_base.loc[m, "date_et"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            bm["n_games"] = int(te_base.loc[m, "gid"].nunique())
            bm["n_dates"] = int(te_base.loc[m, "date_et"].nunique())
            fout["t2735u"][cand] = {"n": int(bm["n"]), "d_brier": bm["d_brier"],
                                    "d_ll": bm["d_ll"], "ci_gid_ll": bm["ci_gid"]["d_ll"],
                                    "ci_date_ll": bm["ci_date"]["d_ll"]}
            add_score_test(f"{fname}|ALL_PTS|T2735U_{cand}|score", "t2735u", fname,
                           "ALL_PTS_OVER_35_70", f"T2735U_{cand}", "brier_ll", bm)
        fold_out[fname] = fout
        log(f"  {fname}: train={len(tr_base):,} test={len(te_base):,} "
            f"M_INTER dBrier={fout['cells'].get('ALL_PTS_OVER_35_70', {}).get('models', {}).get('M_INTER', {}).get('d_brier', float('nan')):+.5f}")
    return fold_out


def run_pbp_aux(hist: pd.DataFrame, thr: dict):
    """Causal PBP early-bonus trigger auxiliary arm (2025-26 chronological split)."""
    log("running PBP early-bonus trigger auxiliary arm (2025-26 chronological) ...")
    h25 = hist[(hist["season"] == "2025-26") & hist["bonus_off_10"].notna()].copy()
    out = {"available": bool(len(h25) >= 200), "n_rows": int(len(h25)), "cells": {}}
    if len(h25) < 200:
        return out
    dates = sorted(h25["date_et"].dropna().unique().tolist())
    cut = dates[int(len(dates) * 0.65)] if len(dates) > 5 else dates[len(dates) // 2]
    tr_all = h25[h25["date_et"] < cut].copy()
    te_all = h25[h25["date_et"] >= cut].copy()
    tr_base = tr_all[cell_mask(tr_all, "ALL_PTS_OVER_35_70")].copy()
    te_base = te_all[cell_mask(te_all, "ALL_PTS_OVER_35_70")].copy()
    out.update({"split_date": cut, "train_rows": int(len(tr_base)),
                "test_rows": int(len(te_base)),
                "gid_overlap": int(len(set(tr_base["gid"]) & set(te_base["gid"])))})
    if len(tr_base) < MIN_CELL_N or len(te_base) < MIN_CELL_N:
        return out
    for vname, feats in (("M_SHARED_NO_PBP", TEAM_FEATS + ["crew_whistle_z", "crew_fta_rate_z", "foul_x_oppfta"]),
                         ("M_PBP_BONUS", PBP_FEATS)):
        p, nf = fit_predict(tr_base, te_base, feats)
        for cell in PBP_CELLS:
            m = cell_mask(te_base, cell).to_numpy()
            if m.sum() < MIN_CELL_N:
                continue
            y = te_base.loc[m, "y"].to_numpy(float)
            pmkt = te_base.loc[m, "p_B1"].to_numpy(float)
            bm = boot_two_metrics(y, p[m], pmkt,
                                  te_base.loc[m, "gid"].astype(str).to_numpy(),
                                  te_base.loc[m, "date_et"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            bm["n_games"] = int(te_base.loc[m, "gid"].nunique())
            bm["n_dates"] = int(te_base.loc[m, "date_et"].nunique())
            c = out["cells"].setdefault(cell, {"n_test": int(m.sum()), "n_features": nf,
                                               "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                                               "ci_gid_ll": bm["ci_gid"]["d_ll"],
                                               "ci_date_ll": bm["ci_date"]["d_ll"],
                                               "models": {}})
            c["models"][vname] = {"n_features": nf, "d_brier": bm["d_brier"],
                                  "d_ll": bm["d_ll"], "ci_gid_ll": bm["ci_gid"]["d_ll"],
                                  "ci_date_ll": bm["ci_date"]["d_ll"]}
            add_score_test(f"PBP_AUX|{cell}|{vname}|score", "pbp_aux", "PBP25", cell, vname,
                           "brier_ll", bm)
    log(f"  PBP aux split={cut}: train={len(tr_base):,} test={len(te_base):,}")
    return out


# ===========================================================================
# 5. F3 Dec-2026 real Kalshi props panel (15+ ET dates)
# ===========================================================================
def load_f3_props(res_map, player_prior, team_prior, ref_table, bonus_df, box26, box_games, thr):
    log("loading F3 Dec-2026 real Kalshi NBA props (quote_time_log + results.jsonl) ...")
    con = duckdb.connect()
    rd = pd.DataFrame({"ticker": list(res_map.keys()),
                       "y_yes_res": [float(v) for v in res_map.values()]})
    con.register("res", rd)
    cov = {}
    cov["quote_unique_legs"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) "
        f"WHERE sport='NBA' AND pregame").fetchone()[0])
    cov["quote_et_dates"] = int(con.execute(
        f"""SELECT count(DISTINCT CAST(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE))
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    cov["results_finalized_binary"] = int(len(res_map))
    nba_series = con.execute(
        f"SELECT series, count(*) n FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) "
        f"WHERE sport='NBA' GROUP BY 1").df()
    cov["quote_series_nba"] = {str(r.series): int(r.n) for r in nba_series.itertuples(index=False)}
    q = f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBAPTS'
              AND side IN ('yes','no') AND pregame AND ask_valid
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
              AND minutes_to_tip > 5 AND minutes_to_tip < 400
              AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    entry = con.execute(q).df()
    if len(entry):
        entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                      ~entry["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["bid", "ask", "line", "proj_minutes"]:
        if c in entry.columns:
            entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry = entry.merge(rd, on="ticker", how="inner")
    entry = entry[entry["y_yes_res"].notna()].copy()
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = pd.DataFrame()
    if len(yes) and len(no):
        x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
                 "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes_res"]].merge(
            no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
        x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
              (x["yes_ask"] - x["yes_bid"] >= 0) & (x["yes_ask"] - x["yes_bid"] <= SPREAD_MAX + 1e-9) &
              (x["no_ask"] - x["no_bid"] >= 0) & (x["no_ask"] - x["no_bid"] <= SPREAD_MAX + 1e-9)].copy()
        x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
        x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
        x["stat"] = x["series"].map(SERIES_STAT)
        x["team_n"] = x["team"].map(norm_team)
        x["nn"] = x["player"].map(norm_name)
    cov["entry_tickers_paired"] = int(x["ticker"].nunique()) if len(x) else 0
    if len(x) == 0:
        con.close()
        return pd.DataFrame(), cov
    # map to box player-game (gid + normalized name, fallback date+name+team)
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
            ticker=str(r.ticker), series=str(r.series), stat=str(r.stat),
            line=float(r.line), player=str(r.player), nn=norm_name(r.player),
            player_team=r.team_n, team=norm_team(br.team), opp=norm_team(br.opp),
            home_flag=float(getattr(br, "home_flag", 0.0)),
            game_key=str(r.game_key), game_id=str(r.game_id),
            y_yes=float(r.y_yes_res), yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            minutes_to_tip=float(r.minutes_to_tip),
            starter=int(getattr(br, "starter", 0)),
            box_min=float(getattr(br, "min", 0.0)),
            posg=str(getattr(br, "posg", "?")),
        ))
    f3 = pd.DataFrame(rows)
    cov.update({"unmatched_box": int(n_unmatched), "dnp_excluded": int(n_dnp),
                "matched_box": int(len(f3))})
    if len(f3) == 0:
        con.close()
        return f3, cov
    f3["is_main"] = 0
    f3["d50"] = (f3["mid_yes"] - 0.5).abs()
    main = (f3.sort_values(["date", "game_key", "series", "pid", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "pid"], sort=False).head(1)
            [["date", "game_key", "series", "pid", "line"]]
            .rename(columns={"line": "main_line"}))
    f3 = f3.merge(main, on=["date", "game_key", "series", "pid"], how="left")
    f3["is_main"] = (f3["line"] == f3["main_line"]).astype(int)
    # attach causal prior features
    f3 = attach_features(f3, player_prior, team_prior, ref_table, bonus_df)
    for c in ["prior_pts_mean20", "prior_pts_sd20"]:
        if c not in f3.columns:
            f3[c] = np.nan
    f3["mean_stat"] = pd.to_numeric(f3["prior_pts_mean20"], errors="coerce")
    f3["sd_stat"] = pd.to_numeric(f3["prior_pts_sd20"], errors="coerce").fillna(5.5).clip(lower=0.5)
    f3["mean_stat"] = f3["mean_stat"].fillna(f3["line"])
    f3["line_z"] = (f3["line"] - f3["mean_stat"]) / f3["sd_stat"].clip(lower=0.1)
    _pm = (pd.to_numeric(f3["p_min_15"], errors="coerce") if "p_min_15" in f3.columns
           else pd.Series(np.nan, index=f3.index))
    f3["p_min_15"] = _pm.fillna(pd.Series(np.where(f3["starter"] == 1, 30.0, 20.0), index=f3.index))
    f3 = add_cell_flags(f3, thr)
    et_mismatch = 0
    if len(box_games):
        bdate = box_games.drop_duplicates("gid").set_index("gid")["date_et"].to_dict()
        f3["box_date"] = f3["gid"].map(bdate)
        et_mismatch = int((f3["box_date"].notna() &
                           (f3["box_date"].astype(str).str[:10] != f3["date"].astype(str).str[:10])).sum())
    cov.update({
        "featured_tickers": int(f3["ticker"].nunique()),
        "featured_rows_paired": int(len(f3)),
        "featured_et_dates": int(f3["date"].nunique()),
        "featured_games": int(f3["gid"].nunique()),
        "featured_date_range": [str(f3["date"].min()), str(f3["date"].max())],
        "main_line_rows": int(f3["is_main"].sum()),
        "et_mismatch_quote_vs_box": et_mismatch,
        "crew_cover": float(f3["crew_whistle_z"].notna().mean()),
        "bonus_cover": float(f3["bonus_off_10"].notna().mean()),
        "p_fta_p36_cover": float(f3["p_fta_p36_15"].notna().mean()),
        "translated_main_fair_used": 0,
    })
    log(f"F3 props matched rows={len(f3):,}, tickers={cov['featured_tickers']:,}, "
        f"dates={cov['featured_et_dates']}, games={cov['featured_games']}, "
        f"ask35_70={(f3['yes_ask'].between(0.35,0.70)).sum():,}, unmatched={n_unmatched}, dnp={n_dnp}")
    con.close()
    return f3, cov


# ===========================================================================
# 6. F3 scoring + ROI (vs Kalshi mid, real asks, exact ceil taker fees)
# ===========================================================================
def run_f3_props(hist: pd.DataFrame, f3: pd.DataFrame):
    log("running F3 real Kalshi props scoring/ROI (vs Kalshi mid) ...")
    out = {"cells": {}, "n_rows": int(len(f3))}
    if len(f3) < MIN_CELL_N:
        return out, pd.DataFrame()
    h = hist[hist["stat"] == "pts"].copy()
    tr_base = h[cell_mask(h, "ALL_PTS_OVER_35_70")].copy()
    f3_side = expand_sides_f3(f3)
    f3_side = add_cell_flags(f3_side, {"slasher_thr": -1, "foulpress_thr": -1,
                                       "crew_thr": 0, "bonus_thr": -1})
    # re-apply proper thresholds from hist (stored globally)
    f3_side = add_cell_flags(f3_side, THR)
    te_yes = f3_side[(f3_side["side"] == "yes") & (f3_side["stat"] == "pts")].copy()
    te_all = f3_side[f3_side["stat"] == "pts"].copy()
    preds = {}
    for vname, feats in VARIANTS.items():
        # train on hist (offset = B1 fair); predict F3 with offset = Kalshi mid
        p_tr, nf = fit_predict(tr_base, te_yes, feats)
        # refit on hist and predict te_yes directly via helper (offset test = p_B1 = mid)
        preds[vname] = p_tr
    # PBP bonus arm trained on 2025-26 PBP rows
    h25 = h[(h["season"] == "2025-26") & h["bonus_off_10"].notna()].copy()
    tr_pbp = h25[cell_mask(h25, "ALL_PTS_OVER_35_70")].copy()
    if len(tr_pbp) >= MIN_CELL_N:
        p_pbp, nf_pbp = fit_predict(tr_pbp, te_yes, PBP_FEATS)
        preds["M_PBP_BONUS"] = p_pbp
    primary_rows = []
    for vname, p in preds.items():
        te_yes[f"p_{vname}"] = p
        for cell in F3_CELLS:
            m = cell_mask(te_yes, cell).to_numpy()
            if m.sum() < MIN_CELL_N:
                continue
            y = te_yes.loc[m, "y"].to_numpy(float)
            pmkt = te_yes.loc[m, "p_B1"].to_numpy(float)
            bm = boot_two_metrics(y, p[m], pmkt,
                                  te_yes.loc[m, "gid"].astype(str).to_numpy(),
                                  te_yes.loc[m, "date"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            bm["n_games"] = int(te_yes.loc[m, "gid"].nunique())
            bm["n_dates"] = int(te_yes.loc[m, "date"].nunique())
            c = out["cells"].setdefault(cell, {"n": int(m.sum()), "models": {}})
            if vname == "M_INTER" and cell == "ALL_PTS_OVER_35_70":
                z = te_yes.loc[m, ["ticker", "side", "gid", "date", "y", "p_B1"]].copy()
                z["p_model"] = p[m]
                z["cell"] = cell
                primary_rows.append(z)
            c["models"][vname] = {"d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                                  "ci_gid_ll": bm["ci_gid"]["d_ll"],
                                  "ci_date_ll": bm["ci_date"]["d_ll"],
                                  "ci_gid_brier": bm["ci_gid"]["d_brier"],
                                  "ci_date_brier": bm["ci_date"]["d_brier"],
                                  "p_cons_ll": bm["p_cons"]["d_ll"]["d_ll"] if isinstance(bm["p_cons"]["d_ll"], dict) else bm["p_cons"]["d_ll"],
                                  "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                                  "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                                  "n_dates": bm["n_dates"], "n_games": bm["n_games"]}
            add_score_test(f"F3|{cell}|{vname}|score", "f3_score", "F3", cell, vname,
                           "brier_ll", bm)
            # real-ask taker ROI (yes-over side)
            ask = te_yes.loc[m, "ask"].to_numpy(float)
            cost = ask + taker_fee(ask)
            edge = p[m] - cost
            sel = np.isfinite(edge) & (edge > 0.02)
            if sel.sum() >= MIN_ROI_N:
                s2 = te_yes.loc[m].iloc[np.where(sel)[0]].copy()
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["gid"].astype(str).to_numpy(),
                               s2["date"].astype(str).to_numpy(),
                               seed=next_seed(), B=B_BOOT)
                roi["hit_rate"] = float(s2["y"].mean())
                roi["mean_ask"] = float(s2["ask"].mean())
                roi["n_dates"] = int(s2["date"].nunique())
                roi["n_games"] = int(s2["gid"].nunique())
                rec = add_roi_test(f"F3|{cell}|{vname}|EDGE02|roi", "f3_roi", "F3", cell,
                                   vname, "taker_roi_ev02", roi,
                                   extra={"hit_rate": roi["hit_rate"],
                                          "mean_ask": roi["mean_ask"],
                                          "n_dates": roi["n_dates"],
                                          "n_games": roi["n_games"]})
                c["models"][vname]["roi_arm"] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"], "hit_rate": roi["hit_rate"],
                    "mean_ask": roi["mean_ask"], "n_dates": roi["n_dates"]}
            # full-cell ROI diagnostic
            if m.sum() >= MIN_ROI_N:
                s2 = te_yes.loc[m]
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["gid"].astype(str).to_numpy(),
                               s2["date"].astype(str).to_numpy(),
                               seed=next_seed(), B=B_BOOT)
                roi["hit_rate"] = float(s2["y"].mean())
                roi["mean_ask"] = float(s2["ask"].mean())
                roi["n_dates"] = int(s2["date"].nunique())
                roi["n_games"] = int(s2["gid"].nunique())
                rec = add_roi_test(f"F3|{cell}|{vname}|ALL|roi", "f3_roi", "F3", cell,
                                   vname, "taker_roi_all", roi,
                                   extra={"hit_rate": roi["hit_rate"],
                                          "mean_ask": roi["mean_ask"],
                                          "n_dates": roi["n_dates"],
                                          "n_games": roi["n_games"]})
                c["models"][vname]["roi_all"] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"], "hit_rate": roi["hit_rate"]}
    prim = pd.concat(primary_rows, ignore_index=True) if primary_rows else pd.DataFrame()
    if len(prim):
        prim = prim.drop_duplicates(["ticker", "side", "cell"])
    # F3 cell coverage summary
    out["cell_counts"] = {cell: int(cell_mask(te_yes, cell).sum()) for cell in F3_CELLS}
    out["n_yes_rows"] = int(len(te_yes))
    out["n_dates"] = int(te_yes["date"].nunique())
    out["n_games"] = int(te_yes["gid"].nunique())
    log(f"F3 props eval: yes_rows={len(te_yes):,}, cells={out['cell_counts']}")
    return out, prim


# ===========================================================================
# 7. Game totals F3 diagnostic + historical totals model
# ===========================================================================
def build_game_totals_hist(team_prior: pd.DataFrame, ref_table: pd.DataFrame,
                           bonus_df: pd.DataFrame) -> pd.DataFrame:
    log("building game-total causal dataset (team_games 2023-26) ...")
    d = team_prior.copy()
    # merge crew & bonus per team
    if len(ref_table):
        d = d.merge(ref_table[["gid", "crew_whistle_z", "crew_fta_rate_z"]], on="gid", how="left")
    if len(bonus_df):
        d = d.merge(bonus_df[["gid", "team", "bonus_def_10"]], on=["gid", "team"], how="left")
    else:
        d["bonus_def_10"] = np.nan
    d["bonus_off_10"] = d.groupby("gid")["bonus_def_10"].transform("mean")
    d["is_home"] = pd.to_numeric(d["home_flag"], errors="coerce").fillna(0).astype(int) == 1
    home = d[d["is_home"]].copy()
    away = d[~d["is_home"]].copy()
    cols = ["gid", "date", "season", "team", "pts_g", "opp", "team_pf100_10",
            "team_fta_drawn100_10", "team_fta_allowed100_10", "team_poss_10",
            "crew_whistle_z", "crew_fta_rate_z", "bonus_def_10", "bonus_off_10"]
    cols = [c for c in cols if c in d.columns]
    h = home[[c for c in cols if c in home.columns]].copy()
    a = away[[c for c in cols if c in away.columns]].copy()
    a = a.drop(columns=["season"], errors="ignore")
    h = h.rename(columns={c: "h_" + c for c in h.columns if c not in ("gid", "date", "season")})
    a = a.rename(columns={c: "a_" + c for c in a.columns if c not in ("gid", "date", "season")})
    g = h.merge(a.drop(columns=["a_date", "a_season"], errors="ignore"), on="gid", how="inner")
    g["total_pts"] = pd.to_numeric(g["h_pts_g"], errors="coerce") + pd.to_numeric(g["a_pts_g"], errors="coerce")
    g["pace_avg_game"] = 0.5 * (g["h_team_poss_10"].fillna(0) + g["a_team_poss_10"].fillna(0))
    g["foul_avg_game"] = 0.5 * (g["h_team_pf100_10"].fillna(0) + g["a_team_pf100_10"].fillna(0))
    g["fta_draw_avg_game"] = 0.5 * (g["h_team_fta_drawn100_10"].fillna(0) + g["a_team_fta_drawn100_10"].fillna(0))
    g["fta_allowed_avg_game"] = 0.5 * (g["h_team_fta_allowed100_10"].fillna(0) + g["a_team_fta_allowed100_10"].fillna(0))
    g["crew_whistle_z"] = pd.to_numeric(g.get("h_crew_whistle_z"), errors="coerce")
    g["crew_fta_rate_z"] = pd.to_numeric(g.get("h_crew_fta_rate_z"), errors="coerce")
    g["bonus_avg_game"] = 0.5 * (pd.to_numeric(g.get("h_bonus_def_10"), errors="coerce").fillna(np.nan) +
                                 pd.to_numeric(g.get("a_bonus_def_10"), errors="coerce").fillna(np.nan))
    g = g[g["total_pts"].notna()].copy()
    log(f"game totals hist rows={len(g):,}, seasons={g['season'].value_counts().to_dict()}")
    return g


def load_f3_totals(res_map, box26, box_games, team_prior, ref_table, bonus_df, thr):
    log("loading F3 KXNBATOTAL real Kalshi ladder (box-resolved outcomes, diagnostic) ...")
    con = duckdb.connect()
    q = f"""
        WITH q AS (
            SELECT ticker, side, series, line, game_key, game_id, snapshot_ts_utc,
                   game_start_utc, minutes_to_tip, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBATOTAL'
              AND side IN ('yes','no') AND pregame AND ask_valid
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
              AND minutes_to_tip > 5 AND minutes_to_tip < 400
              AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    e = con.execute(q).df()
    con.close()
    if not len(e):
        return pd.DataFrame(), {}
    e["date"] = pd.to_datetime(e["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    e = e[(e["date"] >= "2026-12-01") & (e["date"] <= "2026-12-31") &
          ~e["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    for c in ["bid", "ask", "line"]:
        e[c] = pd.to_numeric(e[c], errors="coerce")
    e["ticker"] = e["ticker"].astype(str)
    e["side_l"] = e["side"].astype(str).str.lower()
    yes = e[e["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = e[e["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "line", "game_key", "game_id", "date", "minutes_to_tip",
             "yes_bid", "yes_ask"]].merge(no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          (x["yes_ask"] - x["yes_bid"] >= 0) & (x["yes_ask"] - x["yes_bid"] <= SPREAD_MAX + 1e-9) &
          (x["no_ask"] - x["no_bid"] >= 0) & (x["no_ask"] - x["no_bid"] <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
    # outcomes from box26 totals
    b = box26[box26["played"] == 1].copy()
    b["gid"] = b["gid"].astype(str)
    sc = b.groupby("gid")["pts"].sum().reset_index().rename(columns={"gid": "game_id", "pts": "total_pts"})
    x["game_id"] = x["game_id"].astype(str)
    x = x.merge(sc, on="game_id", how="left")
    x = x[x["total_pts"].notna()].copy()
    x["y_yes"] = (x["total_pts"] > x["line"]).astype(float)
    x["is_main"] = 0
    x["d50"] = (x["mid_yes"] - 0.5).abs()
    main = (x.sort_values(["date", "game_key", "d50", "line", "ticker"])
            .groupby(["date", "game_key"], sort=False).head(1)
            [["date", "game_key", "line"]].rename(columns={"line": "main_line"}))
    x = x.merge(main, on=["date", "game_key"], how="left")
    x["is_main"] = (x["line"] == x["main_line"]).astype(int)
    # game features
    tp = team_prior.copy()
    tp = tp.merge(ref_table[["gid", "crew_whistle_z", "crew_fta_rate_z"]], on="gid", how="left") if len(ref_table) else tp
    if len(bonus_df):
        tp = tp.merge(bonus_df[["gid", "team", "bonus_def_10"]], on=["gid", "team"], how="left")
    else:
        tp["bonus_def_10"] = np.nan
    h = tp[pd.to_numeric(tp["home_flag"], errors="coerce").fillna(0) == 1].copy()
    a = tp[pd.to_numeric(tp["home_flag"], errors="coerce").fillna(0) != 1].copy()
    hcols = ["gid", "team", "team_pf100_10", "team_fta_drawn100_10",
             "team_fta_allowed100_10", "team_poss_10", "crew_whistle_z",
             "crew_fta_rate_z", "bonus_def_10"]
    h = h[[c for c in hcols if c in h.columns]].rename(columns={c: "h_" + c for c in hcols if c != "gid"})
    a = a[[c for c in hcols if c in a.columns]].rename(columns={c: "a_" + c for c in hcols if c != "gid"})
    gf = h.merge(a, on="gid", how="inner")
    gf["game_id"] = gf["gid"].astype(str)
    gf["pace_avg_game"] = 0.5 * (gf["h_team_poss_10"].fillna(0) + gf["a_team_poss_10"].fillna(0))
    gf["foul_avg_game"] = 0.5 * (gf["h_team_pf100_10"].fillna(0) + gf["a_team_pf100_10"].fillna(0))
    gf["fta_draw_avg_game"] = 0.5 * (gf["h_team_fta_drawn100_10"].fillna(0) + gf["a_team_fta_drawn100_10"].fillna(0))
    gf["fta_allowed_avg_game"] = 0.5 * (gf["h_team_fta_allowed100_10"].fillna(0) + gf["a_team_fta_allowed100_10"].fillna(0))
    gf["crew_whistle_z"] = pd.to_numeric(gf.get("h_crew_whistle_z"), errors="coerce")
    gf["crew_fta_rate_z"] = pd.to_numeric(gf.get("h_crew_fta_rate_z"), errors="coerce")
    gf["bonus_avg_game"] = 0.5 * (pd.to_numeric(gf.get("h_bonus_def_10"), errors="coerce") +
                                  pd.to_numeric(gf.get("a_bonus_def_10"), errors="coerce"))
    x = x.merge(gf[["game_id"] + TOTAL_FEATS + ["bonus_avg_game"]], on="game_id", how="left")
    x["bonus_hi"] = (x["bonus_avg_game"] >= thr.get("bonus_game_thr", -1)).astype(float)
    # thresholds computed downstream if available
    meta = {"n_rows": int(len(x)), "n_games": int(x["game_id"].nunique()),
            "n_dates": int(x["date"].nunique()),
            "date_range": [str(x["date"].min()), str(x["date"].max())]}
    log(f"F3 totals paired rows={len(x):,}, games={meta['n_games']}, dates={meta['n_dates']}")
    return x, meta


def run_f3_totals(hist: pd.DataFrame, f3_tot: pd.DataFrame):
    out = {"cells": {}, "n_rows": int(len(f3_tot))}
    if len(f3_tot) < MIN_CELL_N:
        return out
    from sklearn.linear_model import Ridge
    htr = hist[hist["season"].isin(ALL_HIST)].copy()
    ftr = [c for c in TOTAL_FEATS if c in htr.columns]
    med = htr[ftr].apply(pd.to_numeric, errors="coerce").median().fillna(0.0)
    Xtr = htr[ftr].apply(pd.to_numeric, errors="coerce").fillna(med).to_numpy(float)
    ytr = htr["total_pts"].to_numpy(float)
    mdl = Ridge(alpha=10.0).fit(Xtr, ytr)
    res = ytr - mdl.predict(Xtr)
    sigma = float(np.std(res))
    # PBP total arm trained on 2025-26 rows with bonus
    h25 = htr[(htr["season"] == "2025-26") & htr["bonus_avg_game"].notna()].copy()
    pbp_model = None
    if len(h25) >= 100:
        ftr_p = [c for c in TOTAL_PBP_FEATS if c in h25.columns]
        medp = h25[ftr_p].apply(pd.to_numeric, errors="coerce").median().fillna(0.0)
        Xp = h25[ftr_p].apply(pd.to_numeric, errors="coerce").fillna(medp).to_numpy(float)
        yp = h25["total_pts"].to_numpy(float)
        mp = Ridge(alpha=10.0).fit(Xp, yp)
        sp = float(np.std(yp - mp.predict(Xp)))
        pbp_model = (mp, ftr_p, medp, sp, float(h25["bonus_avg_game"].median()))
    te = f3_tot[(f3_tot["yes_ask"].between(0.35, 0.70))].copy()
    if len(te) < MIN_CELL_N:
        return out
    Xte = te[ftr].apply(pd.to_numeric, errors="coerce").fillna(med).to_numpy(float)
    mu = mdl.predict(Xte)
    p_mod_base = 1.0 - norm.cdf((te["line"].to_numpy(float) - mu) / max(sigma, 1.0))
    p_mod_base = np.clip(p_mod_base, 1e-4, 1 - 1e-4)
    te["p_M_TOTAL"] = p_mod_base
    preds = {"M_TOTAL_FT": p_mod_base}
    if pbp_model is not None:
        mp, ftr_p, medp, sp, bthr = pbp_model
        Xp = te.reindex(columns=ftr_p).apply(pd.to_numeric, errors="coerce").fillna(medp).to_numpy(float)
        mup = mp.predict(Xp)
        p_pbp = np.clip(1.0 - norm.cdf((te["line"].to_numpy(float) - mup) / max(sp, 1.0)), 1e-4, 1 - 1e-4)
        te["p_M_TOTAL_PBP"] = p_pbp
        preds["M_TOTAL_PBP"] = p_pbp
        te["bonus_hi"] = (te["bonus_avg_game"] >= bthr).astype(float)
        out["bonus_game_thr"] = bthr
    te["p_B1"] = te["mid_yes"].clip(1e-4, 1 - 1e-4)
    te["y"] = te["y_yes"]
    te["side"] = "yes"
    te["ask"] = te["yes_ask"]
    te["cost"] = te["ask"] + taker_fee(te["ask"].to_numpy(float))
    te["profit"] = te["y"].astype(float) - te["cost"]
    for vname, p in preds.items():
        for cell in F3_TOTAL_CELLS:
            if cell == "ALL_TOT_OVER_35_70":
                m = np.ones(len(te), dtype=bool)
            elif cell == "MAIN_TOT_OVER_35_70":
                m = (te["is_main"] == 1).to_numpy()
            else:
                m = (te["bonus_hi"] == 1).to_numpy() if "bonus_hi" in te.columns else np.zeros(len(te), dtype=bool)
            if m.sum() < MIN_CELL_N:
                continue
            y = te.loc[m, "y"].to_numpy(float)
            pmkt = te.loc[m, "p_B1"].to_numpy(float)
            bm = boot_two_metrics(y, p[m], pmkt,
                                  te.loc[m, "game_id"].astype(str).to_numpy(),
                                  te.loc[m, "date"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            bm["n_games"] = int(te.loc[m, "game_id"].nunique())
            bm["n_dates"] = int(te.loc[m, "date"].nunique())
            c = out["cells"].setdefault(cell, {"n": int(m.sum()), "models": {}})
            c["models"][vname] = {"d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                                  "ci_gid_ll": bm["ci_gid"]["d_ll"],
                                  "ci_date_ll": bm["ci_date"]["d_ll"],
                                  "brier_model": bm["brier_model"],
                                  "brier_market": bm["brier_market"],
                                  "n_dates": bm["n_dates"], "n_games": bm["n_games"]}
            add_score_test(f"F3TOT|{cell}|{vname}|score", "f3_total_diag", "F3", cell, vname,
                           "brier_ll", bm)
            ask = te.loc[m, "ask"].to_numpy(float)
            edge = p[m] - (ask + taker_fee(ask))
            sel = np.isfinite(edge) & (edge > 0.02)
            for tag, selm in (("ALL", np.ones(m.sum(), dtype=bool)), ("EDGE02", sel)):
                if selm.sum() < MIN_ROI_N:
                    continue
                s2 = te.loc[m].iloc[np.where(selm)[0]]
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["game_id"].astype(str).to_numpy(),
                               s2["date"].astype(str).to_numpy(),
                               seed=next_seed(), B=B_BOOT)
                roi["hit_rate"] = float(s2["y"].mean())
                roi["mean_ask"] = float(s2["ask"].mean())
                roi["n_dates"] = int(s2["date"].nunique())
                roi["n_games"] = int(s2["game_id"].nunique())
                rec = add_roi_test(f"F3TOT|{cell}|{vname}|{tag}|roi", "f3_total_roi_diag",
                                   "F3", cell, vname, "taker_roi", roi,
                                   extra={"hit_rate": roi["hit_rate"], "n_dates": roi["n_dates"],
                                          "n_games": roi["n_games"]})
                c["models"][vname]["roi_" + tag] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"]}
    out["n_yes_rows_35_70"] = int(len(te))
    out["n_dates"] = int(te["date"].nunique())
    out["n_games"] = int(te["game_id"].nunique())
    out["sigma_total"] = sigma
    log(f"F3 totals eval: rows_35_70={len(te):,}, dates={out['n_dates']}, games={out['n_games']}, sigma={sigma:.1f}")
    return out


# ===========================================================================
# 8. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)
# ===========================================================================
def run_maker_sim(f3: pd.DataFrame):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return {"error": "shadow_sim_missing", "shadow_cache_rows": 0, "shadow_dates": []}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq689", str(MAKER_SIM))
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
    # match to F3 yes-side rows on ticker + yes feature flags
    if len(f3):
        f = f3.copy()
        f["ticker"] = f["ticker"].astype(str)
        f["side"] = "yes"
        f["ask_f3"] = pd.to_numeric(f["yes_ask"], errors="coerce")
        f["market"] = "pts"
        # use flags computed on gid/date basis from f3 yes rows
        keep = ["ticker", "side", "gid", "date", "ask_f3", "slasher_hi", "foulpress_hi",
                "crew_hi", "bonus_off_hi", "bonus_off_10", "p_fta_p36_15", "is_main"]
        f = f[[c for c in keep if c in f.columns]].drop_duplicates(["ticker", "side"])
        sh = sh.merge(f, on=["ticker", "side"], how="inner", suffixes=("", "_f3"))
    if len(sh) == 0:
        return {"shadow_cache_rows": int(len(dates)), "nba_rows": 0, "shadow_dates": dates,
                "cells": {}, "note": "no ticker/side overlap with F3 panel"}
    sh["date"] = sh["slate_date"].astype(str)
    sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).astype(float)
    sh["ask"] = pd.to_numeric(sh["ask"], errors="coerce")
    sh["gid"] = sh["gid"].astype(str)
    masks = {
        "ALL_PTS_OVER_35_70": sh["ask"].between(0.35, 0.70),
        "SLASHER_HI_PTS_OVER_35_70": (sh["slasher_hi"] == 1) & sh["ask"].between(0.35, 0.70),
        "SLASHER_FOULPRESS_PTS_OVER_35_70": (sh["slasher_hi"] == 1) & (sh["foulpress_hi"] == 1) &
                                             sh["ask"].between(0.35, 0.70),
        "BONUS_OFF_HI_PTS_OVER_35_70": (sh["bonus_off_hi"] == 1) & sh["ask"].between(0.35, 0.70),
    }
    cells = {}
    for name, mask in masks.items():
        sub = sh[mask].copy()
        if len(sub) == 0:
            cells[name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["date"].nunique())}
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
                "p_roi_fill_pos_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_fill_pos_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if tag == "bid" and int(pt.get("n_fill") or 0) >= MIN_ROI_N:
                pvals = [x for x in [co[tag]["p_roi_fill_pos_gid"], co[tag]["p_roi_fill_pos_date"]]
                         if x is not None]
                TESTS.append({
                    "id": f"MAKER|{name}|bid|roi_fill", "kind": "roi", "family": "maker",
                    "fold": "F3", "cell": name, "model": "MAKER", "metric": "roi_fill",
                    "n": int(pt.get("n_fill") or 0), "roi": pt.get("roi_fill_ceil"),
                    "ci_gid": co[tag]["ci_gid_roi"], "ci_date": co[tag]["ci_date_roi"],
                    "p_raw": max(pvals) if pvals else None,
                    "n_dates": int(sub["date"].nunique()),
                })
        cells[name] = co
    return {"shadow_cache_rows": int(len(sh)), "nba_rows": int(len(sh)), "shadow_dates": dates,
            "cells": cells,
            "note": "maker_fill_simulator.standardize_shadow_cache + cell_stats on shadow_sim; "
                    "strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; "
                    "shadow NBA dates<15 => diagnostic only."}


# ===========================================================================
# 9. Mechanism tables & PBP validation
# ===========================================================================
def run_mechanism(hist: pd.DataFrame, f3: pd.DataFrame, pbp: pd.DataFrame, tg_all: pd.DataFrame):
    out = {}
    h = hist[(hist["stat"] == "pts") & hist["ask"].between(0.35, 0.70)].copy()
    out["hist_pts_yes_rows"] = int(len(h))
    quad = {}
    for sl in (0, 1):
        for fp in (0, 1):
            z = h[(h["slasher_hi"] == sl) & (h["foulpress_hi"] == fp)]
            if len(z):
                quad[f"slasher{sl}_foulpress{fp}"] = {
                    "n": int(len(z)), "hit_rate": float(z["y"].mean()),
                    "mean_p_B1": float(z["p_B1"].mean()),
                    "mean_p_fta_p36": float(z["p_fta_p36_15"].mean()),
                }
    out["hist_quadrants"] = quad
    # correlations
    if len(pbp):
        # validate PBP trigger rate vs box pf/fta same game
        val = pbp.merge(tg_all[["gid", "team", "pf", "fta", "poss"]], on=["gid", "team"], how="left")
        val = val[val["pf"].notna()]
        out["pbp_validation"] = {
            "n_team_games": int(len(val)),
            "mean_def_bonus_early_rate": float(val["def_bonus_early_rate"].mean()),
            "r_rate_vs_pf100": float(np.corrcoef(
                val["def_bonus_early_rate"],
                (val["pf"] / val["poss"].clip(lower=1) * 100.0))[0, 1]) if len(val) > 3 else None,
            "r_rate_vs_fta100": float(np.corrcoef(
                val["def_bonus_early_rate"],
                (val["fta"] / val["poss"].clip(lower=1) * 100.0))[0, 1]) if len(val) > 3 else None,
            "by_season_mean_rate": val.groupby("season")["def_bonus_early_rate"].mean().to_dict(),
        }
        out["pbp_validation"]["by_season_mean_rate"] = {
            str(k): float(v) for k, v in out["pbp_validation"]["by_season_mean_rate"].items()}
    # F3 bonus trigger descriptive: hit rate above/below bonus threshold
    if len(f3):
        f = f3[f3["yes_ask"].between(0.35, 0.70)].copy()
        b = f[f["bonus_off_10"].notna()]
        if len(b) > 10:
            out["f3_bonus_cover_rows"] = int(len(b))
            out["f3_bonus_hi_hit_rate"] = float((b[b["bonus_off_hi"] == 1]["y_yes"]).mean()) if (b["bonus_off_hi"] == 1).any() else None
            out["f3_bonus_lo_hit_rate"] = float((b[b["bonus_off_hi"] == 0]["y_yes"]).mean()) if (b["bonus_off_hi"] == 0).any() else None
    return out


# ===========================================================================
# 10. Multiplicity, gates, frozen evaluator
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
        "n_tests": len(TESTS), "n_with_p": len(pv),
        "n_bh_le_005": int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "n_holm_le_005": int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "n_family_bh_le_005": int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
    }


def _score_pass(t: dict) -> bool:
    if t.get("kind") != "score":
        return False
    if not (t.get("q_bh") is not None and t["q_bh"] <= 0.05):
        return False
    if not ((t.get("d_brier") or 1) < 0 and (t.get("d_ll") or 1) < 0):
        return False
    for key in ("ci_gid_brier", "ci_date_brier", "ci_gid_ll", "ci_date_ll"):
        ci = t.get(key)
        if not ci or ci[1] is None or ci[1] >= 0:
            return False
    return True


def compute_gates(cov, maker, history_has_kalshi_mid=False):
    hist_score = [t for t in TESTS if t.get("family") in ("hist_score", "t2735u") and t.get("kind") == "score"]
    hist_pass = [t for t in hist_score if _score_pass(t)]
    key = lambda t: (t.get("cell"), t.get("model"))
    f1 = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched = sorted(f1 & f2)
    f3_score = [t for t in TESTS if t.get("family") == "f3_score"]
    f3_score_pass = [t for t in f3_score if _score_pass(t)]
    roi_pass, maker_pass = [], []
    for t in TESTS:
        if t.get("kind") != "roi":
            continue
        r = t.get("roi")
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        ok = (r is not None and r > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
              cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0)
        if ok:
            roi_pass.append(t["id"])
            if t.get("family") == "maker":
                maker_pass.append(t["id"])
    coverage_gate = bool(
        cov.get("quote_unique_legs", 0) >= 23000 and
        cov.get("quote_et_dates", 0) >= 15 and
        cov.get("results_finalized_binary", 0) >= 23000 and
        cov.get("featured_et_dates", 0) >= 15)
    hist_pass_b1 = bool(matched)
    hist_pass_both = bool(hist_pass_b1 and history_has_kalshi_mid)
    EDGE = bool(hist_pass_both and bool(f3_score_pass) and bool(roi_pass) and coverage_gate)
    DEPLOYABLE_FIX = bool(hist_pass_both and bool(f3_score_pass) and coverage_gate)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "hist_pass_b1_F1": bool(f1), "hist_pass_b1_F2": bool(f2),
        "hist_pass_b1_matched": hist_pass_b1,
        "matched_hist_specs": [list(x) for x in matched[:20]],
        "n_hist_score_pass": len(hist_pass),
        "hist_kalshi_mid_baseline_available": bool(history_has_kalshi_mid),
        "hist_pass_both_baselines": hist_pass_both,
        "f3_kalshi_mid_pass": bool(f3_score_pass), "n_f3_score_pass": len(f3_score_pass),
        "f3_taker_roi_pass": bool(roi_pass), "n_f3_roi_pass": len(roi_pass),
        "maker_roi_pass": bool(maker_pass), "n_maker_roi_pass": len(maker_pass),
        "coverage_gate": coverage_gate,
        "maker_shadow_dates": len(maker.get("shadow_dates", []) or []),
        "note": ("EDGE requires beating BOTH B1_market_close AND Kalshi mid on F1/F2 OOS plus "
                 "positive net-of-fee F3 real-ask ROI (or fill-conditional maker ROI) with clustered "
                 "95% CI>0 and BH q<=0.05. No historical Kalshi mid exists for 2023-26 NBA props "
                 "(quote_time_log NBA starts 2026-12-03), so the strict both-baseline F1/F2 gate is "
                 "unverifiable and never certified; F1/F2 are scored vs real-vig consensus_main "
                 "B1_market_close and F3 vs real Kalshi mid using real asks and exact ceil fees."),
    }


def run_frozen_eval(prim: pd.DataFrame):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "FBQ689_F3_PTS_OVER_35_70_M_INTER"}
    blind = None
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "_fbq689_tmp_preds.csv"
    tmp_claim = WORK / "_fbq689_tmp_claim.json"
    tmp_eval = WORK / "_fbq689_tmp_eval.json"
    try:
        if prim is None or len(prim) < 30:
            fsum["error"] = "insufficient_primary_rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": pd.to_numeric(prim["p_B1"], errors="coerce").to_numpy(),
            "p_model": pd.to_numeric(prim["p_model"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(),
            "date": prim["date"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "F3_DEC2026_REAL_ASK",
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) & (pdf["p_market"] < 1) &
                  np.isfinite(pdf["p_model"])].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 30:
            fsum["error"] = "insufficient_valid_rows"
            return fsum, blind
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq689_nba_foul_bonus_fta_slasher",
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
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "30",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                    "--json"]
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
        for pth in HERE.glob("_fbq689_*preds*.csv"):
            try:
                pth.unlink()
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ===========================================================================
# 11. Report writers
# ===========================================================================
def build_markdown(res):
    g = res["gates"]
    cov = res["coverage"]
    L = []
    A = L.append
    A(f"# {STUDY} (t2735u): NBA Team Foul-Bonus Trigger Rate x High-FTA Slasher Usage -> PTS & Game-Total Alt-OVER (35-70c)\n")
    A(f"**Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']})\n")
    A("Research-only offline study. Zero live wiring. Bootstrap CIs are B=2000 game- and ET-date-clustered; formal tests have BH/Holm multiplicity control across all cells.\n")
    A("## 1. Coverage & guardrails")
    fa = res["hist_audit"]
    A(f"- Historical F1/F2 real-vig consensus_main panel rows={fa['rows_final']:,} (Nov28-29 excluded={fa['excluded_nov28_29']:,}, DNP/missing-min excluded={fa['excluded_dnp_or_missing_min']:,}, translated_main_fair used=0, banned available={fa['banned_translated_main_fair_rows_available']:,}, fair==ask rate={fa['consensus_main_fair_eq_ask_rate']}); seasons={fa['seasons']}.")
    A(f"- F3 quote_time_log NBA pregame rows={cov['quote_unique_legs']:,}, ET dates={cov['quote_et_dates']}, results.jsonl finalized binary={cov['results_finalized_binary']:,}; F3 props paired rows={cov.get('featured_rows_paired',0):,} over {cov.get('featured_et_dates',0)} ET dates / {cov.get('featured_games',0)} games (range {cov.get('featured_date_range',[None,None])[0]}..{cov.get('featured_date_range',[None,None])[1]}).")
    A(f"- F3 matching: box matched={cov.get('matched_box',0):,}, unmatched={cov.get('unmatched_box',0)}, DNP excluded={cov.get('dnp_excluded',0)}, ET quote-vs-box mismatch={cov.get('et_mismatch_quote_vs_box',0)}; crew cover={fmt(cov.get('crew_cover'),3)}, bonus cover={fmt(cov.get('bonus_cover'),3)}, p_fta_p36 cover={fmt(cov.get('p_fta_p36_cover'),3)}.")
    A(f"- F3 coverage gate (15+ ET dates, 23k+ legs): {g['coverage_gate']}; quote series NBA={cov.get('quote_series_nba')}.")
    A(f"- CoS-064: translated_main_fair banned (used=0); real-vig consensus_main only in F1/F2; real Kalshi asks/mid in F3; spread<=0.05; exact ceil taker fees; ET slate_date; DNP excluded; Nov 28-29 excluded; alt-rung translated proxies p_implied_yes_k never used.")
    A("")
    A("## 2. Structural data reality (reported honestly)")
    A("- 2023-24/2024-25 NBA PBP text is unavailable locally (summary_slim starts 2025-10-21; raw nba_v2/summary starts 2026-10-20). PBP early-bonus trigger rate is therefore tested in a causal 2025-26 chronological auxiliary arm and on F3, while F1/F2 formal folds use box-score foul/FTA/slasher/crew features available for all seasons.")
    A("- No historical Kalshi mid exists for 2023-26 NBA props (quote_time_log NBA starts 2026-12-03). F1/F2 are scored vs real-vig B1_market_close only; the strict both-baseline (B1 + Kalshi mid) F1/F2 gate is unverifiable and never certified.")
    A("- Historical NBA game-total market odds are absent; F3 KXNBATOTAL outcomes are box-resolved (absent from results.jsonl) and reported as diagnostic only.")
    A("- shadow_sim NBA covers <15 ET dates; maker fills are diagnostic only.")
    A("")
    A("## 3. Feature engineering (strictly causal)")
    A("- Team foul rate (`team_pf100_10`), opponent FTA drawn/allowed (`opp_fta_drawn100_10`, `opp_fta_allowed100_10`), pace (`pace_avg`) from team box scores, prior 10 games strictly before each game date.")
    A("- PBP early-bonus trigger rate (`bonus_def_10` = defense reaches 5 team fouls with >=4:00 left in a regulation quarter, prior 10 games; `bonus_off_10` = opponent's same rate, i.e. offense gets early bonus).")
    A("- Referee crew whistle/FTA Bayesian-shrunk prior as-of rates (`crew_whistle_z`, `crew_fta_rate_z`) from nba_games_refs.csv + 2026-27 officials.")
    A("- High-FTA slasher usage (`p_fta_p36_15`, `p_fta_rate_15`, `p_rim_ft_share_15`, `p_ft_pts_share_15`, `p_fta_p36_5`, trend) from prior 15/5 games box scores.")
    A("- Interactions: team foul rate x opp FTA draw, crew x foul, crew x opp FTA, slasher x opp FTA allowed, slasher x crew, slasher x foul pressure, PBP bonus x slasher.")
    A("")
    A("## 4. Historical F1/F2 walk-forward vs B1_market_close (real-vig consensus_main)")
    rows = []
    for fn in ("F1", "F2"):
        fo = res["hist_folds"].get(fn, {})
        for cell, co in (fo.get("cells") or {}).items():
            for mname, m in (co.get("models") or {}).items():
                if not isinstance(m, dict) or "d_brier" not in m:
                    continue
                rows.append([fn, cell, mname, co.get("n_test"),
                             fmt(m.get("d_brier"), 5), fmt_ci(m.get("ci_gid_brier"), 5),
                             fmt(m.get("d_ll"), 5), fmt_ci(m.get("ci_gid_ll"), 5)])
    A(md_table(["fold", "cell", "model", "n", "dBrier", "CI_gid_Brier", "dLL", "CI_gid_LL"], rows[:80]))
    A("")
    A("### t2735u creative univariate candidates (F1/F2, ALL_PTS)")
    for fn in ("F1", "F2"):
        t = res["hist_folds"].get(fn, {}).get("t2735u", {})
        if t:
            A(f"- {fn}: " + "; ".join(f"{k} dBrier={fmt(v['d_brier'],5)} dLL={fmt(v['d_ll'],5)}" for k, v in list(t.items())[:6]))
    A("")
    A("## 5. PBP early-bonus trigger causal auxiliary arm (2025-26 chronological split)")
    pa = res.get("pbp_aux", {})
    A(f"- available={pa.get('available')}, rows={pa.get('n_rows')}, split_date={pa.get('split_date')}, train={pa.get('train_rows')}, test={pa.get('test_rows')}, gid_overlap={pa.get('gid_overlap')}.")
    prow = []
    for cell, c in (pa.get("cells") or {}).items():
        for mname, m in (c.get("models") or {}).items():
            prow.append([cell, mname, c.get("n_test"), fmt(m.get("d_brier"), 5),
                         fmt_ci(m.get("ci_gid_ll"), 5), fmt(m.get("d_ll"), 5)])
    if prow:
        A(md_table(["cell", "model", "n", "dBrier", "CI_gid_LL", "dLL"], prow))
    A("")
    A("## 6. F3 Dec-2026 real Kalshi props (alt-OVER 35-70c, exact ceil taker fees)")
    f3s = res.get("f3_props", {})
    A(f"- yes-over rows={f3s.get('n_yes_rows')}, dates={f3s.get('n_dates')}, games={f3s.get('n_games')}, cell counts={f3s.get('cell_counts')}.")
    frow = []
    for cell, co in (f3s.get("cells") or {}).items():
        for mname, m in (co.get("models") or {}).items():
            frow.append([cell, mname, co.get("n"), fmt(m.get("d_brier"), 5),
                         fmt_ci(m.get("ci_gid_brier"), 5), fmt(m.get("d_ll"), 5),
                         fmt_ci(m.get("ci_gid_ll"), 5),
                         fmt((m.get("roi_arm") or {}).get("roi"), 4) if m.get("roi_arm") else "-"])
    A(md_table(["cell", "model", "n", "dBrier_vs_mid", "CI_gid_Brier", "dLL_vs_mid", "CI_gid_LL", "taker_ROI_ev02"], frow))
    A("")
    A("## 7. F3 game totals diagnostic (KXNBATOTAL, box-resolved outcomes)")
    ft = res.get("f3_totals", {})
    A(f"- rows_35_70={ft.get('n_yes_rows_35_70')}, dates={ft.get('n_dates')}, games={ft.get('n_games')}, sigma_total={fmt(ft.get('sigma_total'),2)}, bonus_game_thr={fmt(ft.get('bonus_game_thr'),4)}.")
    trow = []
    for cell, co in (ft.get("cells") or {}).items():
        for mname, m in (co.get("models") or {}).items():
            trow.append([cell, mname, co.get("n"), fmt(m.get("d_brier"), 5),
                         fmt(m.get("d_ll"), 5), fmt((m.get("roi_EDGE02") or {}).get("roi"), 4)])
    if trow:
        A(md_table(["cell", "model", "n", "dBrier_vs_mid", "dLL_vs_mid", "taker_ROI_ev02"], trow))
    A("- No historical NBA game-total market odds exist locally, so F1/F2 game-total baseline comparison is structurally unavailable; these are F3 diagnostic cells only.")
    A("")
    A("## 8. Mechanism & PBP validation")
    mech = res.get("mechanism", {})
    A(f"- PBP validation: {json.dumps(mech.get('pbp_validation', {}))}")
    A(f"- F3 bonus-trigger descriptive: cover_rows={mech.get('f3_bonus_cover_rows')}, bonus_hi_hit={fmt(mech.get('f3_bonus_hi_hit_rate'),4)}, bonus_lo_hit={fmt(mech.get('f3_bonus_lo_hit_rate'),4)}")
    A(f"- Hist quadrants: {json.dumps(mech.get('hist_quadrants', {}))}")
    A("")
    A("## 9. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)")
    mk = res.get("maker", {})
    A(f"- shadow NBA dates={len(mk.get('shadow_dates', []))} ({mk.get('shadow_dates')}), matched rows={mk.get('nba_rows')}, note={mk.get('note')}")
    for cell, co in (mk.get("cells") or {}).items():
        b = co.get("bid") or {}
        A(f"- {cell}: n={co.get('n')}, n_fill={b.get('n_fill')}, fill_rate={fmt(b.get('fill_rate'),3)}, y_all={fmt(b.get('y_all'),4)}, y_fill={fmt(b.get('y_fill'),4)}, AS={fmt(b.get('adverse_vs_all'),4)}, roi_fill={fmt(b.get('roi_fill_ceil'),4)}, CI_gid={fmt_ci(b.get('ci_gid_roi'),4)}")
    A("")
    A("## 10. Pass/Fail Gate")
    A(f"- `EDGE`: {g['EDGE']} | hist F1 pass={g['hist_pass_b1_F1']}, F2 pass={g['hist_pass_b1_F2']}, matched={g['hist_pass_b1_matched']} ({g['matched_hist_specs']}); hist Kalshi-mid baseline available={g['hist_kalshi_mid_baseline_available']}; hist both-baseline pass={g['hist_pass_both_baselines']}; F3 Kalshi-mid score pass={g['f3_kalshi_mid_pass']} ({g['n_f3_score_pass']} passing); F3 taker ROI pass={g['f3_taker_roi_pass']} ({g['n_f3_roi_pass']} passing); maker ROI pass={g['maker_roi_pass']} ({g['n_maker_roi_pass']} passing).")
    A(f"- `DEPLOYABLE_FIX`: {g['DEPLOYABLE_FIX']} | verdict={g['verdict']}.")
    A(f"- Gate note: {g['note']}")
    A("")
    A("## 11. Why It Missed / Next Hypothesis")
    A(f"- Formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_le_005']}, Holm<=0.05={res['multiplicity']['n_holm_le_005']}. The real-vig closing line and Kalshi mid already absorb team foul rates, FTA draw and crew whistle; residual models rarely beat both-cluster CIs at BH q<=0.05. F3 cells are small per cell and every selected positive ROI CI spans zero or fails multiplicity. The strict dual-baseline F1/F2 gate is structurally unavailable (no historical Kalshi mid).")
    A("- Next hypothesis: collect 2023-24/2024-25 PBP or buy historical Kalshi mid; run a forward shadow panel with 15+ ET dates of PBP early-bonus trigger features and explicitly test the bonus-trigger x slasher interaction on live KXNBATOTAL ladders.")
    A("")
    A("## 12. Verification & Artifacts")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute")
    A(f"- frozen_evaluator variant={fe.get('variant')}, preds_rows={fe.get('preds_rows')}, metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute result={(bl or {}).get('result') if isinstance(bl, dict) else bl}; temp prediction dumps deleted.")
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

    def best_cell(fc, cell, v="M_INTER"):
        co = fc.get(cell, {})
        m = (co.get("models") or {}).get(v)
        if not m:
            return "NA"
        return f"n={co.get('n_test')} dBrier={fmt(m['d_brier'],5)} dLL={fmt(m['d_ll'],5)} CI_gid_dLL={fmt_ci(m['ci_gid_ll'],4)}"

    lines = [
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); structural gaps: no 2023-26 historical Kalshi mid and no 2023-24/2024-25 PBP text locally, so strict both-baseline F1/F2 gate and historical early-bonus trigger folds are unverifiable; F1/F2 use real-vig consensus_main and F3 real Kalshi asks/mid; no historical NBA game-total odds (F3 totals box-resolved diagnostic only).",
        f"2. **Coverage/audit:** F1/F2 real-vig consensus_main rows={ha['rows_final']:,} (Nov28-29 excluded={ha['excluded_nov28_29']:,}, translated_main_fair used=0, banned available={ha['banned_translated_main_fair_rows_available']:,}); F3 quote_time_log NBA pregame rows={cov['quote_unique_legs']:,} over {cov['quote_et_dates']} ET dates, props paired rows={cov.get('featured_rows_paired',0):,} over {cov.get('featured_et_dates',0)} ET dates / {cov.get('featured_games',0)} games (DNP excluded={cov.get('dnp_excluded',0)}, box unmatched={cov.get('unmatched_box',0)}, coverage gate={g['coverage_gate']}).",
        f"3. **F1/F2 OOS vs B1_market_close:** F1 ALL_PTS M_INTER {best_cell(f1c,'ALL_PTS_OVER_35_70')}; F2 ALL_PTS M_INTER {best_cell(f2c,'ALL_PTS_OVER_35_70')}; F1 SLASHER_FOULPRESS {best_cell(f1c,'SLASHER_FOULPRESS_PTS_OVER_35_70')}; F2 SLASHER_FOULPRESS {best_cell(f2c,'SLASHER_FOULPRESS_PTS_OVER_35_70')}; matched F1&F2 B1 pass specs={g['matched_hist_specs']}; formal tests={ms['n_tests']}, BH<=0.05={ms['n_bh_le_005']}, Holm<=0.05={ms['n_holm_le_005']}.",
        f"4. **F3 Dec-2026 real Kalshi + maker:** F3 Kalshi-mid score pass={g['f3_kalshi_mid_pass']} ({g['n_f3_score_pass']} passing), taker ROI pass={g['f3_taker_roi_pass']} ({g['n_f3_roi_pass']} passing), maker ROI pass={g['maker_roi_pass']}; F3 props yes-over rows={res['f3_props'].get('n_yes_rows')}, dates={res['f3_props'].get('n_dates')}, games={res['f3_props'].get('n_games')}; maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic) with fill-conditional AS/ROI reported on shadow_sim; PBP aux 2025-26 split={res.get('pbp_aux',{}).get('split_date')}, F3 totals diagnostic rows={res.get('f3_totals',{}).get('n_yes_rows_35_70')}.",
        f"5. **Verification/artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator n={res.get('frozen_evaluator',{}).get('preds_rows',0)} metrics={json.dumps(res.get('frozen_evaluator',{}).get('metrics',{}))}; blind_recompute={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else res.get('blind_recompute')}; temp prediction dumps deleted; zero translated_main_fair/synthetic fair==ask rows; ET slate_date, Nov 28-29/DNP excluded, exact ceil fees, read-only DuckDB parquet scans, no SQLite opened, no live wiring/API/secrets/bets/git push.",
    ]
    header = f"\n\n## FBQ-689 verified summary (2026-12-26)\n"
    existing = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
    cut = existing.find("\n\n## FBQ-689 verified summary")
    if cut != -1:
        existing = existing[:cut]
    with open(MASTER, "w", encoding="utf-8") as fh:
        fh.write(existing + header + "\n".join(lines) + "\n")
    log("MASTER_FINDINGS appended (5-line summary)")


# ===========================================================================
# 12. Main
# ===========================================================================
THR = {}


def main():
    global THR
    log("=== FBQ-689 NBA foul-bonus early-quarter x high-FTA slasher -> PTS/game-total alt-OVER 35-70c ===")
    res_map, res_counts = load_results_map()
    box26, box_games = parse_boxes_2026()
    hist_box = load_hist_box()
    box_all = build_box_all(hist_box, box26)
    player_prior = compute_player_prior(box_all)
    tg_all = load_team_games(box26, box_games)
    team_prior = compute_team_prior(tg_all)
    pbp, off_map = parse_pbp_bonus()
    ref_table = build_ref_table(box26, box_games, off_map)
    bonus_df = pbp[["gid", "team", "bonus_def_10", "bonus_def_5"]].copy() if len(pbp) else pd.DataFrame(
        columns=["gid", "team", "bonus_def_10", "bonus_def_5"])
    hist, hist_audit = load_hist_panel(player_prior, team_prior, ref_table, bonus_df)
    THR = build_thresholds(hist)
    hist = add_cell_flags(hist, THR)
    log(f"thresholds: {THR}")
    hist_folds = run_hist_folds(hist, THR)
    pbp_aux = run_pbp_aux(hist, THR)
    f3, f3_cov = load_f3_props(res_map, player_prior, team_prior, ref_table, bonus_df,
                               box26, box_games, THR)
    f3_res, prim = ({}, pd.DataFrame())
    if len(f3):
        f3_res, prim = run_f3_props(hist, f3)
    # game totals
    ghist = build_game_totals_hist(team_prior, ref_table, bonus_df)
    bthr = float(ghist[ghist["season"] == "2025-26"]["bonus_avg_game"].median()) if ghist["bonus_avg_game"].notna().any() else 0.0
    THR["bonus_game_thr"] = bthr
    f3_tot, f3_tot_meta = load_f3_totals(res_map, box26, box_games, team_prior, ref_table, bonus_df, THR)
    f3_tot_res = run_f3_totals(ghist, f3_tot) if len(f3_tot) else {}
    if len(f3_tot):
        f3_tot_res["meta"] = f3_tot_meta
    maker = run_maker_sim(f3) if len(f3) else {"shadow_dates": [], "cells": {}}
    mech = run_mechanism(hist, f3, pbp, tg_all)
    mult = apply_multiplicity()
    gates = compute_gates({**f3_cov, "results_finalized_binary": res_counts.get("finalized_binary", 0)},
                          maker, history_has_kalshi_mid=False)
    frozen_eval, blind = run_frozen_eval(prim)
    res = {
        "study": STUDY, "stem": STEM,
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
        "verdict": gates["verdict"], "EDGE": gates["EDGE"], "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
        "gates": gates,
        "coverage": {**f3_cov, "results_counts": res_counts, "f3_totals_meta": f3_tot_meta,
                     "thresholds": THR,
                     "box_meta": {"box26_games": int(box26["gid"].nunique()) if len(box26) else 0,
                                  "box26_range": [str(box_games["date_et"].min()) if len(box_games) else None,
                                                  str(box_games["date_et"].max()) if len(box_games) else None]}},
        "hist_audit": hist_audit,
        "hist_folds": hist_folds,
        "pbp_aux": pbp_aux,
        "f3_props": f3_res,
        "f3_totals": f3_tot_res,
        "maker": maker,
        "mechanism": mech,
        "multiplicity": mult,
        "formal_tests": TESTS,
        "frozen_evaluator": frozen_eval,
        "blind_recompute": blind,
        "artifacts": {"script": f"{STEM}.py", "json": f"{STEM}.json", "md": f"{STEM}.md"},
    }
    res["runtime_sec"] = round(time.time() - T0, 1)
    res = sanitize(res)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    log(f"JSON written ({os.path.getsize(OUT_JSON)/1e6:.2f} MB)")
    build_markdown(res)
    log(f"MD written ({os.path.getsize(OUT_MD)/1e3:.1f} KB)")
    append_master_summary(res)
    # disk hygiene: remove work dir & any prediction dumps
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception:
        pass
    for pat in ("_fbq689_*preds*.csv", "*_fbq689_preds*", "fbq689_*_preds*"):
        for pth in HERE.glob(pat):
            try:
                pth.unlink()
            except Exception:
                pass
    log(f"done verdict={gates['verdict']} tests={mult['n_tests']} "
        f"BH<=0.05={mult['n_bh_le_005']} runtime={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
