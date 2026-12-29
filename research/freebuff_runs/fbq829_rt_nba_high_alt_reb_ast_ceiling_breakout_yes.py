#!/usr/bin/env python3
"""FBQ-829: Right-tail ceiling YES T5 — NBA high-alt rebounds (10+/12+/14+)
and assists (8+/10+/12+) breakouts from rebound chances x pace x missed-shot
volume, small-ball mismatch, potential assists and drop coverage.

Research only. Read-only inputs (derived parquet/pickle/JSON, odds_hist.db via
URI ?mode=ro, DuckDB read-only parquet scan, results.jsonl). No bets, no live
APIs, no secrets, no live wiring, no git push. All outputs under
research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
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
from scipy.stats import nbinom, poisson, skew

T0 = time.time()
STUDY = "FBQ-829"
STEM = "fbq829_rt_nba_high_alt_reb_ast_ceiling_breakout_yes"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = HERE / "fbq829_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
PREDS_PATH = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
BOX_PATH = HERE / "fbq491_work/box_all.pkl"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
TG_PATH = ROOT / "data/nba_factors/team_games.pkl"
SLIM_SUM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = str(ROOT / "data/odds_hist.db")
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
FB550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"

SEED = 8292026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
SPREAD_HIST_MAX = 0.06
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
MARKETS = ["reb", "ast"]
RUNG_LABELS = {
    "reb": [("reb_10+", 9.5, 10.5), ("reb_12+", 11.5, 12.5), ("reb_14+", 13.5, 99.0)],
    "ast": [("ast_8+", 7.5, 8.5), ("ast_10+", 9.5, 10.5), ("ast_12+", 11.5, 99.0)],
}
HIGH_LABELS = {m: [x[0] for x in RUNG_LABELS[m]] for m in MARKETS}
MODELS = ["RAW_NB2", "RAW_PL", "RAW_HURDLE", "ANCHOR_NB2", "ANCHOR_PL",
          "ANCHOR_HURDLE", "ANCHOR_NB2_FEAT"]
PRIMARY_MODEL = "ANCHOR_NB2"
FEAT_MODEL = "ANCHOR_NB2_FEAT"
BOX_CANDS = {
    "reb": ["cand_reb_chances_x_share", "cand_reb_tout_x_share",
            "cand_reb_smallball_x_share", "cand_reb_oreb_channel",
            "cand_reb_dreb_channel"],
    "ast": ["cand_ast_pot_x_pace", "cand_ast_efg_x_pace_share",
            "cand_ast_drop_x_share", "cand_ast_usage_x_share"],
}
PBP_CANDS = {
    "reb": ["cand_pbp_drop_x_reb_share", "cand_pbp_reb_rim_share"],
    "ast": ["cand_pbp_drop_x_ast_share", "cand_pbp_ast_rim_share"],
}
MEAN_FEATS = {
    "reb": ["reb_chances", "p_reb_share10", "teammate_out_min",
            "opp_big_min_share10", "t_pace10", "is_C", "is_F"],
    "ast": ["pot_ast_proxy", "p_ast_share10", "team_efg10",
            "t_usage_conc10", "opp_drop_proxy", "t_pace10", "teammate_out_min"],
}
ANCHOR_FEATS = {
    "reb": ["reb_chances_x_share", "p_reb_share10", "teammate_out_min",
            "opp_smallball", "t_pace10", "is_C", "is_F"],
    "ast": ["ast_pot_x_pace", "p_ast_share10", "team_efg10",
            "t_usage_conc10", "opp_drop_proxy", "t_pace10", "teammate_out_min"],
}

TESTS: list[dict] = []
_SEED_I = [0]
NAME_LAST_FIX = {"claxton": "claxton"}  # kept for clarity


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 7919 * _SEED_I[0]


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    s = s.lower().strip()
    if "," in s:
        a, b = s.split(",", 1)
        s = f"{b.strip()} {a.strip()}"
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sorted_key(s: str) -> str:
    return " ".join(sorted(str(s).split()))


def last_key(s: str) -> str:
    t = str(s).split()
    return t[-1] if t else ""


# Reuse verified FBQ-550 primitives.
_spec = importlib.util.spec_from_file_location("fb550", str(FB550_PATH))
FB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FB)
FB.STUDY = STUDY

norm_team = FB.norm_team
fee_ceil = FB.fee_ceil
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
sigmoid = FB.sigmoid


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def ex_date(d) -> bool:
    return str(d or "")[5:10] in NOV_EXCL


def zarr(v) -> np.ndarray:
    return np.asarray(pd.to_numeric(pd.Series(v), errors="coerce"), float)


def roll_shift(df, key, col, win=10, minp=3, how="mean"):
    s = pd.to_numeric(df[col], errors="coerce")
    g = df.groupby(key, sort=False)[col]
    sh = pd.to_numeric(s, errors="coerce").groupby(df[key], sort=False).shift(1)
    r = sh.groupby(df[key], sort=False).rolling(win, min_periods=minp)
    if how == "mean":
        out = r.mean()
    elif how == "sum":
        out = r.sum()
    else:
        out = r.mean()
    out.index = out.index.droplevel(0)
    return out.reindex(df.index).to_numpy(float)


# ===========================================================================
# 1. PBP summary parser (2025-26 slim + 2026-27 raw): rim / assist context
# ===========================================================================
DIST_RE = re.compile(r"(\d+)[- ]foot")


def _team_map_slim(d):
    out = {}
    for c in d.get("competitors") or []:
        if c.get("id") is not None and c.get("abbr"):
            out[str(c["id"])] = norm_team(c["abbr"])
    return out


def _team_map_raw(d):
    out = {}
    for t in (d.get("boxscore") or {}).get("teams") or []:
        tm = t.get("team") or {}
        if tm.get("id") is not None and tm.get("abbreviation"):
            out[str(tm["id"])] = norm_team(tm["abbreviation"])
    return out


def parse_pbp():
    log("parsing PBP summaries (2025-26 slim + 2026-27 raw) for rim/drop & assist context ...")
    files = [(p, "slim") for p in sorted(glob.glob(SLIM_SUM_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(RAW_SUM_GLOB))]
    team_c = {}
    player_c = {}
    game_meta = {}
    n_ok = 0
    for path, kind in files:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            raw_date = str(d.get("date", ""))
            tmap = _team_map_slim(d)
            plays = d.get("plays") or []
            season = "2026-27" if raw_date[:4] >= "2026-07" else "2025-26"
            if raw_date[:4] == "2026" and raw_date >= "2026-10-01":
                season = "2026-27"
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]
            raw_date = str(comps[0].get("date", "") if comps else "")
            tmap = _team_map_raw(d)
            plays = d.get("plays") or []
            season = "2026-27"
        if not gid or not tmap or not plays:
            continue
        try:
            date_et = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_date[:10]
        if not date_et:
            continue
        n_ok += 1
        game_meta[gid] = dict(date_et=date_et, season=season)
        for pl in plays:
            if kind == "slim":
                typ = str(pl.get("t", "") or "")
                txt = str(pl.get("x", "") or "")
                tid = str(pl.get("tm", "") or "")
                ath = [str(a) for a in (pl.get("ath") or []) if a is not None and str(a)]
            else:
                typ = str(((pl.get("type") or {}).get("text")) or "")
                txt = str(pl.get("text", "") or "")
                tid = str((pl.get("team") or {}).get("id", "") or "")
                ath = []
                for q in pl.get("participants") or []:
                    aid = (q.get("athlete") or {}).get("id")
                    if aid is not None and str(aid):
                        ath.append(str(aid))
            low = (typ + " " + txt).lower()
            if "free throw" in low:
                continue
            if not ("makes" in low or "misses" in low):
                continue
            if "rebound" in low or "jump ball" in low or "foul" in low:
                continue
            team = tmap.get(tid, "")
            if not team:
                continue
            made = ("makes" in low) and ("misses" not in low)
            is3 = ("three point" in low) or ("3-point" in low) or ("3pt" in low)
            m = DIST_RE.search(low)
            dist = float(m.group(1)) if m else None
            if dist is None:
                if ("layup" in low) or ("dunk" in low) or ("tip shot" in low):
                    dist = 2.0
            is_rim = (dist is not None and dist <= 4.0) or ("layup" in low) or ("dunk" in low)
            if is3:
                is_rim = False
            key = (gid, team)
            tc = team_c.get(key)
            if tc is None:
                tc = dict(rim_fga=0, rim_fgm=0, rim_ast_fgm=0, fga=0, fgm=0, ast_fgm=0)
                team_c[key] = tc
            tc["fga"] += 1
            if made:
                tc["fgm"] += 1
            assister = ath[1] if (len(ath) > 1 and "assists" in low) else ""
            if made and assister:
                tc["ast_fgm"] += 1
            if is_rim:
                tc["rim_fga"] += 1
                if made:
                    tc["rim_fgm"] += 1
                    if assister:
                        tc["rim_ast_fgm"] += 1
            if made and assister:
                pk = (gid, assister)
                pc = player_c.get(pk)
                if pc is None:
                    pc = dict(pbp_ast=0, pbp_ast_rim=0, pbp_ast_3=0, pbp_ast_mid=0)
                    player_c[pk] = pc
                pc["pbp_ast"] += 1
                if is_rim:
                    pc["pbp_ast_rim"] += 1
                elif is3:
                    pc["pbp_ast_3"] += 1
                else:
                    pc["pbp_ast_mid"] += 1
    trows = []
    for (gid, team), c in team_c.items():
        gm = game_meta.get(gid, {})
        trows.append(dict(gid=gid, team=team, date_et=gm.get("date_et", ""),
                          season=gm.get("season", ""), **c))
    prows = []
    for (gid, pid), c in player_c.items():
        gm = game_meta.get(gid, {})
        prows.append(dict(gid=gid, pid=str(pid), date_et=gm.get("date_et", ""),
                          season=gm.get("season", ""), **c))
    pbp_team = pd.DataFrame(trows)
    pbp_player = pd.DataFrame(prows)
    log(f"PBP parsed files_ok={n_ok}, team_games={len(pbp_team):,}, player_ast_rows={len(pbp_player):,}")
    return pbp_team, pbp_player, set(game_meta.keys())


# ===========================================================================
# 2. Causal box -> mechanism feature panel (all seasons incl 2026-27)
# ===========================================================================
def build_feature_panel():
    cache = WORK / "feat_cache.parquet"
    if cache.exists():
        try:
            feat = pd.read_parquet(cache)
            pbp_cov = {}
            for s in HIST_SEASONS + ["2026-27"]:
                sub = feat[(feat["season"] == s) & (feat["played"] == 1)]
                pbp_cov[s] = float(sub["opp_pbp_rim_fg10"].notna().mean()) if len(sub) else None
            log(f"loaded cached feature panel: rows={len(feat):,} pbp_cov={pbp_cov}")
            return feat, pbp_cov
        except Exception as e:
            log(f"feature cache load failed ({e}); rebuilding")
    log("loading box_all and building causal box/PBP features ...")
    bx = pd.read_pickle(BOX_PATH).copy()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["season"] = bx["season_label"].astype(str)
    bx["date"] = bx["date_et"].astype(str).str[:10]
    bx["date_ord"] = pd.to_datetime(bx["date"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    bx = bx[bx["date_ord"].notna()].copy()
    bx["date_ord"] = bx["date_ord"].astype(int)
    bx["team"] = bx["team"].map(norm_team)
    bx["opp"] = bx["opp"].map(norm_team)
    bx["posg"] = bx["posg"].fillna("F").astype(str)
    for c in ["min", "pts", "reb", "ast", "oreb", "dreb", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "tov", "stl", "blk", "pf", "pm", "starter", "dnp"]:
        if c not in bx.columns:
            bx[c] = 0.0
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    bx["played"] = ((bx["dnp"] == 0) & (bx["min"] > 0)).astype(int)
    bx["usg_raw"] = bx["fga"] + 0.44 * bx["fta"] + bx["tov"]

    # team-game aggregates
    pl = bx[bx["played"] == 1].copy()
    agg_cols = ["min", "pts", "reb", "ast", "oreb", "dreb", "fgm", "fga", "tpm", "tpa",
                "ftm", "fta", "tov", "stl", "blk", "pf", "usg_raw"]
    team = pl.groupby(["gid", "team"], as_index=False).agg(
        **{c: (c, "sum") for c in agg_cols},
        n_players=("pid", "nunique"),
        max_usg=("usg_raw", "max"),
    )
    # team meta (date/season/opp) & big minute share
    meta = pl.groupby(["gid", "team"], as_index=False).agg(
        date=("date", "first"), date_ord=("date_ord", "first"),
        season=("season", "first"), opp=("opp", "first"))
    big = pl.assign(_big=np.where(pl["posg"] == "C", pl["min"], 0.0),
                    _f=np.where(pl["posg"] == "F", pl["min"], 0.0),
                    _g=np.where(pl["posg"] == "G", pl["min"], 0.0)).groupby(
        ["gid", "team"], as_index=False)[["_big", "_f", "_g"]].sum()
    team = team.merge(meta, on=["gid", "team"], how="left").merge(big, on=["gid", "team"], how="left")
    team["team_tmin"] = team["min"].clip(lower=1.0)
    team["poss"] = team["fga"] + 0.44 * team["fta"] - team["oreb"] + team["tov"]
    team["pace"] = team["poss"] * 240.0 / team["team_tmin"]
    team["fg_pct"] = (team["fgm"] / team["fga"].replace(0, np.nan)).fillna(0.0)
    team["efg"] = ((team["fgm"] + 0.5 * team["tpm"]) / team["fga"].replace(0, np.nan)).fillna(0.0)
    team["ast_per_fgm"] = (team["ast"] / team["fgm"].replace(0, np.nan)).fillna(0.0)
    team["three_pa_rate"] = (team["tpa"] / team["fga"].replace(0, np.nan)).fillna(0.0)
    team["fta_rate"] = (team["fta"] / team["poss"].replace(0, np.nan)).fillna(0.0)
    team["own_miss"] = (team["fga"] - team["fgm"]).clip(lower=1.0)
    team["big_min_share"] = (team["_big"] / team["team_tmin"]).fillna(0.0)
    team["f_min_share"] = (team["_f"] / team["team_tmin"]).fillna(0.0)
    team["g_min_share"] = (team["_g"] / team["team_tmin"]).fillna(0.0)
    team["usage_conc"] = (team["max_usg"] / team["usg_raw"].replace(0, np.nan)).fillna(0.0)
    # merge team_height from nba_factors team_games if available
    try:
        tgf = pd.read_pickle(TG_PATH).copy()
        tgf["gid"] = tgf["gid"].astype(str)
        tgf["team"] = tgf["team"].map(norm_team)
        if "team_height" in tgf.columns:
            hmap = tgf.drop_duplicates(["gid", "team"])[["gid", "team", "team_height"]]
            team = team.merge(hmap, on=["gid", "team"], how="left")
        else:
            team["team_height"] = np.nan
    except Exception:
        team["team_height"] = np.nan

    # opponent own stats merge
    own_cols = ["gid", "team", "fga", "fgm", "oreb", "dreb", "ast", "tov", "tpm", "tpa",
                "poss", "pace", "own_miss", "fg_pct", "efg", "ast_per_fgm", "three_pa_rate",
                "big_min_share", "team_height"]
    opp = team[own_cols].rename(columns={c: "o_" + c for c in own_cols if c not in ("gid", "team")})
    opp = opp.rename(columns={"team": "opp"})
    team = team.merge(opp, on=["gid", "opp"], how="left")
    for c in ["o_fga", "o_fgm", "o_oreb", "o_dreb", "o_ast", "o_tov", "o_tpm", "o_tpa",
              "o_poss", "o_pace", "o_own_miss", "o_fg_pct", "o_efg", "o_ast_per_fgm",
              "o_three_pa_rate", "o_big_min_share", "o_team_height"]:
        team[c] = pd.to_numeric(team.get(c), errors="coerce").fillna(0.0)
    team["oreb_rate"] = (team["oreb"] / (team["oreb"] + team["o_dreb"]).clip(lower=1)).clip(0, 1)
    team["dreb_rate"] = (team["dreb"] / (team["dreb"] + team["o_oreb"]).clip(lower=1)).clip(0, 1)
    team["def_ast_per_fgm"] = team["o_ast_per_fgm"]
    team["def_fg_pct"] = team["o_fg_pct"]
    team["def_efg"] = team["o_efg"]
    team["def_3pa_rate"] = team["o_three_pa_rate"]
    team["def_2pa_rate"] = (1.0 - team["o_three_pa_rate"]).clip(0, 1)
    team["def_oreb_allowed_rate"] = (team["o_oreb"] / (team["o_oreb"] + team["dreb"]).clip(lower=1)).clip(0, 1)
    team["def_dreb_rate"] = (team["o_dreb"] / (team["o_dreb"] + team["oreb"]).clip(lower=1)).clip(0, 1)
    team["def_blk_rate"] = team["blk"] / team["o_fga"].clip(lower=1)
    # rest days
    team = team.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    team["rest_days"] = team.groupby("team", sort=False)["date_ord"].diff().fillna(7.0).clip(0, 14)
    team["b2b"] = (team["rest_days"] <= 1).astype(float)

    roll_src = {
        "t_pace10": "pace", "t_fga10": "fga", "t_fg_pct10": "fg_pct", "t_miss_e10": "own_miss",
        "t_oreb_rate10": "oreb_rate", "t_dreb_rate10": "dreb_rate",
        "t_ast_per_fgm10": "ast_per_fgm", "t_efg10": "efg", "t_3pa_rate10": "three_pa_rate",
        "t_fta_rate10": "fta_rate", "t_big_min_share10": "big_min_share",
        "t_usage_conc10": "usage_conc", "t_height10": "team_height",
        "t_def_fg_pct10": "def_fg_pct", "t_def_efg10": "def_efg",
        "t_def_3pa_rate10": "def_3pa_rate", "t_def_2pa_rate10": "def_2pa_rate",
        "t_def_ast_per_fgm10": "def_ast_per_fgm", "t_def_blk_rate10": "def_blk_rate",
        "t_def_oreb_allowed10": "def_oreb_allowed_rate", "t_def_dreb10": "def_dreb_rate",
        "t_def_pace10": "o_pace", "t_def_miss10": "o_own_miss",
    }
    for out_c, src in roll_src.items():
        team[out_c] = roll_shift(team, "team", src, win=10, minp=3)

    tkeep = ["gid", "team", "rest_days", "b2b"] + list(roll_src.keys())
    tctx = team[tkeep].copy()
    opp_tctx = tctx[["gid", "team"] + list(roll_src.keys())].copy()
    opp_tctx = opp_tctx.rename(columns={"team": "opp",
                                        **{c: "o_" + c for c in roll_src.keys()}})
    # merge into player rows
    feat = bx.copy()
    feat = feat.merge(tctx, on=["gid", "team"], how="left")
    feat = feat.merge(opp_tctx, on=["gid", "opp"], how="left")

    # teammate-out proxy (lagged: priority rotation players missing the previous game)
    log("  computing lagged teammate-out proxy ...")
    team_sorted = bx.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    out_map = {}
    for tm, grp in team_sorted.groupby("team", sort=False):
        gids = list(dict.fromkeys(grp["gid"].tolist()))
        gidx = {g: i for i, g in enumerate(gids)}
        T = len(gids)
        played_roster = {}
        min_arrays = {}
        rows_by_gid = {}
        for g, gg in grp.groupby("gid", sort=False):
            plg = gg[gg["played"] == 1]
            played_roster[g] = set(plg["pid"].astype(str))
            rows_by_gid[g] = gg
            for pid, mm in zip(plg["pid"].astype(str), plg["min"].astype(float)):
                arr = min_arrays.setdefault(pid, np.full(T, np.nan))
                arr[gidx[g]] = mm
        prior_mean = {}
        for pid, arr in min_arrays.items():
            # mean min over games strictly before previous game (window of 10)
            prior_mean[pid] = pd.Series(arr).shift(2).rolling(10, min_periods=1).mean().to_numpy()
        for t_i in range(1, T):
            g = gids[t_i]
            prev_g = gids[t_i - 1]
            prev_played = played_roster.get(prev_g, set())
            rot = set()
            rot_min = {}
            for pid, pm in prior_mean.items():
                avg = pm[t_i]
                if np.isfinite(avg) and avg >= 20.0:
                    rot.add(pid)
                    rot_min[pid] = float(avg)
            out = rot - prev_played
            gg = rows_by_gid.get(g)
            if gg is None:
                continue
            for pid in gg["pid"].astype(str):
                oth = [p for p in out if p != pid]
                out_map[(g, pid)] = (
                    float(len(oth)),
                    float(sum(rot_min.get(p, 0.0) for p in oth)),
                    float(max([rot_min.get(p, 0.0) for p in oth], default=0.0)),
                )
    out_df = pd.DataFrame([
        dict(gid=g, pid=p, teammate_out_count=v[0], teammate_out_min=v[1],
             teammate_out_max=v[2]) for (g, p), v in out_map.items()
    ])
    feat = feat.merge(out_df, on=["gid", "pid"], how="left")
    for c in ["teammate_out_count", "teammate_out_min", "teammate_out_max"]:
        feat[c] = pd.to_numeric(feat.get(c), errors="coerce").fillna(0.0)
    feat["teammate_out_prev"] = (feat["teammate_out_count"] > 0).astype(float)

    # player rolling features (played rows only), strictly shift(1)
    log("  computing player prior rolling features ...")
    # team totals for shares
    tt = team[["gid", "team", "reb", "ast", "oreb", "dreb", "min", "usg_raw"]].copy()
    tt = tt.rename(columns={"reb": "t_reb", "ast": "t_ast", "oreb": "t_oreb", "dreb": "t_dreb",
                            "min": "t_min", "usg_raw": "t_usg"})
    p2 = feat[feat["played"] == 1].copy()
    p2 = p2.merge(tt, on=["gid", "team"], how="left")
    for c in ["t_reb", "t_ast", "t_oreb", "t_dreb", "t_min", "t_usg"]:
        p2[c] = pd.to_numeric(p2[c], errors="coerce").fillna(1.0)
    p2["reb_share"] = p2["reb"] / p2["t_reb"].clip(lower=1)
    p2["ast_share"] = p2["ast"] / p2["t_ast"].clip(lower=1)
    p2["oreb_share"] = p2["oreb"] / p2["t_oreb"].clip(lower=1)
    p2["dreb_share"] = p2["dreb"] / p2["t_dreb"].clip(lower=1)
    p2["usg_share"] = p2["usg_raw"] / p2["t_usg"].clip(lower=1)
    p2["min_share"] = p2["min"] / p2["t_min"].clip(lower=1)
    p2["reb36"] = 36.0 * p2["reb"] / p2["min"].clip(lower=1)
    p2["ast36"] = 36.0 * p2["ast"] / p2["min"].clip(lower=1)
    p2["fgm_rate"] = p2["fgm"] / p2["fga"].clip(lower=1)
    p2["sort_idx"] = np.arange(len(p2))
    p2 = p2.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    pfeat = p2[["gid", "pid"]].copy()
    roll_defs = [
        ("p_min10", "min", 10), ("p_min5", "min", 5), ("p_reb10", "reb", 10),
        ("p_ast10", "ast", 10), ("p_oreb10", "oreb", 10), ("p_dreb10", "dreb", 10),
        ("p_fga10", "fga", 10), ("p_min_share10", "min_share", 10),
        ("p_reb_share10", "reb_share", 10), ("p_ast_share10", "ast_share", 10),
        ("p_oreb_share10", "oreb_share", 10), ("p_dreb_share10", "dreb_share", 10),
        ("p_usage_share10", "usg_share", 10), ("p_reb36_10", "reb36", 10),
        ("p_ast36_10", "ast36", 10), ("p_fgm_rate10", "fgm_rate", 10),
        ("p_reb10_sd", "reb", 10), ("p_ast10_sd", "ast", 10),
    ]
    p2["sort_idx"] = p2["sort_idx"].to_numpy()
    for name, col, win in roll_defs:
        s = pd.to_numeric(p2[col], errors="coerce")
        sh = s.groupby(p2["pid"], sort=False).shift(1)
        r = sh.groupby(p2["pid"], sort=False).rolling(win, min_periods=(3 if name.endswith("_sd") else 2))
        vals = r.std(ddof=1) if name.endswith("_sd") else r.mean()
        vals.index = vals.index.droplevel(0)
        pfeat[name] = vals.reindex(p2.index).to_numpy(float)
    pfeat["prior_n"] = p2.groupby("pid", sort=False).cumcount()
    pfeat["sort_idx"] = p2["sort_idx"].to_numpy()
    feat = feat.merge(pfeat, on=["gid", "pid"], how="left")
    feat["p_min_proj"] = (0.65 * feat["p_min10"] + 0.35 * feat["p_min5"])
    feat["p_min_proj"] = feat["p_min_proj"].fillna(feat["p_min10"]).fillna(24.0)

    # PBP parse & features
    pbp_team, pbp_player, pbp_gids = parse_pbp()
    if len(pbp_team):
        pbp_team = pbp_team.copy()
        pbp_team["date_ord"] = pd.to_datetime(pbp_team["date_et"], errors="coerce").map(
            lambda d: d.toordinal() if pd.notna(d) else np.nan)
        pbp_team = pbp_team[pbp_team["date_ord"].notna()].copy()
        pbp_team["date_ord"] = pbp_team["date_ord"].astype(int)
        pbp_team["team"] = pbp_team["team"].map(norm_team)
        # opponent team in same game
        g_teams = pbp_team.groupby("gid")["team"].agg(lambda s: list(dict.fromkeys(s)))
        opp_lookup = {}
        for gid, ts in g_teams.items():
            if len(ts) >= 2:
                for tm in ts:
                    other = [t for t in ts if t != tm]
                    if other:
                        opp_lookup[(gid, tm)] = other[0]
        pbp_team["opp"] = [opp_lookup.get((g, t), "") for g, t in zip(pbp_team["gid"], pbp_team["team"])]
        # opponent offense rim stats in same game -> this team's defense allowed
        om = pbp_team[["gid", "team", "rim_fga", "rim_fgm", "rim_ast_fgm"]].rename(
            columns={"team": "opp", "rim_fga": "opp_rim_fga", "rim_fgm": "opp_rim_fgm",
                     "rim_ast_fgm": "opp_rim_ast_fgm"})
        pbp_team = pbp_team.merge(om, on=["gid", "opp"], how="left")
        pbp_team["def_rim_fg"] = (pbp_team["opp_rim_fgm"] / pbp_team["opp_rim_fga"].replace(0, np.nan))
        pbp_team["def_rim_ast_rate"] = (pbp_team["opp_rim_ast_fgm"] / pbp_team["opp_rim_fgm"].replace(0, np.nan))
        pbp_team["def_rim_fga_rate"] = (pbp_team["opp_rim_fga"] / 90.0)
        for c in ["def_rim_fg", "def_rim_ast_rate", "def_rim_fga_rate"]:
            pbp_team[c] = pd.to_numeric(pbp_team[c], errors="coerce")
        pbp_team = pbp_team.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
        for out_c, src in [("pit_def_rim_fg10", "def_rim_fg"), ("pit_def_rim_ast_rate10", "def_rim_ast_rate"),
                           ("pit_def_rim_fga_rate10", "def_rim_fga_rate")]:
            pbp_team[out_c] = pbp_team.groupby("team", sort=False)[src].transform(
                lambda x: x.shift(1).rolling(10, min_periods=3).mean())
        pbp_tkeep = pbp_team[["gid", "team", "pit_def_rim_fg10", "pit_def_rim_ast_rate10",
                              "pit_def_rim_fga_rate10"]].copy()
        pbp_opp = pbp_tkeep.rename(columns={"team": "opp", "pit_def_rim_fg10": "opp_pbp_rim_fg10",
                                            "pit_def_rim_ast_rate10": "opp_pbp_rim_ast_rate10",
                                            "pit_def_rim_fga_rate10": "opp_pbp_rim_fga_rate10"})
        feat = feat.merge(pbp_opp, on=["gid", "opp"], how="left")
    else:
        for c in ["opp_pbp_rim_fg10", "opp_pbp_rim_ast_rate10", "opp_pbp_rim_fga_rate10"]:
            feat[c] = np.nan
    # player PBP assist context
    if len(pbp_player):
        pp = pbp_player.copy()
        pp["pid"] = pp["pid"].astype(str)
        pp["pbp_ast_rim_share"] = pp["pbp_ast_rim"] / (pp["pbp_ast"] + 0.5)
        pp["pbp_ast_3_share"] = pp["pbp_ast_3"] / (pp["pbp_ast"] + 0.5)
        pp["pbp_ast_rim_share"] = pd.to_numeric(pp.get("pbp_ast_rim_share"), errors="coerce").fillna(0.0)
        pp["pbp_ast_3_share"] = pd.to_numeric(pp.get("pbp_ast_3_share"), errors="coerce").fillna(0.0)
        # include zero-assist player rows for games with PBP
        base_pl = feat[feat["played"] == 1][["gid", "pid"]].copy()
        base_pl = base_pl[base_pl["gid"].isin(pbp_gids)]
        base_pl = base_pl.merge(pp[["gid", "pid", "pbp_ast", "pbp_ast_rim", "pbp_ast_3",
                                    "pbp_ast_rim_share", "pbp_ast_3_share"]],
                                on=["gid", "pid"], how="left")
        for c in ["pbp_ast", "pbp_ast_rim", "pbp_ast_3", "pbp_ast_rim_share", "pbp_ast_3_share"]:
            base_pl[c] = pd.to_numeric(base_pl.get(c), errors="coerce").fillna(0.0)
        # use date from feat via merge
        dmap = feat.drop_duplicates(["gid", "pid"])[["gid", "pid", "date_ord"]]
        base_pl = base_pl.merge(dmap, on=["gid", "pid"], how="left")
        base_pl = base_pl.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
        pbp_roll = base_pl[["gid", "pid"]].copy()
        for out_c, src in [("pbp_ast10", "pbp_ast"), ("pbp_ast_rim10", "pbp_ast_rim"),
                           ("pbp_ast_rim_share10", "pbp_ast_rim_share"),
                           ("pbp_ast_3_share10", "pbp_ast_3_share")]:
            pbp_roll[out_c] = base_pl.groupby("pid", sort=False)[src].transform(
                lambda x: x.shift(1).rolling(10, min_periods=2).mean())
        feat = feat.merge(pbp_roll, on=["gid", "pid"], how="left")
    else:
        for c in ["pbp_ast10", "pbp_ast_rim10", "pbp_ast_rim_share10", "pbp_ast_3_share10"]:
            feat[c] = np.nan

    # derived mechanism features
    feat["is_G"] = (feat["posg"] == "G").astype(float)
    feat["is_F"] = (feat["posg"] == "F").astype(float)
    feat["is_C"] = (feat["posg"] == "C").astype(float)
    feat["own_miss_e10"] = pd.to_numeric(feat.get("t_miss_e10"), errors="coerce").fillna(45.0)
    feat["opp_miss_e10"] = pd.to_numeric(feat.get("o_t_miss_e10"), errors="coerce").fillna(45.0)
    feat["t_pace10"] = pd.to_numeric(feat.get("t_pace10"), errors="coerce").fillna(100.0)
    feat["opp_pace10"] = pd.to_numeric(feat.get("o_t_pace10"), errors="coerce").fillna(100.0)
    feat["opp_big_min_share10"] = pd.to_numeric(feat.get("o_t_big_min_share10"), errors="coerce").fillna(0.18)
    feat["opp_oreb_rate10"] = pd.to_numeric(feat.get("o_t_oreb_rate10"), errors="coerce").fillna(0.25)
    feat["opp_dreb_rate10"] = pd.to_numeric(feat.get("o_t_dreb_rate10"), errors="coerce").fillna(0.75)
    feat["opp_height10"] = pd.to_numeric(feat.get("o_t_height10"), errors="coerce").fillna(0.0)
    feat["team_efg10"] = pd.to_numeric(feat.get("t_efg10"), errors="coerce").fillna(0.52)
    feat["t_usage_conc10"] = pd.to_numeric(feat.get("t_usage_conc10"), errors="coerce").fillna(0.30)
    feat["team_ast_per_fgm10"] = pd.to_numeric(feat.get("t_ast_per_fgm10"), errors="coerce").fillna(0.60)
    feat["team_fga10"] = pd.to_numeric(feat.get("t_fga10"), errors="coerce").fillna(85.0)
    feat["team_fg_pct10"] = pd.to_numeric(feat.get("t_fg_pct10"), errors="coerce").fillna(0.47)
    feat["opp_drop_proxy"] = (
        pd.to_numeric(feat.get("o_t_def_ast_per_fgm10"), errors="coerce").fillna(0.60) *
        pd.to_numeric(feat.get("o_t_def_2pa_rate10"), errors="coerce").fillna(0.65))
    feat["reb_chances"] = ((feat["own_miss_e10"] + feat["opp_miss_e10"]) *
                           0.5 * (feat["t_pace10"] + feat["opp_pace10"]) / 100.0)
    feat["p_reb_share10"] = pd.to_numeric(feat.get("p_reb_share10"), errors="coerce").fillna(0.0)
    feat["p_ast_share10"] = pd.to_numeric(feat.get("p_ast_share10"), errors="coerce").fillna(0.0)
    feat["p_oreb_share10"] = pd.to_numeric(feat.get("p_oreb_share10"), errors="coerce").fillna(0.0)
    feat["p_dreb_share10"] = pd.to_numeric(feat.get("p_dreb_share10"), errors="coerce").fillna(0.0)
    feat["pot_ast_proxy"] = (feat["team_ast_per_fgm10"] * feat["p_ast_share10"] *
                             feat["team_fga10"] * feat["team_fg_pct10"])
    feat["opp_smallball"] = (1.0 - feat["opp_big_min_share10"]).clip(0, 1)
    feat["reb_chances_x_share"] = feat["reb_chances"] * feat["p_reb_share10"]
    feat["reb_tout_x_share"] = feat["teammate_out_min"] * feat["p_reb_share10"]
    feat["reb_smallball_x_share"] = feat["opp_smallball"] * (feat["is_C"] + 0.5 * feat["is_F"]) * feat["p_reb_share10"]
    feat["ast_pot_x_pace"] = feat["pot_ast_proxy"] * (feat["t_pace10"] / 100.0)
    feat["ast_efg_x_pace_share"] = feat["team_efg10"] * feat["p_ast_share10"] * (feat["t_pace10"] / 100.0)
    feat["ast_drop_x_share"] = feat["opp_drop_proxy"] * feat["p_ast_share10"]
    feat["ast_usage_x_share"] = feat["t_usage_conc10"] * feat["p_ast_share10"]
    feat["cand_reb_chances_x_share"] = feat["reb_chances_x_share"]
    feat["cand_reb_tout_x_share"] = feat["reb_tout_x_share"]
    feat["cand_reb_smallball_x_share"] = feat["reb_smallball_x_share"]
    feat["cand_reb_oreb_channel"] = feat["own_miss_e10"] * feat["p_oreb_share10"] * (feat["t_pace10"] / 100.0)
    feat["cand_reb_dreb_channel"] = feat["opp_miss_e10"] * feat["p_dreb_share10"] * (feat["t_pace10"] / 100.0)
    feat["cand_ast_pot_x_pace"] = feat["ast_pot_x_pace"]
    feat["cand_ast_efg_x_pace_share"] = feat["ast_efg_x_pace_share"]
    feat["cand_ast_drop_x_share"] = feat["ast_drop_x_share"]
    feat["cand_ast_usage_x_share"] = feat["ast_usage_x_share"]
    feat["opp_pbp_rim_fg10"] = pd.to_numeric(feat.get("opp_pbp_rim_fg10"), errors="coerce")
    feat["opp_pbp_rim_ast_rate10"] = pd.to_numeric(feat.get("opp_pbp_rim_ast_rate10"), errors="coerce")
    feat["pbp_ast_rim_share10"] = pd.to_numeric(feat.get("pbp_ast_rim_share10"), errors="coerce")
    feat["cand_pbp_drop_x_reb_share"] = feat["opp_pbp_rim_fg10"] * feat["p_reb_share10"]
    feat["cand_pbp_reb_rim_share"] = feat["opp_pbp_rim_ast_rate10"] * feat["p_reb_share10"]
    feat["cand_pbp_drop_x_ast_share"] = feat["opp_pbp_rim_fg10"] * feat["p_ast_share10"]
    feat["cand_pbp_ast_rim_share"] = feat["pbp_ast_rim_share10"]
    feat["actual_reb"] = feat["reb"]
    feat["actual_ast"] = feat["ast"]
    # ensure numeric core columns
    for c in ["p_reb10", "p_ast10", "p_reb_share10", "p_ast_share10", "p_min10", "p_min5",
              "p_min_proj", "prior_n", "teammate_out_min", "teammate_out_count"]:
        feat[c] = pd.to_numeric(feat.get(c), errors="coerce")
    log(f"feature panel: rows={len(feat):,}, gids={feat['gid'].nunique():,}, seasons={feat['season'].value_counts().to_dict()}")
    pbp_cov = {}
    for s in HIST_SEASONS + ["2026-27"]:
        sub = feat[(feat["season"] == s) & (feat["played"] == 1)]
        pbp_cov[s] = float(sub["opp_pbp_rim_fg10"].notna().mean()) if len(sub) else None
    log(f"PBP feature coverage by season: {pbp_cov}")
    try:
        feat.to_parquet(cache, index=False)
        log(f"cached feature panel to {cache.name}")
    except Exception as e:
        log(f"feature cache write failed: {e}")
    return feat, pbp_cov


# ===========================================================================
# 3. Historical book ladders (real-vig consensus_main + odds_hist alt)
# ===========================================================================
def load_hist_panel(feat):
    log("loading historical normal lines (consensus_main) and odds_hist high-alt ladders ...")
    legs = pd.read_parquet(LEGS_PATH, columns=["sport", "season", "date", "gid", "entity",
                                               "market", "side", "line", "ask", "fair",
                                               "hit", "price_source"])
    audit = {
        "total_rows": int(len(legs)),
        "translated_main_fair_rows_available": int(((legs["sport"] == "NBA") &
                                                    (legs["price_source"] == "translated_main_fair")).sum()),
        "consensus_main_rows": int(((legs["sport"] == "NBA") &
                                    (legs["price_source"] == "consensus_main")).sum()),
        "translated_main_fair_used": 0,
    }
    p = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main") &
             (legs["side"].astype(str).str.upper() == "YES") &
             (legs["market"].isin(MARKETS))].copy()
    for c in ["fair", "ask", "line", "hit"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p = p[p["fair"].between(1e-4, 1 - 1e-4) & p["ask"].between(1e-4, 1 - 1e-4) &
          p["line"].notna() & p["hit"].isin([0.0, 1.0])].copy()
    audit["fair_eq_ask_rate_pre"] = float((p["fair"] - p["ask"]).abs().le(1e-9).mean()) if len(p) else None
    p = p[(p["fair"] - p["ask"]).abs() > 1e-9].copy()
    p["spread"] = (p["ask"] - p["fair"]).abs()
    p = p[p["spread"] <= SPREAD_HIST_MAX].copy()
    p["date"] = p["date"].astype(str).str[:10]
    p = p[~p["date"].map(ex_date)].copy()
    p["gid"] = p["gid"].astype(str)
    p["nn"] = p["entity"].map(norm_name)
    b = pd.read_parquet(BASE_PATH, columns=["event_id", "gid", "pid", "player", "stat", "line",
                                            "team", "opp", "season", "date_et", "actual", "min"]).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    b["stat"] = b["stat"].astype(str).str.lower()
    bmap = b.drop_duplicates(["gid", "nn", "stat", "line"])
    x = p.merge(bmap[["gid", "nn", "stat", "line", "pid", "team", "opp", "season"]].rename(
                    columns={"season": "season_base"}),
                left_on=["gid", "nn", "market", "line"],
                right_on=["gid", "nn", "stat", "line"], how="left")
    x["season"] = x["season_base"].where(x["season_base"].notna(), x["season"])
    audit["main_base_join_match_rate"] = float(x["pid"].notna().mean()) if len(x) else None
    x = x[x["pid"].notna()].copy()
    x["pid"] = x["pid"].astype(str)
    x["market"] = x["market"].astype(str)
    x["p_market"] = np.clip(pd.to_numeric(x["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    x["ask_price"] = np.clip(pd.to_numeric(x["ask"], errors="coerce"), 1e-4, 1 - 1e-4)
    x["line"] = pd.to_numeric(x["line"], errors="coerce")
    x["y"] = pd.to_numeric(x["hit"], errors="coerce")
    x["team"] = x["team"].map(norm_team)
    x["opp"] = x["opp"].map(norm_team)
    x["rung_family"] = "normal"
    x["source"] = "consensus_main"
    x["price_source"] = "consensus_main"
    x["vig_half"] = x["ask_price"] - x["p_market"]
    x["nbooks"] = np.nan
    x["season"] = x["season"].astype(str)
    x = x[["gid", "pid", "date", "season", "market", "line", "y", "p_market", "ask_price",
           "rung_family", "source", "price_source", "vig_half", "nbooks", "team", "opp"]].copy()
    # join feature panel
    fcols = [c for c in feat.columns if c not in ("date", "season", "team", "opp", "posg")]
    f2 = feat[["gid", "pid", "posg", "played", "actual_reb", "actual_ast", "p_min_proj", "prior_n"] +
              [c for c in fcols if c not in ("gid", "pid", "posg", "played", "actual_reb", "actual_ast",
                                             "p_min_proj", "prior_n")]].copy()
    f2 = f2.drop_duplicates(["gid", "pid"])
    x = x.merge(f2, on=["gid", "pid"], how="left")
    x = x[x["prior_n"].fillna(0) >= MIN_PRIOR_GAMES].copy()
    x = x[x["p_min_proj"].fillna(24) > 18.0].copy()
    x["actual_count"] = np.where(x["market"] == "reb", x["actual_reb"], x["actual_ast"])
    x["y"] = (x["actual_count"] > x["line"]).astype(float)
    audit["main_featured_rows"] = int(len(x))
    audit["main_by_season"] = {str(k): int(v) for k, v in x["season"].value_counts().items()}
    main_line_map = {}
    for r in x.itertuples(index=False):
        main_line_map[(str(r.gid), str(r.pid), str(r.market))] = float(r.line)

    # odds_hist high-alt ladders
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    raw = pd.read_sql_query(
        "SELECT event_id,commence_time,book,market,player,line,over_price,under_price,snapshot_ts "
        "FROM prop_lines WHERE sport='basketball_nba' AND "
        "((market='player_rebounds' AND line>=9.5) OR (market='player_assists' AND line>=7.5))", con)
    con.close()
    audit["odds_hist_raw_rows"] = int(len(raw))
    raw["ct"] = pd.to_datetime(raw["commence_time"], utc=True, errors="coerce")
    raw["st"] = pd.to_datetime(raw["snapshot_ts"], utc=True, errors="coerce")
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw = raw[raw["ct"].notna() & raw["st"].notna() & raw["line"].notna() & (raw["st"] < raw["ct"])].copy()
    raw = raw[raw["line"] % 1 != 0].copy()
    # last snapshot per book
    raw = raw.sort_values("st").groupby(["event_id", "player", "market", "line", "book"],
                                        as_index=False).tail(1)
    op = pd.to_numeric(raw["over_price"], errors="coerce").to_numpy(float)
    up = pd.to_numeric(raw["under_price"], errors="coerce").to_numpy(float)
    p_over = np.where(op > 0, 100.0 / (op + 100.0), -op / (-op + 100.0))
    p_under = np.where(up > 0, 100.0 / (up + 100.0), -up / (-up + 100.0))
    raw["p_over"] = p_over
    raw["p_under"] = p_under
    ok = np.isfinite(raw["p_over"]) & np.isfinite(raw["p_under"]) & (raw["p_over"] > 0) & (raw["p_under"] > 0)
    raw = raw[ok].copy()
    raw["q_nv_over"] = raw["p_over"] / (raw["p_over"] + raw["p_under"])
    raw["vig_half"] = raw["p_over"] - raw["q_nv_over"]
    g = raw.groupby(["event_id", "player", "market", "line"], as_index=False).agg(
        nbooks=("book", "nunique"), fair=("q_nv_over", "median"),
        ask=("p_over", "median"), vig=("vig_half", "median"))
    audit["odds_hist_collapsed_all"] = int(len(g))
    g = g[(g["nbooks"] >= 2) & g["fair"].between(1e-4, 1 - 1e-4) &
          g["ask"].between(1e-4, 1 - 1e-4) & (g["vig"] <= SPREAD_MAX)].copy()
    audit["odds_hist_collapsed_realvig"] = int(len(g))
    g["stat"] = g["market"].map({"player_rebounds": "reb", "player_assists": "ast"})
    # map event -> gid/date/season via fs_nba_base event_id
    emap = b.dropna(subset=["event_id"]).drop_duplicates("event_id")[["event_id", "gid", "date_et", "season"]].copy()
    emap["event_id"] = emap["event_id"].astype(str)
    g["event_id"] = g["event_id"].astype(str)
    g = g.merge(emap, on="event_id", how="left")
    audit["odds_hist_event_map_rate"] = float(g.drop_duplicates("event_id")["gid"].notna().mean()) if len(g) else None
    g = g[g["gid"].notna()].copy()
    g["gid"] = g["gid"].astype(str)
    g["date"] = g["date_et"].astype(str).str[:10]
    g["season"] = g["season"].astype(str)
    # player name maps per gid from base
    b2 = b.drop_duplicates(["gid", "player", "pid"])[["gid", "pid", "player"]].copy()
    b2["nn"] = b2["player"].map(norm_name)
    b2["sk"] = b2["nn"].map(sorted_key)
    b2["lk"] = b2["nn"].map(last_key)
    exact_map = {}
    sorted_map = {}
    last_map = {}
    for r in b2.itertuples(index=False):
        exact_map.setdefault((r.gid, r.nn), r.pid)
        sorted_map.setdefault((r.gid, r.sk), r.pid)
        last_map.setdefault((r.gid, r.lk), set()).add(r.pid)
    g["nn"] = g["player"].map(norm_name)
    g["sk"] = g["nn"].map(sorted_key)
    g["lk"] = g["nn"].map(last_key)
    pids = []
    for r in g.itertuples(index=False):
        pid = exact_map.get((r.gid, r.nn))
        if pid is None:
            pid = sorted_map.get((r.gid, r.sk))
        if pid is None:
            cand = last_map.get((r.gid, r.lk), set())
            if len(cand) == 1:
                pid = next(iter(cand))
        pids.append(pid)
    g["pid"] = pids
    audit["odds_hist_player_map_rate"] = float(g["pid"].notna().mean()) if len(g) else None
    g = g[g["pid"].notna()].copy()
    g["pid"] = g["pid"].astype(str)
    # drop rows equal to main line to avoid overlap/double count
    keep = []
    for r in g.itertuples(index=False):
        ml = main_line_map.get((str(r.gid), str(r.pid), str(r.stat)))
        keep.append(ml is None or abs(float(r.line) - float(ml)) > 1e-6)
    g = g[np.asarray(keep, bool)].copy()
    g["p_market"] = np.clip(g["fair"].astype(float), 1e-4, 1 - 1e-4)
    g["ask_price"] = np.clip(g["ask"].astype(float), 1e-4, 1 - 1e-4)
    g["line"] = pd.to_numeric(g["line"], errors="coerce")
    g["market"] = g["stat"].astype(str)
    g["source"] = "odds_hist_realvig_high_alt"
    g["price_source"] = "odds_hist_realvig_high_alt"
    g["vig_half"] = g["vig"].astype(float)
    g["nbooks"] = g["nbooks"].astype(float)
    g = g[["gid", "pid", "date", "season", "market", "line", "p_market", "ask_price",
           "source", "price_source", "vig_half", "nbooks", "nn"]].copy()
    # rung family
    fam = []
    for r in g.itertuples(index=False):
        f = None
        for lab, lo, hi in RUNG_LABELS[r.market]:
            if lo - 1e-6 <= float(r.line) <= hi + 1e-6:
                f = lab
                break
        fam.append(f if f is not None else "other_high")
    g["rung_family"] = fam
    tmap = feat[["gid", "pid", "team", "opp"]].drop_duplicates(["gid", "pid"]).copy()
    g = g.merge(tmap, on=["gid", "pid"], how="left")
    g = g.merge(f2, on=["gid", "pid"], how="left")
    g = g[g["played"].fillna(0) == 1].copy()
    g = g[g["prior_n"].fillna(0) >= MIN_PRIOR_GAMES].copy()
    g = g[g["p_min_proj"].fillna(24) > 18.0].copy()
    g = g[~g["date"].map(ex_date)].copy()
    g["actual_count"] = np.where(g["market"] == "reb", g["actual_reb"], g["actual_ast"])
    g["y"] = (pd.to_numeric(g["actual_count"], errors="coerce") > g["line"]).astype(float)
    g["team"] = g["team"].map(norm_team)
    g["opp"] = g["opp"].map(norm_team)
    audit["high_alt_featured_rows"] = int(len(g))
    audit["high_alt_by_season"] = {str(k): int(v) for k, v in g["season"].value_counts().items()}
    audit["high_alt_by_family"] = {str(k): int(v) for k, v in g["rung_family"].value_counts().items()}
    # align columns
    common = ["gid", "pid", "date", "season", "market", "line", "y", "p_market", "ask_price",
              "rung_family", "source", "price_source", "vig_half", "nbooks", "team", "opp"]
    x["market"] = x["market"].astype(str)
    panel = pd.concat([x[common], g[common]], ignore_index=True)
    panel = panel[~panel["date"].map(ex_date)].copy()
    # attach features
    feat_cols = [c for c in feat.columns if c not in ("date", "season", "team", "opp", "posg")]
    f3 = feat[["gid", "pid", "posg", "played", "actual_reb", "actual_ast"] +
              [c for c in feat_cols if c not in ("gid", "pid", "posg", "played", "actual_reb", "actual_ast")]].copy()
    f3 = f3.drop_duplicates(["gid", "pid"])
    # avoid duplicate feature cols from x already joined; drop from panel then merge once
    extra_cols = [c for c in panel.columns if c not in common]
    panel = panel.drop(columns=extra_cols, errors="ignore")
    panel = panel.merge(f3, on=["gid", "pid"], how="left")
    panel["actual_count"] = np.where(panel["market"] == "reb", panel["actual_reb"], panel["actual_ast"])
    panel["y"] = (pd.to_numeric(panel["actual_count"], errors="coerce") > panel["line"]).astype(float)
    panel = panel[(panel["prior_n"].fillna(0) >= MIN_PRIOR_GAMES) &
                  (panel["p_min_proj"].fillna(24) > 18.0)].copy()
    # ensure unique rows per fold/gid/pid/market/line (main vs alt already separated)
    panel["season"] = panel["season"].astype(str)
    panel["date"] = panel["date"].astype(str).str[:10]
    audit["featured_rows"] = int(len(panel))
    audit["by_season"] = {str(k): int(v) for k, v in panel["season"].value_counts().items()}
    audit["by_market_family"] = {f"{k[0]}|{k[1]}": int(v) for k, v in panel.groupby(["market", "rung_family"]).size().items()}
    audit["gid_unique"] = int(panel["gid"].nunique())
    log(f"hist panel: main={len(x):,}, high_alt={len(g):,}, combined={len(panel):,} "
        f"seasons={audit['by_season']}")
    return panel, audit


# ===========================================================================
# 4. F3 Dec-2026 Kalshi panel (ET slate_date, real asks, results)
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


def load_f3_panel(feat):
    log("building Dec-2026 F3 KXNBAREB / KXNBAAST real Kalshi panel ...")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes_res": list(res_map.values())})
    cov = {"quote_files": int(len(glob.glob(QUOTE_GLOB))),
           "results_finalized_binary": int(len(res_map))}
    con = duckdb.connect()
    con.register("res", res_df)
    cov["quote_rows"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    cov["quote_unique_legs"] = int(con.execute(
        f"SELECT count(DISTINCT ticker) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    cov["quote_et_dates"] = int(con.execute(
        f"""SELECT count(DISTINCT CAST(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE))
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)""").fetchone()[0])
    q = f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series IN ('KXNBAREB','KXNBAAST')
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
        entry["date_et"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        entry = entry[(entry["date_et"] >= "2026-12-01") & (entry["date_et"] <= "2026-12-31") &
                      ~entry["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["bid", "ask", "line", "minutes_to_tip"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry = entry.merge(res_df, on="ticker", how="inner")
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = pd.DataFrame()
    if len(yes) and len(no):
        x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date_et",
                 "minutes_to_tip", "yes_bid", "yes_ask", "y_yes_res"]].merge(
            no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
        x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
              (x["yes_ask"] - x["yes_bid"] >= 0) & (x["yes_ask"] - x["yes_bid"] <= SPREAD_MAX + 1e-9) &
              (x["no_ask"] - x["no_bid"] >= 0) & (x["no_ask"] - x["no_bid"] <= SPREAD_MAX + 1e-9)].copy()
        x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
        x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
        x["team_n"] = x["team"].map(norm_team)
        x["nn"] = x["player"].map(norm_name)
    cov["entry_tickers_paired"] = int(x["ticker"].nunique()) if len(x) else 0
    # map to box_all 2026-27 by gid+norm name (+ fallback sorted tokens / last name+team)
    bx = feat[feat["season"] == "2026-27"].copy()
    bx["gid"] = bx["gid"].astype(str)
    bx["nn"] = bx["name"].fillna("").map(norm_name)
    bx["sk"] = bx["nn"].map(sorted_key)
    bx["lk"] = bx["nn"].map(last_key)
    bx["team_n"] = bx["team"].map(norm_team)
    bmap_exact = {}
    bmap_sorted = {}
    bmap_last = {}
    for r in bx.drop_duplicates(["gid", "nn"]).itertuples(index=False):
        bmap_exact.setdefault((r.gid, r.nn), r)
        bmap_sorted.setdefault((r.gid, r.sk), r)
    for r in bx.itertuples(index=False):
        if r.lk:
            bmap_last.setdefault((r.gid, r.lk, r.team_n), r)
    rows = []
    n_unmatched = n_dnp = 0
    for r in x.itertuples(index=False):
        rr = bmap_exact.get((str(r.game_id), r.nn))
        if rr is None:
            rr = bmap_sorted.get((str(r.game_id), sorted_key(r.nn)))
        if rr is None:
            rr = bmap_last.get((str(r.game_id), last_key(r.nn), r.team_n))
        if rr is None:
            n_unmatched += 1
            continue
        if int(float(getattr(rr, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append(dict(
            gid=str(rr.gid), pid=str(rr.pid), date=str(r.date_et), season="2026-27",
            ticker=str(r.ticker), series=str(r.series), market="reb" if str(r.series) == "KXNBAREB" else "ast",
            line=float(r.line), player=str(r.player), nn=str(r.nn),
            team=norm_team(rr.team), opp=norm_team(rr.opp),
            game_key=str(r.game_key), game_id=str(r.game_id), y_yes=float(r.y_yes_res),
            yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            minutes_to_tip=float(r.minutes_to_tip),
            posg=str(getattr(rr, "posg", "F")), starter=int(float(getattr(rr, "starter", 0) or 0)),
            box_min=float(getattr(rr, "min", 0.0)), box_date=str(getattr(rr, "date", ""))[:10],
            played=int(getattr(rr, "played", 0))))
    f3 = pd.DataFrame(rows)
    cov["unmatched_box"] = int(n_unmatched)
    cov["dnp_excluded"] = int(n_dnp)
    cov["matched_box"] = int(len(f3))
    cov["et_mismatch_quote_vs_box"] = int((f3["date"] != f3["box_date"]).sum()) if len(f3) else 0
    if len(f3):
        cov["quote_high_rung_dates"] = int(f3["date"].nunique())
        cov["quote_high_rung_games"] = int(f3["gid"].nunique())
    # determine main line per player-game-market from matched rows
    f3["d50"] = (f3["mid_yes"] - 0.5).abs()
    main = (f3.sort_values(["date", "gid", "pid", "market", "d50", "line", "ticker"])
            .groupby(["date", "gid", "pid", "market"], sort=False).head(1)[
                ["date", "gid", "pid", "market", "line"]].rename(columns={"line": "main_line"}))
    f3 = f3.merge(main, on=["date", "gid", "pid", "market"], how="left")
    # attach features
    fcols = [c for c in feat.columns if c not in ("date", "season", "team", "opp", "posg")]
    f2 = feat[["gid", "pid", "posg", "played", "actual_reb", "actual_ast", "p_min_proj", "prior_n"] +
              [c for c in fcols if c not in ("gid", "pid", "posg", "played", "actual_reb", "actual_ast",
                                             "p_min_proj", "prior_n")]].copy()
    f2 = f2.drop_duplicates(["gid", "pid"])
    f3 = f3.merge(f2, on=["gid", "pid"], how="left")
    f3["date"] = f3["date"].astype(str)
    # rung family
    fam = []
    for r in f3.itertuples(index=False):
        ln = float(r.line)
        if abs(ln - float(r.main_line)) < 1e-6:
            fam.append("normal")
            continue
        lab = None
        for l2, lo, hi in RUNG_LABELS[r.market]:
            if lo - 1e-6 <= ln <= hi + 1e-6:
                lab = l2
                break
        fam.append(lab if lab is not None else "other_alt")
    f3["rung_family"] = fam
    f3 = f3[(f3["rung_family"] != "other_alt") & (f3["prior_n"].fillna(0) >= MIN_PRIOR_GAMES) &
            (f3["p_min_proj"].fillna(24) > 18.0)].copy()
    f3["actual_count"] = np.where(f3["market"] == "reb", f3["actual_reb"], f3["actual_ast"])
    f3["y"] = pd.to_numeric(f3["y_yes"], errors="coerce")
    # outcome consistency check vs box
    chk = f3[f3["actual_count"].notna()].copy()
    chk["y_box"] = (chk["actual_count"] > chk["line"]).astype(float)
    cov["outcome_box_agree"] = float((chk["y"] == chk["y_box"]).mean()) if len(chk) else None
    cov["featured_tickers"] = int(f3["ticker"].nunique())
    cov["featured_rows"] = int(len(f3))
    cov["featured_et_dates"] = int(f3["date"].nunique())
    cov["featured_games"] = int(f3["gid"].nunique())
    cov["featured_date_range"] = [str(f3["date"].min()), str(f3["date"].max())] if len(f3) else [None, None]
    cov["featured_by_series_family"] = {f"{k[0]}|{k[1]}": int(v) for k, v in f3.groupby(["series", "rung_family"]).size().items()}
    cov["high_rung_rows"] = int(f3["rung_family"].isin([x for m in MARKETS for x in HIGH_LABELS[m]]).sum())
    cov["high_rung_et_dates"] = int(f3.loc[f3["rung_family"].isin([x for m in MARKETS for x in HIGH_LABELS[m]]), "date"].nunique()) if len(f3) else 0
    cov["translated_main_fair_used"] = 0
    cov["nov28_29_excluded"] = True
    cov["coverage_gate"] = bool(cov["quote_et_dates"] >= 15 and cov["quote_unique_legs"] >= 23000 and
                                cov["featured_et_dates"] >= 15)
    log(f"F3 panel: matched_rows={len(f3):,} tickers={cov['featured_tickers']:,} "
        f"ET_dates={cov['featured_et_dates']} games={cov['featured_games']} "
        f"unmatched={n_unmatched} dnp={n_dnp} coverage_gate={cov['coverage_gate']}")
    return f3, cov, res_counts


# ===========================================================================
# 5. Count tail models (NB2 / Poisson-lognormal / hurdle) + market anchor
# ===========================================================================
def fit_poisson_glm(X, y, offset, l2=1e-3):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(offset, float)
    med = np.nanmedian(X, axis=0) if len(X) else np.zeros(X.shape[1])
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med[None, :])
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (Xi - mu) / sd

    def obj(w):
        z = np.clip(off + Xs @ w, -12.0, 12.0)
        m = np.exp(z)
        nll = float(np.sum(m - y * z) + 0.5 * l2 * np.sum(w * w))
        g = Xs.T @ (m - y) + l2 * w
        return nll, g

    res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B")
    return dict(w=np.asarray(res.x, float), mu=mu, sd=sd, med=med)


def apply_poisson_glm(model, X, offset):
    X = np.asarray(X, float)
    Xi = np.where(np.isfinite(X), X, model["med"][None, :])
    Xs = (Xi - model["mu"]) / model["sd"]
    off = np.asarray(offset, float)
    return np.exp(np.clip(off + Xs @ model["w"], -12.0, 12.0))


def fit_count_model(box_tr, market):
    d = box_tr[(box_tr["played"] == 1) &
               (box_tr["prior_n"].fillna(0) >= MIN_PRIOR_GAMES) &
               (box_tr["p_min_proj"].fillna(24) > 18.0) &
               (~box_tr["date"].map(ex_date))].copy()
    yname = "actual_reb" if market == "reb" else "actual_ast"
    base_col = "p_reb10" if market == "reb" else "p_ast10"
    y = pd.to_numeric(d[yname], errors="coerce").fillna(0.0).to_numpy(float)
    base = pd.to_numeric(d[base_col], errors="coerce").clip(lower=0.2).fillna(1.0).to_numpy(float)
    off = np.log(base)
    X = d[MEAN_FEATS[market]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mdl = fit_poisson_glm(X, y, off, l2=1e-3)
    mu = np.clip(apply_poisson_glm(mdl, X, off), 0.05, 45.0)
    # dispersion r: E[(y-mu)^2] = mu + mu^2/r
    num = float(np.sum(mu * mu))
    den = float(np.sum((y - mu) ** 2 - mu))
    r = float(np.clip(num / max(den, 1e-3), 0.3, 100.0))
    p0_emp = float(np.mean(y == 0))
    p0_nb2 = float(np.mean((r / (r + mu)) ** r))
    pi0 = float(np.clip((p0_emp - p0_nb2) / max(1.0 - p0_nb2, 1e-6), 0.0, 0.45))
    sigma2 = float(np.clip(np.log1p(1.0 / max(r, 0.3)), 0.01, 1.5))
    info = dict(market=market, n_fit=int(len(d)), r=r, pi0=pi0, sigma2=sigma2,
                p0_emp=p0_emp, p0_nb2=p0_nb2,
                mean_actual=float(np.mean(y)), mean_mu=float(np.mean(mu)))
    return dict(glm=mdl, r=r, pi0=pi0, sigma2=sigma2, base_col=base_col, market=market, info=info)


def _compute_mu(model, df):
    base = pd.to_numeric(df[model["base_col"]], errors="coerce").clip(lower=0.2).fillna(1.0).to_numpy(float)
    X = df[MEAN_FEATS[model["market"]]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    return np.clip(apply_poisson_glm(model["glm"], X, np.log(base)), 0.05, 45.0)


PL_NODES, PL_WEIGHTS = None, None


def _pl_nodes():
    global PL_NODES, PL_WEIGHTS
    if PL_NODES is None:
        nodes, weights = np.polynomial.hermite.hermgauss(15)
        PL_NODES = np.sqrt(2.0) * nodes
        PL_WEIGHTS = weights / np.sqrt(np.pi)
    return PL_NODES, PL_WEIGHTS


def predict_raw(model, df, kind):
    if len(df) == 0:
        return np.array([], float)
    mu = _compute_mu(model, df)
    line = pd.to_numeric(df["line"], errors="coerce").fillna(5.0).to_numpy(float)
    thr = np.floor(line).astype(int) + 1
    thr = np.clip(thr, 1, 80)
    if kind == "nb2":
        p = nbinom.sf(thr - 1, model["r"], model["r"] / (model["r"] + mu))
        p = np.asarray(p, float)
    elif kind == "hurdle":
        p = nbinom.sf(thr - 1, model["r"], model["r"] / (model["r"] + mu))
        p = (1.0 - model["pi0"]) * np.asarray(p, float)
    elif kind == "pl":
        z, w = _pl_nodes()
        sig = math.sqrt(model["sigma2"])
        m = mu[:, None] * np.exp(sig * z[None, :] - 0.5 * model["sigma2"])
        surv = poisson.sf((thr - 1)[:, None], m)
        p = surv @ w
        p = np.asarray(p, float)
    else:
        p = np.full(len(df), np.nan)
    return np.clip(p, 1e-5, 1 - 1e-5)


class AnchorModel:
    def __init__(self, feats=None, l2=0.05):
        self.feats = feats or []
        self.l2 = l2
        self.params = None
        self.mu = None
        self.sd = None
        self.med = None

    def _X(self, df, fit=False):
        if not self.feats:
            return np.zeros((len(df), 0))
        X = df[self.feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        if fit:
            self.med = np.nanmedian(X, axis=0) if len(X) else np.zeros(len(self.feats))
            self.med = np.where(np.isfinite(self.med), self.med, 0.0)
            Xi = np.where(np.isfinite(X), X, self.med[None, :])
            self.mu = Xi.mean(axis=0)
            sd = Xi.std(axis=0)
            self.sd = np.where(sd > 1e-9, sd, 1.0)
        else:
            Xi = np.where(np.isfinite(X), X, self.med[None, :])
        return (Xi - self.mu) / self.sd

    def fit(self, df, p_raw, p_mkt, y):
        p_raw = np.clip(np.asarray(p_raw, float), 1e-5, 1 - 1e-5)
        p_mkt = np.clip(np.asarray(p_mkt, float), 1e-5, 1 - 1e-5)
        y = np.asarray(y, float)
        zm = logit(p_mkt)
        rr = logit(p_raw) - zm
        Xs = self._X(df, fit=True)
        # design residual scale + optional features
        def obj(par):
            b0, b1 = par[0], par[1]
            w = par[2:]
            z = zm + b0 + b1 * rr + (Xs @ w if Xs.shape[1] else 0.0)
            p = expit(np.clip(z, -20, 20))
            nll = float(-np.sum(y * np.log(np.clip(p, 1e-12, 1)) +
                                (1 - y) * np.log(np.clip(1 - p, 1e-12, 1))))
            nll += self.l2 * float(np.sum(w * w)) + 1e-4 * (b1 * b1)
            g_z = p - y
            g0 = float(np.sum(g_z))
            g1 = float(np.sum(g_z * rr)) + 2e-4 * b1
            gw = (Xs.T @ g_z + 2 * self.l2 * w) if Xs.shape[1] else np.zeros(0)
            return nll, np.concatenate([[g0, g1], gw])
        res = minimize(obj, np.zeros(2 + Xs.shape[1]), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.params = np.asarray(res.x, float)
        return self

    def predict(self, df, p_raw, p_mkt):
        p_raw = np.clip(np.asarray(p_raw, float), 1e-5, 1 - 1e-5)
        p_mkt = np.clip(np.asarray(p_mkt, float), 1e-5, 1 - 1e-5)
        zm = logit(p_mkt)
        rr = logit(p_raw) - zm
        Xs = self._X(df, fit=False)
        b0, b1 = self.params[0], self.params[1]
        w = self.params[2:]
        z = zm + b0 + b1 * rr + (Xs @ w if Xs.shape[1] else 0.0)
        return np.clip(expit(np.clip(z, -20, 20)), 1e-4, 1 - 1e-4)


def pav_decreasing(vals, wts=None):
    """Isotonic decreasing PAV; returns fitted non-increasing values."""
    v = np.asarray(vals, float)
    if len(v) <= 1:
        return v.copy()
    if wts is None:
        wts = np.ones_like(v)
    blocks = []
    for i, (val, wt) in enumerate(zip(v, wts)):
        blocks.append([val, float(wt), 1])
        while len(blocks) >= 2 and blocks[-2][0] < blocks[-1][0]:
            a, b = blocks[-2], blocks[-1]
            nw = a[1] + b[1]
            nv = (a[0] * a[1] + b[0] * b[1]) / max(nw, 1e-12)
            blocks[-2] = [nv, nw, a[2] + b[2]]
            blocks.pop()
    out = []
    for val, wt, cnt in blocks:
        out.extend([val] * cnt)
    out = np.asarray(out, float)
    return out[:len(v)]


def enforce_monotone(df, col, keys=("gid", "pid", "market")):
    if len(df) == 0:
        return 0
    n_fix = 0
    df = df.copy()
    for _, idx in df.groupby(list(keys), sort=False).groups.items():
        if len(idx) <= 1:
            continue
        sub = df.loc[idx].sort_values("line")
        vals = pd.to_numeric(sub[col], errors="coerce").to_numpy(float)
        ok = np.isfinite(vals)
        if ok.sum() <= 1:
            continue
        adj = vals.copy()
        adj[ok] = pav_decreasing(vals[ok])
        n_fix += int(np.sum(np.abs(adj - vals) > 1e-9))
        df.loc[sub.index, col] = adj
    return n_fix


def fit_and_predict_fold(train_legs, test_legs, box_tr, markets=("reb", "ast")):
    pred_store = {}
    fit_info = {}
    for market in markets:
        tr = train_legs[train_legs["market"] == market].copy()
        te = test_legs[test_legs["market"] == market].copy()
        if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
            continue
        cm = fit_count_model(box_tr, market)
        fit_info[market] = cm["info"]
        p_tr_raw = {k: predict_raw(cm, tr, k) for k in ["nb2", "pl", "hurdle"]}
        p_te_raw = {k: predict_raw(cm, te, k) for k in ["nb2", "pl", "hurdle"]}
        # anchored models
        anchor_models = {}
        for kind in ["nb2", "pl", "hurdle"]:
            am = AnchorModel(feats=[]).fit(tr, p_tr_raw[kind], tr["p_market"], tr["y"])
            anchor_models[kind] = am
            te[f"ANCHOR_{kind.upper()}"] = am.predict(te, p_te_raw[kind], te["p_market"])
            te[f"RAW_{kind.upper()}"] = p_te_raw[kind]
        amf = AnchorModel(feats=ANCHOR_FEATS[market]).fit(tr, p_tr_raw["nb2"], tr["p_market"], tr["y"])
        anchor_models["nb2_feat"] = amf
        te[FEAT_MODEL] = amf.predict(te, p_te_raw["nb2"], te["p_market"])
        for c in MODELS:
            if c in te.columns:
                enforce_monotone(te, c)
        pred_store[market] = te
    return pred_store, fit_info


def get_populations(df, market):
    pops = {}
    fam = df["rung_family"].astype(str)
    highs = HIGH_LABELS[market]
    pops["all"] = np.ones(len(df), bool)
    pops["normal"] = (fam == "normal").to_numpy()
    pops["high_all"] = fam.isin(highs).to_numpy()
    for lab in highs:
        pops[lab] = (fam == lab).to_numpy()
    return {k: v for k, v in pops.items() if v.sum() >= MIN_CELL_N}


def add_score_test(tid, family, fold, model, market, population, bm, extra=None):
    rec = {
        "id": tid, "kind": "score", "family": family, "family_raw": family,
        "fold": fold, "model": model, "market": market, "population": population,
        "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
        "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
        "p_value": float(max([bm["p_cons"].get("d_brier") if bm["p_cons"].get("d_brier") is not None else 1.0,
                              bm["p_cons"].get("d_ll") if bm["p_cons"].get("d_ll") is not None else 1.0])),
        "p_brier": bm["p_cons"].get("d_brier"), "p_ll": bm["p_cons"].get("d_ll"),
        "brier_model": bm.get("brier_model"), "brier_market": bm.get("brier_market"),
        "logloss_model": bm.get("logloss_model"), "logloss_market": bm.get("logloss_market"),
        "hit_rate": bm.get("hit_rate"), "mean_model": bm.get("mean_model"),
        "mean_market": bm.get("mean_market"),
        "n_games": int(extra.get("n_games", 0)) if extra else 0,
        "n_dates": int(extra.get("n_dates", 0)) if extra else 0,
        "status": "ok",
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def add_roi_test(tid, family, fold, model, market, population, roi, extra=None):
    rec = {
        "id": tid, "kind": "roi", "family": family, "fold": fold, "model": model,
        "market": market, "population": population, "mask": population, "policy": "yes_ask_edge",
        "n": int(roi["n"]), "n_games": int(roi.get("n_games", 0)), "n_dates": int(roi.get("n_dates", 0)),
        "avg_price": roi.get("mean_ask"), "hit_rate": roi.get("hit_rate"),
        "roi": roi.get("roi"), "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "ci_gid_roi": roi.get("ci_gid"), "ci_date_roi": roi.get("ci_date"),
        "p_value": roi.get("p_le0_cons"), "status": "ok",
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


# ===========================================================================
# 6. Historical fold evaluation + feature discovery
# ===========================================================================
def score_panel(df, p_model, p_base, model, fold, family, market, extra_pop=True,
                max_populations=None):
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
    p_model = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    ok = np.isfinite(y) & np.isfinite(p_model) & np.isfinite(p_base)
    if ok.sum() < MIN_CELL_N:
        return 0
    mk = market if extra_pop else "pooled"
    pops = get_populations(df, market) if extra_pop else {"all": ok}
    n_added = 0
    for pop, mask in pops.items():
        sel = mask & ok
        if sel.sum() < MIN_CELL_N:
            continue
        sub = df.loc[sel]
        bm = boot_two_metrics(sub["y"].to_numpy(float), p_model[sel], p_base[sel],
                              sub["gid"].astype(str).to_numpy(),
                              sub["date"].astype(str).to_numpy(),
                              seed=next_seed(), B=B_BOOT)
        add_score_test(f"{family}|{fold}|{market}|{model}|{pop}", family, fold, model, market,
                       pop, bm, extra={"n_games": int(sub["gid"].nunique()),
                                       "n_dates": int(sub["date"].nunique())})
        n_added += 1
    return n_added


def run_hist_folds(hist, feat):
    log("running F1/F2 chronological walk-forward model evaluation ...")
    fold_audit = {}
    fold_panels = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_box = feat[feat["season"].isin(fold["train"])].copy()
        tr_legs = hist[hist["season"].isin(fold["train"])].copy()
        te_legs = hist[hist["season"] == fold["test"]].copy()
        gid_overlap = len(set(tr_legs["gid"]) & set(te_legs["gid"]))
        tr_box = tr_box[~tr_box["date"].map(ex_date)]
        tr_legs = tr_legs[~tr_legs["date"].map(ex_date)]
        te_legs = te_legs[~te_legs["date"].map(ex_date)]
        pred_store, fit_info = fit_and_predict_fold(tr_legs, te_legs, tr_box)
        te_all = pd.concat(list(pred_store.values()), ignore_index=True) if pred_store else te_legs.copy()
        fold_panels[fname] = te_all.copy()
        fold_audit[fname] = {
            "n_train_box": int(len(tr_box)), "n_train_legs": int(len(tr_legs)),
            "n_test_legs": int(len(te_legs)), "n_test_scored": int(len(te_all)),
            "train_gids": int(tr_legs["gid"].nunique()), "test_gids": int(te_legs["gid"].nunique()),
            "gid_overlap": int(gid_overlap), "count_model_info": fit_info,
        }
        assert gid_overlap == 0, f"gid overlap in {fname}"
        # formal score tests: all models on key populations; subset on individual rungs
        for market in MARKETS:
            sub = te_all[te_all["market"] == market].copy()
            if len(sub) < MIN_CELL_N:
                continue
            base = sub["p_market"].to_numpy(float)
            pop_masks = get_populations(sub, market)
            for model in MODELS:
                if model not in sub.columns:
                    continue
                pm = pd.to_numeric(sub[model], errors="coerce").to_numpy(float)
                for pop, mask in pop_masks.items():
                    sel = mask & np.isfinite(pm)
                    if sel.sum() < MIN_CELL_N:
                        continue
                    if pop not in ("all", "normal", "high_all") and model not in (PRIMARY_MODEL, "RAW_NB2", FEAT_MODEL):
                        continue
                    sub2 = sub.loc[sel]
                    bm = boot_two_metrics(sub2["y"].to_numpy(float), pm[sel], base[sel],
                                          sub2["gid"].astype(str).to_numpy(),
                                          sub2["date"].astype(str).to_numpy(),
                                          seed=next_seed(), B=B_BOOT)
                    add_score_test(f"HIST|{market}|{fname}|{model}|{pop}", "hist_score",
                                   fname, model, market, pop, bm,
                                   extra={"n_games": int(sub2["gid"].nunique()),
                                          "n_dates": int(sub2["date"].nunique())})
        log(f"  {fname} done: train_legs={len(tr_legs):,}, test_legs={len(te_legs):,}, TESTS={len(TESTS)}")
    return fold_audit, fold_panels


def run_feature_discovery_hist(hist):
    log("running historical feature discovery (box candidates) F1/F2 walk-forward ...")
    notes = []
    for fold in FOLDS:
        fname = fold["name"]
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        for market in MARKETS:
            trm = tr[tr["market"] == market].copy()
            tem = te[te["market"] == market].copy()
            if len(trm) < MIN_CELL_N or len(tem) < MIN_CELL_N:
                continue
            for cand in BOX_CANDS[market]:
                if cand not in trm.columns or cand not in tem.columns:
                    continue
                trc = trm[trm[cand].notna()].copy()
                tec = tem[tem[cand].notna()].copy()
                if len(trc) < MIN_CELL_N or len(tec) < MIN_CELL_N:
                    notes.append({"fold": fname, "market": market, "cand": cand, "status": "insufficient_rows"})
                    continue
                Xtr = trc[[cand]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                Xte = tec[[cand]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                mdl = OffsetLogit(C=0.05).fit(Xtr, trc["y"].to_numpy(float),
                                              logit(np.clip(trc["p_market"].to_numpy(float), 1e-4, 1 - 1e-4)))
                pm = mdl.predict(Xte, logit(np.clip(tec["p_market"].to_numpy(float), 1e-4, 1 - 1e-4)))
                bm = boot_two_metrics(tec["y"].to_numpy(float), pm, tec["p_market"].to_numpy(float),
                                      tec["gid"].astype(str).to_numpy(),
                                      tec["date"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                add_score_test(f"T2735U_HIST|{fname}|{market}|{cand}", "t2735u_hist",
                               fname, f"T2735U_{cand}", market, "all", bm,
                               extra={"n_games": int(tec["gid"].nunique()),
                                      "n_dates": int(tec["date"].nunique()),
                                      "n_train": int(len(trc))})
                notes.append({"fold": fname, "market": market, "cand": cand, "status": "ok",
                              "n": int(len(tec)), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"]})
    return notes


def run_pbp_feature_discovery(hist, f3):
    log("running PBP feature discovery (2025-26 within-season WF + F3) ...")
    notes = []
    h25 = hist[hist["season"] == "2025-26"].copy()
    for market in MARKETS:
        h25m = h25[h25["market"] == market].copy()
        for cand in PBP_CANDS[market]:
            if cand not in h25m.columns or cand not in f3.columns:
                continue
            cov_hist = float(h25m[cand].notna().mean()) if len(h25m) else None
            if cov_hist is None or cov_hist < 0.05:
                notes.append({"market": market, "cand": cand, "status": "no_F1_F2_PBP_coverage_inconclusive",
                              "hist_2025_26_coverage": cov_hist})
                continue
            # within 2025-26 chronological WF
            tr = h25m[(h25m["date"] < "2026-01-15") & h25m[cand].notna()].copy()
            te = h25m[(h25m["date"] >= "2026-01-15") & h25m[cand].notna()].copy()
            if len(tr) >= MIN_CELL_N and len(te) >= MIN_CELL_N:
                mdl = OffsetLogit(C=0.05).fit(tr[[cand]].to_numpy(float), tr["y"].to_numpy(float),
                                              logit(np.clip(tr["p_market"].to_numpy(float), 1e-4, 1 - 1e-4)))
                pm = mdl.predict(te[[cand]].to_numpy(float),
                                 logit(np.clip(te["p_market"].to_numpy(float), 1e-4, 1 - 1e-4)))
                bm = boot_two_metrics(te["y"].to_numpy(float), pm, te["p_market"].to_numpy(float),
                                      te["gid"].astype(str).to_numpy(),
                                      te["date"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                add_score_test(f"T2735U_PBP_WF25|{market}|{cand}", "t2735u_pbp",
                               "WF25-26", f"T2735U_{cand}", market, "all", bm,
                               extra={"n_games": int(te["gid"].nunique()),
                                      "n_dates": int(te["date"].nunique()),
                                      "n_train": int(len(tr))})
            # F3 frozen train 2025-26 -> test F3 high rungs
            trf = h25m[h25m[cand].notna()].copy()
            tef = f3[(f3["market"] == market) & (f3["rung_family"].isin(HIGH_LABELS[market])) &
                     (f3[cand].notna())].copy()
            if len(trf) >= MIN_CELL_N and len(tef) >= MIN_CELL_N:
                mdl = OffsetLogit(C=0.05).fit(trf[[cand]].to_numpy(float), trf["y"].to_numpy(float),
                                              logit(np.clip(trf["p_market"].to_numpy(float), 1e-4, 1 - 1e-4)))
                pm = mdl.predict(tef[[cand]].to_numpy(float),
                                 logit(np.clip(tef["mid_yes"].to_numpy(float), 1e-4, 1 - 1e-4)))
                bm = boot_two_metrics(tef["y"].to_numpy(float), pm, tef["mid_yes"].to_numpy(float),
                                      tef["gid"].astype(str).to_numpy(),
                                      tef["date"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                add_score_test(f"T2735U_PBP_F3|{market}|{cand}", "t2735u_pbp",
                               "F3", f"T2735U_{cand}", market, "high_all", bm,
                               extra={"n_games": int(tef["gid"].nunique()),
                                      "n_dates": int(tef["date"].nunique()),
                                      "n_train": int(len(trf))})
                notes.append({"market": market, "cand": cand, "status": "ok_pbp",
                              "n_f3": int(len(tef)), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"]})
            notes.append({"market": market, "cand": cand, "f1_f2": "INCONCLUSIVE_NO_PBP_2023_25",
                          "hist_2025_26_coverage": cov_hist})
    return notes


# ===========================================================================
# 7. F3 frozen model, score/ROI tests, right-tail accounting, placebo
# ===========================================================================
def fit_f3_predictions(hist, f3, feat):
    log("fitting frozen prior-season models (train 2023-24..2025-26) -> F3 Dec-2026 ...")
    tr = hist.copy()
    tr_box = feat[feat["season"].isin(HIST_SEASONS)].copy()
    tr_box = tr_box[~tr_box["date"].map(ex_date)]
    tr = tr[~tr["date"].map(ex_date)]
    f3 = f3.copy()
    if "p_market" not in f3.columns:
        f3["p_market"] = pd.to_numeric(f3["mid_yes"], errors="coerce")
    pred_store, fit_info = fit_and_predict_fold(tr, f3, tr_box)
    te_all = pd.concat(list(pred_store.values()), ignore_index=True) if pred_store else f3.copy()
    # add Kalshi baseline columns
    te_all["p_market_b1"] = te_all["p_market"].copy()
    te_all["p_market"] = te_all["mid_yes"].astype(float)
    te_all["ask_price"] = te_all["yes_ask"].astype(float)
    te_all["fold"] = "F3"
    return te_all, fit_info


def build_trades_yes_ask(sub, p_model, edge_min=0.01):
    if len(sub) < MIN_ROI_N:
        return None
    p = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    ask = pd.to_numeric(sub["yes_ask"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    fee = taker_fee(ask)
    edge = p - ask - fee
    keep = np.isfinite(edge) & np.isfinite(ask) & (ask > 0) & (ask < 1) & (edge > edge_min)
    if keep.sum() < MIN_CELL_N:
        return None
    tr = sub.loc[keep].copy()
    tr["price"] = ask[keep]
    tr["fee"] = fee[keep]
    tr["won"] = y[keep]
    tr["model_side_p"] = p[keep]
    tr["side"] = "yes"
    return tr.reset_index(drop=True)


def run_f3_eval(f3p):
    log("evaluating F3 vs Kalshi mid + real YES ask taker ROI ...")
    res = {}
    for market in MARKETS:
        sub = f3p[f3p["market"] == market].copy()
        if len(sub) < MIN_CELL_N:
            continue
        base = sub["mid_yes"].to_numpy(float)
        pop_masks = get_populations(sub, market)
        for model in MODELS:
            if model not in sub.columns:
                continue
            pm = pd.to_numeric(sub[model], errors="coerce").to_numpy(float)
            for pop, mask in pop_masks.items():
                sel = mask & np.isfinite(pm)
                if sel.sum() < MIN_CELL_N:
                    continue
                if pop not in ("all", "normal", "high_all") and model not in (PRIMARY_MODEL, "RAW_NB2", FEAT_MODEL):
                    continue
                sub2 = sub.loc[sel]
                bm = boot_two_metrics(sub2["y"].to_numpy(float), pm[sel], base[sel],
                                      sub2["gid"].astype(str).to_numpy(),
                                      sub2["date"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                add_score_test(f"F3_SCORE|{market}|{model}|{pop}", "f3_score_mid",
                               "F3", model, market, pop, bm,
                               extra={"n_games": int(sub2["gid"].nunique()),
                                      "n_dates": int(sub2["date"].nunique())})
            # ROI trades on YES high rungs and normal/all
            for pop in ["all", "normal", "high_all"] + HIGH_LABELS[market]:
                mask = pop_masks.get(pop)
                if mask is None:
                    continue
                sub2 = sub.loc[mask].copy()
                pm2 = pd.to_numeric(sub2[model], errors="coerce").to_numpy(float)
                tr = build_trades_yes_ask(sub2, pm2, edge_min=0.01)
                if tr is None:
                    continue
                price = tr["price"].to_numpy(float)
                fee = tr["fee"].to_numpy(float)
                won = tr["won"].to_numpy(bool)
                profit = np.where(won, 1.0 - price, -price) - fee
                cost = price + fee
                roi_val = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
                rr = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(),
                              tr["date"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
                rr["roi"] = roi_val
                rr["n"] = int(len(tr))
                rr["n_games"] = int(tr["gid"].nunique())
                rr["n_dates"] = int(tr["date"].nunique())
                rr["hit_rate"] = float(won.mean())
                rr["mean_ask"] = float(price.mean())
                rr["p_le0_cons"] = max([rr.get("p_le0_gid") or 1.0, rr.get("p_le0_date") or 1.0])
                add_roi_test(f"F3_ROI|{market}|{model}|{pop}", "f3_roi", "F3", model,
                             market, pop, rr, extra={"edge_min": 0.01,
                                                     "stake": float(cost.sum()),
                                                     "pnl": float(profit.sum())})
    return res


def right_tail_accounting(fold_panels, hist_panel, f3p):
    log("building right-tail accounting + price-matched placebo cells ...")
    out = []
    cand_placebo = []
    panels = {
        "F1": fold_panels["F1"],
        "F2": fold_panels["F2"],
        "F3": f3p,
    }
    # full historical pool for placebo matching within fold
    for fold_name, df in panels.items():
        if len(df) == 0:
            continue
        use = df.copy()
        if fold_name == "F3":
            use["p_base"] = pd.to_numeric(use["mid_yes"], errors="coerce")
            use["mean_yes_price"] = pd.to_numeric(use["yes_ask"], errors="coerce")
            use["ask_use"] = pd.to_numeric(use["yes_ask"], errors="coerce")
        else:
            use["p_base"] = pd.to_numeric(use["p_market"], errors="coerce")
            use["mean_yes_price"] = pd.to_numeric(use["p_market"], errors="coerce")
            use["ask_use"] = pd.to_numeric(use["ask_price"], errors="coerce")
        use["y"] = pd.to_numeric(use["y"], errors="coerce")
        use["actual_count"] = pd.to_numeric(use["actual_count"], errors="coerce")
        use["price_bin"] = np.floor(np.clip(use["p_base"].fillna(0.5), 0, 0.9999) / 0.05).astype(int)
        for market in MARKETS:
            dm = use[use["market"] == market].copy()
            if len(dm) == 0:
                continue
            fams = ["normal"] + HIGH_LABELS[market]
            for fam in fams:
                sub = dm[dm["rung_family"] == fam].copy()
                if len(sub) == 0:
                    continue
                p_model = pd.to_numeric(sub.get(PRIMARY_MODEL, pd.Series(np.nan, index=sub.index)),
                                        errors="coerce").to_numpy(float)
                base_p = sub["p_base"].to_numpy(float)
                y = sub["y"].to_numpy(float)
                ask = sub["ask_use"].to_numpy(float)
                fee = taker_fee(ask)
                profit = np.where(y > 0.5, 1.0 - ask, -ask) - fee
                cost = ask + fee
                hit_rate = float(np.nanmean(y)) if len(y) else None
                mean_price = float(np.nanmean(sub["mean_yes_price"].to_numpy(float))) if len(sub) else None
                mean_base = float(np.nanmean(base_p)) if len(sub) else None
                roi_buy = float(np.nansum(profit) / np.nansum(cost)) if np.nansum(cost) > 0 else None
                stake = float(np.nansum(cost))
                pnl = float(np.nansum(profit))
                brier_m = float(np.nanmean((p_model - y) ** 2)) if np.isfinite(p_model).any() else None
                brier_b = float(np.nanmean((base_p - y) ** 2)) if np.isfinite(base_p).any() else None
                pm_clip = np.clip(p_model, 1e-6, 1 - 1e-6)
                ll_m = float(np.nanmean(-(y * np.log(pm_clip) + (1 - y) * np.log(1 - pm_clip)))) if np.isfinite(p_model).any() else None
                pb_clip = np.clip(base_p, 1e-6, 1 - 1e-6)
                ll_b = float(np.nanmean(-(y * np.log(pb_clip) + (1 - y) * np.log(1 - pb_clip)))) if np.isfinite(base_p).any() else None
                # tail calibration
                okp = np.isfinite(p_model) & np.isfinite(y)
                mean_pred = float(np.nanmean(p_model[okp])) if okp.any() else None
                # reliability slope in top tail (top 20% of predicted or >=0.5 if >=15 rows)
                slope_top = None
                if okp.sum() >= 15:
                    pm_ok, y_ok = p_model[okp], y[okp]
                    thr_q = np.quantile(pm_ok, 0.80)
                    top = pm_ok >= thr_q
                    if top.sum() >= 10:
                        z = logit(np.clip(pm_ok[top], 1e-4, 1 - 1e-4))
                        # logistic slope y ~ a + b*z by simple Newton / minimize
                        def obj(ab):
                            a, b = ab
                            q = expit(np.clip(a + b * z, -20, 20))
                            return float(-np.sum(y_ok[top] * np.log(np.clip(q, 1e-12, 1)) +
                                                 (1 - y_ok[top]) * np.log(np.clip(1 - q, 1e-12, 1))))
                        rr = minimize(obj, np.array([0.0, 1.0]), method="Nelder-Mead")
                        if rr.success:
                            slope_top = float(rr.x[1])
                # skewness / exceedance
                ac = sub["actual_count"].dropna().to_numpy(float)
                emp_skew = float(skew(ac)) if len(ac) >= 8 and np.std(ac) > 1e-9 else None
                bp = np.clip(base_p, 1e-3, 1 - 1e-3)
                mkt_skew = float(np.mean((1 - 2 * bp) / np.sqrt(bp * (1 - bp)))) if len(bp) else None
                exceed_ratio = (hit_rate / mean_base) if (mean_base and mean_base > 0 and hit_rate is not None) else None
                # price-matched placebo from same fold/market/price bin outside this family
                pmask = (dm["rung_family"] != fam) & dm["price_bin"].isin(sub["price_bin"].unique()) & \
                        np.isfinite(dm["p_base"]) & np.isfinite(dm["y"])
                pool = dm.loc[pmask].copy()
                phit = pprice = phit_minus = proi = None
                if len(pool) > 0:
                    pool = pool.sort_values(["date", "gid"]).reset_index(drop=True)
                    bins = {b: g.index.to_list() for b, g in pool.groupby("price_bin")}
                    chosen = []
                    for bi in sub["price_bin"].to_numpy():
                        arr = bins.get(int(bi))
                        if arr:
                            chosen.append(arr[len(chosen) % len(arr)])
                    if chosen:
                        pl = pool.loc[chosen]
                        py = pl["y"].to_numpy(float)
                        pa = pd.to_numeric(pl["mean_yes_price"], errors="coerce").to_numpy(float)
                        pask = pd.to_numeric(pl["ask_use"], errors="coerce").to_numpy(float)
                        pfee = taker_fee(pask)
                        pprofit = np.where(py > 0.5, 1.0 - pask, -pask) - pfee
                        pcost = pask + pfee
                        phit = float(np.nanmean(py))
                        pprice = float(np.nanmean(pa))
                        phit_minus = phit - pprice
                        proi = float(np.nansum(pprofit) / np.nansum(pcost)) if np.nansum(pcost) > 0 else None
                out.append({
                    "fold": fold_name, "market": market, "rung_family": fam,
                    "n": int(len(sub)), "player_games": int(sub.groupby(["gid", "pid"]).ngroups),
                    "games": int(sub["gid"].nunique()), "et_dates": int(sub["date"].nunique()),
                    "date_range": [str(sub["date"].min()), str(sub["date"].max())],
                    "yes_hit_rate": hit_rate, "mean_yes_price": mean_price,
                    "mean_market_baseline": mean_base, "hit_minus_price": (hit_rate - mean_price) if (hit_rate is not None and mean_price is not None) else None,
                    "mean_taker_fee": float(np.nanmean(fee)) if len(fee) else None,
                    "stake_dollars": stake, "pnl_dollars": pnl,
                    "fee_adjusted_taker_roi_buy_all_yes": roi_buy,
                    "predicted_mean": mean_pred,
                    "reliability_slope_top_tail": slope_top,
                    "brier_model_primary": brier_m, "brier_baseline": brier_b,
                    "d_brier": (brier_m - brier_b) if (brier_m is not None and brier_b is not None) else None,
                    "logloss_model_primary": ll_m, "logloss_baseline": ll_b,
                    "d_ll": (ll_m - ll_b) if (ll_m is not None and ll_b is not None) else None,
                    "empirical_skewness": emp_skew, "market_implied_bernoulli_skew": mkt_skew,
                    "exceedance_ratio_hit_vs_market": exceed_ratio,
                    "placebo_n": len(chosen) if phit is not None else 0,
                    "placebo_hit_rate": phit, "placebo_mean_price": pprice,
                    "placebo_hit_minus_price": phit_minus, "placebo_roi": proi,
                    "cand_minus_placebo_hit_minus_price": ((hit_rate - mean_price) - phit_minus)
                    if (hit_rate is not None and mean_price is not None and phit_minus is not None) else None,
                    "cand_minus_placebo_roi": (roi_buy - proi) if (roi_buy is not None and proi is not None) else None,
                })
                # candidate top-tercile feature cell vs price-matched placebo
                feat_col = "reb_chances_x_share" if market == "reb" else "ast_pot_x_pace"
                if feat_col in sub.columns:
                    fv = pd.to_numeric(sub[feat_col], errors="coerce")
                    if fv.notna().sum() >= 15:
                        thr = fv.quantile(0.667)
                        cand = sub[fv >= thr]
                        if len(cand) >= 10:
                            cy = cand["y"].to_numpy(float)
                            cp = pd.to_numeric(cand["mean_yes_price"], errors="coerce").to_numpy(float)
                            ca = pd.to_numeric(cand["ask_use"], errors="coerce").to_numpy(float)
                            cfee = taker_fee(ca)
                            cprofit = np.where(cy > 0.5, 1.0 - ca, -ca) - cfee
                            ccost = ca + cfee
                            croi = float(np.nansum(cprofit) / np.nansum(ccost)) if np.nansum(ccost) > 0 else None
                            chit = float(np.nanmean(cy))
                            chm = chit - float(np.nanmean(cp))
                            # placebo: same market/price bins, outside candidate mask
                            in_cand = sub.index.isin(cand.index)
                            pl_pool = dm.loc[(dm["rung_family"] == fam) & (~dm.index.isin(cand.index)) &
                                             dm["price_bin"].isin(cand["price_bin"].unique())].copy()
                            # also allow same market different family for placebo if thin
                            if len(pl_pool) < 10:
                                pl_pool = dm.loc[(~dm.index.isin(cand.index)) &
                                                 dm["price_bin"].isin(cand["price_bin"].unique())].copy()
                            ph = phm = proi2 = None
                            if len(pl_pool) > 0:
                                pl_pool = pl_pool.reset_index(drop=True)
                                pl_pool["price_bin"] = np.floor(np.clip(pl_pool["p_base"].fillna(0.5), 0, 0.9999) / 0.05).astype(int)
                                bins2 = {b: g.index.to_list() for b, g in pl_pool.groupby("price_bin")}
                                ch2 = []
                                for bi in cand["price_bin"].to_numpy():
                                    arr = bins2.get(int(bi))
                                    if arr:
                                        ch2.append(arr[len(ch2) % len(arr)])
                                if ch2:
                                    pl = pl_pool.loc[ch2]
                                    py = pl["y"].to_numpy(float)
                                    pa = pd.to_numeric(pl["mean_yes_price"], errors="coerce").to_numpy(float)
                                    paask = pd.to_numeric(pl["ask_use"], errors="coerce").to_numpy(float)
                                    pfee2 = taker_fee(paask)
                                    ppr = np.where(py > 0.5, 1.0 - paask, -paask) - pfee2
                                    pc2 = paask + pfee2
                                    ph = float(np.nanmean(py))
                                    phm = ph - float(np.nanmean(pa))
                                    proi2 = float(np.nansum(ppr) / np.nansum(pc2)) if np.nansum(pc2) > 0 else None
                            cand_placebo.append({
                                "fold": fold_name, "market": market, "rung_family": fam,
                                "feature": feat_col, "n": int(len(cand)),
                                "games": int(cand["gid"].nunique()), "et_dates": int(cand["date"].nunique()),
                                "hit_rate": chit, "mean_price": float(np.nanmean(cp)),
                                "hit_minus_price": chm, "roi": croi,
                                "placebo_n": int(len(ch2)) if ph is not None else 0,
                                "placebo_hit_rate": ph, "placebo_hit_minus_price": phm,
                                "placebo_roi": proi2,
                                "cand_minus_placebo_hit_minus_price": (chm - phm) if phm is not None else None,
                                "cand_minus_placebo_roi": (croi - proi2) if (croi is not None and proi2 is not None) else None,
                            })
    return out, cand_placebo


# ===========================================================================
# 8. Maker diagnostic (shadow_sim; <15 dates => no maker claim)
# ===========================================================================
def run_maker_diag(f3p):
    log("running maker fill-conditional diagnostic on shadow_sim (10 ET dates < 15) ...")
    out = dict(shadow_cache_rows=0, shadow_nba_rows=0, shadow_dates=[],
               note="Maker shadow cache covers <15 ET dates; diagnostic only, no maker-ROI claim.",
               series_cells=[])
    if not SHADOW_SIM.exists():
        out["error"] = "shadow_sim_missing"
        return out
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_829", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        out["error"] = str(e)
        return out
    out["shadow_cache_rows"] = int(len(sh))
    sh_nba = sh[(sh["sport"] == "NBA") & (sh["side"].astype(str).str.lower().isin(["yes", "no"]))].copy()
    out["shadow_nba_rows"] = int(len(sh_nba))
    out["shadow_dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
    # match F3 high-rung YES tickers
    tr = f3p[f3p["rung_family"].isin([x for m in MARKETS for x in HIGH_LABELS[m]])].copy()
    sm = sh_nba[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c", "ask"]].copy()
    sm["side"] = sm["side"].astype(str).str.lower()
    m = tr.copy()
    m["side"] = "yes"
    m = m.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_sh"))
    if len(m) >= MIN_CELL_N:
        m["hit"] = pd.to_numeric(m["y"], errors="coerce")
        m["ask"] = pd.to_numeric(m["ask_sh"] if "ask_sh" in m.columns else m["ask"], errors="coerce")
        m["model_p"] = pd.to_numeric(m[PRIMARY_MODEL], errors="coerce")
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            try:
                st = ms.cell_stats(m, lim_col, fill_col, B=1000, seed=next_seed(), include_date=True)
                if st is None:
                    continue
                pt = st.get("point", {})
                out["series_cells"].append({
                    "tag": tag, "n_matched": int(len(m)),
                    "n_fill": int(pt.get("n_fill", 0) or 0),
                    "fill_rate": pt.get("fill_rate"), "y_fill": pt.get("y_fill"),
                    "y_all": pt.get("y_all"), "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "ci_gid": st.get("ci_gid", {}).get("roi_fill_ceil"),
                    "ci_date": st.get("ci_date", {}).get("roi_fill_ceil"),
                })
            except Exception as e:
                out["series_cells"].append({"tag": tag, "error": str(e)})
    return out


# ===========================================================================
# 9. Multiplicity, gates, frozen eval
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
    # all tests includes t2735u discovery; make all corrections apply to every cell tested
    return dict(
        n_tests=len(TESTS),
        n_with_p=int(sum(1 for t in TESTS if t.get("p_value") is not None)),
        n_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        n_holm_0_05=int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
        note="BH/Holm across all formal score+ROI+discovery cells; family-level BH also stored.")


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
    f1_keys = {t.get("model") for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {t.get("model") for t in hist_pass if t.get("fold") == "F2"}
    # match same model+market+population across folds
    f1_specs = {(t.get("model"), t.get("market"), t.get("population")) for t in hist_pass if t.get("fold") == "F1"}
    f2_specs = {(t.get("model"), t.get("market"), t.get("population")) for t in hist_pass if t.get("fold") == "F2"}
    matched = sorted(f1_specs & f2_specs)
    f3_score_tests = [t for t in TESTS if t.get("family") == "f3_score_mid"]
    f3_score_pass = [t for t in f3_score_tests if _score_pass(t)]
    roi_tests = [t for t in TESTS if t.get("kind") == "roi" and t.get("family") == "f3_roi"]
    roi_pass = []
    for t in roi_tests:
        r = t.get("roi")
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        if (r is not None and r > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and t.get("n", 0) >= 50 and t.get("n_dates", 0) >= 15
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
            roi_pass.append(t["id"])
    coverage_gate = bool(f3_cov.get("coverage_gate", False))
    hist_matched = bool(matched)
    f3_score_mid = bool(f3_score_pass)
    f3_roi = bool(roi_pass)
    maker_shadow_dates = len(maker.get("shadow_dates", []) or [])
    maker_as_pass = False
    EDGE = bool(hist_matched and f3_score_mid and f3_roi and coverage_gate)
    DEPLOYABLE_FIX = bool(hist_matched and f3_score_mid and coverage_gate)
    if not coverage_gate:
        verdict = "INCONCLUSIVE"
    elif EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        hist_pass_F1=bool(f1_specs), hist_pass_F2=bool(f2_specs),
        hist_matched_pass=hist_matched, n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched],
        f3_score_mid_pass=f3_score_mid, n_f3_score_pass=len(f3_score_pass),
        f3_score_pass_examples=[t["id"] for t in f3_score_pass[:12]],
        f3_roi_pass=f3_roi, n_f3_roi_pass=len(roi_pass),
        f3_roi_pass_examples=roi_pass[:12],
        coverage_gate=coverage_gate,
        maker_shadow_dates=maker_shadow_dates, maker_as_pass=maker_as_pass,
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close "
              "(real-vig consensus_main / real-vig odds_hist high-alt; clustered gid+date 95% CI<0; "
              "BH q<=0.05 across every cell tested) AND F3 KXNBAREB/KXNBAAST high-rung model beats "
              "Kalshi mid on Brier+LogLoss (clustered CI<0, BH q<=0.05) AND positive net-of-fee real "
              "YES-ask taker ROI on 50+ F3 bets, 15+ ET dates, both gid+date CI>0, BH q<=0.05. "
              "DEPLOYABLE_FIX = matched F1&F2 B1 pass AND F3 Kalshi-mid score pass (no ROI claim). "
              "Maker shadow cache covers 10 ET dates (<15) -> diagnostic only."))


def run_frozen_eval(f3p):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = dict(preds_rows=0, variant=PRIMARY_MODEL,
                guidance="F3 Dec-2026 KXNBAREB/KXNBAAST YES legs; p_market=real YES ask for ROI; p_model=ANCHOR_NB2; exact ceil taker fee")
    blind_summary = None
    try:
        sub = f3p.copy()
        pm = pd.to_numeric(sub.get(PRIMARY_MODEL), errors="coerce")
        sub = sub[np.isfinite(pm) & (pm > 0) & (pm < 1) &
                  np.isfinite(pd.to_numeric(sub["yes_ask"], errors="coerce")) &
                  np.isfinite(pd.to_numeric(sub["y"], errors="coerce"))].copy()
        if len(sub) < 50:
            fsum["error"] = "insufficient primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(sub["y"], errors="coerce").to_numpy(float),
            "p_market": pd.to_numeric(sub["yes_ask"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(sub[PRIMARY_MODEL], errors="coerce").to_numpy(float),
            "kalshi_mid": pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": sub["ticker"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY,
               "--variant-id", f"F3_REB_AST_HIGH_ALT_{PRIMARY_MODEL}_YES",
               "--family", "fbq829_rt_nba_high_alt_reb_ast", "--status", "discard",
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
                blind_summary = {k: bj.get(k) for k in ["result", "promotion_edge", "production_ok",
                                                        "brier_skill_vs_market", "n_recomputed",
                                                        "notes", "edge_notes"] if k in bj}
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ===========================================================================
# 10. Report + MASTER append
# ===========================================================================
def top_rows(tests, family=None, kind=None, n=10):
    ts = [t for t in tests if (family is None or t.get("family") == family) and
          (kind is None or t.get("kind") == kind) and t.get("q_bh") is not None]
    ts = sorted(ts, key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9,
                                   t.get("p_value") if t.get("p_value") is not None else 9,
                                   (t.get("d_brier") if t.get("d_brier") is not None else 9)))
    return ts[:n]


def build_report(res):
    g = res["gates"]
    cov = res["f3_coverage"]
    lines = []
    A = lines.append
    A(f"# {STUDY}: Right-tail ceiling YES T5 — NBA high-alt rebounds (10+/12+/14+) and assists (8+/10+/12+) breakouts")
    A("")
    A(f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) | seed={res['seed']} | B={res['B']} gid/ET-date clustered bootstrap | runtime={res['runtime_sec']:.1f}s")
    A("")
    A("## 0. Strongest counterargument first")
    A("- The historical high-alt rebound/assist ladders are thin (odds_hist collapsed real-vig rungs: "
      f"{res['hist_audit'].get('high_alt_featured_rows', 0):,} featured player-rung rows vs "
      f"{res['hist_audit'].get('main_featured_rows', 0):,} normal-line rows). Parent studies FBQ-674 "
      "(rebound missed-shot-pool FFT) and FBQ-662 (potential assists / rebound cannibalization) both "
      "returned NO EDGE, and FBQ-792 is not present locally (comparison INCONCLUSIVE/unavailable). "
      "High-rung YES props carry wide vig and low liquidity, so any apparent breakout signal must survive "
      "harsh multiplicity and both B1_market_close and Kalshi-mid baselines. We did not find a cell "
      "that clears the dual-baseline + real-ask ROI gate." if g['verdict'] == 'NO EDGE' else
      "- Thin ladders, parent-study NO EDGE history, and high vig remain the main risks even for any passing cell.")
    A("")
    A("## 1. Hypothesis & design")
    A("- Right-tail YES high-alt rungs: rebounds 10+/12+/14+ (odds_hist lines 9.5-10.5 / 11.5-12.5 / >=13.5) and assists 8+/10+/12+ (lines 7.5-8.5 / 9.5-10.5 / >=11.5), plus normal main lines.")
    A("- Rebound mechanism: expected missed shots (own + opponent FGA x (1-FG%) prior 10), pace, player rebound share (prior 10), lagged teammate-rebounder-out proxy, opponent size proxy (opponent big-minute share, OREB/DREB rates, height proxy).")
    A("- Assist mechanism: prior assists, potential-assist proxy (team assisted-FG share x player assist share x projected team FGM), pace, teammate eFG, usage concentration, opponent drop-coverage proxy (box assisted-FG/2PA allowed + PBP 2025-26/2026-27 rim FG% allowed and assisted-rim rate).")
    A("- Count-tail models fitted on strictly-prior box player-games: negative binomial (NB2), Poisson-lognormal (15-node Gauss-Hermite), zero-inflated hurdle NB2; raw and market-anchored (logistic residual over logit(market)); predictions monotonic across lines per player-game (PAV decreasing).")
    A("- Fixed chronological WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 Dec-2026 frozen prior-season fit (no refit on F3). Zero gid overlap; Nov 28-29 excluded; proj_minutes <=18 excluded (MR-80); ET slate_date joins; DNP/unmatched excluded.")
    A("- Baselines: F1/F2 real-vig consensus_main close fair + real-vig odds_hist high-alt no-vig median (fair != ask; zero translated_main_fair rows used); F3 Kalshi mid and real YES asks (spread<=0.05, exact ceil taker fee).")
    A("")
    A("## 2. Data & guardrail audit")
    A(md_table(["Audit", "Value"], [
        ["NBA translated_main_fair rows available (BANNED, unused)", f"{res['hist_audit'].get('translated_main_fair_rows_available', 0):,}"],
        ["NBA consensus_main rows", f"{res['hist_audit'].get('consensus_main_rows', 0):,}"],
        ["consensus_main fair==ask rate after filter", f"{res['hist_audit'].get('fair_eq_ask_rate_pre', 0):.6f}"],
        ["translated_main_fair rows used", "0"],
        ["Historical main-line featured rows / seasons", f"{res['hist_audit'].get('main_featured_rows', 0):,} / {res['hist_audit'].get('main_by_season', {})}"],
        ["Historical high-alt featured rows / seasons", f"{res['hist_audit'].get('high_alt_featured_rows', 0):,} / {res['hist_audit'].get('high_alt_by_season', {})}"],
        ["Historical high-alt by rung", f"{res['hist_audit'].get('high_alt_by_family', {})}"],
        ["odds_hist event map / player map", f"{fmt(res['hist_audit'].get('odds_hist_event_map_rate'))} / {fmt(res['hist_audit'].get('odds_hist_player_map_rate'))}"],
        ["F3 quote_time_log unique legs / ET dates", f"{cov.get('quote_unique_legs', 0):,} / {cov.get('quote_et_dates', 0)}"],
        ["F3 matched high+normal rows / tickers / ET dates / games", f"{cov.get('featured_rows', 0):,} / {cov.get('featured_tickers', 0):,} / {cov.get('featured_et_dates', 0)} / {cov.get('featured_games', 0)}"],
        ["F3 high-rung ET dates / rows", f"{cov.get('high_rung_et_dates', 0)} / {cov.get('high_rung_rows', 0):,}"],
        ["F3 unmatched box / DNP excluded", f"{cov.get('unmatched_box', 0)} / {cov.get('dnp_excluded', 0)}"],
        ["F3 ET date mismatch quote vs box", f"{cov.get('et_mismatch_quote_vs_box', 0)}"],
        ["F3 outcome box agreement", f"{fmt(cov.get('outcome_box_agree'))}"],
        ["F3 coverage gate (15+ ET dates, 23k+ legs)", f"{cov.get('coverage_gate', False)}"],
        ["PBP feature coverage by season", f"{res.get('pbp_coverage', {})}"],
        ["FBQ-792 comparison", "NOT AVAILABLE LOCALLY (INCONCLUSIVE)"],
    ]))
    A("")
    A("## 3. Count-model fit audit")
    for fold in ["F1", "F2", "F3"]:
        fi = res.get("fit_audit", {}).get(fold, {})
        if fi:
            A(f"- {fold}: " + "; ".join(
                [f"{m}: n_fit={v.get('n_fit')}, mean_actual={fmt(v.get('mean_actual'))}, mean_mu={fmt(v.get('mean_mu'))}, r={fmt(v.get('r'))}, pi0={fmt(v.get('pi0'))}, sigma2={fmt(v.get('sigma2'))}"
                 for m, v in fi.items()]))
    A("")
    A("## 4. Formal multiplicity & gates")
    A(f"- Formal tests={res['multiplicity']['n_tests']}, with p={res['multiplicity']['n_with_p']}, BH q<=0.05={res['multiplicity']['n_bh_0_05']}, Holm q<=0.05={res['multiplicity']['n_holm_0_05']}, family BH={res['multiplicity']['n_family_bh_0_05']}.")
    A(f"- Hist F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}, matched F1&F2 specs={g['matched_hist_specs']}.")
    A(f"- F3 Kalshi-mid score pass={g['f3_score_mid_pass']} ({g['n_f3_score_pass']} cells); F3 real-ask taker ROI pass={g['f3_roi_pass']} ({g['n_f3_roi_pass']} arms); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic); maker AS pass={g['maker_as_pass']}.")
    A("")
    A("## 5. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)")
    hs = []
    for fold in ["F1", "F2"]:
        th = top_rows([t for t in res["tests"] if t.get("family") == "hist_score" and t.get("fold") == fold], n=1)
        if th:
            t = th[0]
            hs.append([fold, f"{t.get('market')}/{t.get('model')}/{t.get('population')}", t.get("n"),
                       fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                       f"[{fmt(t.get('ci_gid_brier')[0])},{fmt(t.get('ci_gid_brier')[1])}]", fmt(t.get("q_bh"))])
    if hs:
        A(md_table(["Fold", "Best cell", "n", "dBrier", "dLogLoss", "CI_gid_B", "q_BH"], hs))
    A("")
    A("Top formal historical score cells (by BH q then p):")
    th = top_rows([t for t in res["tests"] if t.get("family") == "hist_score"], 10)
    if th:
        A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
                   [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                     fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))] for t in th]))
    A("")
    A("## 6. F3 Dec-2026 real Kalshi (Kalshi mid score / real YES ask taker ROI)")
    ms = top_rows([t for t in res["tests"] if t.get("family") == "f3_score_mid"], 10)
    if ms:
        A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
                   [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                     fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))] for t in ms]))
    rt = top_rows([t for t in res["tests"] if t.get("family") == "f3_roi"], kind="roi", n=10)
    if rt:
        A(md_table(["id", "n", "dates", "hit", "ROI", "CI_gid", "CI_date", "q_BH"],
                   [[t["id"], t.get("n"), t.get("n_dates"), fmt(t.get("hit_rate")),
                     pct(t.get("roi"), 2), pct_ci(t.get("ci_gid")), pct_ci(t.get("ci_date")),
                     fmt(t.get("q_bh"))] for t in rt]))
    A("")
    A("## 7. Right-tail accounting (every rung family; candidate model = ANCHOR_NB2)")
    rt_rows = []
    for r in res.get("right_tail_accounting", []):
        rt_rows.append([
            r["fold"], r["market"], r["rung_family"], r["n"], r["player_games"], r["games"], r["et_dates"],
            fmt(r["yes_hit_rate"]), fmt(r["mean_yes_price"]), fmt(r["hit_minus_price"]),
            fmt(r["mean_taker_fee"]), fmt(r["fee_adjusted_taker_roi_buy_all_yes"]),
            fmt(r["predicted_mean"]), fmt(r["reliability_slope_top_tail"]),
            fmt(r["brier_model_primary"]), fmt(r["brier_baseline"]), fmt(r["d_brier"]),
            fmt(r["empirical_skewness"]), fmt(r["market_implied_bernoulli_skew"]),
            fmt(r["exceedance_ratio_hit_vs_market"]),
            fmt(r["placebo_hit_minus_price"]), fmt(r["cand_minus_placebo_hit_minus_price"]),
            fmt(r["stake_dollars"]), fmt(r["pnl_dollars"]),
        ])
    if rt_rows:
        A(md_table(["Fold", "Mkt", "Rung", "n", "P-G", "Games", "Dates", "Hit", "MeanYES", "Hit-Px",
                    "Fee", "ROI_yes", "Pred", "SlopeTop", "BrierM", "BrierB", "dBrier",
                    "EmpSkew", "MktSkew", "Exceed", "PlacH-Px", "Cand-Plac", "Stake$", "PnL$"], rt_rows))
    A("")
    A("### Candidate top-tercile feature cells vs price-matched placebo")
    cp = res.get("candidate_vs_placebo", [])
    if cp:
        A(md_table(["Fold", "Mkt", "Rung", "Feature", "n", "Hit", "MeanPx", "Hit-Px", "ROI",
                    "Plac_Hit-Px", "Plac_ROI", "Cand-Plac_Hit-Px", "Cand-Plac_ROI"],
                   [[r["fold"], r["market"], r["rung_family"], r["feature"], r["n"], fmt(r["hit_rate"]),
                     fmt(r["mean_price"]), fmt(r["hit_minus_price"]), fmt(r["roi"]),
                     fmt(r["placebo_hit_minus_price"]), fmt(r["placebo_roi"]),
                     fmt(r["cand_minus_placebo_hit_minus_price"]), fmt(r["cand_minus_placebo_roi"])] for r in cp[:24]]))
    A("")
    A("## 8. Feature discovery (invented candidates, strict WF OOS, BH/Holm)")
    disc = [t for t in res["tests"] if t.get("family") in ("t2735u_hist", "t2735u_pbp")]
    if disc:
        disc = sorted(disc, key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9,
                                           t.get("p_value") if t.get("p_value") is not None else 9))
        A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
                   [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                     fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))] for t in disc[:20]]))
    A("")
    pbp_notes = res.get("pbp_discovery_notes", [])
    if pbp_notes:
        A(f"- PBP candidate notes: {json.dumps(pbp_notes[:8])}")
    A("")
    A("## 9. Maker fill-conditional diagnostic (shadow_sim; 10 ET dates < 15)")
    mk = res.get("maker") or {}
    A(f"- shadow_cache_rows={mk.get('shadow_cache_rows', 0):,}, shadow_nba_rows={mk.get('shadow_nba_rows', 0):,}, shadow_dates={len(mk.get('shadow_dates', []) or [])} (<15 diagnostic only; no maker claim).")
    if mk.get("series_cells"):
        A(md_table(["tag", "n_matched", "n_fill", "fill_rate", "y_fill", "y_all", "adverse_vs_all", "roi_fill_ceil"],
                   [[c.get("tag"), c.get("n_matched"), c.get("n_fill"), fmt(c.get("fill_rate")),
                     fmt(c.get("y_fill")), fmt(c.get("y_all")), fmt(c.get("adverse_vs_all")),
                     fmt(c.get("roi_fill_ceil"))] for c in mk.get("series_cells", [])]))
    A("")
    A("## 10. Verification (frozen evaluator / blind recompute)")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}
    A(f"- frozen_evaluator rows={fe.get('preds_rows', 0)}, variant={fe.get('variant')}, metrics={json.dumps(fe.get('metrics', {}))}")
    A(f"- blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}")
    A("")
    A("## 11. Artifacts & guardrails")
    A(f"- Script: `{STEM}.py`; Metrics: `{STEM}.json`; Report: `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A(f"- OOS prediction panel: {'retained (EDGE)' if g['EDGE'] else 'deleted per FBQ-667 hygiene (non-EDGE verdict)'}.")
    A("- Research only; no bets/API/secrets/live wiring; read-only SQLite (URI ?mode=ro); no translated_main_fair used; ET slate_date joins; Nov 28-29 excluded; MR-80 proj_minutes<=18 excluded.")
    return "\n".join(lines) + "\n"


def append_master_summary(res):
    g = res["gates"]
    cov = res["f3_coverage"]
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    except Exception:
        txt = ""
    if "FBQ-829 verified summary" in txt:
        log("MASTER_FINDINGS already has FBQ-829 summary; skipping append")
        return
    best_hist = res.get("hist_summary", [])
    best_h = best_hist[0] if best_hist else ["F1", "none", 0, "NA", "NA", "NA"]
    bl = res.get("blind_recompute") or {}
    fe = res.get("frozen_evaluator") or {}
    rt = res.get("right_tail_accounting", [])
    rt_high = [r for r in rt if r["rung_family"] != "normal"]
    n_rt = sum(r["n"] for r in rt_high)
    hit_vs_px = float(np.mean([r["hit_minus_price"] for r in rt_high if r["hit_minus_price"] is not None])) if rt_high else None
    lines = [
        "",
        "## FBQ-829 verified summary (2026-12-26)",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NBA high-alt rebound (10+/12+/14+) & assist (8+/10+/12+) ceiling YES breakouts from missed-shot pool x pace x share, teammate-out, small-ball mismatch, potential assists & drop coverage; parent FBQ-674/662 NO EDGE; FBQ-792 not available locally (INCONCLUSIVE).",
        f"2. **F1/F2 OOS:** hist main={res['hist_audit'].get('main_featured_rows', 0):,}, high-alt={res['hist_audit'].get('high_alt_featured_rows', 0):,}; matched F1&F2 pass specs={len(g['matched_hist_specs'])}; best fold cell={best_h[0]} {best_h[1]} n={best_h[2]} dBrier={best_h[3]} dLL={best_h[4]} q={best_h[5]}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['multiplicity']['n_holm_0_05']}.",
        f"3. **F3 Dec-2026 & right-tail accounting:** coverage gate={cov.get('coverage_gate')} (quote {cov.get('quote_unique_legs', 0):,} legs / {cov.get('quote_et_dates', 0)} ET dates; matched {cov.get('featured_rows', 0):,} rows / {cov.get('featured_et_dates', 0)} dates / {cov.get('featured_games', 0)} games; high-rung rows={cov.get('high_rung_rows', 0):,} dates={cov.get('high_rung_et_dates', 0)}); F3 Kalshi-mid score pass={g['f3_score_mid_pass']}; F3 real-ask taker ROI pass={g['f3_roi_pass']}; high-alt accounting n={n_rt:,} mean hit-minus-price={fmt(hit_vs_px)}; maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic, no maker claim).",
        f"4. **Verification/artifacts:** `{STEM}.py`; `{STEM}.json`; `{STEM}.md`; frozen_evaluator n={fe.get('preds_rows', 0)} metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}; {'OOS preds retained' if g['EDGE'] else 'raw prediction dumps deleted per FBQ-667 hygiene'}.",
        "5. **Guardrails:** zero translated_main_fair rows used (banned rows available recorded: "
        f"{res['hist_audit'].get('translated_main_fair_rows_available', 0):,}); real-vig consensus_main + odds_hist two-sided real-vig ladders + real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP/unmatched excluded); ET slate_date joins; 15+ date/23k+ leg F3 coverage; Nov 28-29 excluded; MR-80 proj_minutes<=18 excluded; read-only SQLite (?mode=ro); no live wiring/API/secrets/bets/git push.",
    ]
    try:
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e}")


def main():
    log(f"{STUDY} start")
    feat, pbp_cov = build_feature_panel()
    hist, hist_audit = load_hist_panel(feat)
    f3, f3_cov, res_counts = load_f3_panel(feat)

    fold_audit, fold_panels = run_hist_folds(hist, feat)
    disc_notes = run_feature_discovery_hist(hist)
    pbp_notes = run_pbp_feature_discovery(hist, f3)

    f3p, f3_fit_info = fit_f3_predictions(hist, f3, feat)
    run_f3_eval(f3p)

    rt_account, cand_placebo = right_tail_accounting(fold_panels, hist, f3p)
    maker = run_maker_diag(f3p)

    multiplicity = apply_multiplicity()
    gates = compute_gates(maker, f3_cov)

    # primary F3 prediction panel for frozen evaluator & artifact
    pred_cols = ["fold", "date", "gid", "pid", "market", "line", "rung_family", "ticker",
                 "y", "p_market", "mid_yes", "yes_ask", "p_model"]
    pred_frames = []
    for fold_name, df in [("F1", fold_panels["F1"]), ("F2", fold_panels["F2"]), ("F3", f3p)]:
        d = df.copy()
        d["fold"] = fold_name
        d["p_model"] = pd.to_numeric(d.get(PRIMARY_MODEL), errors="coerce")
        if fold_name == "F3":
            d["p_market"] = pd.to_numeric(d["mid_yes"], errors="coerce")
            d["yes_ask"] = pd.to_numeric(d["yes_ask"], errors="coerce")
            d["ticker"] = d["ticker"].astype(str)
        else:
            d["p_market"] = pd.to_numeric(d["p_market"], errors="coerce")
            d["mid_yes"] = np.nan
            d["yes_ask"] = pd.to_numeric(d["ask_price"], errors="coerce")
            d["ticker"] = ""
        pred_frames.append(d[[c for c in pred_cols if c in d.columns]].copy())
    preds = pd.concat(pred_frames, ignore_index=True)
    preds = preds[np.isfinite(pd.to_numeric(preds["p_model"], errors="coerce")) &
                  np.isfinite(pd.to_numeric(preds["p_market"], errors="coerce")) &
                  np.isfinite(pd.to_numeric(preds["y"], errors="coerce"))].copy()
    preds["p_b1"] = np.where(preds["fold"] == "F3", np.nan, preds["p_market"])
    preds.to_csv(PREDS_PATH, index=False)
    log(f"wrote OOS prediction panel temporarily rows={len(preds):,}")

    frozen_summary, blind_summary = run_frozen_eval(f3p)

    fit_audit = {
        "F1": fold_audit["F1"].get("count_model_info", {}),
        "F2": fold_audit["F2"].get("count_model_info", {}),
        "F3": f3_fit_info,
    }
    hist_summary = []
    for fold in ["F1", "F2"]:
        th = top_rows([t for t in TESTS if t.get("family") == "hist_score" and t.get("fold") == fold], n=1)
        if th:
            t = th[0]
            hist_summary.append([fold, f"{t.get('market')}/{t.get('model')}/{t.get('population')}",
                                 t.get("n"), t.get("d_brier"), t.get("d_ll"), t.get("q_bh")])
    result = {
        "study": STUDY,
        "spec": "FBQ-829 right-tail ceiling YES T5: NBA high-alt rebound (10+/12+/14+) & assist (8+/10+/12+) breakouts from missed-shot pool x pace x share, small-ball mismatch, teammate-out, potential assists & drop coverage vs B1_market_close / Kalshi mid / real YES asks",
        "seed": SEED, "B": B_BOOT,
        "verdict": gates["verdict"],
        "gates": gates,
        "multiplicity": multiplicity,
        "f3_coverage": f3_cov,
        "results_counts": res_counts,
        "hist_audit": hist_audit,
        "pbp_coverage": pbp_cov,
        "fold_audit": fold_audit,
        "fit_audit": fit_audit,
        "hist_summary": hist_summary,
        "right_tail_accounting": rt_account,
        "candidate_vs_placebo": cand_placebo,
        "discovery_notes": disc_notes,
        "pbp_discovery_notes": pbp_notes,
        "frozen_evaluator": frozen_summary,
        "blind_recompute": blind_summary,
        "maker": maker,
        "tests": TESTS,
        "config": {"min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
                   "min_prior_games": MIN_PRIOR_GAMES, "spread_max": SPREAD_MAX,
                   "taker_fee": TAKER, "maker_fee": MAKER,
                   "rung_labels": RUNG_LABELS, "models": MODELS, "primary_model": PRIMARY_MODEL},
        "artifacts": {"script": f"{STEM}.py", "json": f"{STEM}.json", "report": f"{STEM}.md",
                      "master_findings_append": True},
        "runtime_sec": float(time.time() - T0),
    }
    safe = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe, fh, indent=1)
    report = build_report(safe)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(report)
    append_master_summary(safe)
    # FBQ-667 / disk hygiene: non-winner raw prediction dump deleted.
    if not safe["gates"]["EDGE"]:
        try:
            if PREDS_PATH.exists():
                PREDS_PATH.unlink()
            log("deleted preds CSV per FBQ-667 hygiene (non-EDGE verdict)")
        except Exception as e:
            log(f"preds delete failed: {e}")
    # delete any temp files in work dir
    for pth in list(WORK.glob("*")):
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
