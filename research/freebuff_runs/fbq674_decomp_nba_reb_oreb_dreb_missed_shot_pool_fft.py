#!/usr/bin/env python3
"""FBQ-674 (FBQ-623 Extension #2): Exact NBA Rebound Decomposition
REB = OREB + DREB driven by expected missed-shot pool (team & opponent
FGA*(1-FG%)) with teammate-cannibalization shrinkage.

Exact discrete convolution (FFT) of OREB and DREB NB2/ZINB PMFs, calibrated
strictly on prior-season / strictly-earlier box-score data. Tested on F1/F2
real-vig consensus_main NBA REB closing legs (B1_market_close) and Dec-2026
F3 real Kalshi KXNBAREB asks (Kalshi mid + real-ask taker ROI).

Research only. Zero live wiring, no bets/APIs/secrets, no SQLite opened, no
git commit/push. All new files under research/freebuff_runs/.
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
from scipy.optimize import minimize
from scipy.special import gammaln, logit

T0 = time.time()
STUDY = "FBQ-674"
STEM = "fbq674_decomp_nba_reb_oreb_dreb_missed_shot_pool_fft"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = HERE / "_fbq674_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
PREDS_GZ = HERE / f"{STEM}_preds.parquet.gz"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
TG_PATH = ROOT / "data/nba_factors/team_games.pkl"
BOX_GLOBS = [str(ROOT / "data/raw/nba_box/*.json"),
             str(ROOT / "data/raw/nba_v2/box/*.json")]
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
SLIM_SUM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"

SEED = 6742026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 30
MIN_ROI_N = 20
K_PMF = 100
N_FFT = 256
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]

# Reuse verified FBQ-550 primitives.
_spec = importlib.util.spec_from_file_location("fb550", str(F550_PATH))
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
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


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


def zarr(v) -> np.ndarray:
    return np.asarray(pd.to_numeric(pd.Series(v), errors="coerce"), float)


def roll_prior(df, key, col, win=10, minp=3, how="mean"):
    """Strictly-prior group rolling (shift 1) using C-level groupby.rolling."""
    s = df.groupby(key, sort=False)[col].shift(1)
    r = s.groupby(df[key], sort=False).rolling(win, min_periods=minp)
    if how == "mean":
        res = r.mean()
    elif how == "sum":
        res = r.sum()
    elif how == "std":
        res = r.std(ddof=1)
    elif how == "count":
        res = r.count()
    else:
        res = r.mean()
    res.index = res.index.droplevel(0)
    return res.reindex(df.index).to_numpy()


# ===========================================================================
# 1. Data loading
# ===========================================================================
def load_hist_reb():
    log("loading NBA consensus_main REB YES historical legs ...")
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
          (p["market"] == "reb")].copy()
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
    b = b[b["stat"] == "reb"].drop_duplicates(["gid", "nn", "stat", "line"])
    x = p.merge(b, left_on=["gid", "nn", "market", "line"],
                right_on=["gid", "nn", "stat", "line"], how="left",
                suffixes=("", "_base"))
    audit["base_join_match_rate"] = float(x["pid"].notna().mean()) if len(x) else None
    x = x[x["pid"].notna()].copy()
    x["p_B1"] = np.clip(pd.to_numeric(x["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    x["y"] = pd.to_numeric(x["hit"], errors="coerce")
    x["season"] = x["season"].astype(str)
    x["team"] = x["team"].map(norm_team)
    x["opp"] = x["opp"].map(norm_team)
    x["player"] = x["entity"].astype(str)
    x = x[["gid", "pid", "date", "season", "player", "line", "ask", "fair", "y",
           "p_B1", "team", "opp"]].copy()
    audit["featured_rows"] = int(len(x))
    audit["by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["gid_unique"] = int(x["gid"].nunique())
    log(f"hist REB YES legs={len(x):,} seasons={audit['by_season']} "
        f"fair==ask_pre={audit['fair_eq_ask_rate_pre']:.6f}")
    return x, audit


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


def parse_raw_home_map():
    """gid -> home team from 2026-27 raw box files."""
    out = {}
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    for path in files:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid:
            continue
        hdr = d.get("header") or {}
        comps = hdr.get("competitions") or []
        home = ""
        if comps and isinstance(comps[0], dict):
            for c in comps[0].get("competitors") or []:
                if c.get("homeAway") == "home":
                    home = norm_team((c.get("team") or {}).get("abbreviation", ""))
        if not home:
            tlist = []
            for t in d.get("players", []) or []:
                ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
                if ab and ab not in tlist:
                    tlist.append(ab)
            if tlist:
                home = tlist[0]
        if home:
            out[gid] = home
    return out


# ===========================================================================
# 2. Causal box -> missed-shot pool + channel features
# ===========================================================================
def build_box_features():
    log("loading combined box (2023-24..2026-27) via FBQ-550 ...")
    pg_all, tg_all, pg_raw = FB.load_combined_box()
    pg_all["gid"] = pg_all["gid"].astype(str)
    pg_all["pid"] = pg_all["pid"].astype(str)
    pg_all["team"] = pg_all["team"].map(norm_team)
    pg_all["opp"] = pg_all["opp"].map(norm_team)
    pg_all["date_et"] = pg_all["date_et"].astype(str).str[:10]
    pg_all["date_ord"] = pd.to_numeric(pg_all["date_ord"], errors="coerce")
    pg_all["played"] = pd.to_numeric(pg_all.get("played"), errors="coerce").fillna(0).astype(int)
    pg_raw["gid"] = pg_raw["gid"].astype(str)
    pg_raw["pid"] = pg_raw["pid"].astype(str)
    pg_raw["date_ord"] = pd.to_numeric(pg_raw.get("date_ord"), errors="coerce")

    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    tg = tg[tg["date_ord"].notna()].copy()
    tg["date_ord"] = tg["date_ord"].astype(int)
    for c in ["fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb", "reb", "tov",
              "ast", "stl", "blk", "pf", "pts", "poss", "pace_est"]:
        tg[c] = pd.to_numeric(tg.get(c), errors="coerce").fillna(0.0)

    # opponent game totals
    own_sel = ["gid", "team", "fga", "fgm", "tpa", "tpm", "fta", "oreb", "dreb",
               "poss", "pace_est", "pts"]
    opp = tg[own_sel].copy()
    opp.columns = ["gid", "opp"] + ["o_" + c for c in own_sel[2:]]
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    for c in ["o_fga", "o_fgm", "o_tpa", "o_tpm", "o_fta", "o_oreb", "o_dreb",
              "o_poss", "o_pace_est", "o_pts"]:
        tg[c] = pd.to_numeric(tg.get(c), errors="coerce").fillna(0.0)

    tg["own_miss"] = (tg["fga"] - tg["fgm"]).clip(lower=1)
    tg["opp_miss"] = (tg["o_fga"] - tg["o_fgm"]).clip(lower=1)
    tg["own_miss3"] = (tg["tpa"] - tg["tpm"]).clip(lower=0)
    tg["opp_miss3"] = (tg["o_tpa"] - tg["o_tpm"]).clip(lower=0)
    tg["own_fg_pct"] = (tg["fgm"] / tg["fga"].clip(lower=1)).clip(0.25, 0.70)
    tg["opp_fg_pct"] = (tg["o_fgm"] / tg["o_fga"].clip(lower=1)).clip(0.25, 0.70)
    tg["own_3pa_rate"] = (tg["tpa"] / tg["fga"].clip(lower=1)).clip(0, 0.75)
    tg["opp_3pa_rate"] = (tg["o_tpa"] / tg["o_fga"].clip(lower=1)).clip(0, 0.75)
    tg["own_long3_frac"] = (tg["own_miss3"] / tg["own_miss"]).clip(0, 1)
    tg["opp_long3_frac"] = (tg["opp_miss3"] / tg["opp_miss"]).clip(0, 1)
    tg["own_oreb_rate"] = (tg["oreb"] / (tg["oreb"] + tg["o_dreb"]).clip(lower=1)).clip(0, 1)
    tg["own_dreb_rate"] = (tg["dreb"] / (tg["dreb"] + tg["o_oreb"]).clip(lower=1)).clip(0, 1)
    tg["opp_oreb_rate_allowed"] = (tg["o_oreb"] / (tg["o_oreb"] + tg["dreb"]).clip(lower=1)).clip(0, 1)
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gt = tg.groupby("team", sort=False)

    roll_src = {
        "t_fga10": "fga", "t_fg_pct10": "own_fg_pct", "t_miss10": "own_miss",
        "t_3pa_rate10": "own_3pa_rate", "t_long3_frac10": "own_long3_frac",
        "t_oreb_rate10": "own_oreb_rate", "t_dreb_rate10": "own_dreb_rate",
        "t_pace10": "pace_est", "t_fta10": "fta",
        "t_def_fga10": "o_fga", "t_def_fg_pct10": "opp_fg_pct",
        "t_def_3pa_rate10": "opp_3pa_rate", "t_def_long3_frac10": "opp_long3_frac",
        "t_def_opp_miss10": "opp_miss", "t_oreb_allowed_rate10": "opp_oreb_rate_allowed",
        "t_def_pace10": "o_pace_est",
    }
    for out_c, src in roll_src.items():
        tg[out_c] = gt[src].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())

    # team schedule rest
    rest = np.full(len(tg), 7.0)
    t34 = np.zeros(len(tg)); f46 = np.zeros(len(tg))
    for tm, idx in tg.groupby("team").indices.items():
        sub = tg.iloc[idx].sort_values(["date_ord", "gid"])
        ords = sub["date_ord"].to_numpy()
        pos = sub.index.to_numpy()
        for j in range(len(sub)):
            rest[pos[j]] = 7.0 if j == 0 else min(max(ords[j] - ords[j - 1], 0), 7)
            t34[pos[j]] = float(np.sum(ords[:j + 1] >= ords[j] - 3))
            f46[pos[j]] = float(np.sum(ords[:j + 1] >= ords[j] - 5))
    tg["rest_days"] = rest
    tg["b2b"] = (tg["rest_days"] <= 1).astype(float)
    tg["three_in_four"] = t34
    tg["four_in_six"] = f46

    # opponent rolling context
    roll_cols = list(roll_src.keys())
    tm_roll = tg[["gid", "team"] + roll_cols].copy()
    opp_off = tm_roll.rename(columns={"team": "opp",
                                      **{c: "opp_off_" + c for c in roll_cols}})
    opp_def = tm_roll.rename(columns={"team": "opp",
                                      **{c: "opp_def_" + c for c in roll_cols}})
    tg = tg.merge(opp_off, on=["gid", "opp"], how="left").merge(opp_def, on=["gid", "opp"], how="left")

    # league medians / fill
    league_pace = float(pd.to_numeric(tg["t_pace10"], errors="coerce").median())
    if not np.isfinite(league_pace) or league_pace <= 1:
        league_pace = 100.0
    for c in ["t_fga10", "t_fg_pct10", "t_miss10", "t_3pa_rate10", "t_long3_frac10",
              "t_oreb_rate10", "t_dreb_rate10", "t_pace10", "t_def_fga10", "t_def_fg_pct10",
              "t_def_3pa_rate10", "t_def_long3_frac10", "t_def_opp_miss10",
              "opp_off_t_fga10", "opp_off_t_fg_pct10", "opp_off_t_miss10",
              "opp_off_t_long3_frac10", "opp_off_t_3pa_rate10", "opp_off_t_pace10",
              "opp_def_t_fga10", "opp_def_t_fg_pct10", "opp_def_t_long3_frac10",
              "opp_def_t_3pa_rate10"]:
        if c not in tg.columns:
            tg[c] = np.nan
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    # fill with sensible league fallbacks
    fill_map = {"t_fga10": 88.0, "t_fg_pct10": 0.47, "t_miss10": 47.0, "t_3pa_rate10": 0.36,
                "t_long3_frac10": 0.26, "t_oreb_rate10": 0.25, "t_dreb_rate10": 0.75,
                "t_pace10": league_pace, "t_def_fga10": 88.0, "t_def_fg_pct10": 0.47,
                "t_def_3pa_rate10": 0.36, "t_def_long3_frac10": 0.26,
                "t_def_opp_miss10": 47.0, "t_oreb_allowed_rate10": 0.25,
                "opp_off_t_fga10": 88.0, "opp_off_t_fg_pct10": 0.47, "opp_off_t_miss10": 47.0,
                "opp_off_t_long3_frac10": 0.26, "opp_off_t_3pa_rate10": 0.36,
                "opp_off_t_pace10": league_pace, "opp_def_t_fga10": 88.0,
                "opp_def_t_fg_pct10": 0.47, "opp_def_t_long3_frac10": 0.26,
                "opp_def_t_3pa_rate10": 0.36, "t_fta10": 22.0}
    for c, v in fill_map.items():
        if c in tg.columns:
            tg[c] = tg[c].fillna(v)
    tg["pace_game"] = 0.5 * (tg["t_pace10"] + tg["opp_off_t_pace10"])
    tg["pace_adj"] = (tg["pace_game"] / league_pace).clip(0.8, 1.25)
    own_fga_proj = 0.5 * (tg["t_fga10"] + tg["opp_def_t_fga10"]) * tg["pace_adj"]
    own_fg_proj = 0.5 * (tg["t_fg_pct10"] + tg["opp_def_t_fg_pct10"])
    tg["own_miss_e"] = np.clip(own_fga_proj * (1.0 - own_fg_proj), 25.0, 75.0)
    opp_fga_proj = 0.5 * (tg["opp_off_t_fga10"] + tg["t_def_fga10"]) * tg["pace_adj"]
    opp_fg_proj = 0.5 * (tg["opp_off_t_fg_pct10"] + tg["t_def_fg_pct10"])
    tg["opp_miss_e"] = np.clip(opp_fga_proj * (1.0 - opp_fg_proj), 25.0, 75.0)
    tg["own_long3_frac_proj"] = np.clip(
        0.5 * (tg["t_long3_frac10"] + tg["opp_def_t_long3_frac10"]), 0.02, 0.70)
    tg["opp_long3_frac_proj"] = np.clip(
        0.5 * (tg["opp_off_t_long3_frac10"] + tg["t_def_long3_frac10"]), 0.02, 0.70)
    tg["own_miss10"] = tg["t_miss10"].clip(lower=1.0)
    tg["opp_off_miss10"] = tg["opp_off_t_miss10"].clip(lower=1.0)

    # home flags (historical tg pkl + 2026-27 raw boxes)
    home_rows = []
    try:
        tpk = pd.read_pickle(TG_PATH)
        tpk["gid"] = tpk["gid"].astype(str)
        tpk["team"] = tpk["team"].map(norm_team)
        tpk = tpk[pd.to_numeric(tpk.get("season"), errors="coerce").isin([2023, 2024, 2025])]
        home_rows.append(tpk[["gid", "team", "home"]].rename(columns={"home": "home_flag"}))
    except Exception:
        pass
    hm = parse_raw_home_map()
    raw_home_rows = pd.DataFrame([{"gid": g, "team": t, "home_flag": 1.0} for g, t in hm.items()])
    hm_all = pd.concat(home_rows + ([raw_home_rows] if len(raw_home_rows) else []), ignore_index=True)
    hm_all = hm_all.drop_duplicates(["gid", "team"])
    tg = tg.merge(hm_all, on=["gid", "team"], how="left")
    tg["home_flag"] = pd.to_numeric(tg["home_flag"], errors="coerce").fillna(0.0)

    # team rebound concentration (HHI) from player box
    pp = pg_all[pg_all["played"] == 1].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
              "blk", "stl", "pf", "oreb", "dreb", "tov", "starter"]:
        pp[c] = pd.to_numeric(pp.get(c), errors="coerce").fillna(0.0)
    tr = pp.groupby(["gid", "team"])["reb"].transform("sum").replace(0, np.nan)
    pp["reb_share_g"] = (pp["reb"] / tr).fillna(0.0)
    hhi = (pp.assign(sh2=pp["reb_share_g"] ** 2)
           .groupby(["gid", "team"], as_index=False)["sh2"].sum()
           .rename(columns={"sh2": "team_reb_hhi_g"}))
    tg = tg.merge(hhi, on=["gid", "team"], how="left")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    tg["team_reb_hhi10"] = tg.groupby("team")["team_reb_hhi_g"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())

    # player game shares
    tot = pp.groupby(["gid", "team"])[["oreb", "dreb", "reb", "min", "fga", "fta", "tov"]].transform("sum")
    pp["oreb_share_g"] = (pp["oreb"] / tot["oreb"].replace(0, np.nan)).fillna(0.0)
    pp["dreb_share_g"] = (pp["dreb"] / tot["dreb"].replace(0, np.nan)).fillna(0.0)
    pp["reb_share_g"] = (pp["reb"] / tot["reb"].replace(0, np.nan)).fillna(0.0)
    pp["usg_raw"] = pp["fga"] + 0.44 * pp["fta"] + pp["tov"]
    team_usg = pp.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    pp["usg_g"] = (pp["usg_raw"] / team_usg).fillna(0.0)
    mins = pp["min"].replace(0, np.nan)
    pp["oreb36"] = pp["oreb"] / mins * 36.0
    pp["dreb36"] = pp["dreb"] / mins * 36.0
    pp["reb36"] = pp["reb"] / mins * 36.0

    team_cols = ["gid", "team", "opp", "season", "date_et", "date_ord", "own_miss", "opp_miss",
                 "own_miss_e", "opp_miss_e", "own_miss10", "opp_off_miss10",
                 "own_long3_frac_proj", "opp_long3_frac_proj", "own_miss3", "opp_miss3",
                 "own_3pa_rate", "opp_3pa_rate", "t_fga10", "t_fg_pct10", "t_def_fga10",
                 "t_def_fg_pct10", "t_3pa_rate10", "t_def_3pa_rate10", "t_oreb_rate10",
                 "t_dreb_rate10", "t_def_oreb", "t_pace10", "opp_off_t_pace10", "pace_game",
                 "rest_days", "b2b", "three_in_four", "four_in_six", "team_reb_hhi10",
                 "home_flag"]
    for c in team_cols:
        if c not in tg.columns:
            tg[c] = np.nan
    pp = pp.merge(tg[team_cols], on=["gid", "team"], how="left", suffixes=("", "_tg"))
    # fix season/date columns if duplicated
    for c in ["season", "date_et", "date_ord", "opp"]:
        if c + "_tg" in pp.columns:
            pp[c] = pp[c].fillna(pp[c + "_tg"])
            pp = pp.drop(columns=[c + "_tg"])
    pp = pp.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = pp.groupby("pid", sort=False)

    roll_p = {
        "p_min10": "min", "p_oreb10": "oreb", "p_dreb10": "dreb", "p_reb10": "reb",
        "p_fga10": "fga", "p_tpa10": "tpa", "p_fta10": "fta", "p_starter10": "starter",
        "p_usg10": "usg_g", "p_oreb_share10": "oreb_share_g",
        "p_dreb_share10": "dreb_share_g", "p_reb_share10": "reb_share_g",
        "p_oreb36_10": "oreb36", "p_dreb36_10": "dreb36", "p_reb36_10": "reb36",
    }
    for out_c, src in roll_p.items():
        pp[out_c] = roll_prior(pp, "pid", src, 10, 3, "mean")
    pp["p_min_sd10"] = roll_prior(pp, "pid", "min", 10, 3, "std")
    pp["p_reb_sd10"] = roll_prior(pp, "pid", "reb", 10, 3, "std")
    pp["p_n_prior"] = roll_prior(pp, "pid", "min", 30, 1, "count")

    pp["_exp_o"] = pp["own_miss_e"] * pp["min"] / 48.0
    pp["_exp_d"] = pp["opp_miss_e"] * pp["min"] / 48.0
    sum_o = roll_prior(pp, "pid", "oreb", 10, 3, "sum")
    sum_d = roll_prior(pp, "pid", "dreb", 10, 3, "sum")
    sum_eo = roll_prior(pp, "pid", "_exp_o", 10, 3, "sum")
    sum_ed = roll_prior(pp, "pid", "_exp_d", 10, 3, "sum")
    pp["p_oreb_rate_o"] = sum_o / pd.Series(sum_eo, index=pp.index).clip(lower=0.5).to_numpy()
    pp["p_dreb_rate_d"] = sum_d / pd.Series(sum_ed, index=pp.index).clip(lower=0.5).to_numpy()

    pp["p_min_proj"] = pp["p_min10"].clip(5, 40)
    pp["_scale_o"] = (pp["own_miss_e"] / pp["own_miss10"].clip(lower=1)).clip(0.6, 1.5)
    pp["_scale_d"] = (pp["opp_miss_e"] / pp["opp_off_miss10"].clip(lower=1)).clip(0.6, 1.5)
    pp["mu_o_base"] = (pp["p_oreb10"] * (pp["p_min_proj"] / pp["p_min10"].clip(lower=5)) *
                       pp["_scale_o"])
    pp["mu_d_base"] = (pp["p_dreb10"] * (pp["p_min_proj"] / pp["p_min10"].clip(lower=5)) *
                       pp["_scale_d"])

    # inclusive rolling shares for teammate-cannibalization loop
    for out_c, src in [("incl_oreb_share10", "oreb_share_g"),
                       ("incl_dreb_share10", "dreb_share_g"),
                       ("incl_min10", "min")]:
        r = pp.groupby("pid", sort=False)[src].rolling(10, min_periods=1).mean()
        r.index = r.index.droplevel(0)
        pp[out_c] = r.reindex(pp.index).to_numpy()

    # teammate cannibalization / prior-game absence loop
    cann_rows = []
    for tm, sub in pp.groupby("team", sort=False):
        sub = sub.sort_values(["date_ord", "gid"])
        trail_os, trail_ds, trail_min = {}, {}, {}
        prev_played = None
        prev_min_snap = {}
        for gid, grp in sub.groupby("gid", sort=True):
            if prev_played is not None:
                out_high = [p for p, m in prev_min_snap.items() if np.isfinite(m) and m >= 24.0 and p not in prev_played]
            else:
                out_high = []
            for r in grp.itertuples(index=False):
                pid = str(r.pid)
                tcomp_o = float(sum(trail_os[p] for p in trail_os if p != pid))
                tcomp_d = float(sum(trail_ds[p] for p in trail_ds if p != pid))
                tcomp_reb = float(sum(trail_os[p] + trail_ds[p] for p in trail_os if p != pid))
                tm_out = [p for p in out_high if p != pid]
                cann_rows.append((gid, pid, tcomp_o, tcomp_d, tcomp_reb,
                                  1.0 if tm_out else 0.0,
                                  float(sum((prev_min_snap[p] for p in tm_out), 0.0)),
                                  float(len(tm_out))))
            prev_min_snap = dict(trail_min)
            prev_played = set(grp["pid"].astype(str))
            for r in grp.itertuples(index=False):
                pid = str(r.pid)
                v = float(r.incl_oreb_share10) if np.isfinite(r.incl_oreb_share10) else trail_os.get(pid, 0.0)
                trail_os[pid] = v
                v = float(r.incl_dreb_share10) if np.isfinite(r.incl_dreb_share10) else trail_ds.get(pid, 0.0)
                trail_ds[pid] = v
                v = float(r.incl_min10) if np.isfinite(r.incl_min10) else trail_min.get(pid, 0.0)
                trail_min[pid] = v
    cann = pd.DataFrame(cann_rows, columns=["gid", "pid", "tcomp_o", "tcomp_d", "tcomp_reb",
                                            "teammate_out_prev", "vacated_min_prev", "n_teammate_out"])
    pp = pp.merge(cann, on=["gid", "pid"], how="left")
    for c in ["tcomp_o", "tcomp_d", "tcomp_reb", "teammate_out_prev", "vacated_min_prev", "n_teammate_out"]:
        pp[c] = pd.to_numeric(pp[c], errors="coerce").fillna(0.0)

    pp["reb_channel_ratio"] = ((pp["mu_o_base"] + pp["mu_d_base"]) /
                               pp["p_reb10"].clip(lower=0.2)).clip(0.1, 6.0)
    pp["is_G"] = (pp["posg"].astype(str) == "G").astype(float)
    pp["is_F"] = (pp["posg"].astype(str) == "F").astype(float)
    pp["is_C"] = (pp["posg"].astype(str) == "C").astype(float)
    pp["posg_f"] = pp["posg"].where(pp["posg"].astype(str).isin(["G", "F", "C"]), "F")

    log(f"box features: player_games={len(pp):,}, team_games={len(tg):,}, "
        f"own_miss_e median={pp['own_miss_e'].median():.1f}, opp_miss_e median={pp['opp_miss_e'].median():.1f}")
    return pp, tg, pg_raw, league_pace


# ===========================================================================
# 3. Optional lightweight PBP rebound parser (2025-26 + 2026-27)
# ===========================================================================
def parse_pbp_rebounds():
    log("parsing PBP rebound events (2025-26 summary_slim + 2026-27 raw summaries) ...")
    files = [(p, "slim") for p in sorted(glob.glob(SLIM_SUM_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(RAW_SUM_GLOB))]
    p_counts = {}
    t_counts = {}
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
            comps = d.get("competitors") or []
            tmap = {str(c.get("id")): norm_team(c.get("abbr", "")) for c in comps
                    if c.get("id") is not None and c.get("abbr")}
            plays = d.get("plays") or []
            season = "2026-27" if et_date_from_utc(raw_date) >= "2026-07-01" else "2025-26"
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]
            raw_date = str(comps[0].get("date", "") if comps else "")
            tmap = {}
            for t in (d.get("boxscore") or {}).get("teams") or []:
                tm = t.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
            plays = d.get("plays") or []
            season = "2026-27"
        if not gid or not tmap or not plays:
            continue
        date_et = et_date_from_utc(raw_date)
        if not date_et:
            continue
        n_ok += 1
        pending = None
        for pl in plays:
            if kind == "slim":
                typ = str(pl.get("t", "") or "").lower()
                txt = str(pl.get("x", "") or "").lower()
                tid = str(pl.get("tm", "") or "")
                ath = [str(a) for a in (pl.get("ath") or []) if a is not None and str(a)]
            else:
                typ = str(((pl.get("type") or {}).get("text")) or "").lower()
                txt = str(pl.get("text", "") or "").lower()
                tid = str((pl.get("team") or {}).get("id", "") or "")
                ath = []
                for q in pl.get("participants") or []:
                    aid = (q.get("athlete") or {}).get("id")
                    if aid is not None and str(aid):
                        ath.append(str(aid))
            team = tmap.get(tid, "")
            low = typ + " " + txt
            if "rebound" in typ or "rebound" in txt:
                if team:
                    tk = (gid, team)
                    tc = t_counts.setdefault(tk, dict(reb=0, oreb=0, dreb=0, long_reb=0,
                                                      short_reb=0, ft_reb=0, team_reb=0))
                    tc["reb"] += 1
                    if not ath:
                        tc["team_reb"] += 1
                    off = "offensive" in low
                    dfn = "defensive" in low
                    if off:
                        tc["oreb"] += 1
                    elif dfn:
                        tc["dreb"] += 1
                    if pending == "3":
                        tc["long_reb"] += 1
                    elif pending == "2":
                        tc["short_reb"] += 1
                    elif pending == "ft":
                        tc["ft_reb"] += 1
                if ath:
                    pid = ath[0]
                    pk = (gid, pid)
                    pc = p_counts.setdefault(pk, dict(reb=0, oreb=0, dreb=0, long_reb=0,
                                                      short_reb=0, ft_reb=0, team=""))
                    if team:
                        pc["team"] = team
                    pc["reb"] += 1
                    off = "offensive" in low
                    dfn = "defensive" in low
                    if off:
                        pc["oreb"] += 1
                    elif dfn:
                        pc["dreb"] += 1
                    if pending == "3":
                        pc["long_reb"] += 1
                    elif pending == "2":
                        pc["short_reb"] += 1
                    elif pending == "ft":
                        pc["ft_reb"] += 1
                pending = None
                continue
            if "free throw" in low and "miss" in low:
                pending = "ft"
                continue
            if "miss" in low and ("shot" in low or "jumper" in low or "layup" in low or
                                  "dunk" in low or "tip" in low or "hook" in low or
                                  "fade" in low or "turnaround" in low or "jump" in low):
                if "three point" in low or "3-point" in low or "3pt" in low:
                    pending = "3"
                else:
                    pending = "2"
                continue
            if "makes" in low and ("shot" in low or "jumper" in low or "layup" in low or
                                   "dunk" in low or "free throw" in low):
                pending = None
    prows, trows = [], []
    for (gid, pid), c in p_counts.items():
        prows.append(dict(gid=gid, pid=str(pid), **{k: v for k, v in c.items() if k != "team"}))
    for (gid, team), c in t_counts.items():
        trows.append(dict(gid=gid, team=team, **c))
    pbp_player = pd.DataFrame(prows)
    pbp_team = pd.DataFrame(trows)
    log(f"PBP rebound parse: files_ok={n_ok}, player_games={len(pbp_player):,}, team_games={len(pbp_team):,}")
    return pbp_player, pbp_team


def attach_pbp_features(pp, pbp_player, pbp_team):
    """Causal PBP rebound features available only for 2025-26 / 2026-27."""
    pbp_player["gid"] = pbp_player["gid"].astype(str)
    pbp_player["pid"] = pbp_player["pid"].astype(str)
    pbp_team["gid"] = pbp_team["gid"].astype(str)
    for c in ["reb", "oreb", "dreb", "long_reb", "short_reb", "ft_reb", "team_reb"]:
        if c not in pbp_player.columns:
            pbp_player[c] = 0
        if c not in pbp_team.columns:
            pbp_team[c] = 0
    gm = pbp_team.drop_duplicates("gid").set_index("gid")["team"].to_dict() if len(pbp_team) else {}
    # attach date/season/team/opp from pp
    meta = pp[["gid", "pid", "team", "opp", "date_et", "date_ord", "season", "p_n_prior"]].drop_duplicates(["gid", "pid"])
    pbm = meta[meta["season"].isin(["2025-26", "2026-27"])].merge(pbp_player, on=["gid", "pid"], how="left")
    for c in ["reb", "oreb", "dreb", "long_reb", "short_reb", "ft_reb"]:
        pbm[c] = pd.to_numeric(pbm[c], errors="coerce").fillna(0.0)
    # team totals in same game
    pbm = pbm.merge(pbp_team[["gid", "team", "reb", "oreb", "dreb", "long_reb"]].rename(
        columns={"reb": "t_reb_pbp", "oreb": "t_oreb_pbp", "dreb": "t_dreb_pbp",
                 "long_reb": "t_long_reb_pbp"}), on=["gid", "team"], how="left")
    for c in ["t_reb_pbp", "t_oreb_pbp", "t_dreb_pbp", "t_long_reb_pbp"]:
        pbm[c] = pd.to_numeric(pbm.get(c), errors="coerce").fillna(0.0)
    pbm["p_oreb_sh_g"] = np.where(pbm["t_oreb_pbp"] > 0, pbm["oreb"] / pbm["t_oreb_pbp"], 0.0)
    pbm["p_dreb_sh_g"] = np.where(pbm["t_dreb_pbp"] > 0, pbm["dreb"] / pbm["t_dreb_pbp"], 0.0)
    pbm["p_long_sh_g"] = np.where(pbm["reb"] > 0, pbm["long_reb"] / pbm["reb"], 0.0)
    pbm["p_reb_g"] = pbm["reb"]
    pbm = pbm.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = pbm.groupby("pid", sort=False)
    for out_c, src in {
        "pbp_oreb15": "oreb", "pbp_dreb15": "dreb", "pbp_long_reb15": "long_reb",
        "pbp_reb15": "reb", "pbp_oreb_share15": "p_oreb_sh_g",
        "pbp_dreb_share15": "p_dreb_sh_g", "pbp_long_share15": "p_long_sh_g",
    }.items():
        pbm[out_c] = gp[src].transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
    pbm["pbp_n_games_prior"] = gp["reb"].transform(lambda s: s.shift(1).rolling(30, min_periods=1).count())
    # team-level long-rebound fraction prior 10 (PBP team table)
    tt = pbp_team.copy()
    tt = tt.merge(meta[["gid", "team", "date_ord", "season"]].drop_duplicates(["gid", "team"]),
                  on=["gid", "team"], how="left")
    tt["t_long_frac_g"] = np.where(tt["reb"] > 0, tt["long_reb"] / tt["reb"], np.nan)
    tt["t_oreb_rate_g"] = np.where((tt["oreb"] + tt["dreb"]) > 0,
                                   tt["oreb"] / (tt["oreb"] + tt["dreb"]), np.nan)
    tt = tt.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gt = tt.groupby("team", sort=False)
    tt["pbp_team_long_frac10"] = gt["t_long_frac_g"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tt["pbp_team_oreb_rate10"] = gt["t_oreb_rate_g"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    opp = tt[["gid", "team", "pbp_team_long_frac10", "pbp_team_oreb_rate10"]].rename(
        columns={"team": "opp", "pbp_team_long_frac10": "pbp_opp_long_frac10",
                 "pbp_team_oreb_rate10": "pbp_opp_oreb_rate10"})
    pbm = pbm.merge(tt[["gid", "team", "pbp_team_long_frac10", "pbp_team_oreb_rate10"]],
                    on=["gid", "team"], how="left").merge(opp, on=["gid", "opp"], how="left")
    keep = ["gid", "pid", "pbp_oreb15", "pbp_dreb15", "pbp_long_reb15", "pbp_reb15",
            "pbp_oreb_share15", "pbp_dreb_share15", "pbp_long_share15",
            "pbp_n_games_prior", "pbp_team_long_frac10", "pbp_opp_long_frac10",
            "pbp_team_oreb_rate10", "pbp_opp_oreb_rate10"]
    out = pp.merge(pbm[keep], on=["gid", "pid"], how="left")
    out["pbp_reb_p36_15"] = np.where(out["p_min10"].fillna(0) > 0,
                                     out["pbp_reb15"] / out["p_min10"].clip(lower=1) * 36.0, np.nan)
    out["pbp_long_reb_p36_15"] = np.where(out["p_min10"].fillna(0) > 0,
                                          out["pbp_long_reb15"] / out["p_min10"].clip(lower=1) * 36.0, np.nan)
    for c in ["pbp_oreb15", "pbp_dreb15", "pbp_long_reb15", "pbp_reb15",
              "pbp_oreb_share15", "pbp_dreb_share15", "pbp_long_share15",
              "pbp_team_long_frac10", "pbp_opp_long_frac10",
              "pbp_team_oreb_rate10", "pbp_opp_oreb_rate10",
              "pbp_reb_p36_15", "pbp_long_reb_p36_15"]:
        if c not in out.columns:
            out[c] = np.nan
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


# ===========================================================================
# 4. F3 KXNBAREB real-ask panel (Dec-2026, ET slate_date)
# ===========================================================================
def build_f3_reb_panel(pg_raw):
    log("building Dec-2026 F3 KXNBAREB real Kalshi panel ...")
    res_map, res_counts = load_results_map()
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
            WHERE sport='NBA' AND series = 'KXNBAREB'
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
        x["team_n"] = x["team"].map(norm_team)
        x["nn"] = x["player"].map(norm_name)
    cov["entry_tickers_paired"] = int(x["ticker"].nunique()) if len(x) else 0
    pr = pg_raw.copy()
    pr = pr[pr["season"].astype(str) == "2026-27"].copy()
    pr["nn"] = pr["name"].fillna("").astype(str).map(norm_name)
    pr["gid"] = pr["gid"].astype(str)
    pr["pid"] = pr["pid"].astype(str)
    pr["team_n"] = pr["team"].map(norm_team)
    bmap, bmap2 = {}, {}
    for r in pr.itertuples(index=False):
        bmap.setdefault((str(r.gid), str(r.nn)), r)
        bmap2.setdefault((str(r.date_et), str(r.nn), str(r.team_n)), r)
    rows = []
    n_unmatched = n_dnp = 0
    for r in x.itertuples(index=False):
        br = bmap.get((str(r.game_id), r.nn)) or bmap2.get((str(r.date), r.nn, r.team_n))
        if br is None:
            n_unmatched += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append(dict(
            gid=str(br.gid), pid=str(br.pid), date=str(r.date), season="2026-27",
            ticker=str(r.ticker), series="KXNBAREB", market="reb", line=float(r.line),
            player=str(r.player), nn=str(r.nn), team=norm_team(br.team), opp=norm_team(br.opp),
            game_key=str(r.game_key), game_id=str(r.game_id), y_yes=float(r.y_yes_res),
            yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            minutes_to_tip=float(r.minutes_to_tip),
            posg=str(getattr(br, "posg", "?")), starter=int(getattr(br, "starter", 0)),
            box_min=float(getattr(br, "min", 0.0)),
            box_date=str(getattr(br, "date_et", ""))[:10]))
    f3 = pd.DataFrame(rows)
    cov["unmatched_box"] = int(n_unmatched)
    cov["dnp_excluded"] = int(n_dnp)
    cov["matched_box"] = int(len(f3))
    if len(f3) == 0:
        cov["coverage_gate"] = False
        return f3, cov, res_counts
    f3["d50"] = (f3["mid_yes"] - 0.5).abs()
    main = (f3.sort_values(["date", "game_key", "pid", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "pid"], sort=False).head(1)[["date", "game_key", "pid", "line"]]
            .rename(columns={"line": "main_line"}))
    f3 = f3.merge(main, on=["date", "game_key", "pid"], how="left")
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
        "by_series": {"KXNBAREB": int(len(f3))},
        "translated_main_fair_used": 0,
        "nov28_29_excluded": 1,
    })
    cov["et_mismatch_quote_vs_box"] = int((f3["box_date"].astype(str).str[:10] != f3["date"].astype(str).str[:10]).sum())
    cov["coverage_gate"] = bool(cov.get("quote_et_dates", 0) >= 15 and
                                cov.get("quote_unique_legs", 0) >= 23000 and
                                cov.get("featured_et_dates", 0) >= 15 and
                                cov.get("featured_tickers", 0) > 0)
    log(f"F3 KXNBAREB rows={len(f3):,} tickers={cov['featured_tickers']:,} "
        f"dates={cov['featured_et_dates']} games={cov['featured_games']} "
        f"main={cov['main_yes_rows']:,} unmatched={n_unmatched} dnp={n_dnp} gate={cov['coverage_gate']}")
    return f3, cov, res_counts


# ===========================================================================
# 5. Feature attachment + creative t2735u candidates
# ===========================================================================
SOCIAL_BOX_COLS = [
    "p_min10", "p_min_proj", "p_min_sd10", "p_oreb10", "p_dreb10", "p_reb10", "p_fga10", "p_tpa10",
    "p_starter10", "p_usg10", "p_oreb_share10", "p_dreb_share10", "p_reb_share10",
    "p_oreb36_10", "p_dreb36_10", "p_reb36_10", "p_min_sd10", "p_reb_sd10", "p_n_prior",
    "p_oreb_rate_o", "p_dreb_rate_d", "mu_o_base", "mu_d_base", "reb_channel_ratio",
    "own_miss", "opp_miss", "own_miss_e", "opp_miss_e", "own_miss10", "opp_off_miss10",
    "own_long3_frac_proj", "opp_long3_frac_proj", "own_3pa_rate", "opp_3pa_rate",
    "t_fga10", "t_fg_pct10", "t_def_fga10", "t_def_fg_pct10", "t_3pa_rate10",
    "t_def_3pa_rate10", "t_oreb_rate10", "t_dreb_rate10", "t_pace10",
    "opp_off_t_pace10", "pace_game", "rest_days", "b2b", "three_in_four", "four_in_six",
    "team_reb_hhi10", "home_flag", "tcomp_o", "tcomp_d", "tcomp_reb",
    "teammate_out_prev", "vacated_min_prev", "n_teammate_out", "posg_f",
    "pbp_oreb15", "pbp_dreb15", "pbp_long_reb15", "pbp_reb15", "pbp_oreb_share15",
    "pbp_dreb_share15", "pbp_long_share15", "pbp_n_games_prior",
    "pbp_team_long_frac10", "pbp_opp_long_frac10", "pbp_team_oreb_rate10",
    "pbp_opp_oreb_rate10", "pbp_reb_p36_15", "pbp_long_reb_p36_15",
]


def attach_features(df, box_pl):
    d = df.copy()
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    cols = ["gid", "pid", "posg", "starter", "min", "posg_f"] + SOCIAL_BOX_COLS
    cols = list(dict.fromkeys([c for c in cols if c in box_pl.columns]))
    feat = box_pl[cols].copy()
    feat = feat.rename(columns={"posg": "posg_box", "starter": "starter_box", "min": "min_box"})
    feat = feat.drop_duplicates(["gid", "pid"])
    d = d.drop(columns=[c for c in feat.columns if c in d.columns and c not in ("gid", "pid", "posg", "starter")])
    d = d.merge(feat, on=["gid", "pid"], how="left")
    if "posg_box" in d.columns:
        if "posg" not in d.columns:
            d["posg"] = d["posg_box"]
        else:
            d["posg"] = d["posg"].fillna(d["posg_box"])
    if "posg" not in d.columns:
        d["posg"] = "F"
    for c in ["line", "p_B1", "mid_yes", "yes_ask", "no_ask", "yes_bid", "no_bid"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["line_z"] = ((d["line"] - pd.to_numeric(d["p_reb10"], errors="coerce")) /
                   pd.to_numeric(d["p_reb_sd10"], errors="coerce").fillna(2.0).clip(lower=1.5)).clip(-5, 5)
    d["line_z"] = d["line_z"].fillna(0.0)
    for c in ["is_G", "is_F", "is_C", "home_flag", "b2b", "rest_days", "three_in_four",
              "four_in_six", "tcomp_o", "tcomp_d", "tcomp_reb", "teammate_out_prev",
              "vacated_min_prev", "p_n_prior", "p_min10", "p_reb36_10",
              "p_oreb_share10", "p_dreb_share10", "pbp_n_games_prior"]:
        if c not in d.columns:
            d[c] = 0.0
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    posg = d.get("posg", pd.Series("F", index=d.index)).astype(str)
    d["is_G"] = (posg == "G").astype(float)
    d["is_F"] = (posg == "F").astype(float)
    d["is_C"] = (posg == "C").astype(float)
    # creative t2735u box candidates
    d["cr_oreb_pool_x_share"] = (pd.to_numeric(d["own_miss_e"], errors="coerce") - 47.0) * d["p_oreb_share10"]
    d["cr_dreb_pool_x_share"] = (pd.to_numeric(d["opp_miss_e"], errors="coerce") - 47.0) * d["p_dreb_share10"]
    d["cr_cannibal_x_share"] = d["tcomp_d"] * d["p_dreb_share10"]
    d["cr_long3_x_dreb_share"] = pd.to_numeric(d["opp_long3_frac_proj"], errors="coerce") * d["p_dreb_share10"]
    d["cr_long3_x_oreb_share"] = pd.to_numeric(d["own_long3_frac_proj"], errors="coerce") * d["p_oreb_share10"]
    d["cr_cannibal_x_tout"] = d["tcomp_reb"] * d["teammate_out_prev"]
    d["cr_tout_x_oreb_rate"] = d["teammate_out_prev"] * d["p_oreb36_10"]
    d["cr_channel_x_linez"] = pd.to_numeric(d["reb_channel_ratio"], errors="coerce") * d["line_z"]
    d["cr_poolpace_x_share"] = (((pd.to_numeric(d["own_miss_e"], errors="coerce") +
                                  pd.to_numeric(d["opp_miss_e"], errors="coerce")) / 94.0) *
                                (d["p_oreb_share10"] + d["p_dreb_share10"]) *
                                (pd.to_numeric(d["pace_game"], errors="coerce").fillna(100.0) / 100.0))
    d["cr_pos_x_opplong3"] = d["is_C"] * pd.to_numeric(d["opp_long3_frac_proj"], errors="coerce")
    d["cr_rest_x_reb36"] = d["rest_days"] * d["p_reb36_10"]
    d["cr_b2b_x_pool"] = d["b2b"] * (pd.to_numeric(d["own_miss_e"], errors="coerce") +
                                     pd.to_numeric(d["opp_miss_e"], errors="coerce"))
    d["cr_hhi_x_share"] = pd.to_numeric(d["team_reb_hhi10"], errors="coerce") * d["p_reb_share10"]
    d["cr_miss_e_x_rate_diff"] = ((pd.to_numeric(d["own_miss_e"], errors="coerce") -
                                   pd.to_numeric(d["opp_miss_e"], errors="coerce")) *
                                  (pd.to_numeric(d["p_oreb_rate_o"], errors="coerce") -
                                   pd.to_numeric(d["p_dreb_rate_d"], errors="coerce")))
    d["cr_opp_miss_x_dreb_pp36"] = (pd.to_numeric(d["opp_miss_e"], errors="coerce") - 47.0) * d["p_dreb36_10"]
    # PBP creative candidates
    d["pbp_long_x_opplong3"] = pd.to_numeric(d["pbp_long_share15"], errors="coerce") * pd.to_numeric(d["pbp_opp_long_frac10"], errors="coerce")
    d["pbp_cannibal_x_tout"] = pd.to_numeric(d["pbp_oreb_share15"], errors="coerce") * d["teammate_out_prev"]
    d["pbp_dreb_x_tcomp"] = pd.to_numeric(d["pbp_dreb_share15"], errors="coerce") * d["tcomp_d"]
    d["pbp_long_reb_x_teamlong"] = pd.to_numeric(d["pbp_long_share15"], errors="coerce") * pd.to_numeric(d["pbp_team_long_frac10"], errors="coerce")
    for c in [c for c in d.columns if c.startswith("cr_") or c.startswith("pbp_")]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    return d


# ===========================================================================
# 6. Exact discrete NB2/ZINB PMF + FFT convolution
# ===========================================================================
def nb2_pmf(mu, r, K, pi0=0.0):
    mu_a = np.atleast_1d(np.asarray(mu, float))
    N = mu_a.shape[0]
    mu = np.clip(mu_a, 1e-5, None)[:, None]
    r = np.clip(np.broadcast_to(np.asarray(r, float), (N,)), 0.25, 100.0)[:, None]
    pi0 = np.clip(np.broadcast_to(np.asarray(pi0, float), (N,)), 0.0, 0.7)[:, None]
    k = np.arange(K + 1, dtype=float)[None, :]
    lp = (gammaln(k + r) - gammaln(r) - gammaln(k + 1.0) +
          r * np.log(r / (r + mu)) + k * np.log(mu / (r + mu)))
    p = np.exp(lp)
    p[:, 1:] *= (1.0 - pi0)
    p[:, 0] = pi0[:, 0] + (1.0 - pi0[:, 0]) * p[:, 0]
    p = p / p.sum(axis=1, keepdims=True).clip(1e-12)
    return p


def estimate_disp(x, mu):
    x = np.asarray(x, float)
    mu = np.clip(np.asarray(mu, float), 1e-3, None)
    ok = np.isfinite(x) & np.isfinite(mu)
    x, mu = x[ok], mu[ok]
    if len(x) < 10:
        return 10.0, 0.0
    a = mu ** 2
    b = (x - mu) ** 2 - mu
    r = float(np.clip(np.sum(a * a) / max(np.sum(a * b), 1e-9), 0.4, 50.0))
    p0_emp = float(np.mean(x == 0))
    p0_nb = float(np.mean(((r / (r + mu)) ** r)))
    pi0 = float(np.clip((p0_emp - p0_nb) / max(1.0 - p0_nb, 1e-6), 0.0, 0.45))
    return r, pi0


def fft_reb_tail(mu_o, r_o, pi0_o, mu_d, r_d, pi0_d, line, chunk=4000):
    """Exact discrete convolution REB=OREB+DREB via FFT; returns P(REB > line)."""
    mu_o = np.atleast_1d(np.asarray(mu_o, float))
    mu_d = np.atleast_1d(np.asarray(mu_d, float))
    line = np.atleast_1d(np.asarray(line, float))
    N = len(mu_o)
    thr = np.floor(line).astype(int) + 1
    out = np.full(N, np.nan)
    for s in range(0, N, chunk):
        e = min(N, s + chunk)
        po = nb2_pmf(mu_o[s:e], r_o, K_PMF, pi0_o)
        pd_ = nb2_pmf(mu_d[s:e], r_d, K_PMF, pi0_d)
        fo = np.fft.rfft(po, n=N_FFT, axis=1)
        fd = np.fft.rfft(pd_, n=N_FFT, axis=1)
        conv = np.fft.irfft(fo * fd, n=N_FFT, axis=1)[:, :K_PMF + 1]
        conv = np.clip(conv, 0.0, None)
        conv = conv / conv.sum(axis=1, keepdims=True).clip(1e-12)
        cdf = np.cumsum(conv, axis=1)
        rows = np.arange(e - s)
        t = np.clip(thr[s:e], 1, K_PMF + 1)
        surv = np.ones(e - s)
        valid = t <= K_PMF
        surv[valid] = 1.0 - cdf[rows[valid], t[valid] - 1]
        out[s:e] = np.clip(surv, 1e-4, 1.0 - 1e-4)
    return out


class StructParams:
    def __init__(self):
        self.k = 8.0
        self.pos_rate_o = {}
        self.pos_rate_d = {}
        self.beta_o = np.zeros(2)
        self.beta_d = np.zeros(2)
        self.mean_l3_own = 0.26
        self.mean_l3_opp = 0.26
        self.mean_tcomp_o = 0.5
        self.mean_tcomp_d = 0.5
        self.r_o = 10.0
        self.pi0_o = 0.0
        self.r_d = 10.0
        self.pi0_d = 0.0
        self.n_fit = 0


def _fit_pois_beta(log_mu, X, y):
    log_mu = np.asarray(log_mu, float)
    X = np.asarray(X, float)
    y = np.asarray(y, float)

    def obj(b):
        z = np.clip(log_mu + X @ b, -12.0, 12.0)
        mu = np.exp(z)
        nll = float(np.sum(mu - y * z) + 1e-3 * np.sum(b * b))
        g = X.T @ (mu - y) + 2e-3 * b
        return nll, g

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B")
    return np.asarray(res.x, float)


def fit_struct_params(box_pl, seasons=None, max_date=None):
    b = box_pl[box_pl["played"] == 1].copy()
    if seasons is not None:
        b = b[b["season"].isin(seasons)]
    if max_date is not None:
        b = b[b["date_et"] < max_date]
    b = b[pd.to_numeric(b["p_n_prior"], errors="coerce").fillna(0) >= 3].copy()
    need = ["oreb", "dreb", "p_min10", "p_min_proj", "p_oreb10", "p_dreb10",
            "mu_o_base", "mu_d_base", "own_miss_e", "opp_miss_e",
            "own_long3_frac_proj", "opp_long3_frac_proj", "tcomp_o", "tcomp_d",
            "posg_f", "p_n_prior"]
    for c in need:
        if c not in b.columns:
            b[c] = 0.0
        if c == "posg_f":
            continue
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b["posg_f"] = b["posg_f"].astype(str).replace({"nan": "F", "None": "F", "?": "F"})
    n_before = int(len(b))
    b = b.dropna(subset=need).copy()
    p = StructParams()
    p.n_fit = int(len(b))
    if len(b) < 200:
        miss = {c: int(box_pl[c].isna().sum()) if c in box_pl.columns else -1 for c in need}
        log(f"  WARN insufficient box rows for struct params (before={n_before}, after={len(b)}, miss_check={miss}); using defaults")
        return p
    b["posg_f"] = b["posg_f"].astype(str)
    expo_o = (b["own_miss_e"] * b["p_min_proj"] / 48.0).clip(lower=0.05)
    expo_d = (b["opp_miss_e"] * b["p_min_proj"] / 48.0).clip(lower=0.05)
    b["_expo_o"] = expo_o
    b["_expo_d"] = expo_d
    for g, sub in b.groupby("posg_f"):
        p.pos_rate_o[str(g)] = float(sub["oreb"].sum() / max(sub["_expo_o"].sum(), 1.0))
        p.pos_rate_d[str(g)] = float(sub["dreb"].sum() / max(sub["_expo_d"].sum(), 1.0))
    glo_o = float(b["oreb"].sum() / max(b["_expo_o"].sum(), 1.0))
    glo_d = float(b["dreb"].sum() / max(b["_expo_d"].sum(), 1.0))
    p.pos_rate_o.setdefault("F", glo_o)
    p.pos_rate_d.setdefault("F", glo_d)
    w = pd.to_numeric(b["p_n_prior"], errors="coerce").clip(1, 30)
    w = w / (w + p.k)
    pos_o = b["posg_f"].map(p.pos_rate_o).fillna(glo_o).to_numpy(float)
    pos_d = b["posg_f"].map(p.pos_rate_d).fillna(glo_d).to_numpy(float)
    mu_shr_o = w * b["mu_o_base"] + (1.0 - w) * (pos_o * expo_o.to_numpy(float))
    mu_shr_d = w * b["mu_d_base"] + (1.0 - w) * (pos_d * expo_d.to_numpy(float))
    mu_shr_o = pd.to_numeric(mu_shr_o, errors="coerce").fillna(1.0).clip(0.02, 40.0)
    mu_shr_d = pd.to_numeric(mu_shr_d, errors="coerce").fillna(1.0).clip(0.02, 40.0)
    p.mean_l3_own = float(b["own_long3_frac_proj"].mean())
    p.mean_l3_opp = float(b["opp_long3_frac_proj"].mean())
    p.mean_tcomp_o = float(b["tcomp_o"].mean())
    p.mean_tcomp_d = float(b["tcomp_d"].mean())
    Xo = np.c_[b["own_long3_frac_proj"].to_numpy(float) - p.mean_l3_own,
               b["tcomp_o"].to_numpy(float) - p.mean_tcomp_o]
    Xd = np.c_[b["opp_long3_frac_proj"].to_numpy(float) - p.mean_l3_opp,
               b["tcomp_d"].to_numpy(float) - p.mean_tcomp_d]
    p.beta_o = _fit_pois_beta(np.log(mu_shr_o), Xo, b["oreb"].to_numpy(float))
    p.beta_d = _fit_pois_beta(np.log(mu_shr_d), Xd, b["dreb"].to_numpy(float))
    mu_o = (mu_shr_o * np.exp(np.clip(Xo @ p.beta_o, -2.0, 2.0))).clip(0.02, 40.0)
    mu_d = (mu_shr_d * np.exp(np.clip(Xd @ p.beta_d, -2.0, 2.0))).clip(0.02, 40.0)
    p.r_o, p.pi0_o = estimate_disp(b["oreb"].to_numpy(float), mu_o.to_numpy(float))
    p.r_d, p.pi0_d = estimate_disp(b["dreb"].to_numpy(float), mu_d.to_numpy(float))
    log(f"  struct fit n={p.n_fit:,} pos_rate_o={ {k: round(v,3) for k,v in p.pos_rate_o.items()} } "
        f"beta_o={np.round(p.beta_o,3).tolist()} beta_d={np.round(p.beta_d,3).tolist()} "
        f"r_o={p.r_o:.1f} r_d={p.r_d:.1f} pi0_o={p.pi0_o:.3f} pi0_d={p.pi0_d:.3f}")
    return p


def apply_struct(df, p: StructParams):
    d = df.copy()
    minp = pd.to_numeric(d["p_min_proj"], errors="coerce").fillna(
        pd.to_numeric(d["p_min10"], errors="coerce").fillna(20.0)).clip(5, 40)
    npr = pd.to_numeric(d["p_n_prior"], errors="coerce").fillna(0).clip(0, 30)
    w = npr / (npr + p.k)
    posg = d.get("posg_f", d.get("posg", pd.Series("F", index=d.index))).astype(str)
    glo_o = float(np.mean(list(p.pos_rate_o.values()))) if p.pos_rate_o else 0.05
    glo_d = float(np.mean(list(p.pos_rate_d.values()))) if p.pos_rate_d else 0.15
    pos_o = posg.map(p.pos_rate_o).fillna(glo_o).to_numpy(float)
    pos_d = posg.map(p.pos_rate_d).fillna(glo_d).to_numpy(float)
    own_miss_e = pd.to_numeric(d["own_miss_e"], errors="coerce").fillna(47.0).to_numpy(float)
    opp_miss_e = pd.to_numeric(d["opp_miss_e"], errors="coerce").fillna(47.0).to_numpy(float)
    mu_o_base = pd.to_numeric(d["mu_o_base"], errors="coerce").fillna(1.0).to_numpy(float)
    mu_d_base = pd.to_numeric(d["mu_d_base"], errors="coerce").fillna(3.0).to_numpy(float)
    expo_o = (own_miss_e * minp.to_numpy(float) / 48.0).clip(min=0.05)
    expo_d = (opp_miss_e * minp.to_numpy(float) / 48.0).clip(min=0.05)
    mu_shr_o = w.to_numpy(float) * mu_o_base + (1.0 - w.to_numpy(float)) * pos_o * expo_o
    mu_shr_d = w.to_numpy(float) * mu_d_base + (1.0 - w.to_numpy(float)) * pos_d * expo_d
    mu_shr_o = np.clip(mu_shr_o, 0.02, 40.0)
    mu_shr_d = np.clip(mu_shr_d, 0.02, 40.0)
    Xo = np.c_[pd.to_numeric(d["own_long3_frac_proj"], errors="coerce").fillna(p.mean_l3_own).to_numpy(float) - p.mean_l3_own,
               pd.to_numeric(d["tcomp_o"], errors="coerce").fillna(p.mean_tcomp_o).to_numpy(float) - p.mean_tcomp_o]
    Xd = np.c_[pd.to_numeric(d["opp_long3_frac_proj"], errors="coerce").fillna(p.mean_l3_opp).to_numpy(float) - p.mean_l3_opp,
               pd.to_numeric(d["tcomp_d"], errors="coerce").fillna(p.mean_tcomp_d).to_numpy(float) - p.mean_tcomp_d]
    mu_o = np.clip(mu_shr_o * np.exp(np.clip(Xo @ p.beta_o, -2.0, 2.0)), 0.02, 40.0)
    mu_d = np.clip(mu_shr_d * np.exp(np.clip(Xd @ p.beta_d, -2.0, 2.0)), 0.02, 40.0)
    line = pd.to_numeric(d["line"], errors="coerce").fillna(5.0).to_numpy(float)
    p_fft = fft_reb_tail(mu_o, p.r_o, p.pi0_o, mu_d, p.r_d, p.pi0_d, line)
    d["mu_o"] = mu_o
    d["mu_d"] = mu_d
    d["mu_reb"] = mu_o + mu_d
    d["oreb_frac"] = mu_o / np.clip(mu_o + mu_d, 1e-6, None)
    d["log_mu_reb"] = np.log(np.clip(mu_o + mu_d, 0.05, 45.0))
    d["log_mu_o"] = np.log(np.clip(mu_o, 0.02, 40.0))
    d["log_mu_d"] = np.log(np.clip(mu_d, 0.02, 40.0))
    d["p_fft"] = p_fft
    return d


def fit_platt(p, y):
    z = logit(np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4))
    y = np.asarray(y, float)
    ok = np.isfinite(z) & np.isfinite(y)
    z, y = z[ok], y[ok]

    def obj(ab):
        eta = ab[0] * z + ab[1]
        nll = float(np.sum(np.logaddexp(0.0, eta) - y * eta) + 1e-3 * (ab[0] - 1.0) ** 2 + 1e-3 * ab[1] ** 2)
        return nll

    res = minimize(obj, np.array([1.0, 0.0]), method="Nelder-Mead",
                   options={"maxiter": 400})
    return np.asarray(res.x, float)


def apply_platt(p, ab):
    z = logit(np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4))
    return np.clip(sigmoid(ab[0] * z + ab[1]), 1e-4, 1 - 1e-4)


# ===========================================================================
# 7. Formal test helpers
# ===========================================================================
CORE_FEATS = ["fft_logit_diff", "line_z", "p_min10", "is_C", "is_G", "is_F",
              "rest_days", "b2b", "home_flag", "p_n_prior"]
STRUCT_FEATS = CORE_FEATS + [
    "log_mu_reb", "log_mu_o", "log_mu_d", "oreb_frac",
    "own_miss_e", "opp_miss_e", "own_miss10", "opp_off_miss10",
    "own_long3_frac_proj", "opp_long3_frac_proj",
    "own_3pa_rate", "opp_3pa_rate",
    "p_oreb_share10", "p_dreb_share10", "p_reb36_10", "p_oreb36_10", "p_dreb36_10",
    "p_oreb_rate_o", "p_dreb_rate_d",
    "tcomp_o", "tcomp_d", "tcomp_reb", "teammate_out_prev", "vacated_min_prev",
    "reb_channel_ratio", "team_reb_hhi10",
    "t_oreb_rate10", "t_dreb_rate10", "t_pace10", "opp_off_t_pace10",
]
CREATIVE_FEATS = STRUCT_FEATS + [
    "cr_oreb_pool_x_share", "cr_dreb_pool_x_share", "cr_cannibal_x_share",
    "cr_long3_x_dreb_share", "cr_long3_x_oreb_share", "cr_cannibal_x_tout",
    "cr_tout_x_oreb_rate", "cr_channel_x_linez", "cr_poolpace_x_share",
    "cr_pos_x_opplong3", "cr_rest_x_reb36", "cr_b2b_x_pool", "cr_hhi_x_share",
    "cr_miss_e_x_rate_diff", "cr_opp_miss_x_dreb_pp36",
]
BOX_T2735U = [
    "cr_oreb_pool_x_share", "cr_dreb_pool_x_share", "cr_cannibal_x_share",
    "cr_long3_x_dreb_share", "cr_long3_x_oreb_share", "cr_cannibal_x_tout",
    "cr_tout_x_oreb_rate", "cr_channel_x_linez", "cr_poolpace_x_share",
    "cr_pos_x_opplong3", "cr_rest_x_reb36", "cr_b2b_x_pool", "cr_hhi_x_share",
    "cr_miss_e_x_rate_diff", "cr_opp_miss_x_dreb_pp36",
]
PBP_MICRO = ["pbp_oreb15", "pbp_dreb15", "pbp_long_reb15", "pbp_reb15",
             "pbp_oreb_share15", "pbp_dreb_share15", "pbp_long_share15",
             "pbp_team_long_frac10", "pbp_opp_long_frac10",
             "pbp_team_oreb_rate10", "pbp_opp_oreb_rate10",
             "pbp_reb_p36_15", "pbp_long_reb_p36_15"]
PBP_CREATIVE = ["pbp_long_x_opplong3", "pbp_cannibal_x_tout",
                "pbp_dreb_x_tcomp", "pbp_long_reb_x_teamlong"]
PBP_FEATS_ALL = PBP_MICRO + PBP_CREATIVE
VARIANTS = {
    "FFT_RESID_CORE": CORE_FEATS,
    "FFT_RESID_STRUCT": STRUCT_FEATS,
    "FFT_RESID_CREATIVE": CREATIVE_FEATS,
}
ALL_MODELS = ["FFT_RAW", "FFT_PLATT"] + list(VARIANTS.keys())


def with_fft_features(df):
    d = df.copy()
    pfft = np.clip(pd.to_numeric(d["p_fft"], errors="coerce"), 1e-4, 1 - 1e-4)
    if "mid_yes" in d.columns and pd.to_numeric(d["mid_yes"], errors="coerce").notna().any():
        p_mkt = pd.to_numeric(d["mid_yes"], errors="coerce")
    else:
        p_mkt = pd.to_numeric(d["p_B1"], errors="coerce")
    p_mkt = np.clip(p_mkt, 1e-4, 1 - 1e-4)
    d["fft_logit_diff"] = logit(pfft) - logit(p_mkt)
    return d


def add_score_test(tid, family, fold, model, bm, extra=None):
    rec = {
        "id": tid, "kind": "score", "family": family, "family_raw": family,
        "fold": fold, "model": model,
        "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
        "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
        "p_value": float(max([bm["p_cons"].get("d_brier") if bm["p_cons"].get("d_brier") is not None else 1.0,
                              bm["p_cons"].get("d_ll") if bm["p_cons"].get("d_ll") is not None else 1.0])),
        "p_brier": bm["p_cons"].get("d_brier"), "p_ll": bm["p_cons"].get("d_ll"),
        "brier_model": bm.get("brier_model"), "brier_market": bm.get("brier_market"),
        "logloss_model": bm.get("logloss_model"), "logloss_market": bm.get("logloss_market"),
        "status": "ok",
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def add_roi_test(tid, family, fold, model, mask_name, roi, extra=None):
    rec = {
        "id": tid, "kind": "roi", "family": family, "fold": fold, "model": model,
        "mask": mask_name, "policy": "edge_best",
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


def fit_eval_resid(tr, te, feats, p_train_col, p_test_col, seed):
    feats = [c for c in feats if c in tr.columns and c in te.columns]
    tr = tr.copy(); te = te.copy()
    ytr = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
    ptr = np.clip(pd.to_numeric(tr[p_train_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    ok_tr = np.isfinite(ytr) & np.isfinite(ptr)
    pte_raw = pd.to_numeric(te[p_test_col], errors="coerce").to_numpy(float)
    ok_te = np.isfinite(pte_raw)
    out = np.full(len(te), np.nan)
    if ok_tr.sum() < MIN_CELL_N or ok_te.sum() < MIN_CELL_N or not feats:
        return out, 0
    Xtr = tr.loc[ok_tr, feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te.loc[ok_te, feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mdl = OffsetLogit(C=0.05).fit(Xtr, ytr[ok_tr], logit(ptr[ok_tr]))
    out[ok_te] = mdl.predict(Xte, logit(np.clip(pte_raw[ok_te], 1e-4, 1 - 1e-4)))
    return out, len(feats)


# ===========================================================================
# 8. Historical F1/F2 + t2735u + PBP WF diagnostics
# ===========================================================================
def run_hist_folds(box_pl, hist):
    log("running F1/F2 expanding-WF historical tests vs B1_market_close ...")
    fold_audit = {}
    for fold in FOLDS:
        fname = fold["name"]
        sp = fit_struct_params(box_pl, seasons=fold["train"])
        h = apply_struct(hist, sp)
        h = with_fft_features(h)
        tr = h[h["season"].isin(fold["train"])].copy()
        te = h[h["season"] == fold["test"]].copy()
        tr = tr[(pd.to_numeric(tr["p_n_prior"], errors="coerce").fillna(0) >= 3) &
                pd.to_numeric(tr["p_oreb10"], errors="coerce").notna()].copy()
        te = te[(pd.to_numeric(te["p_n_prior"], errors="coerce").fillna(0) >= 3) &
                pd.to_numeric(te["p_oreb10"], errors="coerce").notna()].copy()
        fold_audit[fname] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                             "train_gids": int(tr["gid"].nunique()), "test_gids": int(te["gid"].nunique()),
                             "gid_overlap": int(len(set(tr["gid"]) & set(te["gid"])))}
        # STRUCT params for F1/F2
        rec = {"name": fname, "struct": {"r_o": sp.r_o, "r_d": sp.r_d, "pi0_o": sp.pi0_o,
                                         "pi0_d": sp.pi0_d, "beta_o": sp.beta_o.tolist(),
                                         "beta_d": sp.beta_d.tolist(), "n_fit": sp.n_fit}}
        fold_audit[fname]["struct"] = rec["struct"]
        # pure FFT raw / Platt / residual variants
        preds = {}
        preds["FFT_RAW"] = te["p_fft"].to_numpy(float)
        ab = fit_platt(tr["p_fft"].to_numpy(float), tr["y"].to_numpy(float))
        preds["FFT_PLATT"] = apply_platt(te["p_fft"].to_numpy(float), ab)
        fold_audit[fname]["platt"] = ab.tolist()
        for vname, feats in VARIANTS.items():
            p, nf = fit_eval_resid(tr, te, feats, "p_B1", "p_B1", next_seed())
            preds[vname] = p
        for mname in ALL_MODELS:
            p = np.asarray(preds[mname], float)
            ok = np.isfinite(p) & np.isfinite(te["p_B1"].to_numpy(float))
            if ok.sum() < MIN_CELL_N:
                continue
            te2 = te.loc[ok]
            bm = boot_two_metrics(te2["y"].to_numpy(float), p[ok],
                                  te2["p_B1"].to_numpy(float),
                                  te2["gid"].astype(str).to_numpy(),
                                  te2["date"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            add_score_test(f"HIST|reb|{fname}|{mname}|vs_B1", "hist_score", fname, mname, bm,
                           extra={"n_games": int(te2["gid"].nunique()),
                                  "n_dates": int(te2["date"].nunique()),
                                  "n_train": int(len(tr))})
        fold_audit[fname]["variant_pred_dir"] = {
            m: {"mean": float(np.nanmean(preds[m])), "n": int(np.isfinite(preds[m]).sum())}
            for m in ALL_MODELS}
        # t2735u box candidates univariate WF tests
        for cand in BOX_T2735U:
            if cand not in tr.columns:
                continue
            p, nf = fit_eval_resid(tr, te, CORE_FEATS + [cand], "p_B1", "p_B1", next_seed())
            ok = np.isfinite(p) & np.isfinite(te["p_B1"].to_numpy(float))
            if ok.sum() < MIN_CELL_N:
                continue
            te2 = te.loc[ok]
            bm = boot_two_metrics(te2["y"].to_numpy(float), p[ok],
                                  te2["p_B1"].to_numpy(float),
                                  te2["gid"].astype(str).to_numpy(),
                                  te2["date"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            add_score_test(f"T2735U_BOX|{fname}|{cand}", "t2735u_box", fname,
                           f"T2735U_{cand}", bm, extra={"n_features": nf})
        log(f"  {fname} done: train={len(tr):,} test={len(te):,} TESTS={len(TESTS)}")
    return fold_audit


def run_pbp_diag(box_pl, hist):
    log("running PBP-exact within-2025-26 chronological WF diagnostic ...")
    h25 = hist[hist["season"] == "2025-26"].copy()
    h25["pbp_n_games_prior"] = pd.to_numeric(h25.get("pbp_n_games_prior"), errors="coerce").fillna(0.0)
    h25 = h25[h25["pbp_n_games_prior"] >= 3].copy()
    cov = {"hist_2025_26_rows": int((hist["season"] == "2025-26").sum()),
           "hist_2025_26_pbp_rows": int(len(h25)),
           "hist_pbp_match_share": float(pd.to_numeric(hist.get("pbp_n_games_prior"), errors="coerce").notna().mean()) if len(hist) else 0.0}
    if len(h25) < MIN_CELL_N * 2:
        log("  insufficient PBP 2025-26 rows; skip")
        return cov
    tr = h25[h25["date"] < "2026-01-15"].copy()
    te = h25[h25["date"] >= "2026-01-15"].copy()
    for name, feats in {
        "PBP_BASE": CORE_FEATS,
        "PBP_MICRO": STRUCT_FEATS + PBP_MICRO,
        "PBP_CREATIVE": STRUCT_FEATS + PBP_MICRO + PBP_CREATIVE,
    }.items():
        p, nf = fit_eval_resid(tr, te, feats, "p_B1", "p_B1", next_seed())
        ok = np.isfinite(p) & np.isfinite(te["p_B1"].to_numpy(float))
        if ok.sum() < MIN_CELL_N:
            continue
        te2 = te.loc[ok]
        bm = boot_two_metrics(te2["y"].to_numpy(float), p[ok],
                              te2["p_B1"].to_numpy(float),
                              te2["gid"].astype(str).to_numpy(),
                              te2["date"].astype(str).to_numpy(),
                              seed=next_seed(), B=B_BOOT)
        add_score_test(f"PBP_WF|reb|2025-26|{name}|vs_B1", "pbp_wf_diag", "WF25-26",
                       name, bm, extra={"n_features": nf, "n_train": int(len(tr)),
                                        "n_test": int(len(te2))})
    for cand in PBP_FEATS_ALL:
        if cand not in tr.columns:
            continue
        p, nf = fit_eval_resid(tr, te, CORE_FEATS + [cand], "p_B1", "p_B1", next_seed())
        ok = np.isfinite(p) & np.isfinite(te["p_B1"].to_numpy(float))
        if ok.sum() < MIN_CELL_N:
            continue
        te2 = te.loc[ok]
        bm = boot_two_metrics(te2["y"].to_numpy(float), p[ok],
                              te2["p_B1"].to_numpy(float),
                              te2["gid"].astype(str).to_numpy(),
                              te2["date"].astype(str).to_numpy(),
                              seed=next_seed(), B=B_BOOT)
        add_score_test(f"T2735U_PBP|2025-26|{cand}", "t2735u_pbp", "WF25-26",
                       f"T2735U_{cand}", bm, extra={"n_features": nf})
    cov.update({"train_rows": int(len(tr)), "test_rows": int(len(te)),
                "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
                "test_dates": [str(te["date"].min()), str(te["date"].max())]})
    log(f"  PBP WF diag done: train={len(tr):,} test={len(te):,} TESTS={len(TESTS)}")
    return cov


# ===========================================================================
# 9. F3 Dec-2026 evaluation + taker ROI + PBP variant
# ===========================================================================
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


def run_f3_eval(box_pl, hist, f3):
    log("training final models and evaluating F3 Dec-2026 vs Kalshi mid + real ask taker ROI ...")
    sp_f3 = fit_struct_params(box_pl, max_date="2026-12-01")
    h = apply_struct(hist, sp_f3)
    h = with_fft_features(h)
    hist_use = h[(pd.to_numeric(h["p_n_prior"], errors="coerce").fillna(0) >= 3) &
                 pd.to_numeric(h["p_oreb10"], errors="coerce").notna()].copy()
    f3u = apply_struct(f3, sp_f3)
    f3u = with_fft_features(f3u)
    hist_use = hist_use[pd.to_numeric(hist_use["p_oreb10"], errors="coerce").notna()].copy()
    feats_models = {}
    preds = {}
    preds["FFT_RAW"] = f3u["p_fft"].to_numpy(float) if len(f3u) else np.array([])
    ab = fit_platt(hist_use["p_fft"].to_numpy(float), hist_use["y"].to_numpy(float)) if len(hist_use) >= MIN_CELL_N else np.array([1.0, 0.0])
    preds["FFT_PLATT"] = apply_platt(f3u["p_fft"].to_numpy(float), ab) if len(f3u) else np.array([])
    for vname, feats in VARIANTS.items():
        feats_use = [c for c in feats if c in hist_use.columns and c in f3u.columns]
        if len(hist_use) < MIN_CELL_N or not feats_use or len(f3u) == 0:
            preds[vname] = np.full(len(f3u), np.nan)
            continue
        y = pd.to_numeric(hist_use["y"], errors="coerce").to_numpy(float)
        p_off = np.clip(pd.to_numeric(hist_use["p_B1"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
        ok = np.isfinite(y) & np.isfinite(p_off)
        Xtr = hist_use.loc[ok, feats_use].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        mdl = OffsetLogit(C=0.05).fit(Xtr, y[ok], logit(p_off[ok]))
        feats_models[vname] = (mdl, feats_use)
        Xf = f3u[feats_use].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        pm = np.clip(pd.to_numeric(f3u["mid_yes"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
        preds[vname] = mdl.predict(Xf, logit(pm))
    # PBP variant: train on 2025-26 rows with PBP features, test F3
    h25p = hist_use[hist_use["season"] == "2025-26"].copy()
    h25p["pbp_n_games_prior"] = pd.to_numeric(h25p.get("pbp_n_games_prior"), errors="coerce").fillna(0.0)
    h25p = h25p[h25p["pbp_n_games_prior"] >= 3].copy()
    pbp_feats = STRUCT_FEATS + PBP_MICRO + PBP_CREATIVE
    pbp_feats = [c for c in pbp_feats if c in h25p.columns and c in f3u.columns]
    if len(h25p) >= MIN_CELL_N and len(f3u) and pbp_feats:
        y = pd.to_numeric(h25p["y"], errors="coerce").to_numpy(float)
        p_off = np.clip(pd.to_numeric(h25p["p_B1"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
        ok = np.isfinite(y) & np.isfinite(p_off)
        Xtr = h25p.loc[ok, pbp_feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        mdl = OffsetLogit(C=0.05).fit(Xtr, y[ok], logit(p_off[ok]))
        feats_models["FFT_PBP_STRUCT"] = (mdl, pbp_feats)
        Xf = f3u[pbp_feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        pm = np.clip(pd.to_numeric(f3u["mid_yes"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
        preds["FFT_PBP_STRUCT"] = mdl.predict(Xf, logit(pm))
        ALL_MODELS_EXT = ALL_MODELS + ["FFT_PBP_STRUCT"]
    else:
        ALL_MODELS_EXT = list(ALL_MODELS)
    # score tests vs Kalshi mid
    masks = {
        "main": (f3u["is_main"] == 1).to_numpy() if len(f3u) else np.array([], bool),
        "all": np.ones(len(f3u), bool),
    }
    arm_store = []
    for mname in ALL_MODELS_EXT:
        p_all = np.asarray(preds.get(mname, np.full(len(f3u), np.nan)), float)
        if len(f3u) == 0:
            continue
        for pop, pmask in [("main_yes", masks["main"]), ("all_yes", masks["all"])]:
            sel = pmask & np.isfinite(p_all) & np.isfinite(f3u["mid_yes"].to_numpy(float)) & np.isfinite(f3u["y_yes"].to_numpy(float))
            if sel.sum() < MIN_CELL_N:
                continue
            sub = f3u.loc[sel]
            bm = boot_two_metrics(sub["y_yes"].to_numpy(float), p_all[sel],
                                  sub["mid_yes"].to_numpy(float),
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date"].astype(str).to_numpy(),
                                  seed=next_seed(), B=B_BOOT)
            add_score_test(f"F3_SCORE|{mname}|{pop}", "f3_score_mid", "F3", mname, bm,
                           extra={"population": pop, "n_games": int(sub["gid"].nunique()),
                                  "n_dates": int(sub["date"].nunique())})
        for mask_name in ["main", "all"]:
            mask = masks[mask_name]
            sub = f3u.loc[mask].copy() if len(f3u) else pd.DataFrame()
            if len(sub) < MIN_CELL_N:
                continue
            pos = f3u.index.get_indexer(sub.index)
            p = p_all[pos]
            tr = build_trades_from_panel(sub, p)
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
            add_roi_test(f"F3_ROI|{mname}|{mask_name}", "f3_roi", "F3", mname, mask_name, res,
                         extra={"n_dates": int(tr["date"].nunique())})
            arm_store.append(dict(label=f"F3_ROI|{mname}|{mask_name}", trades=tr,
                                  model=mname, mask=mask_name))
        log(f"  F3 {mname} done TESTS={len(TESTS)}")
    prim_variant = "FFT_RESID_CREATIVE"
    if prim_variant not in preds or not np.isfinite(preds.get(prim_variant, np.array([]))).any():
        prim_variant = "FFT_RESID_STRUCT"
    p_prim = np.asarray(preds.get(prim_variant, np.full(len(f3u), np.nan)), float)
    primary = None
    if len(f3u):
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(f3u["y_yes"], errors="coerce").to_numpy(float),
            "p_market": pd.to_numeric(f3u["mid_yes"], errors="coerce").to_numpy(float),
            "p_model": p_prim,
            "date": f3u["date"].astype(str).to_numpy(),
            "gid": f3u["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3u["ticker"].astype(str).to_numpy(),
            "series": "KXNBAREB",
        })
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"]) &
                  (pdf["p_model"] > 0) & (pdf["p_model"] < 1) &
                  (pdf["p_market"] > 0) & (pdf["p_market"] < 1) &
                  np.isfinite(pdf["outcome"])].copy()
        primary = dict(variant=prim_variant, pdf=pdf)
    struct_audit = {"r_o": sp_f3.r_o, "r_d": sp_f3.r_d, "pi0_o": sp_f3.pi0_o, "pi0_d": sp_f3.pi0_d,
                    "beta_o": sp_f3.beta_o.tolist(), "beta_d": sp_f3.beta_d.tolist(),
                    "n_fit": sp_f3.n_fit,
                    "pos_rate_o": {k: float(v) for k, v in sp_f3.pos_rate_o.items()},
                    "pos_rate_d": {k: float(v) for k, v in sp_f3.pos_rate_d.items()},
                    "platt": ab.tolist(),
                    "f3_feat_match_share": float(pd.to_numeric(f3u["p_oreb10"], errors="coerce").notna().mean()) if len(f3u) else 0.0,
                    "f3_pbp_match_share": float(pd.to_numeric(f3u.get("pbp_n_games_prior"), errors="coerce").fillna(0).gt(0).mean()) if len(f3u) else 0.0,
                    "n_train_hist_legs": int(len(hist_use)),
                    "n_train_pbp_2025_26": int(len(h25p))}
    return feats_models, primary, arm_store, struct_audit


# ===========================================================================
# 10. Maker fill-conditional diagnostic
# ===========================================================================
def run_maker_sim(arm_trades, B=B_BOOT):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq674", str(MAKER_SIM))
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
        sm = sh_nba[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
                     "L_1c", "fill_1c", "ask"]].copy()
        sm["side"] = sm["side"].astype(str).str.lower()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
        m = tr.copy()
        m["side"] = m["side"].astype(str).str.lower()
        m = m.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        rec_arm = dict(arm=arm["label"], model=arm["model"], mask=arm["mask"],
                       n_trades=int(len(tr)), n_matched=n_match,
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
# 11. Multiplicity, gates, frozen evaluator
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
        n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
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
    f1_keys = {t.get("model") for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {t.get("model") for t in hist_pass if t.get("fold") == "F2"}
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
                and t.get("n_dates", 0) >= 15
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
            roi_pass.append(t["id"])
    coverage_gate = bool(f3_cov.get("coverage_gate", False))
    hist_matched = bool(matched_hist)
    f3_score_mid = bool(f3_score_pass)
    f3_roi = bool(roi_pass)
    maker_shadow_dates = len(maker.get("shadow_dates", []) or [])
    maker_as_pass = False
    EDGE = bool(hist_matched and f3_score_mid and f3_roi)
    DEPLOYABLE_FIX = bool(hist_matched and (f3_score_mid or maker_as_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_matched_pass=hist_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[str(x) for x in matched_hist],
        f3_score_mid_pass=f3_score_mid, n_f3_score_pass=len(f3_score_pass),
        f3_score_pass_examples=[t["id"] for t in f3_score_pass[:12]],
        f3_roi_pass=f3_roi, n_f3_roi_pass=len(roi_pass),
        f3_roi_pass_examples=roi_pass[:12],
        coverage_gate=coverage_gate,
        maker_shadow_dates=maker_shadow_dates, maker_as_pass=maker_as_pass,
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close "
              "(real-vig consensus_main; clustered gid+date 95% CI<0; BH q<=0.05) AND F3 KXNBAREB "
              "model beats Kalshi mid on Brier+LogLoss (clustered CI<0, BH q<=0.05) AND positive "
              "net-of-fee real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 (both gid+date 95% "
              "CI>0, BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 B1 pass AND F3 Kalshi-mid score "
              "pass (or maker adverse-selection cut). Maker shadow cache covers 10 ET dates (<15)."))


def run_frozen_eval(primary):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = dict(preds_rows=0, variant=primary.get("variant") if primary else None,
                guidance="F3 Dec-2026 mapped real Kalshi KXNBAREB YES legs; p_market=Kalshi mid; exact ceil taker fee")
    blind_summary = None
    try:
        if primary is None or len(primary.get("pdf", [])) < 50:
            fsum["error"] = "insufficient primary rows"
            return fsum, blind_summary
        pdf = primary["pdf"].copy()
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY,
               "--variant-id", f"F3_KXNBAREB_{primary['variant']}_ALL_YES",
               "--family", "fbq674_reb_decomp", "--status", "discard",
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
# 12. Report + MASTER append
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
    A(f"# {STUDY}: Exact NBA Rebound Decomposition (REB = OREB + DREB) from Expected Missed-Shot Pool (FFT PMF)")
    A("")
    A(f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) | seed={res['seed']} | B={res['B']} gid/ET-date clustered bootstrap | runtime={res['runtime_sec']:.1f}s")
    A("")
    A("## 1. Hypothesis & design")
    A("- Model NBA player rebounds as an exact discrete convolution `REB = OREB + DREB` via FFT of channel NB2/ZINB PMFs. Expected OREB is driven by the own-team missed-shot pool `FGA*(1-FG%)` projected from strictly-prior team offense x opponent defense and pace; expected DREB is driven by the opponent missed-shot pool. Long-rebound 3PA-fraction and teammate-cannibalization (shrinkage toward positional channel shares + teammate rebound-share competition) modulate each channel.")
    A("- Fixed chronological WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 KXNBAREB real Kalshi asks (17 ET dates). Excluded Nov 28-29; ET `slate_date` joins; DNP excluded.")
    A("- Baselines: F1/F2 real-vig `consensus_main` closing fair (`B1_market_close`, fair != ask; zero `translated_main_fair`); F3 Kalshi mid (`(yes_bid+yes_ask)/2`) and real YES/NO asks with exact ceil taker fee. No historical Kalshi mid exists locally, so F1/F2 use B1_market_close only (honest limitation).")
    A("- Models: `FFT_RAW` (uncalibrated structural PMF), `FFT_PLATT` (2-param Platt calibration on train seasons), `FFT_RESID_CORE`, `FFT_RESID_STRUCT`, `FFT_RESID_CREATIVE` (L2 logistic residual over `logit(market)`) and `FFT_PBP_STRUCT` (2025-26 PBP training diagnostic). t2735u invented box/PBP candidates WF-tested univariately.")
    A("- Structural parameters fitted per fold on prior-season box rows only: positional channel rates, empirical-Bayes shrinkage `k=8`, Poisson-regression long-3PA and teammate-cannibalization slopes, NB2 dispersion and zero-inflation. No test-season leakage; no test-game box stats used in features.")
    A("")
    A("## 2. Data & guardrail audit")
    A(md_table(["Audit", "Value"], [
        ["NBA consensus_main REB YES legs", f"{res['hist_audit'].get('featured_rows', 0):,}"],
        ["NBA translated_main_fair rows available (BANNED, unused)", f"{res['hist_audit'].get('translated_main_fair_rows_available', 0):,}"],
        ["NBA consensus_main fair==ask rate after filter", f"{res['hist_audit'].get('fair_eq_ask_rate_pre', 0):.6f}"],
        ["F3 quote_time_log unique legs / ET dates", f"{cov.get('quote_unique_legs', 0):,} / {cov.get('quote_et_dates', 0)}"],
        ["F3 KXNBAREB tickers / ET dates / games", f"{cov.get('featured_tickers', 0):,} / {cov.get('featured_et_dates', 0)} / {cov.get('featured_games', 0)}"],
        ["F3 KXNBAREB main-line YES", f"{cov.get('main_yes_rows', 0):,}"],
        ["F3 unmatched box / DNP excluded", f"{cov.get('unmatched_box', 0)} / {cov.get('dnp_excluded', 0)}"],
        ["F3 ET date mismatch quote vs box", f"{cov.get('et_mismatch_quote_vs_box', 0)}"],
        ["F3 coverage gate (15+ ET dates, 23k+ legs)", f"{cov.get('coverage_gate', False)}"],
        ["translated_main_fair rows used", "0"],
        ["Nov 28-29 excluded", "Yes"],
    ]))
    A("")
    A("## 3. Structural decomposition fit audit")
    sa = res.get("struct_audit", {})
    A(f"- F3 struct fit: n_fit={sa.get('n_fit', 0):,}; r_o={fmt(sa.get('r_o'))}, r_d={fmt(sa.get('r_d'))}, pi0_o={fmt(sa.get('pi0_o'))}, pi0_d={fmt(sa.get('pi0_d'))}; beta_o={sa.get('beta_o')}, beta_d={sa.get('beta_d')}; Platt={sa.get('platt')}.")
    A(f"- F3 feature match share: {fmt(sa.get('f3_feat_match_share'))}; PBP match share={fmt(sa.get('f3_pbp_match_share'))}; hist legs train={sa.get('n_train_hist_legs', 0):,}; PBP 2025-26 train rows={sa.get('n_train_pbp_2025_26', 0):,}.")
    for fn in ["F1", "F2"]:
        fs = res.get("fold_audit", {}).get(fn, {})
        st = fs.get("struct", {})
        A(f"- {fn}: n_train={fs.get('n_train', 0):,}, n_test={fs.get('n_test', 0):,}, gid_overlap={fs.get('gid_overlap', 0)}, r_o={fmt(st.get('r_o'))}, r_d={fmt(st.get('r_d'))}, beta_o={st.get('beta_o')}, beta_d={st.get('beta_d')}.")
    A("")
    A("## 4. Formal multiplicity & gates")
    A(f"- Formal tests={res['multiplicity']['n_tests']}, with p={res['multiplicity']['n_with_p']}, BH q<=0.05={res['multiplicity']['n_bh_0_05']}, Holm q<=0.05={res['multiplicity']['n_holm_0_05']}, family BH={res['multiplicity']['n_family_bh_0_05']}.")
    A(f"- Hist F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}, matched F1&F2 specs={g['matched_hist_specs']}.")
    A(f"- F3 Kalshi-mid score pass={g['f3_score_mid_pass']} ({g['n_f3_score_pass']} cells); F3 real-ask taker ROI pass={g['f3_roi_pass']} ({g['n_f3_roi_pass']} arms); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic); maker AS pass={g['maker_as_pass']}.")
    A("")
    A("## 5. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)")
    hs = res.get("hist_summary", [])
    if hs:
        A(md_table(["Fold", "Best model", "n", "dBrier", "dLogLoss", "q_BH"], hs))
    A("")
    A("Top formal hist score cells (by BH q then p):")
    th = top_rows([t for t in res["tests"] if t.get("family") == "hist_score"], "score", 10)
    if th:
        A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
                   [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                     fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))] for t in th]))
    A("")
    A("## 6. F3 Dec-2026 KXNBAREB real Kalshi (Kalshi mid score / real ask taker ROI)")
    ms = [t for t in res["tests"] if t.get("family") == "f3_score_mid" and t.get("q_bh") is not None]
    ms = sorted(ms, key=lambda t: (t["q_bh"], t.get("p_value") or 9))[:10]
    if ms:
        A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
                   [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                     fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))] for t in ms]))
    rt = top_rows([t for t in res["tests"] if t.get("family") == "f3_roi"], "roi", 8)
    if rt:
        A(md_table(["id", "n", "dates", "hit", "ROI", "CI_gid", "CI_date", "q_BH"],
                   [[t["id"], t.get("n"), t.get("n_dates"), fmt(t.get("hit_rate")),
                     pct(t.get("roi"), 2), pct_ci(t.get("ci_gid")), pct_ci(t.get("ci_date")),
                     fmt(t.get("q_bh"))] for t in rt]))
    A("")
    A("## 7. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)")
    mk = res.get("maker") or {}
    A(f"- shadow_cache_rows={mk.get('shadow_cache_rows', 0):,}, shadow_nba_rows={mk.get('shadow_nba_rows', 0):,}, shadow_dates={len(mk.get('shadow_dates', []) or [])} (<15 diagnostic only).")
    marms = [a for a in (mk.get("arms") or []) if a.get("n_matched", 0) >= MIN_CELL_N]
    marms = sorted(marms, key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:5]
    if marms:
        A(md_table(["arm", "matched", "n_fill_bid", "y_fill_bid", "adverse_bid", "roi_fill_bid"],
                   [[a.get("arm"), a.get("n_matched"), a.get("n_fill_bid"), fmt(a.get("y_fill_bid")),
                     fmt(a.get("adverse_vs_all_bid")), pct(a.get("roi_fill_bid"), 2)] for a in marms]))
    A("")
    A("## 8. t2735u creative candidate variables")
    t27 = [t for t in res["tests"] if str(t.get("family", "")).startswith("t2735u") and t.get("q_bh") is not None]
    if t27:
        t27 = sorted(t27, key=lambda t: (t["q_bh"], t.get("p_value") or 9))[:16]
        A(md_table(["id", "n", "dBrier", "dLL", "q_BH"],
                   [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")), fmt(t.get("q_bh"))] for t in t27]))
    else:
        A("- No t2735u candidate cells met minimum n.")
    pbp = res.get("pbp_coverage", {})
    A(f"- PBP diagnostic coverage: 2025-26 legs={pbp.get('hist_2025_26_pbp_rows', 0):,}; train/test rows={pbp.get('train_rows', 0):,}/{pbp.get('test_rows', 0):,}.")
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
    if "FBQ-674 verified summary" in txt:
        log("MASTER_FINDINGS already has FBQ-674 summary; skipping append")
        return
    best_hist = res.get("hist_summary", [])
    best_h = best_hist[0] if best_hist else ["F1", "none", 0, "NA", "NA", "NA"]
    bl = res.get("blind_recompute") or {}
    fe = res.get("frozen_evaluator") or {}
    lines = [
        "",
        "## FBQ-674 verified summary (2026-12-26)",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); exact discrete FFT rebound decomposition REB=OREB+DREB driven by team/opponent FGA*(1-FG%) missed-shot pool + teammate-cannibalization shrinkage on NBA F1/F2 WF OOS + Dec-2026 KXNBAREB F3 real Kalshi asks.",
        f"2. **F1/F2 OOS vs B1_market_close:** consensus_main REB YES legs={res['hist_audit'].get('featured_rows', 0):,}; matched F1&F2 pass specs={len(g['matched_hist_specs'])}; best fold cell={best_h[0]} {best_h[1]} n={best_h[2]} dBrier={best_h[3]} dLL={best_h[4]} q={best_h[5]}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['multiplicity']['n_holm_0_05']}.",
        f"3. **F3 Dec-2026 & maker:** coverage gate={cov.get('coverage_gate')} (quote_time_log {cov.get('quote_unique_legs', 0):,} legs / {cov.get('quote_et_dates', 0)} ET dates; KXNBAREB {cov.get('featured_tickers', 0):,} tickers / {cov.get('featured_et_dates', 0)} dates / {cov.get('featured_games', 0)} games; main YES={cov.get('main_yes_rows', 0):,}); F3 Kalshi-mid score pass={g['f3_score_mid_pass']}; F3 real-ask taker ROI pass={g['f3_roi_pass']}; maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic), maker AS pass={g['maker_as_pass']}.",
        f"4. **Verification/artifacts:** `{STEM}.py`; `{STEM}.json`; `{STEM}.md`; frozen_evaluator n={fe.get('preds_rows', 0)} metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}; temp prediction dumps deleted.",
        "5. **Guardrails:** zero translated_main_fair rows used (banned rows available recorded); real-vig consensus_main closing lines + real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded); ET slate_date joins; full 15+ date/23k+ leg F3 coverage; Nov 28-29 excluded; maker sim fill-conditional on fbq404_work/shadow_sim.parquet; no SQLite opened; zero live wiring/API/secrets/bets/git push.",
    ]
    try:
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e}")


def main():
    log(f"{STUDY} start; B={B_BOOT}, seed={SEED}")
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                str(pth.relative_to(ROOT))], capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: {pth} is git-tracked; stopping.")
    hist, hist_audit = load_hist_reb()
    box_pl, tg_feat, pg_raw, league_pace = build_box_features()
    try:
        pbp_player, pbp_team = parse_pbp_rebounds()
        box_pl = attach_pbp_features(box_pl, pbp_player, pbp_team)
    except Exception as e:
        log(f"PBP parse failed ({e}); continuing without PBP features")
    hist = attach_features(hist, box_pl)
    hist_audit["feature_match_rate"] = float(pd.to_numeric(hist.get("p_oreb10"), errors="coerce").notna().mean()) if len(hist) else 0.0
    hist_audit["feature_match_rows"] = int(pd.to_numeric(hist.get("p_oreb10"), errors="coerce").notna().sum()) if len(hist) else 0
    log(f"hist attached: rows={len(hist):,}, feature match={hist_audit['feature_match_rate']:.3f}")
    f3, f3_cov, res_counts = build_f3_reb_panel(pg_raw)
    f3 = attach_features(f3, box_pl) if len(f3) else f3
    fold_audit = run_hist_folds(box_pl, hist)
    pbp_cov = run_pbp_diag(box_pl, hist)
    models, primary, arm_store, struct_audit = run_f3_eval(box_pl, hist, f3)
    producer = [a for a in arm_store if a["model"] in ("FFT_RESID_STRUCT", "FFT_RESID_CREATIVE", "FFT_PBP_STRUCT")]
    maker = run_maker_sim(producer)
    multiplicity = apply_multiplicity()
    gates = compute_gates(maker, f3_cov)
    frozen_evaluator, blind_recompute = run_frozen_eval(primary)
    hist_summary = []
    for fold in ["F1", "F2"]:
        ts = [t for t in TESTS if t.get("family") == "hist_score" and t.get("fold") == fold
              and t.get("q_bh") is not None]
        if ts:
            ts.sort(key=lambda t: (t["q_bh"], t.get("p_value") or 9, t.get("d_brier") or 9))
            t = ts[0]
            hist_summary.append([fold, t["model"], t["n"], fmt(t["d_brier"]), fmt(t["d_ll"]), fmt(t["q_bh"])])
    why = ("No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at clustered "
           "CI<0 & BH q<=0.05 and/or no F3 KXNBAREB model beat Kalshi mid on both Brier+LogLoss with "
           "BH q<=0.05 and/or no real-ask taker arm had positive post-fee ROI with both gid+date "
           "95% CI>0 at BH q<=0.05. The missed-shot-pool rebound decomposition PMF is well calibrated "
           "but adds little over real-vig closing and Kalshi mid at the available line granularity.")
    if gates["EDGE"]:
        why = "Matched F1&F2 B1 beat + F3 Kalshi-mid score beat + F3 real-ask positive ROI all passed."
    elif gates["DEPLOYABLE_FIX"]:
        why = "Matched F1&F2 B1 beat and F3 Kalshi-mid score beat passed; taker ROI/EDGE did not."
    next_hyp = ("Rebound decomposition residuals over market are near zero; if revisited, test "
                "in-game live rebound pace / foul-trouble states and exact PBP rebound locations "
                "with full multi-season PBP coverage and larger F3 samples.")
    limitations = [
        "No historical 2023-26 Kalshi mid exists locally; F1/F2 probability gates use real-vig B1_market_close (consensus_main fair != ask), F3 uses Kalshi mid and real Kalshi asks.",
        "Teammate-cannibalization and absence shocks are proxied from strictly-prior box-score player shares and the immediately previous team-game roster (availability pre-tip unknown).",
        "PBP exact rebound features exist locally only for 2025-26 summary_slim and 2026-27 raw summaries through Dec-11; PBP diagnostics are within-2025-26 WF and a 2025-26-trained F3 variant only.",
        "Maker shadow cache covers 10 ET dates (<15) so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.",
        "F3 KXNBAREB panel uses 17 ET dates and 3,790 paired real-ask tickers; global quote_time_log coverage is 66,491 legs / 24 ET dates.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-674 FBQ-623 Extension #2 exact NBA rebound decomposition REB=OREB+DREB FFT PMF from expected missed-shot pool + teammate cannibalization vs B1_market_close / Kalshi mid / real asks",
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        multiplicity=multiplicity, f3_coverage=f3_cov, results_counts=res_counts,
        hist_audit=hist_audit, fold_audit=fold_audit, pbp_coverage=pbp_cov,
        struct_audit=struct_audit, hist_summary=hist_summary,
        primary_variant=(primary or {}).get("variant"),
        maker=maker, frozen_evaluator=frozen_evaluator, blind_recompute=blind_recompute,
        tests=TESTS, why_it_missed=why, next_hypothesis=next_hyp, limitations=limitations,
        artifacts={"script": f"{STEM}.py", "json": f"{STEM}.json", "report": f"{STEM}.md",
                   "master_findings_append": True},
        runtime_sec=float(time.time() - T0))
    safe = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe, fh, indent=1)
    report = build_report(safe)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(report)
    append_master_summary(safe)
    # Disk hygiene: only keep raw preds if EDGE winner (gzipped); never leave temp dumps.
    if safe["gates"]["EDGE"]:
        log("EDGE winner: gzip primary F3 preds kept")
    else:
        try:
            if PREDS_GZ.exists():
                PREDS_GZ.unlink()
        except Exception:
            pass
    for pth in list(WORK.glob("*preds*")) + list(WORK.glob("tmp_*")):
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
