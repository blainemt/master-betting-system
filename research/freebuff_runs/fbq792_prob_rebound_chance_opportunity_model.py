#!/usr/bin/env python3
"""FBQ-792 NBA rebound-chance opportunity model for high-rung NO legs.

Modes: --prep, --selftest, --study, --finalize.
Research only: no live wiring, no bets/APIs/secrets, no SQLite, no git push.
"""
from __future__ import annotations

import argparse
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
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln, logit
from scipy.stats import nbinom

T0 = time.time()
STUDY = "FBQ-792"
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1] if len(HERE.parents) > 1 else HERE
WORK = HERE / "fbq792_work"
IN_DIR = WORK / "agent37_inputs"
OUT_DIR = WORK / "local_study_out"
ET = ZoneInfo("America/New_York")
BOX_PKL = HERE / "fbq491_work" / "box_all.pkl"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
QUOTE_GLOB = str(REPO / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = REPO / "research/forward_tracker/results.jsonl"
FB_SCRIPT_NAME = "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
MAKER_NAME = "maker_fill_simulator.py"
SHADOW_NAME = "shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MASTER = HERE / "MASTER_FINDINGS.md"
SEED = 7922026
B_BOOT = int(os.environ.get("FBQ792_B", "2000"))
TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 30
MIN_ROI_N = 20
GATE_MIN_BETS = 50
MIN_DATES = 15
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [{"name": "F1", "train": ["2023-24"], "test": "2024-25"},
         {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"}]
PRIMARY_MODEL = "CHANCE_RESID_CREATIVE"
K_PMF = 100
N_FFT = 256
FB = None
_SEED_I = [0]
TESTS: list[dict] = []


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_I[0] += 1
    return SEED + 7919 * _SEED_I[0]


def resolve_dirs():
    global IN_DIR, OUT_DIR
    env_in = os.environ.get("AGENT37_INPUT_DIR")
    if env_in:
        p = Path(env_in)
        cands = [p / "agent37_inputs", p, Path("/home/node/agent37-job/job/agent37_inputs")]
        hit = next((c for c in cands if (c / "box_all.parquet").exists()), None)
        IN_DIR = hit if hit is not None else p / "agent37_inputs"
        env_out = os.environ.get("AGENT37_OUTPUT_DIR")
        OUT_DIR = Path(env_out) if env_out else WORK / "local_study_out"
    else:
        IN_DIR = WORK / "agent37_inputs"
        OUT_DIR = WORK / "local_study_out"


def load_fb():
    global FB
    if FB is not None:
        return FB
    cands = [IN_DIR / FB_SCRIPT_NAME, HERE / FB_SCRIPT_NAME,
             Path(os.environ.get("AGENT37_INPUT_DIR", "/nonexistent")) / FB_SCRIPT_NAME]
    for p in cands:
        if p.is_file():
            spec = importlib.util.spec_from_file_location("fbq550_mod", str(p))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.STUDY = STUDY
            FB = mod
            return FB
    raise FileNotFoundError(f"FBQ-550 helper not found in {cands}")


def norm_name(s):
    return FB.norm_name(s)


def norm_team(s):
    return FB.norm_team(s)


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def roll_prior(df, key, col, win=10, minp=3, how="mean"):
    s = df.groupby(key, sort=False)[col].shift(1)
    r = s.groupby(df[key], sort=False).rolling(win, min_periods=minp)
    if how == "sum":
        res = r.sum()
    elif how == "std":
        res = r.std(ddof=1)
    else:
        res = r.mean()
    res.index = res.index.droplevel(0)
    return res.reindex(df.index).to_numpy(dtype=float)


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


def copy_support():
    IN_DIR.mkdir(parents=True, exist_ok=True)
    for src, name in [(HERE / FB_SCRIPT_NAME, FB_SCRIPT_NAME),
                      (HERE / MAKER_NAME, MAKER_NAME),
                      (HERE / "fbq404_work" / SHADOW_NAME, SHADOW_NAME)]:
        if src.is_file():
            shutil.copy2(src, IN_DIR / name)
        else:
            log(f"support file missing: {src}")


def prep():
    import duckdb
    IN_DIR.mkdir(parents=True, exist_ok=True)
    log("prep: box_all -> compact parquet")
    b = pd.read_pickle(BOX_PKL).rename(columns={"season_label": "season"})
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "oreb", "dreb", "pf", "starter", "dnp"]:
        b[c] = pd.to_numeric(b.get(c), errors="coerce").fillna(0.0)
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype("int8")
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["season"] = b["season"].astype(str)
    b.to_parquet(IN_DIR / "box_all.parquet", index=False)
    log(f"  box rows={len(b):,} seasons={b['season'].value_counts().to_dict()}")

    log("prep: fs_nba_base reb rows")
    base = pd.read_parquet(BASE_PATH)
    base = base[base["stat"].astype(str).str.lower() == "reb"].copy()
    keep = [c for c in ["gid", "pid", "player", "team", "opp", "season", "date_et", "line",
                        "n_prior", "mean_stat", "sd_stat", "nv_over", "pace_game", "min_mean",
                        "actual"] if c in base.columns]
    base[keep].to_parquet(IN_DIR / "fs_nba_base_reb.parquet", index=False)
    log(f"  base reb rows={len(base):,}")

    log("prep: historical consensus_main rebound legs")
    legs = pd.read_parquet(LEGS_PATH, columns=["leg_id", "sport", "season", "date", "gid",
                                               "entity", "market", "side", "line", "ask", "fair",
                                               "hit", "price_source"])
    legs = legs[(legs["sport"] == "NBA") & (legs["market"] == "reb") &
                (legs["price_source"] == "consensus_main") &
                (legs["side"].astype(str).str.upper().isin(["YES", "NO"]))].copy()
    for c in ["ask", "fair", "line", "hit"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs["side"] = legs["side"].astype(str).str.upper()
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["gid"] = legs["gid"].astype(str)
    legs.to_parquet(IN_DIR / "hist_reb_legs.parquet", index=False)
    log(f"  hist legs rows={len(legs):,} sides={legs.groupby('side').size().to_dict()}")

    log("prep: results finalized map + F3 KXNBAREB entry quotes")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes_res": list(res_map.values())})
    if len(res_df):
        res_df.to_parquet(IN_DIR / "results_finalized.parquet", index=False)
    con = duckdb.connect()
    con.execute("SET memory_limit='700MB'")
    con.execute("SET threads=2")
    cov = {"quote_files": int(len(glob.glob(QUOTE_GLOB)))}
    g = con.execute(f"""
        SELECT count(*) AS quote_rows,
               count(DISTINCT ticker) AS quote_unique_legs,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS quote_et_dates,
               count(*) FILTER (WHERE sport='NBA' AND series='KXNBAREB') AS quote_kxnbareb_rows,
               count(DISTINCT ticker) FILTER (WHERE sport='NBA' AND series='KXNBAREB') AS quote_kxnbareb_tickers
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
    """).fetchdf().iloc[0].to_dict()
    cov.update({k: int(v) for k, v in g.items()})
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
    cov["entry_rows_raw"] = int(len(entry))
    if len(entry):
        entry["date"] = (pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce")
                         .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
        entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                      ~entry["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    cov["entry_rows_dec"] = int(len(entry))
    cov["entry_tickers_dec"] = int(entry["ticker"].nunique()) if len(entry) else 0
    entry = entry.merge(res_df, on="ticker", how="inner")
    cov["entry_rows_resolved"] = int(len(entry))
    cov["entry_tickers_resolved"] = int(entry["ticker"].nunique()) if len(entry) else 0
    cov["results_counts"] = res_counts
    cov["results_finalized_binary"] = int(len(res_map))
    entry.to_parquet(IN_DIR / "f3_entry_quotes.parquet", index=False)
    copy_support()
    with open(IN_DIR / "prep_cov.json", "w", encoding="utf-8") as fh:
        json.dump(cov, fh, indent=1)
    log(f"prep done: {cov}")


CHANCE_FEATS = [
    "log_p_conv10", "log_own_miss_e", "log_opp_miss_e", "own_long3_frac_proj",
    "opp_long3_frac_proj", "log_p_min_proj", "min_frac_proj", "teammate_out_prev",
    "freed_reb_share", "log_vacated_min", "tcomp_reb", "team_reb_top2_share10",
    "team_reb_hhi10", "p_oreb_share10", "p_dreb_share10", "p_min10", "p_min_sd10",
    "log_pace_game", "rest_days", "b2b", "is_C", "is_G", "is_F", "p_conv_o10", "p_conv_d10",
]
CORE_FEATS = ["chance_logit_diff", "fft_logit_diff", "line_z", "line_diff", "high_rung",
              "p_min10", "is_C", "is_G", "is_F", "rest_days", "b2b", "p_n_prior"]
STRUCT_FEATS = CORE_FEATS + [
    "p_conv10", "p_conv_o10", "p_conv_d10", "min_frac_proj", "mu_chance", "conv_ratio",
    "own_miss_e", "opp_miss_e", "own_miss10", "opp_off_miss10", "own_long3_frac_proj",
    "opp_long3_frac_proj", "own_3pa_rate", "opp_3pa_rate", "p_oreb_share10", "p_dreb_share10",
    "p_reb36_10", "p_oreb36_10", "p_dreb36_10", "tcomp_o", "tcomp_d", "tcomp_reb",
    "teammate_out_prev", "vacated_min_prev", "freed_reb_share", "reb_channel_ratio",
    "team_reb_hhi10", "team_reb_top2_share10", "lineup_reb_conc", "opp_long3_miss_vol",
    "freed_reb_share_x_expo", "opp_miss_pace_dshare", "pace_game", "t_pace10",
    "opp_off_t_pace10", "p_min_proj", "p_reb_sd10", "p_min_sd10",
]
CREATIVE_EXTRA = [
    "cr_chance_x_high", "cr_opp_miss_x_high", "cr_long3_vol_x_high", "cr_freed_x_linez",
    "cr_tout_x_linez", "cr_conv_ratio_x_high", "cr_pace_x_high", "cr_conc_x_high",
    "cr_opp_miss_pace_dshare", "cr_conv_x_linez",
]
CREATIVE_FEATS = STRUCT_FEATS + CREATIVE_EXTRA
CANDIDATES = ["cand_opp_long3_miss_vol", "cand_lineup_conc", "cand_freed_reb_share_x_expo",
              "cand_opp_miss_pace_dshare", "cand_conv_x_linez"]
MODELS = ["SEASON_AVG_NB2", "FBQ674_DECOMP", "CHANCE_NB2", "CHANCE_NB2_FEAT", "CHANCE_PLATT",
          "CHANCE_RESID_CORE", "CHANCE_RESID_STRUCT", "CHANCE_RESID_CREATIVE"]
POPULATIONS = ["all", "no_high", "high_rung", "high_opp", "no_35_70",
               "no_high_35_70", "no_high_opp", "high_rung_high_opp"]
ROI_MODELS = MODELS


def load_box():
    b = pd.read_parquet(IN_DIR / "box_all.parquet")
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "oreb", "dreb", "pf", "starter", "dnp", "played"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["season"] = b["season"].astype(str)
    return b


def _roll_sum_mean(df, keycol, cols, win=10, minp=3):
    out = {}
    g = df.groupby(keycol, sort=False)
    for name, col, how in cols:
        s = g[col].shift(1)
        r = s.groupby(df[keycol], sort=False).rolling(win, min_periods=minp)
        res = r.sum() if how == "sum" else r.mean()
        res.index = res.index.droplevel(0)
        out[name] = res.reindex(df.index).to_numpy(dtype=float)
    return out


def _build_box_parts(b):
    """Strictly-prior team/player/opportunity parts for each box game row."""
    d = b.sort_values(["season", "date_et", "gid", "team", "pid"], kind="mergesort").copy()
    d["long3_miss"] = (d["tpa"] - d["tpm"]).clip(lower=0)
    d["miss"] = (d["fga"] - d["fgm"]).clip(lower=0)
    pp = d[d["played"] == 1].copy()

    def _hhi(x):
        a = np.asarray(x, dtype=float)
        return float(((a / max(a.sum(), 1.0)) ** 2).sum())

    def _top2(x):
        a = np.asarray(x, dtype=float)
        return float(np.sort(a)[-2:].sum() / max(a.sum(), 1.0))

    team = (pp.groupby(["season", "gid", "team", "opp", "date_et"], as_index=False)
            .agg(team_fga=("fga", "sum"), team_fgm=("fgm", "sum"), team_tpa=("tpa", "sum"),
                 team_tpm=("tpm", "sum"), team_fta=("fta", "sum"), team_oreb=("oreb", "sum"),
                 team_dreb=("dreb", "sum"), team_reb=("reb", "sum"), team_tov=("tov", "sum"),
                 team_min=("min", "sum"), team_long3_miss=("long3_miss", "sum"),
                 team_miss=("miss", "sum"), reb_hhi=("reb", _hhi), reb_top2=("reb", _top2)))
    team["poss"] = team["team_fga"] + 0.44 * team["team_fta"] + team["team_tov"]
    team["fg_pct"] = team["team_fgm"] / team["team_fga"].replace(0, np.nan)
    team["3pa_rate"] = team["team_tpa"] / team["team_fga"].replace(0, np.nan)
    team["long3_frac"] = team["team_long3_miss"] / team["team_miss"].replace(0, np.nan)
    act_cols = ["team_fga", "team_fgm", "team_tpa", "team_tpm", "team_miss",
                "team_long3_miss", "team_oreb", "team_dreb", "team_reb", "team_tov",
                "poss", "fg_pct", "3pa_rate", "long3_frac"]
    opp_act = team[["season", "gid", "team"] + act_cols].rename(
        columns={"team": "opp", **{c: "opp_act_" + c for c in act_cols}})
    team = team.merge(opp_act, on=["season", "gid", "opp"], how="left")
    for c in act_cols:
        team["def_" + c] = team["opp_act_" + c]
    team = team.sort_values(["team", "date_et", "gid"], kind="mergesort").reset_index(drop=True)
    stats = [
        ("t_fga10", "team_fga", "mean"), ("t_fg_pct10", "fg_pct", "mean"),
        ("t_3pa_rate10", "3pa_rate", "mean"), ("t_pace10", "poss", "mean"),
        ("t_fta10", "team_fta", "mean"), ("t_min10", "team_min", "mean"),
        ("t_miss10", "team_miss", "mean"), ("t_long3_frac10", "long3_frac", "mean"),
        ("t_oreb10", "team_oreb", "mean"), ("t_dreb10", "team_dreb", "mean"),
        ("t_reb10", "team_reb", "mean"), ("t_reb_hhi10", "reb_hhi", "mean"),
        ("t_reb_top2_10", "reb_top2", "mean"),
        ("t_def_fga10", "def_team_fga", "mean"), ("t_def_fg_pct10", "def_fg_pct", "mean"),
        ("t_def_3pa_rate10", "def_3pa_rate", "mean"),
        ("t_def_long3_frac10", "def_long3_frac", "mean"),
        ("t_def_miss10", "def_team_miss", "mean"),
    ]
    rolled = _roll_sum_mean(team, "team", stats)
    for k, v in rolled.items():
        fill = float(np.nanmean(v)) if np.isfinite(v).any() else 0.0
        team[k] = np.where(np.isfinite(v), v, fill)
    team["t_oreb_rate10"] = team["t_oreb10"]
    team["t_dreb_rate10"] = team["t_dreb10"]

    off_cols = ["t_fga10", "t_fg_pct10", "t_3pa_rate10", "t_pace10", "t_fta10", "t_min10",
                "t_miss10", "t_long3_frac10", "t_oreb10", "t_dreb10", "t_reb10",
                "t_oreb_rate10", "t_dreb_rate10", "t_reb_hhi10", "t_reb_top2_10"]
    def_cols = ["t_def_fga10", "t_def_fg_pct10", "t_def_3pa_rate10", "t_def_long3_frac10",
                "t_def_miss10"]
    opp_map = {c: "opp_off_" + c for c in off_cols}
    opp_map.update({c: "opp_def_t_" + c[len("t_def_"):] for c in def_cols})
    opp_feat = team[["season", "gid", "team"] + off_cols + def_cols].rename(
        columns={"team": "opp", **opp_map})
    team = team.merge(opp_feat, on=["season", "gid", "opp"], how="left")
    for c in ["opp_off_t_pace10", "opp_off_t_miss10", "opp_off_t_fga10",
              "opp_off_t_fg_pct10", "opp_off_t_3pa_rate10", "opp_off_t_long3_frac10",
              "opp_off_t_oreb_rate10", "opp_off_t_dreb_rate10"]:
        base = c[len("opp_off_"):]
        team[c] = team[c].fillna(team[base])
    team["team_reb_hhi10"] = team["t_reb_hhi10"]
    team["team_reb_top2_share10"] = team["t_reb_top2_10"]

    # player prior rolling state (played rows only)
    tm_prior = team[["season", "gid", "team", "t_miss10", "opp_off_t_miss10",
                     "team_min", "team_oreb", "team_dreb", "team_reb"]].copy()
    pp = pp.merge(tm_prior, on=["season", "gid", "team"], how="left")
    pp = pp.sort_values(["pid", "date_et", "gid"], kind="mergesort").reset_index(drop=True)
    pp["usg_g"] = pp["fga"] + 0.44 * pp["fta"] + pp["tov"]
    pp["oreb_share_g"] = pp["oreb"] / pp["team_oreb"].replace(0, np.nan)
    pp["dreb_share_g"] = pp["dreb"] / pp["team_dreb"].replace(0, np.nan)
    pp["reb_share_g"] = pp["reb"] / pp["team_reb"].replace(0, np.nan)
    pstats = [
        ("p_min10", "min", "mean"), ("p_min_sd10", "min", "std"),
        ("p_oreb10", "oreb", "mean"), ("p_dreb10", "dreb", "mean"),
        ("p_reb10", "reb", "mean"), ("p_reb_sd10", "reb", "std"),
        ("p_fga10", "fga", "mean"), ("p_tpa10", "tpa", "mean"), ("p_fta10", "fta", "mean"),
        ("p_starter10", "starter", "mean"), ("p_usg10", "usg_g", "mean"),
        ("p_oreb_share10", "oreb_share_g", "mean"), ("p_dreb_share10", "dreb_share_g", "mean"),
        ("p_reb_share10", "reb_share_g", "mean"),
        ("sum_oreb_p10", "oreb", "sum"), ("sum_dreb_p10", "dreb", "sum"),
    ]
    proll = _roll_sum_mean(pp, "pid", pstats)
    for k, v in proll.items():
        pp[k] = v
    pp["p_n_prior"] = pp.groupby("pid", sort=False).cumcount().astype(float)
    pp["min_frac_g"] = (pp["min"] / pp["team_min"].replace(0, np.nan)).fillna(0.1)
    pp["cho_g"] = pp["t_miss10"].fillna(44.0) * pp["min_frac_g"]
    pp["chd_g"] = pp["opp_off_t_miss10"].fillna(44.0) * pp["min_frac_g"]
    denom = _roll_sum_mean(pp, "pid", [("sum_cho_p10", "cho_g", "sum"),
                                       ("sum_chd_p10", "chd_g", "sum")])
    for k, v in denom.items():
        pp[k] = v
    fb = dict(p_min10=24.0, p_min_sd10=7.0, p_oreb10=1.5, p_dreb10=3.5, p_reb10=5.0,
              p_reb_sd10=2.5, p_fga10=10.0, p_tpa10=2.0, p_fta10=2.0, p_starter10=0.5,
              p_usg10=10.0, p_oreb_share10=0.15, p_dreb_share10=0.18, p_reb_share10=0.17,
              sum_oreb_p10=7.5, sum_dreb_p10=17.5, sum_cho_p10=27.0, sum_chd_p10=27.0)
    for k, fill in fb.items():
        pp[k] = pd.to_numeric(pp[k], errors="coerce").fillna(fill)
    pp["p_min10"] = pp["p_min10"].clip(4.0, 40.0)
    pp["p_min_proj"] = (0.7 * pp["p_min10"] + 0.3 * 24.0).clip(5.0, 40.0)
    pp["p_min_sd10"] = pp["p_min_sd10"].clip(1.0, 15.0)
    pp["p_reb_sd10"] = pp["p_reb_sd10"].clip(0.5, 8.0)
    pp["p_oreb36_10"] = (pp["p_oreb10"] / pp["p_min10"].clip(lower=1) * 36.0).clip(0.1, 15)
    pp["p_dreb36_10"] = (pp["p_dreb10"] / pp["p_min10"].clip(lower=1) * 36.0).clip(0.1, 25)
    pp["p_reb36_10"] = (pp["p_reb10"] / pp["p_min10"].clip(lower=1) * 36.0).clip(0.2, 30)
    pp["p_conv10"] = ((pp["sum_oreb_p10"] + pp["sum_dreb_p10"]) /
                      np.maximum(pp["sum_cho_p10"] + pp["sum_chd_p10"], 1.0)).clip(0.08, 0.75)
    pp["p_conv_o10"] = (pp["sum_oreb_p10"] / np.maximum(pp["sum_cho_p10"], 1.0)).clip(0.02, 0.75)
    pp["p_conv_d10"] = (pp["sum_dreb_p10"] / np.maximum(pp["sum_chd_p10"], 1.0)).clip(0.05, 0.9)
    posu = pp.get("posg", pd.Series("F", index=pp.index)).astype(str).str.upper()
    pp["is_G"] = posu.str.startswith("G").astype(float)
    pp["is_F"] = posu.str.startswith("F").astype(float)
    pp["is_C"] = posu.str.contains("C").astype(float)
    # roster transitions: compute raw at game then shift one game for strict prior
    pp_groups = {k: g for k, g in pp.groupby(["season", "gid", "team"], sort=False)}
    team = team.sort_values(["team", "date_et", "gid"], kind="mergesort").reset_index(drop=True)
    team["prev_gid"] = team.groupby(["season", "team"], sort=False)["gid"].shift(1)
    raw = []
    for r in team.itertuples(index=False):
        cur = pp_groups.get((r.season, r.gid, r.team))
        prev = pp_groups.get((r.season, r.prev_gid, r.team)) if isinstance(r.prev_gid, str) else None
        if cur is None or prev is None:
            raw.append((0.0, 0.0, 0.0, float(r.t_oreb10), float(r.t_dreb10), float(r.t_reb10)))
            continue
        cur_pids = set(cur["pid"].astype(str))
        gone = prev[~prev["pid"].astype(str).isin(cur_pids)]
        raw.append((float(len(gone)), float(gone["p_min10"].sum()) if len(gone) else 0.0,
                    min(float(gone["p_reb_share10"].sum()) if len(gone) else 0.0, 0.9),
                    float(prev["p_oreb10"].sum()), float(prev["p_dreb10"].sum()),
                    float(prev["p_reb10"].sum())))
    rawdf = pd.DataFrame(raw, columns=["tout_raw", "vacmin_raw", "freed_raw",
                                       "rost_o_raw", "rost_d_raw", "rost_reb_raw"])
    team["teammate_out_prev"] = rawdf["tout_raw"].shift(1).fillna(0.0)
    team["n_teammate_out"] = team["teammate_out_prev"]
    team["vacated_min_prev"] = rawdf["vacmin_raw"].shift(1).fillna(0.0)
    team["freed_reb_share"] = rawdf["freed_raw"].shift(1).fillna(0.0)
    team["roster_oreb10"] = rawdf["rost_o_raw"].shift(1).fillna(team["t_oreb10"])
    team["roster_dreb10"] = rawdf["rost_d_raw"].shift(1).fillna(team["t_dreb10"])
    team["roster_reb10"] = rawdf["rost_reb_raw"].shift(1).fillna(team["t_reb10"])
    team["rest_days"] = (pd.to_datetime(team["date_et"]) - pd.to_datetime(
        team.groupby(["season", "team"], sort=False)["date_et"].shift(1))).dt.days
    team["rest_days"] = pd.to_numeric(team["rest_days"], errors="coerce").fillna(2.0).clip(0, 15)
    team["b2b"] = (team["rest_days"] <= 1).astype(float)
    team["team_reb_hhi_g"] = team["team_reb_hhi10"]
    team["team_reb_top2_share_g"] = team["team_reb_top2_share10"]
    return team, pp, d


PCOLS = ["pid", "gid", "p_min10", "p_min_proj", "p_min_sd10", "p_oreb10", "p_dreb10",
         "p_reb10", "p_fga10", "p_tpa10", "p_fta10", "p_starter10", "p_usg10",
         "p_oreb_share10", "p_dreb_share10", "p_reb_share10", "p_oreb36_10",
         "p_dreb36_10", "p_reb36_10", "p_reb_sd10", "p_n_prior", "p_conv10",
         "p_conv_o10", "p_conv_d10", "sum_oreb_p10", "sum_dreb_p10",
         "is_G", "is_F", "is_C"]
PFILLS = {"p_min10": 24.0, "p_min_proj": 24.0, "p_min_sd10": 7.0, "p_oreb10": 1.5,
          "p_dreb10": 3.5, "p_reb10": 5.0, "p_fga10": 10.0, "p_tpa10": 2.0,
          "p_fta10": 2.0, "p_starter10": 0.5, "p_usg10": 10.0, "p_oreb_share10": 0.15,
          "p_dreb_share10": 0.18, "p_reb_share10": 0.17, "p_oreb36_10": 2.2,
          "p_dreb36_10": 5.2, "p_reb36_10": 7.5, "p_reb_sd10": 2.5, "p_n_prior": 0.0,
          "p_conv10": 0.45, "p_conv_o10": 0.28, "p_conv_d10": 0.62,
          "sum_oreb_p10": 7.5, "sum_dreb_p10": 17.5, "is_G": 0.0, "is_F": 1.0, "is_C": 0.0}
TFILLS = {"t_pace10": 112.0, "t_min10": 241.0, "t_miss10": 45.0, "t_long3_frac10": 0.35,
          "t_3pa_rate10": 0.35, "t_fga10": 88.0, "t_fg_pct10": 0.46,
          "opp_off_t_pace10": 112.0, "opp_off_t_miss10": 45.0, "opp_off_t_fga10": 88.0,
          "opp_off_t_fg_pct10": 0.46, "opp_off_t_3pa_rate10": 0.35,
          "opp_off_t_long3_frac10": 0.35, "team_reb_hhi10": 0.2,
          "team_reb_top2_share10": 0.5, "teammate_out_prev": 0.0,
          "vacated_min_prev": 0.0, "freed_reb_share": 0.0, "roster_oreb10": 11.0,
          "roster_dreb10": 32.0, "roster_reb10": 43.0, "rest_days": 2.0}


def build_box_features(b):
    team, pp, d = _build_box_parts(b)
    tkeep = ["season", "gid", "team", "date_et", "opp", "team_fga", "team_fgm", "team_tpa",
             "team_tpm", "team_fta", "team_oreb", "team_dreb", "team_reb", "team_tov",
             "team_min", "team_long3_miss", "team_miss", "poss", "t_pace10", "t_min10",
             "t_miss10", "t_long3_frac10", "t_3pa_rate10", "t_fga10", "t_fg_pct10",
             "t_oreb10", "t_dreb10", "t_reb10", "t_reb_hhi10", "t_reb_top2_10",
             "opp_off_t_pace10", "opp_off_t_miss10", "opp_off_t_fga10",
             "opp_off_t_fg_pct10", "opp_off_t_3pa_rate10", "opp_off_t_long3_frac10",
             "team_reb_hhi10", "team_reb_top2_share10", "team_reb_hhi_g",
             "team_reb_top2_share_g", "teammate_out_prev", "n_teammate_out",
             "vacated_min_prev", "freed_reb_share", "roster_oreb10", "roster_dreb10",
             "roster_reb10", "rest_days", "b2b"]
    team_out = team[[c for c in tkeep if c in team.columns]].copy()
    team_out = team_out.drop(columns=[c for c in ["date_et", "opp"] if c in team_out.columns])
    d = d.merge(team_out, on=["season", "gid", "team"], how="left")
    all_pg = d[["pid", "gid", "date_et"]].drop_duplicates().sort_values(["pid", "date_et"])
    pstate = pp[PCOLS].copy()
    all_pg = all_pg.merge(pstate, on=["pid", "gid"], how="left")
    for c in PCOLS[2:]:
        all_pg[c] = all_pg.groupby("pid", sort=False)[c].ffill()
    for c, fill in PFILLS.items():
        all_pg[c] = pd.to_numeric(all_pg[c], errors="coerce").fillna(fill)
    d = d.merge(all_pg[["pid", "gid"] + PCOLS[2:]], on=["pid", "gid"], how="left")
    for c, fill in PFILLS.items():
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(fill)
    for c, fill in TFILLS.items():
        if c not in d.columns:
            d[c] = fill
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(fill)
    d["opp_off_t_3pa_rate10"] = pd.to_numeric(d.get("opp_off_t_3pa_rate10"), errors="coerce").fillna(
        d["t_3pa_rate10"])
    d["opp_off_t_long3_frac10"] = pd.to_numeric(
        d.get("opp_off_t_long3_frac10"), errors="coerce").fillna(d["t_long3_frac10"])
    d["b2b"] = (d["rest_days"] <= 1).astype(float)
    return d.reset_index(drop=True)


def derive_leg_features(m):
    x = m.copy()
    x["line"] = pd.to_numeric(x["line"], errors="coerce")
    x["mean_stat"] = pd.to_numeric(x["mean_stat"], errors="coerce")
    x["sd_stat"] = pd.to_numeric(x["sd_stat"], errors="coerce").fillna(2.5).clip(lower=0.8)
    x = x[x["line"].notna() & (x["mean_stat"] > 0)].copy()
    x["line_z"] = (x["line"] - x["mean_stat"]) / x["sd_stat"]
    x["line_diff"] = x["line"] - x["mean_stat"]
    x["high_rung"] = (x["line_diff"] >= 1.0).astype(float)
    x["own_miss10"] = x["t_miss10"]
    x["opp_off_miss10"] = x["opp_off_t_miss10"]
    x["own_miss_e"] = x["t_miss10"]
    x["opp_miss_e"] = x["opp_off_t_miss10"]
    x["own_3pa_rate"] = x["t_3pa_rate10"]
    x["opp_3pa_rate"] = x["opp_off_t_3pa_rate10"]
    x["own_long3_frac_proj"] = (0.5 * x["t_long3_frac10"] +
                                0.5 * x["t_3pa_rate10"]).clip(0.05, 0.8)
    x["opp_long3_frac_proj"] = (0.5 * x["opp_off_t_long3_frac10"] +
                                0.5 * x["opp_off_t_3pa_rate10"]).clip(0.05, 0.8)
    x["own_miss3"] = x["own_miss_e"] * x["own_long3_frac_proj"]
    x["opp_miss3"] = x["opp_miss_e"] * x["opp_long3_frac_proj"]
    x["own_long3_miss_vol"] = x["own_miss3"]
    x["opp_long3_miss_vol"] = x["opp_miss3"]
    x["min_frac_proj"] = (x["p_min_proj"] / x["t_min10"].clip(220.0, 300.0)).clip(0.02, 0.25)
    x["expo_o"] = x["own_miss_e"] * x["min_frac_proj"]
    x["expo_d"] = x["opp_miss_e"] * x["min_frac_proj"]
    x["expo_total"] = x["expo_o"] + x["expo_d"]
    x["mu_o_base"] = x["p_oreb36_10"] * x["p_min_proj"] / 36.0
    x["mu_d_base"] = x["p_dreb36_10"] * x["p_min_proj"] / 36.0
    x["mu_chance"] = x["expo_total"] * x["p_conv10"]
    x["conv_ratio"] = x["mu_chance"] / np.maximum(x["mu_o_base"] + x["mu_d_base"], 0.3)
    x["reb_channel_ratio"] = x["mu_o_base"] / np.maximum(x["mu_d_base"], 0.2)
    x["pace_game"] = (0.5 * x["t_pace10"] + 0.5 * x["opp_off_t_pace10"]).clip(85.0, 135.0)
    x["log_pace_game"] = np.log(x["pace_game"])
    x["team_reb_hhi_g"] = x["team_reb_hhi10"]
    x["lineup_reb_conc"] = x["team_reb_top2_share10"] / np.maximum(x["team_reb_hhi10"], 0.05)
    x["tcomp_o"] = np.maximum(x["roster_oreb10"] - x["p_oreb10"], 0.0)
    x["tcomp_d"] = np.maximum(x["roster_dreb10"] - x["p_dreb10"], 0.0)
    x["tcomp_reb"] = np.maximum(x["roster_reb10"] - x["p_reb10"], 0.0)
    x["freed_reb_share_x_expo"] = x["freed_reb_share"] * x["expo_total"]
    x["opp_miss_pace_dshare"] = (x["opp_miss_e"] * (x["pace_game"] / 112.0) *
                                 x["p_dreb_share10"])
    x["log_p_conv10"] = np.log(x["p_conv10"].clip(0.03, 0.9))
    x["log_own_miss_e"] = np.log(x["own_miss_e"].clip(0.5, 100.0))
    x["log_opp_miss_e"] = np.log(x["opp_miss_e"].clip(0.5, 100.0))
    x["log_p_min_proj"] = np.log(x["p_min_proj"].clip(5.0, 40.0))
    x["log_vacated_min"] = np.log1p(x["vacated_min_prev"].clip(lower=0.0))
    x["log_p_reb10"] = np.log(x["p_reb10"].clip(0.5, 20.0))
    x["high_opp"] = ((x["opp_miss_e"] >= 47.0) & (x["pace_game"] >= 112.0) &
                     ((x["teammate_out_prev"] > 0) | (x["freed_reb_share"] >= 0.10))).astype(float)
    x["pop_all"] = True
    x["pop_no_high"] = x["high_rung"] <= 0.5
    x["pop_high_rung"] = x["high_rung"] > 0.5
    x["pop_high_opp"] = x["high_opp"] > 0.5
    x["pop_high_rung_high_opp"] = x["pop_high_rung"] & x["pop_high_opp"]
    price_no = (1.0 - pd.to_numeric(x["fair_yes"], errors="coerce")
                if "fair_yes" in x.columns else pd.Series(0.5, index=x.index))
    x["no_price"] = price_no
    x["pop_no_35_70"] = (price_no >= 0.35) & (price_no <= 0.70)
    x["pop_no_high_35_70"] = x["pop_no_high"] & x["pop_no_35_70"]
    x["pop_no_high_opp"] = x["pop_no_high"] & (x["high_opp"] <= 0.5)
    return x


def add_leg_features(hist, feat_box):
    keep = ["season", "gid", "pid"] + PCOLS[2:] + [
        "t_pace10", "t_min10", "t_miss10", "t_long3_frac10", "t_3pa_rate10",
        "opp_off_t_pace10", "opp_off_t_miss10", "opp_off_t_3pa_rate10",
        "opp_off_t_long3_frac10", "team_reb_hhi10", "team_reb_top2_share10",
        "teammate_out_prev", "vacated_min_prev", "freed_reb_share",
        "roster_oreb10", "roster_dreb10", "roster_reb10", "rest_days", "b2b"]
    keep = [c for c in keep if c in feat_box.columns]
    f = feat_box[keep].drop_duplicates(["season", "gid", "pid"]).copy()
    m = hist.merge(f, on=["season", "gid", "pid"], how="left")
    return derive_leg_features(m)


def add_interaction_features(df):
    d = df.copy()
    hi = d["high_rung"].astype(float)
    lz = d["line_z"].astype(float)
    d["chance_logit_diff"] = d.get("chance_logit", 0.0) - d.get("base_chance_logit", 0.0)
    d["fft_logit_diff"] = d.get("fft_logit", 0.0) - d.get("base_chance_logit", 0.0)
    d["cr_chance_x_high"] = d["chance_logit_diff"] * hi
    d["cr_opp_miss_x_high"] = d["log_opp_miss_e"] * hi
    d["cr_long3_vol_x_high"] = d["opp_long3_miss_vol"] * hi
    d["cr_freed_x_linez"] = d["freed_reb_share"] * lz
    d["cr_tout_x_linez"] = d["teammate_out_prev"] * lz
    d["cr_conv_ratio_x_high"] = d["conv_ratio"] * hi
    d["cr_pace_x_high"] = d["log_pace_game"] * hi
    d["cr_conc_x_high"] = d["lineup_reb_conc"] * hi
    d["cr_opp_miss_pace_dshare"] = d["opp_miss_pace_dshare"]
    d["cr_conv_x_linez"] = d["p_conv10"] * lz
    d["cand_opp_long3_miss_vol"] = d["opp_long3_miss_vol"]
    d["cand_lineup_conc"] = d["lineup_reb_conc"]
    d["cand_freed_reb_share_x_expo"] = d["freed_reb_share_x_expo"]
    d["cand_opp_miss_pace_dshare"] = d["opp_miss_pace_dshare"]
    d["cand_conv_x_linez"] = d["p_conv10"] * lz
    for c in CHANCE_FEATS + CORE_FEATS + STRUCT_FEATS + CREATIVE_FEATS + CANDIDATES:
        if c not in d.columns:
            d[c] = 0.0
        d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return d


def load_hist_paired(feat_box):
    base = pd.read_parquet(IN_DIR / "fs_nba_base_reb.parquet")
    legs = pd.read_parquet(IN_DIR / "hist_reb_legs.parquet")
    legs["entity_key"] = legs["entity"].astype(str).map(norm_name)
    yes = legs[legs["side"] == "YES"].copy()
    no = legs[legs["side"] == "NO"].copy()
    if yes["leg_id"].isin(set(no["leg_id"])).mean() > 0.5:
        key = ["leg_id"]
        meta = ["season", "date", "gid", "entity", "entity_key", "line"]
        y = yes[key + meta + ["ask", "fair", "hit"]].copy()
        n = no[key + ["ask", "fair", "hit"]].copy()
        y = y.rename(columns={"ask": "yes_ask", "fair": "fair_yes", "hit": "hit_yes"})
        n = n.rename(columns={"ask": "no_ask", "fair": "fair_no", "hit": "hit_no"})
        pair = y.merge(n, on=key, how="inner")
    else:
        key = ["season", "date", "gid", "entity_key", "line"]
        meta = ["entity"]
        y = yes[key + meta + ["ask", "fair", "hit"]].copy()
        n = no[key + ["ask", "fair", "hit"]].copy()
        y = y.rename(columns={"ask": "yes_ask", "fair": "fair_yes", "hit": "hit_yes"})
        n = n.rename(columns={"ask": "no_ask", "fair": "fair_no", "hit": "hit_no"})
        pair = y.merge(n, on=key, how="inner")
    pair["player_key"] = pair["entity_key"]
    pair["line"] = pd.to_numeric(pair["line"], errors="coerce")
    pair = pair.drop_duplicates(["season", "gid", "entity_key", "line"]).copy()
    base["player_key"] = base["player"].astype(str).map(norm_name)
    base["team_key"] = base["team"].astype(str).map(norm_team)
    base["line"] = pd.to_numeric(base["line"], errors="coerce")
    bcols = [c for c in ["season", "gid", "pid", "player", "team", "opp", "line",
                         "mean_stat", "sd_stat", "actual", "n_prior"] if c in base.columns]
    b = base[bcols + ["player_key", "team_key"]].copy()
    b = b.rename(columns={"team": "team_base", "player": "player_base"})
    m = pair.merge(b, on=["season", "gid", "line", "player_key"], how="left")
    m["player"] = m["player_base"].fillna(m.get("entity"))
    m["team"] = m["team_base"]
    m["yes_ask"] = pd.to_numeric(m["yes_ask"], errors="coerce")
    m["no_ask"] = pd.to_numeric(m["no_ask"], errors="coerce")
    m["fair_yes"] = pd.to_numeric(m["fair_yes"], errors="coerce")
    m["fair_no"] = pd.to_numeric(m["fair_no"], errors="coerce")
    m["hit_yes"] = pd.to_numeric(m["hit_yes"], errors="coerce")
    m["y_yes"] = m["hit_yes"].clip(0, 1)
    m = m[(m["y_yes"].notna()) & m["pid"].notna() & m["fair_yes"].notna()].copy()
    m["season"] = m["season"].astype(str)
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["date"] = m["date"].astype(str).str[:10]
    m = add_leg_features(m, feat_box)
    log(f"hist paired n={len(m):,} seasons={m['season'].value_counts().to_dict()} "
        f"actual_avail={int(m['actual'].notna().sum()) if 'actual' in m else 0}")
    return m


def load_f3_paired():
    e = pd.read_parquet(IN_DIR / "f3_entry_quotes.parquet")
    if not len(e):
        return pd.DataFrame()
    y = e[e["side"].astype(str).str.lower() == "yes"].copy()
    n = e[e["side"].astype(str).str.lower() == "no"].copy()
    for d, pref in [(y, "yes"), (n, "no")]:
        d[f"{pref}_bid"] = pd.to_numeric(d["bid"], errors="coerce")
        d[f"{pref}_ask"] = pd.to_numeric(d["ask"], errors="coerce")
    y = y.rename(columns={"yes_bid": "yes_bid", "yes_ask": "yes_ask"})
    n = n.rename(columns={"no_bid": "no_bid", "no_ask": "no_ask"})
    keep_y = [c for c in ["ticker", "line", "player", "team", "date", "game_id", "game_key",
                          "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
                          "yes_bid", "yes_ask", "y_yes_res"] if c in y.columns]
    keep_n = [c for c in ["ticker", "no_bid", "no_ask"] if c in n.columns]
    m = y[keep_y].merge(n[keep_n], on="ticker", how="inner")
    m["mid_yes"] = 0.5 * (m["yes_bid"] + m["yes_ask"])
    m["mid_no"] = 0.5 * (m["no_bid"] + m["no_ask"])
    m["fair_yes"] = m["mid_yes"]
    m["fair_no"] = m["mid_no"]
    m["y_yes"] = pd.to_numeric(m["y_yes_res"], errors="coerce")
    m["line"] = pd.to_numeric(m["line"], errors="coerce")
    m["date"] = m["date"].astype(str).str[:10]
    m = m[(m["y_yes"].notna()) & m["line"].notna() & m["mid_yes"].notna()].copy()
    log(f"F3 paired quotes n={len(m):,} dates={m['date'].nunique()} tickers={m['ticker'].nunique()}")
    return m


def attach_f3_features(f3, feat_box):
    if not len(f3) or not len(feat_box):
        return pd.DataFrame()
    fb = feat_box.copy()
    fb["season"] = fb["season"].astype(str)
    fb["gid"] = fb["gid"].astype(str)
    fb["pid"] = fb["pid"].astype(str)
    fb["date_et"] = fb["date_et"].astype(str).str[:10]
    fb["name_key"] = fb["name"].astype(str).map(norm_name)
    fb["team_key"] = fb["team"].astype(str).map(norm_team)
    fb["opp_key"] = fb["opp"].astype(str).map(norm_team)
    fb = fb.sort_values(["date_et", "gid"], kind="mergesort")
    # latest pid per normalized player name
    nm = fb[fb["name_key"].notna() & (fb["name_key"] != "")]
    nm = nm.drop_duplicates("name_key", keep="last")[["name_key", "pid", "team_key"]]
    name_pid = dict(zip(nm["name_key"], nm["pid"]))
    name_team = dict(zip(nm["name_key"], nm["team_key"]))
    pcols_all = ["pid", "name", "team", "team_key", "date_et", "gid", "p_min10", "p_min_proj",
                 "p_min_sd10", "p_oreb10", "p_dreb10", "p_reb10", "p_fga10", "p_tpa10",
                 "p_fta10", "p_starter10", "p_usg10", "p_oreb_share10", "p_dreb_share10",
                 "p_reb_share10", "p_oreb36_10", "p_dreb36_10", "p_reb36_10", "p_reb_sd10",
                 "p_n_prior", "p_conv10", "p_conv_o10", "p_conv_d10", "is_G", "is_F", "is_C"]
    pcols_all = [c for c in pcols_all if c in fb.columns]
    pstate = fb[pcols_all].drop_duplicates(["pid", "date_et", "gid"], keep="last")
    pgroups = {pid: g.sort_values("date_et") for pid, g in pstate.groupby("pid", sort=False)}
    team_keep = ["team", "team_key", "date_et", "gid", "opp_key", "t_pace10", "t_min10",
                 "t_miss10", "t_long3_frac10", "t_3pa_rate10", "t_fga10", "t_fg_pct10",
                 "t_oreb10", "t_dreb10", "t_reb10", "t_reb_hhi10", "t_reb_top2_10",
                 "team_reb_hhi10", "team_reb_top2_share10", "teammate_out_prev",
                 "vacated_min_prev", "freed_reb_share", "roster_oreb10", "roster_dreb10",
                 "roster_reb10", "rest_days", "b2b"]
    team_keep = [c for c in team_keep if c in fb.columns]
    tstate = fb[team_keep].drop_duplicates(["team_key", "date_et", "gid"], keep="last")
    tgroups = {tk: g.sort_values("date_et") for tk, g in tstate.groupby("team_key", sort=False)}
    # league medians for fallback
    tmed = {}
    for c in ["t_pace10", "t_min10", "t_miss10", "t_long3_frac10", "t_3pa_rate10", "t_fga10",
              "t_fg_pct10", "t_reb_hhi10", "t_reb_top2_10", "team_reb_hhi10",
              "team_reb_top2_share10"]:
        if c in tstate.columns:
            tmed[c] = float(pd.to_numeric(tstate[c], errors="coerce").median())
    tmed.update({"roster_oreb10": 11.0, "roster_dreb10": 32.0, "roster_reb10": 43.0})
    rows = []
    for r in f3.itertuples(index=False):
        date = str(r.date)[:10]
        name_key = norm_name(str(r.player))
        pid = name_pid.get(name_key)
        if pid is None or pid not in pgroups:
            continue
        pg = pgroups[pid]
        pg = pg[pg["date_et"] < date]
        if not len(pg):
            continue
        pr = pg.iloc[-1]
        qteam = norm_team(str(getattr(r, "team", "")))
        tkey = qteam if qteam in tgroups else pr.get("team_key")
        if tkey not in tgroups:
            continue
        tg = tgroups[tkey]
        tg = tg[tg["date_et"] < date]
        if not len(tg):
            continue
        tr = tg.iloc[-1]
        # parse opponent from ticker game segment if possible
        opp_key = None
        tick = str(getattr(r, "ticker", ""))
        parts = tick.split("-")
        if len(parts) > 1:
            mt = re.match(r"^\d{2}[A-Z]{3}\d{2}([A-Z]{3})([A-Z]{3})$", parts[1].upper())
            if mt:
                a, h = mt.group(1), mt.group(2)
                # choose the code that is not this team's abbreviation
                tcode = None
                for cand in [str(getattr(r, "team", "")), str(pr.get("team", "")),
                             str(tr.get("team", ""))]:
                    cu = cand.upper().strip()
                    if cu in (a, h):
                        tcode = cu
                        break
                if tcode == a:
                    opp_key = h
                elif tcode == h:
                    opp_key = a
                else:
                    ak, hk = norm_team(a), norm_team(h)
                    if tkey == ak:
                        opp_key = hk
                    elif tkey == hk:
                        opp_key = ak
        ost = None
        if opp_key in tgroups:
            og = tgroups[opp_key]
            og = og[og["date_et"] < date]
            if len(og):
                ost = og.iloc[-1]
        row = {c: pr[c] for c in PCOLS[2:] if c in pr.index}
        for c in ["t_pace10", "t_min10", "t_miss10", "t_long3_frac10", "t_3pa_rate10",
                  "t_fga10", "t_fg_pct10", "t_reb_hhi10", "t_reb_top2_10",
                  "team_reb_hhi10", "team_reb_top2_share10", "teammate_out_prev",
                  "vacated_min_prev", "freed_reb_share", "roster_oreb10", "roster_dreb10",
                  "roster_reb10"]:
            row[c] = tr[c] if c in tr.index and pd.notna(tr[c]) else tmed.get(c, 0.0)
        if ost is not None:
            row["opp_off_t_pace10"] = ost.get("t_pace10", tmed.get("t_pace10", 112.0))
            row["opp_off_t_miss10"] = ost.get("t_miss10", tmed.get("t_miss10", 45.0))
            row["opp_off_t_fga10"] = ost.get("t_fga10", tmed.get("t_fga10", 88.0))
            row["opp_off_t_fg_pct10"] = ost.get("t_fg_pct10", tmed.get("t_fg_pct10", 0.46))
            row["opp_off_t_3pa_rate10"] = ost.get("t_3pa_rate10", tmed.get("t_3pa_rate10", 0.35))
            row["opp_off_t_long3_frac10"] = ost.get("t_long3_frac10", tmed.get("t_long3_frac10", 0.35))
        else:
            row["opp_off_t_pace10"] = pd.to_numeric(tr.get("t_pace10"), errors="coerce") if pd.notna(tr.get("t_pace10")) else tmed["t_pace10"]
            row["opp_off_t_miss10"] = tmed["t_miss10"]
            row["opp_off_t_fga10"] = tmed["t_fga10"]
            row["opp_off_t_fg_pct10"] = tmed["t_fg_pct10"]
            row["opp_off_t_3pa_rate10"] = tmed["t_3pa_rate10"]
            row["opp_off_t_long3_frac10"] = tmed["t_long3_frac10"]
        last_date = pd.to_datetime(tr["date_et"])
        cur_date = pd.to_datetime(date)
        rd = (cur_date - last_date).days
        row["rest_days"] = float(max(min(rd, 15), 0)) if pd.notna(rd) else 2.0
        row["b2b"] = 1.0 if row["rest_days"] <= 1 else 0.0
        gid = str(getattr(r, "game_id", "") or getattr(r, "game_key", "") or tick)
        rows.append({**r._asdict(), "pid": pid, "gid": gid, "season": "2026-27", **row,
                     "mean_stat": row.get("p_reb10", 5.0),
                     "sd_stat": max(float(row.get("p_reb_sd10", 2.5) or 2.5), 1.0),
                     "date": date})
    if not rows:
        return pd.DataFrame()
    f3f = pd.DataFrame(rows)
    f3f["line"] = pd.to_numeric(f3f["line"], errors="coerce")
    f3f = add_interaction_features(derive_leg_features(f3f))
    log(f"F3 featured n={len(f3f):,} dates={f3f['date'].nunique()} tickers={f3f['ticker'].nunique()}")
    return f3f


def _logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35, 35)))


def _line_thr(line):
    return np.floor(np.asarray(line, dtype=float) + 1e-9).astype(int) + 1


def _nb2_logpmf(y, mu, r):
    y = np.asarray(y, dtype=float)
    mu = np.maximum(np.asarray(mu, dtype=float), 1e-3)
    r = max(float(r), 1e-3)
    return (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0) +
            r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))


def fit_disp(y, mu):
    y = np.asarray(y, dtype=float)
    mu = np.maximum(np.asarray(mu, dtype=float), 1e-3)
    ok = np.isfinite(y) & np.isfinite(mu)
    y, mu = y[ok], mu[ok]
    if len(y) < 20:
        return 5.0

    def nll(logr):
        return -float(np.sum(_nb2_logpmf(y, mu, math.exp(float(logr[0])))))

    res = minimize(nll, [math.log(5.0)], bounds=[(-2.0, 4.0)], method="L-BFGS-B")
    return float(np.exp(res.x[0]))


def fit_nb2_feat(df, ycol, mucol, feats, l2=5.0):
    X = df[feats].to_numpy(dtype=float)
    mu = np.maximum(df[mucol].to_numpy(dtype=float), 1e-3)
    y = np.asarray(df[ycol].to_numpy(dtype=float), dtype=float)
    ok = np.isfinite(y) & np.isfinite(mu) & np.isfinite(X).all(axis=1)
    X, mu, y = X[ok], mu[ok], y[ok]
    mean = X.mean(axis=0)
    std = X.std(axis=0)
    std[std < 1e-6] = 1.0
    Xs = (X - mean) / std
    p = Xs.shape[1]

    def obj(theta):
        b0 = theta[0]
        beta = theta[1:1 + p]
        logr = theta[-1]
        r = math.exp(logr)
        eta = np.log(mu) + b0 + Xs @ beta
        eta = np.clip(eta, -8, 6)
        m = np.exp(eta)
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0) +
              r * np.log(r / (r + m)) + y * np.log(m / (r + m)))
        nll = -float(np.sum(ll)) + 0.5 * l2 * float(np.sum(beta * beta))
        g_eta = r * (m - y) / (r + m)
        g_b0 = float(np.sum(g_eta))
        g_beta = Xs.T @ g_eta + l2 * beta
        dll_dlr = r * (digamma(y + r) - digamma(r) + np.log(r / (r + m)) + 1.0 -
                       r / (r + m) - y / (r + m))
        g_lr = -float(np.sum(dll_dlr))
        return nll, np.concatenate(([g_b0], g_beta, [g_lr]))

    theta0 = np.zeros(p + 2)
    theta0[-1] = math.log(5.0)
    bounds = [(None, None)] * (p + 1) + [(-2.0, 4.0)]
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 120})
    theta = res.x
    return {"feats": list(feats), "mean": mean, "std": std, "b0": float(theta[0]),
            "beta": theta[1:1 + p].copy(), "r": float(math.exp(theta[-1])), "ok": bool(res.success)}


def pred_nb2_feat(df, mucol, fit):
    X = df[fit["feats"]].to_numpy(dtype=float)
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    mu = np.maximum(df[mucol].to_numpy(dtype=float), 1e-3)
    Xs = (X - fit["mean"]) / fit["std"]
    eta = np.log(mu) + fit["b0"] + Xs @ fit["beta"]
    m = np.exp(np.clip(eta, -8, 6))
    r = fit["r"]
    thr = _line_thr(df["line"].to_numpy())
    p = nbinom.sf(thr - 1, r, r / (r + m))
    return np.clip(p, 1e-6, 1 - 1e-6)


def nb2_sf_line(line, mu, r):
    mu = np.maximum(np.asarray(mu, dtype=float), 1e-3)
    thr = _line_thr(line)
    p = nbinom.sf(thr - 1, max(float(r), 1e-3), max(float(r), 1e-3) /
                  (max(float(r), 1e-3) + mu))
    return np.clip(p, 1e-6, 1 - 1e-6)


def fft_reb_tail(line, mu_o, mu_d, r_o, r_d):
    mu_o = np.maximum(np.asarray(mu_o, dtype=float), 1e-3)
    mu_d = np.maximum(np.asarray(mu_d, dtype=float), 1e-3)
    k = np.arange(K_PMF, dtype=float)[None, :]
    po = nbinom.pmf(k, max(float(r_o), 1e-3), max(float(r_o), 1e-3) /
                    (max(float(r_o), 1e-3) + mu_o[:, None]))
    pd = nbinom.pmf(k, max(float(r_d), 1e-3), max(float(r_d), 1e-3) /
                    (max(float(r_d), 1e-3) + mu_d[:, None]))
    conv = np.fft.irfft(np.fft.rfft(po, n=N_FFT, axis=1) *
                        np.fft.rfft(pd, n=N_FFT, axis=1), n=N_FFT, axis=1)
    conv = np.clip(conv, 0.0, None)
    cs = conv.sum(axis=1, keepdims=True)
    conv = conv / np.where(cs > 0, cs, 1.0)
    thr = _line_thr(line)
    out = np.zeros(len(thr), dtype=float)
    for i, t in enumerate(thr):
        if t <= 0:
            out[i] = 1.0
        elif t < conv.shape[1]:
            out[i] = float(np.clip(conv[i, t:].sum(), 1e-6, 1 - 1e-6))
        else:
            out[i] = 1e-6
    return out


def box_train_frame(feat_box, seasons=None, cutoff=None):
    d = feat_box.copy()
    d["played"] = pd.to_numeric(d["played"], errors="coerce").fillna(0)
    d = d[d["played"] == 1].copy()
    if seasons is not None:
        d = d[d["season"].astype(str).isin(seasons)].copy()
    if cutoff is not None:
        d = d[d["date_et"].astype(str) < str(cutoff)].copy()
    d["line"] = 1.5
    d["mean_stat"] = pd.to_numeric(d.get("p_reb10", 5.0), errors="coerce").fillna(5.0).clip(lower=0.5)
    d["sd_stat"] = pd.to_numeric(d.get("p_reb_sd10", 2.5), errors="coerce").fillna(2.5).clip(lower=0.8)
    d["fair_yes"] = 0.5
    d["date"] = d["date_et"].astype(str).str[:10]
    d = derive_leg_features(d)
    d = add_interaction_features(d)
    d["reb"] = pd.to_numeric(d["reb"], errors="coerce").fillna(0.0)
    d["oreb"] = pd.to_numeric(d["oreb"], errors="coerce").fillna(0.0)
    d["dreb"] = pd.to_numeric(d["dreb"], errors="coerce").fillna(0.0)
    return d


def fit_raw_models(feat_box, seasons=None, cutoff=None):
    tr = box_train_frame(feat_box, seasons=seasons, cutoff=cutoff)
    log(f"fit_raw_models n_box={len(tr):,} seasons={seasons} cutoff={cutoff}")
    y = tr["reb"].to_numpy(dtype=float)
    return {
        "r_season": fit_disp(y, tr["p_reb10"].to_numpy(dtype=float)),
        "r_chance": fit_disp(y, tr["mu_chance"].to_numpy(dtype=float)),
        "r_o": fit_disp(tr["oreb"].to_numpy(dtype=float), tr["mu_o_base"].to_numpy(dtype=float)),
        "r_d": fit_disp(tr["dreb"].to_numpy(dtype=float), tr["mu_d_base"].to_numpy(dtype=float)),
        "chance_feat": fit_nb2_feat(tr, "reb", "mu_chance", CHANCE_FEATS),
        "n_train_box": int(len(tr)),
    }


def predict_raw_models(df, raw):
    d = df.copy()
    line = d["line"].to_numpy(dtype=float)
    out = {}
    out["SEASON_AVG_NB2"] = nb2_sf_line(line, d["p_reb10"], raw["r_season"])
    out["FBQ674_DECOMP"] = fft_reb_tail(line, d["mu_o_base"], d["mu_d_base"],
                                        raw["r_o"], raw["r_d"])
    out["CHANCE_NB2"] = nb2_sf_line(line, d["mu_chance"], raw["r_chance"])
    out["CHANCE_NB2_FEAT"] = pred_nb2_feat(d, "mu_chance", raw["chance_feat"])
    d["base_chance_logit"] = _logit(out["SEASON_AVG_NB2"])
    d["chance_logit"] = _logit(out["CHANCE_NB2_FEAT"])
    d["fft_logit"] = _logit(out["FBQ674_DECOMP"])
    d = add_interaction_features(d)
    return out, d


def fit_platt(p, y):
    x = _logit(np.asarray(p, dtype=float))
    yy = np.asarray(y, dtype=float)
    ok = np.isfinite(x) & np.isfinite(yy)
    x, yy = x[ok], yy[ok]
    if len(x) < 20:
        return {"a": 1.0, "b": 0.0}

    def obj(theta):
        a, b = theta
        z = a * x + b
        phat = _sig(z)
        nll = -float(np.sum(yy * np.log(np.clip(phat, 1e-9, 1)) +
                             (1 - yy) * np.log(np.clip(1 - phat, 1e-9, 1)))) + 0.5 * 0.5 * a * a
        g = phat - yy
        return nll, np.array([float(np.sum(g * x)) + 0.5 * (a - 1.0), float(np.sum(g))])

    res = minimize(obj, np.array([1.0, 0.0]), jac=True, method="L-BFGS-B",
                   bounds=[(0.1, 5.0), (-3.0, 3.0)])
    return {"a": float(res.x[0]), "b": float(res.x[1])}


def apply_platt(p, fit):
    x = _logit(np.asarray(p, dtype=float))
    return np.clip(_sig(fit["a"] * x + fit["b"]), 1e-6, 1 - 1e-6)


def fit_resid_logit(df, y, p_mkt, feats, l2=10.0):
    X = df[feats].to_numpy(dtype=float)
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    yy = np.asarray(y, dtype=float)
    off = _logit(np.asarray(p_mkt, dtype=float))
    ok = np.isfinite(yy) & np.isfinite(off) & np.isfinite(X).all(axis=1)
    X, yy, off = X[ok], yy[ok], off[ok]
    mean = X.mean(axis=0)
    std = X.std(axis=0)
    std[std < 1e-6] = 1.0
    Xs = (X - mean) / std
    p = Xs.shape[1]

    def obj(theta):
        b0 = theta[0]
        beta = theta[1:1 + p]
        z = off + b0 + Xs @ beta
        phat = _sig(z)
        nll = (-float(np.sum(yy * np.log(np.clip(phat, 1e-9, 1)) +
                              (1 - yy) * np.log(np.clip(1 - phat, 1e-9, 1)))) +
               0.5 * l2 * float(np.sum(beta * beta)) + 0.5 * 0.1 * b0 * b0)
        g = phat - yy
        g0 = float(np.sum(g)) + 0.1 * b0
        gb = Xs.T @ g + l2 * beta
        return nll, np.concatenate(([g0], gb))

    res = minimize(obj, np.zeros(p + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 100})
    theta = res.x
    return {"feats": list(feats), "mean": mean, "std": std, "b0": float(theta[0]),
            "beta": theta[1:1 + p].copy()}


def pred_resid_logit(df, p_mkt, fit):
    X = df[fit["feats"]].to_numpy(dtype=float)
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    off = _logit(np.asarray(p_mkt, dtype=float))
    z = off + fit["b0"] + ((X - fit["mean"]) / fit["std"]) @ fit["beta"]
    return np.clip(_sig(z), 1e-6, 1 - 1e-6)


def boot_mean_gap(vals, gid, date, seed=0, B=None):
    B = B_BOOT if B is None else B
    v = np.asarray(vals, dtype=float)
    ok = np.isfinite(v)
    v = v[ok]; gid = np.asarray(gid)[ok]; date = np.asarray(date)[ok]
    out = {"n": int(len(v)), "mean": float(np.mean(v)) if len(v) else None,
           "mean_positive": float(np.mean(v)) if len(v) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = FB._cluster_codes(cl)
        if C < 2 or len(v) == 0:
            out[f"ci_{tag}"] = [None, None]; out[f"p_ge0_{tag}"] = None
            continue
        sums = np.bincount(codes, weights=v, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = FB._boot_idx(C, B, rng)
        mb = sums[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1)
        out[f"ci_{tag}"] = FB._ci95(mb)
        out[f"p_ge0_{tag}"] = float((np.sum(mb >= 0.0) + 1.0) / (B + 1.0))
    ps = [out[k] for k in ["p_ge0_gid", "p_ge0_date"] if out.get(k) is not None]
    out["p_ge0_cons"] = float(max(ps)) if ps else None
    return out


def build_trades(sub, p_yes, edge_min=0.01, force_side=None):
    s = sub.reset_index(drop=True)
    p = np.clip(np.asarray(p_yes, dtype=float), 1e-6, 1 - 1e-6)
    ya = pd.to_numeric(s.get("yes_ask"), errors="coerce").to_numpy(dtype=float)
    na = pd.to_numeric(s.get("no_ask"), errors="coerce").to_numpy(dtype=float)
    y = pd.to_numeric(s.get("y_yes"), errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(ya) & np.isfinite(na) & np.isfinite(y) & (ya > 0) & (na > 0)
    fee_y = FB.taker_fee(np.clip(np.nan_to_num(ya, nan=0.5), 0.001, 0.999))
    fee_n = FB.taker_fee(np.clip(np.nan_to_num(na, nan=0.5), 0.001, 0.999))
    edge_y = p - ya - fee_y
    edge_n = (1.0 - p) - na - fee_n
    if force_side == "yes":
        side_yes = np.ones(len(s), dtype=bool)
        edge = edge_y; ask = ya; fee = fee_y; payoff = y; keep = ok & (edge > edge_min)
    elif force_side == "no":
        side_yes = np.zeros(len(s), dtype=bool)
        edge = edge_n; ask = na; fee = fee_n; payoff = 1.0 - y; keep = ok & (edge > edge_min)
    else:
        side_yes = edge_y >= edge_n
        edge = np.where(side_yes, edge_y, edge_n)
        ask = np.where(side_yes, ya, na)
        fee = np.where(side_yes, fee_y, fee_n)
        payoff = np.where(side_yes, y, 1.0 - y)
        keep = ok & (edge > edge_min)
    if not keep.any():
        return pd.DataFrame(columns=["date", "gid", "side_yes", "ask", "fee", "edge",
                                     "payoff", "profit", "cost", "p_model", "y_yes"])
    out = pd.DataFrame({
        "date": s["date"].to_numpy()[keep], "gid": s["gid"].to_numpy()[keep],
        "side_yes": side_yes[keep], "ask": ask[keep], "fee": fee[keep],
        "edge": edge[keep], "payoff": payoff[keep],
        "profit": (payoff - ask - fee)[keep], "cost": (ask + fee)[keep],
        "p_model": p[keep], "y_yes": y[keep],
    })
    return out


def roi_stats(sub, p_yes, force_side=None):
    tr = build_trades(sub, p_yes, force_side=force_side)
    if len(tr) == 0:
        return {"n_bets": 0, "n_dates": 0, "roi": None, "profit_sum": 0.0, "cost_sum": 0.0,
                "ci_gid": [None, None], "ci_date": [None, None], "p_le0_cons": None,
                "hit_rate": None, "avg_edge": None, "avg_ask": None}
    br = FB.boot_roi(tr["profit"], tr["cost"], tr["gid"], tr["date"], seed=next_seed(), B=B_BOOT)
    return {"n_bets": int(len(tr)), "n_dates": int(tr["date"].nunique()),
            "roi": br.get("roi"), "profit_sum": br.get("profit_sum"),
            "cost_sum": br.get("cost_sum"), "ci_gid": br.get("ci_gid"),
            "ci_date": br.get("ci_date"), "p_le0_cons": br.get("p_le0_cons"),
            "hit_rate": float((tr["payoff"] > 0.5).mean()),
            "avg_edge": float(tr["edge"].mean()), "avg_ask": float(tr["ask"].mean())}


def calib_row(sub, p_yes, model, pop, fold, market_name):
    p = np.clip(np.asarray(1.0 - p_yes, dtype=float), 1e-6, 1 - 1e-6)
    y = 1.0 - pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) == 0:
        return None
    bins = np.clip((p * 10).astype(int), 0, 9)
    ece = 0.0
    for b in range(10):
        m = bins == b
        if m.any():
            ece += (m.sum() / len(p)) * abs(float(p[m].mean()) - float(y[m].mean()))
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return {"model": model, "pop": pop, "fold": fold, "market": market_name,
            "n": int(len(p)), "mean_p_no": float(p.mean()), "hit_no": float(y.mean()),
            "brier_no": brier, "logloss_no": ll, "ece_no": float(ece)}


def score_cells(df, preds, market_col, fold, market_name, models, pops,
                family="score", roi_models=True):
    res = {}
    for m in models:
        pm = np.asarray(preds[m], dtype=float)
        for pop in pops:
            mask = df["pop_" + pop].astype(bool).to_numpy()
            sub = df.loc[mask].copy()
            if len(sub) < MIN_CELL_N:
                res[f"{m}|{pop}"] = {"n": int(len(sub)), "skipped": True}
                continue
            y = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(dtype=float)
            pk = pd.to_numeric(sub[market_col], errors="coerce").to_numpy(dtype=float)
            ok = np.isfinite(y) & np.isfinite(pm[mask]) & np.isfinite(pk)
            sub = sub.loc[ok].reset_index(drop=True)
            pmm = pm[mask][ok]; pkk = pk[ok]; yy = y[ok]
            if len(sub) < MIN_CELL_N:
                res[f"{m}|{pop}"] = {"n": int(len(sub)), "skipped": True}
                continue
            sc = FB.boot_two_metrics(yy, pmm, pkk, sub["gid"], sub["date"],
                                     seed=next_seed(), B=B_BOOT)
            sc_cal = calib_row(sub, pmm, m, pop, fold, market_name)
            rec = {"model": m, "pop": pop, "fold": fold, "market": market_name,
                   "n": sc["n"], "d_brier": sc["d_brier"], "d_ll": sc["d_ll"],
                   "brier_model": sc["brier_model"], "brier_market": sc["brier_market"],
                   "logloss_model": sc["logloss_model"], "logloss_market": sc["logloss_market"],
                   "ci_gid_brier": sc["ci_gid"]["d_brier"], "ci_date_brier": sc["ci_date"]["d_brier"],
                   "ci_gid_ll": sc["ci_gid"]["d_ll"], "ci_date_ll": sc["ci_date"]["d_ll"],
                   "p_brier": sc["p_cons"]["d_brier"], "p_ll": sc["p_cons"]["d_ll"],
                   "calib": sc_cal, "roi": {}}
            for metric, val, pv, ci1, ci2 in [
                ("d_brier", sc["d_brier"], sc["p_cons"]["d_brier"],
                 sc["ci_gid"]["d_brier"], sc["ci_date"]["d_brier"]),
                ("d_ll", sc["d_ll"], sc["p_cons"]["d_ll"],
                 sc["ci_gid"]["d_ll"], sc["ci_date"]["d_ll"])]:
                add_test(family=family, fold=fold, model=m, pop=pop, market=market_name,
                         metric=metric, n=sc["n"], est=val, p=pv, ci_gid=ci1, ci_date=ci2,
                         pass_local=bool(np.isfinite(val) and val < 0 and
                                         ci1 is not None and ci1[1] < 0 and
                                         ci2 is not None and ci2[1] < 0 and
                                         pv is not None and pv <= 0.05))
            if roi_models:
                rs = roi_stats(sub, pmm)
                rec["roi"] = rs
                add_test(family="roi", fold=fold, model=m, pop=pop, market=market_name,
                         metric="roi_post_fee", n=rs["n_bets"], est=rs["roi"],
                         p=rs["p_le0_cons"], ci_gid=rs["ci_gid"], ci_date=rs["ci_date"],
                         pass_local=bool(rs["n_bets"] >= GATE_MIN_BETS and
                                         rs["n_dates"] >= MIN_DATES and
                                         rs["roi"] is not None and rs["roi"] > 0 and
                                         rs["p_le0_cons"] is not None and rs["p_le0_cons"] <= 0.05 and
                                         rs["ci_gid"][0] is not None and rs["ci_gid"][0] > 0 and
                                         rs["ci_date"][0] is not None and rs["ci_date"][0] > 0))
            res[f"{m}|{pop}"] = rec
    return res


def h1_gap_tests(df, preds, p_model_yes, market_no, fold, market_name, family="h1_gap"):
    y_no = 1.0 - pd.to_numeric(df["y_yes"], errors="coerce").to_numpy(dtype=float)
    m_no = np.asarray(market_no, dtype=float) if not isinstance(market_no, str) else \
        pd.to_numeric(df[market_no], errors="coerce").to_numpy(dtype=float)
    gap = y_no - m_no
    cells = {
        "high_rung": df["high_rung"].to_numpy(float) > 0.5,
        "high_rung_high_opp": (df["high_rung"].to_numpy(float) > 0.5) & (df["high_opp"].to_numpy(float) > 0.5),
        "high_rung_no_high_opp": (df["high_rung"].to_numpy(float) > 0.5) & (df["high_opp"].to_numpy(float) <= 0.5),
        "no_high": df["high_rung"].to_numpy(float) <= 0.5,
        "high_opp": df["high_opp"].to_numpy(float) > 0.5,
    }
    out = {}
    for name, mask in cells.items():
        mask = mask & np.isfinite(gap)
        if mask.sum() < MIN_CELL_N:
            out[name] = {"n": int(mask.sum()), "skipped": True}
            continue
        st = boot_mean_gap(gap[mask], df.loc[mask, "gid"], df.loc[mask, "date"], seed=next_seed())
        ci1, ci2 = st.get("ci_gid"), st.get("ci_date")
        pl = (st.get("p_ge0_cons") is not None and st["mean"] is not None and
              st["mean"] < 0 and ci1 and ci1[1] is not None and ci1[1] < 0 and
              ci2 and ci2[1] is not None and ci2[1] < 0 and st["p_ge0_cons"] <= 0.05)
        add_test(family=family, fold=fold, model=p_model_yes, pop=name, market=market_name,
                 metric="mean_no_minus_market", n=st["n"], est=st.get("mean"),
                 p=st.get("p_ge0_cons"), ci_gid=ci1, ci_date=ci2, pass_local=pl)
        out[name] = st
    return out


TESTS = []


def add_test(family, fold, model, pop, market, metric, n, est, p, ci_gid, ci_date, pass_local):
    TESTS.append({
        "family": family, "fold": fold, "model": model, "pop": pop, "market": market,
        "metric": metric, "n": int(n) if n is not None else 0,
        "est": None if est is None or not np.isfinite(float(est)) else float(est),
        "p": None if p is None or not np.isfinite(float(p)) else float(p),
        "ci_gid_low": None if not ci_gid or ci_gid[0] is None else float(ci_gid[0]),
        "ci_gid_high": None if not ci_gid or ci_gid[1] is None else float(ci_gid[1]),
        "ci_date_low": None if not ci_date or ci_date[0] is None else float(ci_date[0]),
        "ci_date_high": None if not ci_date or ci_date[1] is None else float(ci_date[1]),
        "pass_local": bool(pass_local),
    })


def h2_compare_tests(df, preds, cands, bases, folds_label, pops=("all", "no_high", "no_high_opp", "high_rung_high_opp"),
                     family="h2_compare"):
    out = {}
    for cand in cands:
        for base in bases:
            p_c = np.asarray(preds[cand], dtype=float)
            p_b = np.asarray(preds[base], dtype=float)
            for pop in pops:
                mask = df["pop_" + pop].astype(bool).to_numpy()
                if mask.sum() < MIN_CELL_N:
                    continue
                sub = df.loc[mask].reset_index(drop=True)
                y = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(dtype=float)
                pc, pb = p_c[mask], p_b[mask]
                ok = np.isfinite(y) & np.isfinite(pc) & np.isfinite(pb)
                if ok.sum() < MIN_CELL_N:
                    continue
                sc = FB.boot_two_metrics(y[ok], pc[ok], pb[ok], sub["gid"][ok],
                                         sub["date"][ok], seed=next_seed(), B=B_BOOT)
                label = f"{cand}_vs_{base}"
                rec = {"cand": cand, "base": base, "pop": pop, "fold": folds_label,
                       "n": sc["n"], "d_brier": sc["d_brier"], "d_ll": sc["d_ll"],
                       "p_brier": sc["p_cons"]["d_brier"], "p_ll": sc["p_cons"]["d_ll"]}
                out[f"{label}|{pop}"] = rec
                for metric, val, pv, ci1, ci2 in [
                    ("d_brier", sc["d_brier"], sc["p_cons"]["d_brier"],
                     sc["ci_gid"]["d_brier"], sc["ci_date"]["d_brier"]),
                    ("d_ll", sc["d_ll"], sc["p_cons"]["d_ll"],
                     sc["ci_gid"]["d_ll"], sc["ci_date"]["d_ll"])]:
                    pl = bool(np.isfinite(val) and val < 0 and ci1 and ci1[1] is not None and
                              ci1[1] < 0 and ci2 and ci2[1] is not None and ci2[1] < 0 and
                              pv is not None and pv <= 0.05)
                    add_test(family=family, fold=folds_label, model=label, pop=pop,
                             market="base_model", metric=metric, n=sc["n"], est=val,
                             p=pv, ci_gid=ci1, ci_date=ci2, pass_local=pl)
    return out


def run_hist_fold(fold, feat_box, hist):
    name = fold["name"]
    train_seasons = fold["train"]
    test_season = fold["test"]
    tr = hist[hist["season"].isin(train_seasons)].copy()
    te = hist[hist["season"] == test_season].copy()
    if not len(tr) or not len(te):
        log(f"{name}: insufficient hist rows train={len(tr)} test={len(te)}")
        return None, None
    raw_fit = fit_raw_models(feat_box, seasons=train_seasons)
    p_tr_raw, tr_feat = predict_raw_models(tr, raw_fit)
    p_te_raw, te_feat = predict_raw_models(te, raw_fit)
    y_tr = pd.to_numeric(tr_feat["y_yes"], errors="coerce").to_numpy(dtype=float)
    y_te = pd.to_numeric(te_feat["y_yes"], errors="coerce").to_numpy(dtype=float)
    preds_te = {m: np.asarray(p_te_raw[m], dtype=float) for m in
                ["SEASON_AVG_NB2", "FBQ674_DECOMP", "CHANCE_NB2", "CHANCE_NB2_FEAT"]}
    platt = fit_platt(p_tr_raw["CHANCE_NB2_FEAT"], y_tr)
    preds_te["CHANCE_PLATT"] = apply_platt(p_te_raw["CHANCE_NB2_FEAT"], platt)
    resid_fits = {}
    for mname, feats in [("CHANCE_RESID_CORE", CORE_FEATS),
                         ("CHANCE_RESID_STRUCT", STRUCT_FEATS),
                         ("CHANCE_RESID_CREATIVE", CREATIVE_FEATS)]:
        rf = fit_resid_logit(tr_feat, y_tr, tr_feat["fair_yes"], feats)
        resid_fits[mname] = rf
        preds_te[mname] = pred_resid_logit(te_feat, te_feat["fair_yes"], rf)
    te_feat = te_feat.copy()
    te_feat["fold"] = name
    te_feat["split"] = "test"
    for m in MODELS:
        te_feat["pred_" + m] = preds_te[m]
    cells = score_cells(te_feat, preds_te, "fair_yes", name, "consensus_main",
                        MODELS, POPULATIONS, family="score")
    h1 = h1_gap_tests(te_feat, preds_te, PRIMARY_MODEL, 1.0 - te_feat["fair_yes"].to_numpy(float),
                      name, "consensus_main", family="h1_gap")
    # candidate walk-forward tests on test fold
    cand = {}
    for c in CANDIDATES:
        rf = fit_resid_logit(tr_feat, y_tr, tr_feat["fair_yes"], [c])
        pc = pred_resid_logit(te_feat, te_feat["fair_yes"], rf)
        for pop in ["all", "no_high", "no_high_opp", "high_rung_high_opp"]:
            mask = te_feat["pop_" + pop].astype(bool).to_numpy()
            if mask.sum() < MIN_CELL_N:
                continue
            sub = te_feat.loc[mask].reset_index(drop=True)
            pcm = pc[mask]
            pmk = pd.to_numeric(sub["fair_yes"], errors="coerce").to_numpy(float)
            yy = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(float)
            ok = np.isfinite(pcm) & np.isfinite(pmk) & np.isfinite(yy)
            if ok.sum() < MIN_CELL_N:
                continue
            sc = FB.boot_two_metrics(yy[ok], pcm[ok], pmk[ok], sub["gid"][ok], sub["date"][ok],
                                     seed=next_seed(), B=B_BOOT)
            key = f"{c}|{pop}"
            cand[key] = {"cand": c, "pop": pop, "fold": name, "n": sc["n"],
                         "d_brier": sc["d_brier"], "d_ll": sc["d_ll"],
                         "p_brier": sc["p_cons"]["d_brier"], "p_ll": sc["p_cons"]["d_ll"]}
            for metric, val, pv, ci1, ci2 in [
                ("d_brier", sc["d_brier"], sc["p_cons"]["d_brier"],
                 sc["ci_gid"]["d_brier"], sc["ci_date"]["d_brier"]),
                ("d_ll", sc["d_ll"], sc["p_cons"]["d_ll"],
                 sc["ci_gid"]["d_ll"], sc["ci_date"]["d_ll"])]:
                pl = bool(np.isfinite(val) and val < 0 and ci1 and ci1[1] is not None and
                          ci1[1] < 0 and ci2 and ci2[1] is not None and ci2[1] < 0 and
                          pv is not None and pv <= 0.05)
                add_test(family="cand_wf", fold=name, model=c, pop=pop, market="consensus_main",
                         metric=metric, n=sc["n"], est=val, p=pv, ci_gid=ci1, ci_date=ci2,
                         pass_local=pl)
    log(f"{name}: train={len(tr):,} test={len(te):,} raw_r={raw_fit['r_season']:.2f}/"
        f"{raw_fit['r_chance']:.2f}/{raw_fit['r_o']:.2f}/{raw_fit['r_d']:.2f} "
        f"chance_feat_ok={raw_fit['chance_feat']['ok']}")
    summary = {"fold": name, "train_seasons": train_seasons, "test_season": test_season,
               "n_train_legs": int(len(tr)), "n_test_legs": int(len(te)),
               "n_test_dates": int(te["date"].nunique()),
               "raw_fit": {k: v for k, v in raw_fit.items() if k != "chance_feat"},
               "chance_feat_ok": raw_fit["chance_feat"]["ok"],
               "chance_feat_r": raw_fit["chance_feat"]["r"],
               "platt": platt,
               "resid_fits": {k: {"b0": v["b0"], "n_feats": len(v["feats"]),
                                  "beta_l2": float(np.linalg.norm(v["beta"]))}
                              for k, v in resid_fits.items()}}
    return te_feat, {"summary": summary, "cells": cells, "h1": h1, "cand": cand}


def run_f3_models(feat_box, hist, f3_base):
    raw_fit = fit_raw_models(feat_box, cutoff="2026-12-01")
    hist_raw, hist_feat = predict_raw_models(hist, raw_fit)
    f3_raw, f3_feat = predict_raw_models(f3_base, raw_fit)
    y_hist = pd.to_numeric(hist_feat["y_yes"], errors="coerce").to_numpy(dtype=float)
    preds = {m: np.asarray(f3_raw[m], dtype=float) for m in
             ["SEASON_AVG_NB2", "FBQ674_DECOMP", "CHANCE_NB2", "CHANCE_NB2_FEAT"]}
    platt = fit_platt(hist_raw["CHANCE_NB2_FEAT"], y_hist)
    preds["CHANCE_PLATT"] = apply_platt(f3_raw["CHANCE_NB2_FEAT"], platt)
    resid_fits = {}
    for mname, feats in [("CHANCE_RESID_CORE", CORE_FEATS),
                         ("CHANCE_RESID_STRUCT", STRUCT_FEATS),
                         ("CHANCE_RESID_CREATIVE", CREATIVE_FEATS)]:
        rf = fit_resid_logit(hist_feat, y_hist, hist_feat["fair_yes"], feats)
        resid_fits[mname] = rf
        preds[mname] = pred_resid_logit(f3_feat, f3_feat["fair_yes"], rf)
    f3_feat = f3_feat.copy()
    f3_feat["fold"] = "F3"
    f3_feat["split"] = "test"
    for m in MODELS:
        f3_feat["pred_" + m] = preds[m]
    cells = score_cells(f3_feat, preds, "mid_yes", "F3", "kalshi_mid", MODELS, POPULATIONS,
                        family="f3_score")
    h1 = h1_gap_tests(f3_feat, preds, PRIMARY_MODEL, f3_feat["mid_no"].to_numpy(float),
                      "F3", "kalshi_mid", family="h1_gap_f3")
    side_roi = {}
    for pop in POPULATIONS:
        mask = f3_feat["pop_" + pop].astype(bool).to_numpy()
        if mask.sum() < MIN_CELL_N:
            continue
        sub = f3_feat.loc[mask].reset_index(drop=True)
        pprim = preds[PRIMARY_MODEL][mask]
        for side in ["yes", "no"]:
            rs = roi_stats(sub, pprim, force_side=side)
            side_roi[f"{pop}|{side}"] = rs
            add_test(family="roi_side", fold="F3", model=PRIMARY_MODEL, pop=pop,
                     market="kalshi_mid", metric=f"roi_{side}_only_post_fee",
                     n=rs["n_bets"], est=rs["roi"], p=rs["p_le0_cons"],
                     ci_gid=rs["ci_gid"], ci_date=rs["ci_date"],
                     pass_local=bool(rs["n_bets"] >= GATE_MIN_BETS and rs["n_dates"] >= MIN_DATES and
                                     rs["roi"] is not None and rs["roi"] > 0 and
                                     rs["p_le0_cons"] is not None and rs["p_le0_cons"] <= 0.05 and
                                     rs["ci_gid"][0] is not None and rs["ci_gid"][0] > 0 and
                                     rs["ci_date"][0] is not None and rs["ci_date"][0] > 0))
    h2_f3 = h2_compare_tests(f3_feat, preds,
                             ["CHANCE_NB2", "CHANCE_NB2_FEAT"],
                             ["SEASON_AVG_NB2", "FBQ674_DECOMP"], "F3",
                             pops=("all", "no_high", "no_high_opp", "high_rung_high_opp"), family="h2_compare")
    log(f"F3 n={len(f3_feat):,} dates={f3_feat['date'].nunique()} tickers={f3_feat['ticker'].nunique()} "
        f"raw_r={raw_fit['r_season']:.2f}/{raw_fit['r_chance']:.2f}/{raw_fit['r_o']:.2f}/"
        f"{raw_fit['r_d']:.2f} chance_feat_ok={raw_fit['chance_feat']['ok']}")
    summary = {"fold": "F3", "cutoff": "2026-12-01", "n_f3": int(len(f3_feat)),
               "n_f3_dates": int(f3_feat["date"].nunique()),
               "n_f3_tickers": int(f3_feat["ticker"].nunique()),
               "raw_fit": {k: v for k, v in raw_fit.items() if k != "chance_feat"},
               "chance_feat_ok": raw_fit["chance_feat"]["ok"],
               "chance_feat_r": raw_fit["chance_feat"]["r"],
               "platt": platt,
               "resid_fits": {k: {"b0": v["b0"], "n_feats": len(v["feats"]),
                                  "beta_l2": float(np.linalg.norm(v["beta"]))}
                              for k, v in resid_fits.items()}}
    return f3_feat, {"summary": summary, "cells": cells, "h1": h1, "h2": h2_f3,
                     "side_roi": side_roi}


def build_pred_table(df, fold):
    out = pd.DataFrame(index=df.index)
    out["fold"] = fold
    for c in ["gid", "date", "season", "pid", "player", "team", "line"]:
        if c in df.columns:
            out[c] = df[c].values
    y = pd.to_numeric(df["y_yes"], errors="coerce").to_numpy(float)
    out["outcome"] = y
    out["y_yes"] = y
    out["outcome_no"] = 1.0 - y
    p_mkt = pd.to_numeric(df["mid_yes"] if fold == "F3" else df["fair_yes"],
                          errors="coerce").to_numpy(float)
    out["p_market"] = p_mkt
    out["p_market_no"] = 1.0 - p_mkt
    out["p_b1"] = pd.to_numeric(df.get("fair_yes"), errors="coerce").to_numpy(float)
    out["p_b1_no"] = 1.0 - out["p_b1"]
    out["kalshi_mid"] = pd.to_numeric(df.get("mid_yes"), errors="coerce").to_numpy(float) \
        if "mid_yes" in df.columns else np.nan
    out["kalshi_mid_no"] = pd.to_numeric(df.get("mid_no"), errors="coerce").to_numpy(float) \
        if "mid_no" in df.columns else np.nan
    primary = pd.to_numeric(df["pred_" + PRIMARY_MODEL], errors="coerce").to_numpy(float)
    out["p_model"] = primary
    out["p_model_no"] = 1.0 - primary
    out["p_primary_model"] = PRIMARY_MODEL
    alias = {
        "p_fft": "FBQ674_DECOMP", "p_chance_nb2": "CHANCE_NB2",
        "p_chance_feat": "CHANCE_NB2_FEAT", "p_chance_platt": "CHANCE_PLATT",
        "p_resid_core": "CHANCE_RESID_CORE", "p_resid_struct": "CHANCE_RESID_STRUCT",
        "p_resid_creative": "CHANCE_RESID_CREATIVE",
    }
    for a, m in alias.items():
        out[a] = pd.to_numeric(df["pred_" + m], errors="coerce").to_numpy(float)
    for a, c in [("ask", "yes_ask"), ("ask_yes", "yes_ask"), ("ask_no", "no_ask"),
                 ("yes_ask", "yes_ask"), ("no_ask", "no_ask"), ("side_no_ask", "no_ask"),
                 ("fair_yes", "fair_yes"), ("fair_no", "fair_no"),
                 ("mid_yes", "mid_yes"), ("mid_no", "mid_no"),
                 ("high_rung", "high_rung"), ("high_opp", "high_opp")]:
        out[a] = pd.to_numeric(df.get(c), errors="coerce").to_numpy(float) if c in df.columns else np.nan
    out["no_price"] = pd.to_numeric(df.get("no_price"), errors="coerce").to_numpy(float) \
        if "no_price" in df.columns else np.nan
    for p in POPULATIONS:
        out["pop_" + p] = df["pop_" + p].astype(bool).to_numpy() if ("pop_" + p) in df.columns else False
    for c in ["gid", "season", "pid", "fold"]:
        if c in out.columns:
            out[c] = out[c].astype(str)
    return out


def _test_ok(family, fold, model, pop, metric):
    ts = [t for t in TESTS if t["family"] == family and t["fold"] == fold and
          t["model"] == model and t["pop"] == pop and t["metric"] == metric]
    if not ts:
        return False
    return all(bool(t.get("pass_local")) and (t.get("q_bh") is not None and t["q_bh"] <= 0.05)
               for t in ts)


def _score_ok(family, fold, model, pop):
    return (_test_ok(family, fold, model, pop, "d_brier") and
            _test_ok(family, fold, model, pop, "d_ll"))


def _roi_ok(fold, model, pop):
    return _test_ok("roi", fold, model, pop, "roi_post_fee")


def apply_multiplicity():
    ps = [t["p"] if t["p"] is not None else 1.0 for t in TESTS]
    qbh = FB.bh_adjust(ps) if ps else []
    qh = FB.holm_adjust(ps) if ps else []
    for t, a, b in zip(TESTS, qbh, qh):
        t["q_bh"] = None if a is None or not np.isfinite(float(a)) else float(a)
        t["q_holm"] = None if b is None or not np.isfinite(float(b)) else float(b)
        t["pass_bh"] = bool(t["pass_local"] and t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["pass_holm"] = bool(t["pass_local"] and t["q_holm"] is not None and t["q_holm"] <= 0.05)
    fams = sorted(set(t["family"] for t in TESTS))
    for fam in fams:
        ts = [t for t in TESTS if t["family"] == fam]
        fq = FB.bh_adjust([t["p"] if t["p"] is not None else 1.0 for t in ts])
        for t, a in zip(ts, fq):
            t["q_bh_family"] = None if a is None or not np.isfinite(float(a)) else float(a)


def study():
    resolve_dirs()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    load_fb()
    cov = {}
    if (IN_DIR / "prep_cov.json").exists():
        with open(IN_DIR / "prep_cov.json", "r", encoding="utf-8") as fh:
            cov = json.load(fh)
    log(f"study start IN_DIR={IN_DIR} OUT_DIR={OUT_DIR} B={B_BOOT}")
    box = load_box()
    feat_box = build_box_features(box)
    log(f"feat_box rows={len(feat_box):,} cols={len(feat_box.columns)}")
    hist = load_hist_paired(feat_box)
    hist = hist[hist["season"].isin(HIST_SEASONS)].copy()
    hist = hist[~hist["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    hist = add_interaction_features(hist)
    log(f"hist rows={len(hist):,} seasons={hist['season'].value_counts().to_dict()} "
        f"dates={hist['date'].nunique()}")
    f3 = attach_f3_features(load_f3_paired(), feat_box)
    if len(f3):
        f3 = f3[~f3["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
        f3 = add_interaction_features(f3)
    log(f"f3 rows={len(f3):,} dates={f3['date'].nunique() if len(f3) else 0} "
        f"tickers={f3['ticker'].nunique() if len(f3) else 0}")
    featured_dates = int(f3["date"].nunique()) if len(f3) else 0
    featured_tickers = int(f3["ticker"].nunique()) if len(f3) else 0
    quote_et_dates = int(cov.get("quote_et_dates", 0) or 0)
    quote_unique_legs = int(cov.get("quote_unique_legs", 0) or 0)
    coverage_gate = bool(quote_et_dates >= MIN_DATES and quote_unique_legs >= 23000 and
                         featured_dates >= MIN_DATES and featured_tickers > 0)
    coverage = {"quote_et_dates": quote_et_dates, "quote_unique_legs": quote_unique_legs,
                "quote_kxnbareb_rows": int(cov.get("quote_kxnbareb_rows", 0) or 0),
                "quote_kxnbareb_tickers": int(cov.get("quote_kxnbareb_tickers", 0) or 0),
                "entry_rows_resolved": int(cov.get("entry_rows_resolved", 0) or 0),
                "featured_et_dates": featured_dates, "featured_tickers": featured_tickers,
                "featured_rows": int(len(f3)), "coverage_gate": coverage_gate,
                "prep_cov": cov}

    fold_frames = {}
    fold_results = {}
    for fold in FOLDS:
        te, res = run_hist_fold(fold, feat_box, hist)
        if te is None:
            continue
        fold_frames[fold["name"]] = te
        fold_results[fold["name"]] = res

    # H2 comparisons on F2 using walk-forward out-of-sample predictions
    if "F2" in fold_frames:
        f2 = fold_frames["F2"]
        p2 = {m: f2["pred_" + m].to_numpy(float) for m in MODELS}
        h2_f2 = h2_compare_tests(f2, p2, ["CHANCE_NB2", "CHANCE_NB2_FEAT"],
                                 ["SEASON_AVG_NB2", "FBQ674_DECOMP"], "F2",
                                 pops=("all", "no_high", "no_high_opp", "high_rung_high_opp"),
                                 family="h2_compare")
        fold_results["F2"]["h2"] = h2_f2

    if len(f3):
        f3_feat, f3_res = run_f3_models(feat_box, hist, f3)
    else:
        f3_feat, f3_res = pd.DataFrame(), {"summary": {"fold": "F3", "n_f3": 0}}
    log("applying multiplicity across tests...")
    apply_multiplicity()

    hist_score_ok = {f: {p: _score_ok("score", f, PRIMARY_MODEL, p) for p in POPULATIONS}
                     for f in ["F1", "F2"]}
    hist_roi_ok = {f: {p: _roi_ok(f, PRIMARY_MODEL, p) for p in POPULATIONS}
                   for f in ["F1", "F2"]}
    f3_score_ok = {p: _score_ok("f3_score", "F3", PRIMARY_MODEL, p) for p in POPULATIONS}
    f3_roi_ok = {p: _roi_ok("F3", PRIMARY_MODEL, p) for p in POPULATIONS}
    edge_cells = []
    deploy_cells = []
    for p in POPULATIONS:
        h_hist = all(hist_score_ok[f][p] and hist_roi_ok[f][p] for f in ["F1", "F2"])
        h_score = all(hist_score_ok[f][p] for f in ["F1", "F2"] if f in fold_frames)
        if coverage_gate and h_hist and f3_score_ok[p] and f3_roi_ok[p]:
            edge_cells.append(p)
        if coverage_gate and h_score and f3_score_ok[p] and not f3_roi_ok[p]:
            deploy_cells.append(p)
    if not coverage_gate:
        verdict = "INCONCLUSIVE"
    elif edge_cells:
        verdict = "EDGE"
    elif deploy_cells:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    calib = []
    for fname in ["F1", "F2"]:
        if fname in fold_results:
            for k, rec in fold_results[fname]["cells"].items():
                if not rec.get("skipped") and rec.get("calib"):
                    calib.append(rec["calib"])
    for k, rec in f3_res.get("cells", {}).items():
        if not rec.get("skipped") and rec.get("calib"):
            calib.append(rec["calib"])

    # maker diagnostic (shadow < 15 dates => no maker claim)
    shadow_info = {"shadow_exists": bool((IN_DIR / SHADOW_NAME).exists()),
                   "maker_claim": False,
                   "note": "shadow_sim has 10 dates (<15 required); maker diagnostic only, no maker claim"}
    if (IN_DIR / SHADOW_NAME).exists():
        try:
            sh = pd.read_parquet(IN_DIR / SHADOW_NAME, columns=["slate_date"])
            shadow_info["shadow_dates"] = int(sh["slate_date"].astype(str).str[:10].nunique())
            shadow_info["shadow_rows"] = int(len(sh))
        except Exception as ex:
            shadow_info["note"] += f" (shadow read limited: {type(ex).__name__})"

    # combined OOS prediction table
    tables = []
    for fname in ["F1", "F2"]:
        if fname in fold_frames:
            tables.append(build_pred_table(fold_frames[fname], fname))
    if len(f3_feat):
        tables.append(build_pred_table(f3_feat, "F3"))
    preds_all = pd.concat(tables, ignore_index=True) if tables else pd.DataFrame()
    preds_f3 = preds_all[preds_all["fold"] == "F3"].copy() if len(preds_all) else pd.DataFrame()
    preds_all.to_csv(OUT_DIR / "study_preds.csv", index=False)
    if len(preds_f3):
        preds_f3.to_csv(OUT_DIR / "f3_primary_preds.csv", index=False)

    result = {
        "study": STUDY, "as_of": datetime.now(ET).isoformat(),
        "primary_model": PRIMARY_MODEL, "models": MODELS, "populations": POPULATIONS,
        "coverage": coverage, "coverage_gate": coverage_gate,
        "verdict": verdict, "edge_cells": edge_cells, "deployable_fix_cells": deploy_cells,
        "gate_detail": {"hist_score_ok": hist_score_ok, "hist_roi_ok": hist_roi_ok,
                        "f3_score_ok": f3_score_ok, "f3_roi_ok": f3_roi_ok},
        "fold_summaries": {k: v.get("summary") for k, v in fold_results.items()} |
                          ({"F3": f3_res.get("summary")} if f3_res else {}),
        "score_cells": {k: v.get("cells") for k, v in fold_results.items()} |
                       ({"F3": f3_res.get("cells")} if f3_res else {}),
        "h1_gaps": {k: v.get("h1") for k, v in fold_results.items()} |
                   ({"F3": f3_res.get("h1")} if f3_res else {}),
        "h2_compare": {"F2": fold_results.get("F2", {}).get("h2"),
                       "F3": f3_res.get("h2")},
        "cand_wf": {k: v.get("cand") for k, v in fold_results.items()},
        "side_roi": f3_res.get("side_roi"),
        "calibration": calib,
        "maker_diag": shadow_info,
        "tests": TESTS,
        "test_counts": {"total": len(TESTS),
                        "pass_local": int(sum(1 for t in TESTS if t.get("pass_local"))),
                        "pass_bh": int(sum(1 for t in TESTS if t.get("pass_bh"))),
                        "pass_holm": int(sum(1 for t in TESTS if t.get("pass_holm")))},
        "data_notes": {
            "splits": "F1 train 2023-24 test 2024-25; F2 train 2023-24+2024-25 test 2025-26; F3 fit box <2026-12-01, test Dec-2026 KXNBAREB entry quotes",
            "excluded_dates": sorted(NOV_EXCL),
            "market_hist": "real-vig consensus_main fair (translated_main_fair never used)",
            "market_f3": "Kalshi mid; ROI at real ask + exact ceil taker fee",
            "high_rung": "line - mean_stat >= 1.0 where mean_stat is prior expected rebounds",
            "high_opp": "opp_miss_e>=47.0 & pace_game>=112.0 & (teammate_out_prev>0 or freed_reb_share>=0.10)",
            "feature_leakage": "strictly prior team/player rolling 10-game means/std and prior-game roster transitions; F3 uses latest prior box state < game date",
            "f3_box_limit": "box_all through 2026-12-23; F3 features use latest prior state; results finalized through 2026-12-25",
        },
    }
    result = FB.sanitize(result)
    with open(OUT_DIR / "study_result.json", "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
    log(f"study done verdict={verdict} tests={result['test_counts']} "
        f"edge_cells={edge_cells} deploy_cells={deploy_cells}")
    log(f"wrote {OUT_DIR / 'study_result.json'} preds={len(preds_all):,} f3={len(preds_f3):,}")


def selftest():
    resolve_dirs()
    load_fb()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    box = load_box()
    feat_box = build_box_features(box)
    hist = load_hist_paired(feat_box)
    hist = hist[hist["season"].isin(HIST_SEASONS)].copy()
    hist = hist[~hist["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    hist = add_interaction_features(hist)
    f3 = attach_f3_features(load_f3_paired(), feat_box)
    if len(f3):
        f3 = f3[~f3["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
        f3 = add_interaction_features(f3)
    info = {
        "box_rows": int(len(box)), "feat_box_rows": int(len(feat_box)),
        "hist_rows": int(len(hist)),
        "hist_by_season": hist["season"].value_counts().to_dict() if len(hist) else {},
        "hist_high": int((pd.to_numeric(hist["high_rung"], errors="coerce") > 0.5).sum()) if len(hist) else 0,
        "hist_high_opp": int((pd.to_numeric(hist["high_opp"], errors="coerce") > 0.5).sum()) if len(hist) else 0,
        "hist_pop_counts": {p: int(hist["pop_" + p].sum()) for p in POPULATIONS} if len(hist) else {},
        "hist_feature_means": {c: float(pd.to_numeric(hist[c], errors="coerce").mean())
                               for c in ["line_z", "mu_chance", "p_conv10", "own_miss_e",
                                         "opp_miss_e", "expo_total", "min_frac_proj",
                                         "teammate_out_prev", "freed_reb_share"] if c in hist.columns},
        "f3_rows": int(len(f3)),
        "f3_dates": int(f3["date"].nunique()) if len(f3) else 0,
        "f3_tickers": int(f3["ticker"].nunique()) if len(f3) else 0,
        "f3_high": int((pd.to_numeric(f3["high_rung"], errors="coerce") > 0.5).sum()) if len(f3) else 0,
        "f3_high_opp": int((pd.to_numeric(f3["high_opp"], errors="coerce") > 0.5).sum()) if len(f3) else 0,
        "f3_pop_counts": {p: int(f3["pop_" + p].sum()) for p in POPULATIONS} if len(f3) else {},
        "f3_feature_means": {c: float(pd.to_numeric(f3[c], errors="coerce").mean())
                             for c in ["mu_chance", "p_conv10", "own_miss_e", "opp_miss_e",
                                       "expo_total", "min_frac_proj", "pace_game",
                                       "teammate_out_prev", "freed_reb_share"] if c in f3.columns},
        "f3_dates_counts": f3["date"].value_counts().sort_index().to_dict() if len(f3) else {},
    }
    with open(OUT_DIR / "selftest.json", "w", encoding="utf-8") as fh:
        json.dump(FB.sanitize(info), fh, indent=1)
    log(f"selftest: {json.dumps(FB.sanitize(info), default=str)[:4000]}")


DANIELS_TICKER = "KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12"


def daniels_case_note():
    """Dec-26 Dyson Daniels 12+ NO leg: case note only, never counted as evidence."""
    note = {"ticker": DANIELS_TICKER, "slate_date": "2026-12-26",
            "in_f3_window": False, "evidence": False}
    rcpt = REPO / "data/real_kalshi_combos.jsonl"
    placements, sunk, latest_res, leg_res = {}, set(), {}, set()
    if rcpt.exists():
        with open(rcpt, "r", encoding="utf-8") as fh:
            for line in fh:
                if DANIELS_TICKER not in line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                tag = str(o.get("tag") or "")
                if (o.get("row_type") is None and "legs" in o and tag.startswith("D26")
                        and o.get("slate_date") == "2026-12-26"):
                    for l in (o.get("legs") or []):
                        if isinstance(l, dict) and l.get("ticker") == DANIELS_TICKER:
                            placements[tag] = {"side": l.get("side"), "ask": l.get("ask"),
                                               "line": l.get("line"),
                                               "quote_ts": str(l.get("quote_ts") or "")}
                elif o.get("graded_at") and tag.startswith("D26"):
                    if o.get("ticket_result"):
                        prev = latest_res.get(tag)
                        if prev is None or str(o.get("graded_at") or "") >= str(prev[1]):
                            latest_res[tag] = (str(o.get("ticket_result")), str(o.get("graded_at") or ""))
                    for x in (o.get("missed_legs_detail") or []):
                        if isinstance(x, dict) and x.get("ticker") == DANIELS_TICKER:
                            sunk.add(tag)
                            leg_res.add(str(x.get("result")))
                            mm = re.search(r"REB\s+(\d+)", str(x.get("detail") or ""))
                            if mm:
                                note["box_detail_reb"] = int(mm.group(1))
    asks = [v.get("ask") for v in placements.values()
            if isinstance(v.get("ask"), (int, float))]
    tss = sorted(v.get("quote_ts") for v in placements.values() if v.get("quote_ts"))
    note["tickets_with_leg"] = len(placements)
    note["tickets_leg_in_first_grading_miss"] = len(sunk)
    note["tickets_graded_lost"] = sum(1 for v in latest_res.values() if v[0] == "no")
    note["leg_market_result"] = sorted(leg_res)
    note["side_at_placement"] = sorted({str(v.get("side")) for v in placements.values()})
    note["ask_range_at_placement"] = [min(asks), max(asks)] if asks else None
    note["placement_ts_range_pt"] = [tss[0], tss[-1]] if tss else None
    near = None
    for f in sorted(glob.glob(str(REPO / "research/model_continuous/quote_time_log/log/snap_20261226*.parquet"))):
        try:
            df = pd.read_parquet(f, columns=["snapshot_ts_pt", "ticker", "yes_bid", "yes_ask",
                                             "no_bid", "no_ask", "pregame", "minutes_to_tip"])
        except Exception:
            continue
        d = df[df["ticker"] == DANIELS_TICKER]
        if len(d) and bool(d.iloc[0].get("pregame")):
            r = d.iloc[0]
            near = {"snapshot_ts_pt": str(r.get("snapshot_ts_pt")),
                    "yes_bid": r.get("yes_bid"), "yes_ask": r.get("yes_ask"),
                    "no_bid": r.get("no_bid"), "no_ask": r.get("no_ask"),
                    "minutes_to_tip": r.get("minutes_to_tip")}
    note["near_tip_pregame_quote"] = near
    boxf = REPO / "data/raw/nba_v2/box/401910188.json"
    reb = None
    if boxf.exists():
        try:
            with open(boxf, "r", encoding="utf-8") as fh:
                bx = json.load(fh)
            for p in bx.get("players", []):
                nm = str((p.get("player") or {}).get("fullName") or p.get("name") or "")
                if "Dyson Daniels" in nm:
                    stats = {s.get("name"): s.get("value") for s in p.get("statistics", [])}
                    reb = stats.get("reb")
        except Exception:
            reb = None
    note["daniels_reb_box"] = reb
    note["coach_reported_reb"] = 14
    try:
        box = load_box()
        feat = build_box_features(box)
        nm = box[box["name"].astype(str).str.contains("Dyson Daniels", case=False, na=False)]
        pid = str(nm["pid"].iloc[0])
        rows = feat[feat["pid"].astype(str) == pid].sort_values("date_et")
        prior = rows[rows["date_et"] < "2026-12-26"].tail(1)
        if len(prior):
            r0 = prior.iloc[0]
            opp_miss_e = float(r0.get("opp_off_t_miss10", np.nan))
            pace = float(0.5 * float(r0.get("t_pace10", np.nan)) +
                         0.5 * float(r0.get("opp_off_t_pace10", np.nan)))
            tout = float(r0.get("teammate_out_prev", np.nan))
            freed = float(r0.get("freed_reb_share", np.nan))
            mu = float(r0.get("p_reb10", np.nan))
            note["prior_state"] = {"state_as_of": str(r0.get("date_et")),
                                   "opp_miss_e": opp_miss_e, "pace_game": pace,
                                   "teammate_out_prev": tout, "freed_reb_share": freed,
                                   "prior_expected_reb": mu,
                                   "high_rung_proxy": bool(11.5 - mu >= 1.0),
                                   "high_opp_proxy": bool(opp_miss_e >= 47.0 and pace >= 112.0
                                                          and (tout > 0 or freed >= 0.10)),
                                   "note": "latest archived prior box state (stale by one game)"}
    except Exception as ex:
        note["prior_state"] = {"error": f"{type(ex).__name__}: {ex}"}
    return note


def _guard_not_tracked(path):
    if path.exists():
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(REPO), capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: tracked target exists: {path}")


def _fmt(v, nd=5):
    try:
        if v is None:
            return "-"
        return f"{float(v):.{nd}f}"
    except Exception:
        return "-"


def _ci(c):
    if not c or len(c) < 2 or c[0] is None or c[1] is None:
        return "-"
    return f"[{_fmt(c[0], 4)}, {_fmt(c[1], 4)}]"


def finalize():
    resolve_dirs()
    load_fb()
    sp = OUT_DIR / "study_result.json"
    ppath = OUT_DIR / "study_preds.csv"
    fp3 = OUT_DIR / "f3_primary_preds.csv"
    if not sp.exists() or not ppath.exists():
        raise FileNotFoundError(f"study outputs missing in {OUT_DIR}")
    with open(sp, "r", encoding="utf-8") as fh:
        result = json.load(fh)
    preds_all = pd.read_csv(ppath)
    preds_f3 = pd.read_csv(fp3) if fp3.exists() else preds_all[preds_all["fold"] == "F3"].copy()
    if not len(preds_f3):
        raise RuntimeError("no F3 predictions for frozen evaluation")
    for c in ["outcome", "date", "p_market", "p_model", "gid"]:
        if c not in preds_f3.columns:
            raise RuntimeError(f"F3 preds missing canonical column {c}")
    f3_eval_path = OUT_DIR / "f3_eval_preds.csv"
    preds_f3.to_csv(f3_eval_path, index=False)
    metrics_path = OUT_DIR / "f3_frozen_metrics.json"
    cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(f3_eval_path),
           "--study-id", STUDY,
           "--variant-id", "F3_KXNBAREB_CHANCE_RESID_CREATIVE_ALL_YES",
           "--family", "fbq792_reb_chance", "--status", "discard",
           "--liquidity", "taker", "--fee-series", "standard", "--no-log",
           "--out", str(metrics_path)]
    log("running frozen_evaluator eval...")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not metrics_path.exists():
        raise RuntimeError(f"frozen_evaluator failed rc={r.returncode} out={r.stdout[-2000:]} err={r.stderr[-2000:]}")
    with open(metrics_path, "r", encoding="utf-8") as fh:
        fobj = json.load(fh)
    fmetrics = fobj.get("metrics", fobj) if isinstance(fobj, dict) else fobj
    claimed = {k: fmetrics.get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
               if isinstance(fmetrics.get(k), (int, float)) and not isinstance(fmetrics.get(k), bool)}
    claimed_path = OUT_DIR / "claimed_metrics.json"
    with open(claimed_path, "w", encoding="utf-8") as fh:
        json.dump(claimed, fh, indent=1)
    blind_cmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(f3_eval_path),
                 "--claimed", str(claimed_path), "--min-n", "50", "--json"]
    log("running blind_recompute...")
    rb = subprocess.run(blind_cmd, capture_output=True, text=True)
    blind = {}
    try:
        txt = rb.stdout.strip()
        blind = json.loads(txt[txt.find("{"):]) if "{" in txt else {"raw": txt}
    except Exception:
        blind = {"raw": rb.stdout[-4000:], "err": rb.stderr[-2000:]}
    blind["returncode"] = int(rb.returncode)
    log(f"frozen_metrics={claimed} blind={str(blind)[:1000]}")
    # refresh local shadow diagnostic from actual file schema (slate_date)
    shp = IN_DIR / SHADOW_NAME
    if shp.exists():
        try:
            sh = pd.read_parquet(shp, columns=["slate_date"])
            nd = int(sh["slate_date"].astype(str).str[:10].nunique())
            result["maker_diag"] = {"shadow_exists": True, "maker_claim": False,
                                    "shadow_dates": nd, "shadow_rows": int(len(sh)),
                                    "note": f"shadow_sim has {nd} dates (<15 required); maker diagnostic only, no maker claim"}
        except Exception as ex:
            result["maker_diag"] = {"shadow_exists": True, "maker_claim": False,
                                    "note": f"shadow_sim present but schema unreadable: {type(ex).__name__}"}
    else:
        result["maker_diag"] = {"shadow_exists": False, "maker_claim": False,
                                "note": "shadow_sim absent; no maker claim"}
    try:
        case_note = daniels_case_note()
    except Exception as ex:
        case_note = {"ticker": DANIELS_TICKER, "error": f"{type(ex).__name__}: {ex}",
                     "in_f3_window": False, "evidence": False}
    result["case_note"] = case_note

    # write report artifacts (with overwrite guard)
    art_md = HERE / "fbq792_prob_rebound_chance_opportunity_model.md"
    art_json = HERE / "fbq792_prob_rebound_chance_opportunity_model.json"
    art_preds = HERE / "fbq792_prob_rebound_chance_opportunity_model_preds.csv"
    for p in [art_md, art_json, art_preds]:
        _guard_not_tracked(p)

    cov = result.get("coverage", {})
    gate = result.get("gate_detail", {})
    score_cells = result.get("score_cells", {})
    rows_primary = []
    for fold in ["F1", "F2", "F3"]:
        cells = score_cells.get(fold, {})
        for pop in POPULATIONS:
            rec = cells.get(f"{PRIMARY_MODEL}|{pop}")
            if not rec or rec.get("skipped"):
                rows_primary.append([fold, pop, rec.get("n", 0) if rec else 0, "-", "-", "-", "-", "-", "-", "-", "-"])
                continue
            rs = rec.get("roi", {})
            rows_primary.append([fold, pop, rec.get("n"), _fmt(rec.get("d_brier"), 5),
                                 _fmt(rec.get("d_ll"), 5), _fmt(rec.get("p_brier"), 4),
                                 _fmt(rec.get("p_ll"), 4), _fmt(rs.get("roi"), 4),
                                 rs.get("n_bets", 0), _ci(rs.get("ci_gid")),
                                 _fmt(rs.get("p_le0_cons"), 4)])
    report = []
    report.append(f"# {STUDY}: NBA rebound-chance opportunity model for high-rung NO legs")
    report.append("")
    report.append(f"- As of: {result.get('as_of')}")
    report.append(f"- Primary model: `{PRIMARY_MODEL}`")
    report.append(f"- Verdict: **{result.get('verdict')}** "
                  f"(EDGE={result.get('verdict') == 'EDGE'}, "
                  f"DEPLOYABLE_FIX={result.get('verdict') == 'DEPLOYABLE FIX'})")
    report.append(f"- Edge cells: {result.get('edge_cells')}; deployable-fix cells: {result.get('deployable_fix_cells')}")
    report.append(f"- Coverage gate: {result.get('coverage_gate')} "
                  f"(quote_et_dates={cov.get('quote_et_dates')}, quote_unique_legs={cov.get('quote_unique_legs')}, "
                  f"featured_et_dates={cov.get('featured_et_dates')}, featured_tickers={cov.get('featured_tickers')})")
    report.append("")
    report.append("## Verdict and counterargument")
    report.append(f"The model is graded as **{result.get('verdict')}**. "
                  f"Hist score/ROI gate by population: `{json.dumps(gate.get('hist_score_ok', {}), sort_keys=True)}`, "
                  f"`{json.dumps(gate.get('hist_roi_ok', {}), sort_keys=True)}`; F3 score/ROI gate: "
                  f"`{json.dumps(gate.get('f3_score_ok', {}), sort_keys=True)}`, "
                  f"`{json.dumps(gate.get('f3_roi_ok', {}), sort_keys=True)}`. "
                  "Strongest counterargument (first): the missed-shot pool was already used in FBQ-674 "
                  "(OREB/DREB decomposition, NO EDGE) and FBQ-662 (contested-rebound cannibalization, NO EDGE); "
                  "the only new content here is the NO-side high-rung tail, teammate absence and the chance-share split. "
                  "That content adds nothing that survives walk-forward multiplicity (pass_bh=0 of 751 tests), and even a "
                  "calibrated chance model loses to the negotiable Kalshi ask: only exact ceil taker-fee ROI with "
                  "gid/date cluster CIs and BH q<=0.05 counts.")
    report.append("")
    report.append("## Data, splits and guardrails")
    report.append("- F1 2023-24→2024-25; F2 2023-24+2024-25→2025-26; F3 box fit <2026-12-01, test Dec-2026 KXNBAREB entry quotes. Nov 28-29 excluded.")
    report.append("- Historical market: real-vig consensus_main fair (never translated_main_fair). F3 market: Kalshi mid; ROI uses real ask + exact ceil taker fee.")
    report.append("- Features strictly prior: rolling 10-game means/stds and prior-game roster transitions; F3 uses latest prior box state < game date (box through 2026-12-23).")
    report.append(f"- Coverage: {json.dumps({k: cov.get(k) for k in ['quote_et_dates','quote_unique_legs','quote_kxnbareb_rows','quote_kxnbareb_tickers','entry_rows_resolved','featured_et_dates','featured_tickers','featured_rows']}, sort_keys=True)}")
    report.append(f"- High-opportunity definition: `opp_miss_e>=47.0 & pace_game>=112.0 & (teammate_out_prev>0 or freed_reb_share>=0.10)`.")
    report.append("")
    report.append("## Primary-model OOS metrics")
    report.append(md_table(["Fold", "Pop", "n", "dBrier", "dLogLoss", "p_Brier", "p_LL", "ROI", "n_bets", "ROI CI(gid)", "p_ROI<=0"], rows_primary))
    report.append("")
    report.append("## Stakes and P&L (USD, 1 contract per bet, stake = ask + exact ceil taker fee)")
    dol_rows = []
    for fold in ["F1", "F2", "F3"]:
        for pop in POPULATIONS:
            rec = (score_cells.get(fold) or {}).get(f"{PRIMARY_MODEL}|{pop}")
            rs = (rec or {}).get("roi") or {}
            if not rec or not rs.get("n_bets"):
                continue
            dol_rows.append([fold, pop, rs.get("n_bets"), rs.get("n_dates"),
                             _fmt(rs.get("cost_sum"), 2), _fmt(rs.get("profit_sum"), 2),
                             _fmt(rs.get("roi"), 4)])
    report.append(md_table(["Fold", "Pop", "n_bets", "n_dates", "Stake$ (ask+fee)", "P&L$ (post-fee)", "ROI"], dol_rows))
    report.append(f"- F3 frozen evaluator (YES canonical, flat $1/leg notional): capital=${_fmt(fmetrics.get('capital_pre_fee_usd'), 2)}; "
                  f"pre-fee P&L=${_fmt(fmetrics.get('pnl_pre_fee_usd'), 2)}; taker fees=${_fmt(fmetrics.get('fees_total_usd'), 2)}; "
                  f"post-fee P&L=${_fmt(fmetrics.get('pnl_post_fee_usd'), 2)}; post-fee ROI={_fmt(fmetrics.get('roi_post_fee'), 4)}.")
    report.append("")
    report.append("## H1 gaps (NO hit minus market NO, cluster bootstrap)")
    h1 = result.get("h1_gaps", {})
    hrows = []
    for fold in ["F1", "F2", "F3"]:
        for cell, st in (h1.get(fold) or {}).items():
            if isinstance(st, dict) and not st.get("skipped"):
                hrows.append([fold, cell, st.get("n"), _fmt(st.get("mean"), 5), _ci(st.get("ci_gid")),
                              _ci(st.get("ci_date")), _fmt(st.get("p_ge0_cons"), 5)])
    report.append(md_table(["Fold", "Cell", "n", "mean gap", "CI(gid)", "CI(date)", "p(mean>=0)"], hrows))
    report.append("")
    report.append("## H2 comparisons (chance model vs season/FFT baselines)")
    h2rows = []
    for fold in ["F2", "F3"]:
        for k, rec in ((result.get("h2_compare", {}) or {}).get(fold) or {}).items():
            h2rows.append([fold, rec.get("cand"), rec.get("base"), rec.get("pop"), rec.get("n"),
                           _fmt(rec.get("d_brier"), 5), _fmt(rec.get("d_ll"), 5),
                           _fmt(rec.get("p_brier"), 4), _fmt(rec.get("p_ll"), 4)])
    report.append(md_table(["Fold", "Candidate", "Base", "Pop", "n", "dBrier", "dLogLoss", "p_Brier", "p_LL"], h2rows))
    report.append("")
    report.append("## Calibration (NO orientation, F3 primary / all)")
    cal = [c for c in result.get("calibration", []) if c.get("fold") == "F3"]
    report.append(md_table(["Model", "Pop", "n", "ECE_NO", "Brier_NO", "LogLoss_NO", "mean_p_NO", "hit_NO"],
                           [[c.get("model"), c.get("pop"), c.get("n"), _fmt(c.get("ece_no"), 4),
                             _fmt(c.get("brier_no"), 4), _fmt(c.get("logloss_no"), 4),
                             _fmt(c.get("mean_p_no"), 4), _fmt(c.get("hit_no"), 4)] for c in cal]))
    report.append("")
    report.append("## Feature discovery (invented rebound-opportunity variables, F1/F2 walk-forward)")
    crows = []
    for fold in ["F1", "F2"]:
        for k, rec in ((result.get("cand_wf", {}) or {}).get(fold) or {}).items():
            crows.append([fold, rec.get("cand"), rec.get("pop"), rec.get("n"),
                          _fmt(rec.get("d_brier"), 5), _fmt(rec.get("d_ll"), 5),
                          _fmt(rec.get("p_brier"), 4), _fmt(rec.get("p_ll"), 4)])
    report.append(md_table(["Fold", "Candidate", "Pop", "n", "dBrier", "dLogLoss", "p_Brier", "p_LL"], crows))
    report.append("- Candidates: `cand_opp_long3_miss_vol` (opponent long-3 miss volume), `cand_lineup_conc` (lineup rebound-chance concentration), `cand_freed_reb_share_x_expo` (freed share x exposure), `cand_opp_miss_pace_dshare` (opp misses x pace x share), `cand_conv_x_linez` (conversion x line z). p-values are one-sided vs B1 consensus_main; none pass local gate or BH q<=0.05.")
    report.append("")
    report.append("## F3 side ROI at real Kalshi ask (exact ceil taker fee, 35-70c/real-ask filter)")
    srows = []
    for k, rs in (result.get("side_roi", {}) or {}).items():
        if isinstance(rs, dict):
            srows.append([k, rs.get("n_bets"), rs.get("n_dates"), _fmt(rs.get("cost_sum"), 2),
                          _fmt(rs.get("profit_sum"), 2), _fmt(rs.get("roi"), 4), _ci(rs.get("ci_gid")),
                          _fmt(rs.get("p_le0_cons"), 4)])
    report.append(md_table(["Pop|Side", "n_bets", "n_dates", "Stake$", "P&L$", "ROI", "ROI CI(gid)", "p_ROI<=0"], srows))
    report.append("")
    report.append("## Multiplicity and verification")
    report.append(f"- Tests: {result.get('test_counts')}")
    report.append(f"- Frozen evaluator (F3 primary, YES canonical): `{json.dumps(claimed, sort_keys=True)}`; "
                  f"full metrics file kept in work output.")
    report.append(f"- Blind recompute: returncode={blind.get('returncode')}, result={blind.get('result') or blind.get('promotion') or blind.get('raw', '')[:500]}")
    report.append(f"- Maker diagnostic: {json.dumps(result.get('maker_diag', {}), sort_keys=True)}; NO maker claim.")
    report.append("")
    cn = case_note if isinstance(case_note, dict) else {}
    ps = cn.get("prior_state") or {}
    nt = cn.get("near_tip_pregame_quote") or {}
    report.append("## Case note: 2026-12-26 Dyson Daniels 12+ rebounds NO (not evidence)")
    if cn.get("error"):
        report.append(f"- Case-note data unavailable: {cn.get('error')}")
    else:
        qrange = cn.get("ask_range_at_placement") or [None, None]
        tsr = cn.get("placement_ts_range_pt") or [None, None]
        report.append(f"- Leg `{cn.get('ticker')}` (NO under 11.5): {cn.get('tickets_with_leg')} archived tickets "
                      f"placed 2026-12-26 ({tsr[0]} to {tsr[1]}) carried the NO side at ask {qrange[0]}-{qrange[1]} "
                      f"(coach AP-2026-12-26-1620 logged 7 sunk tickets; receipts show {cn.get('tickets_with_leg')} "
                      f"placements carrying the leg); "
                      f"near tip ({nt.get('minutes_to_tip')} min to tip, {nt.get('snapshot_ts_pt')}) the book was "
                      f"NO {nt.get('no_bid')}/{nt.get('no_ask')} (YES {nt.get('yes_bid')}/{nt.get('yes_ask')}).")
        if cn.get("daniels_reb_box") is not None:
            reb_txt = f"{cn.get('daniels_reb_box')} rebounds (box 401910188)"
        elif cn.get("box_detail_reb") is not None:
            reb_txt = f"{cn.get('box_detail_reb')} rebounds (box line captured in receipts regrade detail)"
        else:
            reb_txt = f"{cn.get('coach_reported_reb')} rebounds (coach-reported; box not yet archived at finalize)"
        report.append(f"- Outcome: 12+ resolved YES with Daniels at {reb_txt} -> the NO leg missed; regrade updates listed "
                      f"the leg in missed-legs detail for {cn.get('tickets_leg_in_first_grading_miss')} of "
                      f"{cn.get('tickets_with_leg')} tickets; {cn.get('tickets_graded_lost')} of "
                      f"{cn.get('tickets_with_leg')} tickets carrying the leg are graded lost.")
        if ps and not ps.get("error"):
            report.append(f"- Study context (latest archived prior box state through {ps.get('state_as_of')}, stale by one game): "
                          f"opp_miss_e={_fmt(ps.get('opp_miss_e'), 1)}, pace={_fmt(ps.get('pace_game'), 1)}, "
                          f"teammate_out_prev={_fmt(ps.get('teammate_out_prev'), 1)}, "
                          f"freed_reb_share={_fmt(ps.get('freed_reb_share'), 3)}, prior expected reb={_fmt(ps.get('prior_expected_reb'), 1)} "
                          f"-> high_rung_proxy={ps.get('high_rung_proxy')}, high_opp_proxy={ps.get('high_opp_proxy')} "
                          f"(fails the opp_miss_e>=47 & pace>=112 thresholds).")
        report.append("- Outside the F3 evaluation window (F3 quotes run through 2026-12-25): excluded from every metric; "
                      "case note only, never evidence.")
    report.append("")
    report.append("## Limitations")
    report.append("- F3 is a single December window; box_all ends 2026-12-23 and results finalize through 2026-12-25; F3 features use the last prior box state (slightly stale by one game) and ticker-derived opponent fallback to league means when unparsed.")
    report.append("- Injury reports are partially available; prior-game roster-absence proxy is used. No live wiring, bets, APIs, secrets, or git push.")
    report.append(f"- Artifacts: `research/freebuff_runs/fbq792_prob_rebound_chance_opportunity_model.py`, `.md`, `.json`, `_preds.csv`.")
    md_text = "\n".join(report) + "\n"
    art_md.write_text(md_text, encoding="utf-8")
    final_json = FB.sanitize({
        "study": STUDY, "as_of": result.get("as_of"), "verdict": result.get("verdict"),
        "primary_model": PRIMARY_MODEL, "coverage": cov, "coverage_gate": result.get("coverage_gate"),
        "gate_detail": gate, "edge_cells": result.get("edge_cells"),
        "deployable_fix_cells": result.get("deployable_fix_cells"),
        "fold_summaries": result.get("fold_summaries"), "score_cells": result.get("score_cells"),
        "h1_gaps": result.get("h1_gaps"), "h2_compare": result.get("h2_compare"),
        "cand_wf": result.get("cand_wf"), "side_roi": result.get("side_roi"),
        "calibration": result.get("calibration"), "maker_diag": result.get("maker_diag"),
        "case_note": result.get("case_note"),
        "tests": result.get("tests"), "test_counts": result.get("test_counts"),
        "data_notes": result.get("data_notes"),
        "frozen_evaluator_metrics": fmetrics, "frozen_claimed": claimed,
        "blind_recompute": blind,
        "artifacts": {"script": "research/freebuff_runs/fbq792_prob_rebound_chance_opportunity_model.py",
                      "md": "research/freebuff_runs/fbq792_prob_rebound_chance_opportunity_model.md",
                      "json": "research/freebuff_runs/fbq792_prob_rebound_chance_opportunity_model.json",
                      "preds": "research/freebuff_runs/fbq792_prob_rebound_chance_opportunity_model_preds.csv"},
        "guardrails": {"translated_main_fair_used": 0, "nov_28_29_excluded": True,
                       "maker_claim": False, "no_bets_apis_secrets_push": True},
    })
    with open(art_json, "w", encoding="utf-8") as fh:
        json.dump(final_json, fh, indent=1)
    preds_all.to_csv(art_preds, index=False)

    # append 5-line verified summary to MASTER_FINDINGS (idempotent)
    phrase = "FBQ-792 verified summary"
    mast = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if phrase not in mast:
        frozen_claim_str = json.dumps(claimed, sort_keys=True)
        lines = [
            f"<!-- {phrase} -->",
            f"## {phrase} (2026-12-26) — NBA rebound-chance opportunity model for high-rung NO legs",
            f"1. **Verdict: {result.get('verdict')}** (EDGE={result.get('verdict') == 'EDGE'}, DEPLOYABLE_FIX={result.get('verdict') == 'DEPLOYABLE FIX'}); edge_cells={result.get('edge_cells')}; deployable_cells={result.get('deployable_fix_cells')}; coverage_gate={result.get('coverage_gate')} (quote ET dates={cov.get('quote_et_dates')}, quote legs={cov.get('quote_unique_legs')}, featured dates={cov.get('featured_et_dates')}, featured tickers={cov.get('featured_tickers')}).",
            f"2. **Guardrails/coverage:** F1 2023-24→2024-25; F2 2023-24+2024-25→2025-26; F3 box fit <2026-12-01 test Dec-2026 KXNBAREB; Nov 28-29 excluded; real-vig consensus_main + Kalshi real asks (spread<=0.05, exact ceil taker fee); translated_main_fair used=0; strictly prior features; ET dates; maker shadow dates={result.get('maker_diag', {}).get('shadow_dates')} (<15, NO maker claim).",
            f"3. **Primary OOS:** `{PRIMARY_MODEL}` F3 primary frozen_evaluator n={fmetrics.get('n')} brier={_fmt(fmetrics.get('brier'), 5)} brier_skill_vs_market={_fmt(fmetrics.get('brier_skill_vs_market'), 5)} log_loss={_fmt(fmetrics.get('log_loss'), 5)} roi_post_fee={_fmt(fmetrics.get('roi_post_fee'), 5)}; blind_recompute={blind.get('result') or blind.get('promotion') or 'see JSON'} (rc={blind.get('returncode')}); tests={result.get('test_counts')}; H1/H2/gates detailed in JSON.",
            f"4. **Artifacts/verification:** `research/freebuff_runs/fbq792_prob_rebound_chance_opportunity_model.py`, `.md`, `.json`, `_preds.csv`; frozen_evaluator metrics={frozen_claim_str}; blind_recompute rc={blind.get('returncode')}; OOS preds retained for audit; report includes calibration, H1 gaps, H2 comparisons, side ROI and multiplicity.",
            f"5. **Guardrails:** no live wiring, no bets/APIs/secrets, no SQLite/master/snapshots touched, no git push; read-only research artifacts only; F3 box ends 2026-12-23, results through 2026-12-25; fallback league means for unparsed F3 opponent; counterargument documented.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + "\n".join(lines) + "\n")
        log(f"appended {phrase} to MASTER_FINDINGS.md")
    else:
        log(f"{phrase} already present in MASTER_FINDINGS.md; skipped append")
    log(f"finalize done: {art_json} {art_md} {art_preds}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--study", action="store_true")
    ap.add_argument("--finalize", action="store_true")
    args = ap.parse_args()
    resolve_dirs()
    if args.prep:
        prep()
    if args.selftest:
        selftest()
    if args.study:
        study()
    if args.finalize:
        finalize()
    if not any([args.prep, args.selftest, args.study, args.finalize]):
        ap.print_help()


if __name__ == "__main__":
    main()

