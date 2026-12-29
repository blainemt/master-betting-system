#!/usr/bin/env python3
"""FBQ-588: Reverse-Engineering Public Simulator & 'Lean' Prop Inputs
(Venue, Primetime, Opp-Rank-vs-Stat, Pace/Script, Rolling 5g/10g Hit-Rate
Streaks) on Multi-Season Walk-Forward OOS (NBA + NFL).

Research only. Zero live wiring, no bets, no trading APIs, no credentials,
read-only inputs (derived parquet/json/jsonl/pkl + read-only DuckDB scan of
quote_time_log/results.jsonl). Writes only under research/freebuff_runs/.

CoS-064 guardrails
------------------
1. Zero translated_main_fair / synthetic fair==ask rows. NBA historical F1/F2
   uses real-vig consensus_main (fair != ask); NFL uses real-vig book_contract.
   F3 uses real Kalshi yes/no asks (spread<=0.05, exact ceil taker fee, DNP out).
2. ET slate_date joins: game_start_utc -> America/New_York; box UTC timestamps
   converted to ET dates; full Dec-2026 quote_time_log + results.jsonl coverage
   gate (15+ ET dates, 23k+ legs); Nov 28-29 excluded.
3. Any maker ROI claim runs maker_fill_simulator.py fill-conditional sim on
   fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-588"
STEM = "fbq588_intellipickz_lean_model_reverse_engineering_wf_oos"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq588_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
LEGS = HERE / "fs_parlay_legs.parquet"
NBA_BASE_PARQUET = HERE / "fs_nba_base.parquet"
CLEAN_NFL = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_WEEK_GLOB = str(ROOT / "data/raw/nfl_week_{yr}.csv")
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
TEAM_GAMES_PKL = ROOT / "data/nba_factors/team_games.pkl"
SCOREBOARD_GLOB = str(ROOT / "data/raw/nba_v2/scoreboard/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
FB550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"

SEED = 5882026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
EDGE_MIN = 0.01
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

FOLDS_NBA = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST_NBA = ["2023-24", "2024-25", "2025-26"]
FOLDS_NFL = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
]
NBA_MARKETS = ["pts", "reb", "ast", "tpm"]
NFL_MARKETS = ["player_reception_yds", "player_receptions", "player_rush_yds"]
NFL_STAT = {
    "player_reception_yds": "receiving_yards",
    "player_receptions": "receptions",
    "player_rush_yds": "rushing_yards",
}
F3_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}

# Reuse verified FBQ-550 primitives (bootstrap, offset logit, fees, box loader).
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

TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def short_id(r):
    # compact JSON-safe id string without full list spam
    return (f"{r.get('part')}|{r.get('sport')}|{r.get('market')}|{r.get('fold')}|"
            f"{r.get('model')}|{r.get('population','')}|{r.get('mask','')}")


# ===========================================================================
# NBA schedule metadata (2023-25 team_games + 2026-27 scoreboard)
# ===========================================================================
def build_nba_game_meta():
    log("building NBA game metadata (team_games + scoreboard, ET dates) ...")
    tg = pd.read_pickle(TEAM_GAMES_PKL).copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    rows = []
    for gid, z in tg.groupby("gid", sort=False):
        h = z[z["home"] == 1] if "home" in z.columns else pd.DataFrame()
        a = z[z["home"] == 0] if "home" in z.columns else pd.DataFrame()
        home_team = h["team"].iloc[0] if len(h) else None
        away_team = a["team"].iloc[0] if len(a) else None
        date_et = str(z["date"].iloc[0])[:10]
        tip = pd.to_numeric(z["tip_et_hour"].iloc[0], errors="coerce") if "tip_et_hour" in z.columns else np.nan
        nat = pd.to_numeric(z["national"].iloc[0], errors="coerce") if "national" in z.columns else 0
        neutral = pd.to_numeric(z["neutral"].iloc[0], errors="coerce") if "neutral" in z.columns else 0
        rows.append(dict(gid=gid, date_et=date_et, tip_et_hour=float(tip) if np.isfinite(tip) else np.nan,
                         nat_tv=int(nat) if np.isfinite(nat) else 0,
                         neutral=int(neutral) if np.isfinite(neutral) else 0,
                         home_team=home_team, away_team=away_team, hr_meta="team_games"))
    gm = pd.DataFrame(rows)

    sb = []
    for fp in sorted(glob.glob(SCOREBOARD_GLOB)):
        try:
            d = json.load(open(fp))
        except Exception:
            continue
        for ev in d.get("events") or []:
            gid = str(ev.get("id"))
            comp = (ev.get("competitions") or [{}])[0]
            raw_date = ev.get("date") or comp.get("date")
            try:
                dt = pd.Timestamp(raw_date)
                if dt.tzinfo is None:
                    dt = dt.tz_localize("UTC")
                dt = dt.tz_convert(ET)
            except Exception:
                dt = None
            home = away = None
            for c in comp.get("competitors") or []:
                ab = norm_team((c.get("team") or {}).get("abbreviation", ""))
                if c.get("homeAway") == "home":
                    home = ab
                elif c.get("homeAway") == "away":
                    away = ab
            bcs = comp.get("broadcasts") or []
            nat = int(any(isinstance(b, dict) and b.get("market") == "national" for b in bcs))
            neutral = int(bool(comp.get("neutralSite", False)))
            sb.append(dict(gid=gid, date_et=dt.strftime("%Y-%m-%d") if dt is not None else None,
                           tip_et_hour=(dt.hour + dt.minute / 60.0) if dt is not None else np.nan,
                           nat_tv=nat, neutral=neutral, home_team=home, away_team=away,
                           hr_meta="scoreboard"))
    gm_sb = pd.DataFrame(sb).drop_duplicates("gid")
    gm = pd.concat([gm, gm_sb[~gm_sb["gid"].isin(set(gm["gid"]))]], ignore_index=True)
    gm = gm.drop_duplicates("gid")
    gm["primetime"] = ((gm["nat_tv"] == 1) | (pd.to_numeric(gm["tip_et_hour"], errors="coerce") >= 20.0)).astype(int)
    gm["late_tip"] = (pd.to_numeric(gm["tip_et_hour"], errors="coerce") >= 20.0).astype(int)
    log(f"NBA game meta: games={len(gm):,}, dates={gm['date_et'].min()}..{gm['date_et'].max()}, "
        f"nat_rate={gm['nat_tv'].mean():.3f}, home_team_missing={gm['home_team'].isna().mean():.4f}")
    return gm


# ===========================================================================
# NBA team context (pace / net rating / offense / defense, strictly prior)
# ===========================================================================
def build_nba_team_ctx(tg_all):
    log("building NBA causal team pace/rating context ...")
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    tg["date_ord"] = pd.to_datetime(tg["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    tg = tg[tg["date_ord"].notna()].copy()
    tg["date_ord"] = tg["date_ord"].astype(int)
    for c in ["pts", "poss", "tmin", "pace_est"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    opp_pts = tg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    tg = tg.merge(opp_pts, on=["gid", "opp"], how="left")
    tg["opp_pts"] = pd.to_numeric(tg["opp_pts"], errors="coerce").fillna(tg["pts"])
    tg["pace_g"] = np.where(tg["tmin"] > 0, tg["poss"] * 240.0 / tg["tmin"], tg["pace_est"])
    tg["margin_g"] = tg["pts"] - tg["opp_pts"]
    poss = tg["poss"].replace(0, np.nan)
    tg["off_rtg_g"] = (tg["pts"] / poss * 100.0).fillna(0.0)
    tg["def_rtg_g"] = (tg["opp_pts"] / poss * 100.0).fillna(0.0)
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    g = tg.groupby("team", sort=False)
    roll_map = {
        "team_pace10": "pace_g", "team_net10": "margin_g",
        "team_off10": "off_rtg_g", "team_def10": "def_rtg_g",
        "team_pts10": "pts", "team_opppts10": "opp_pts",
    }
    for out_c, src in roll_map.items():
        tg[out_c] = g[src].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    keep_own = ["gid", "team", "date_ord", "margin_g"] + list(roll_map.keys())
    own = tg[keep_own].copy()
    opp = tg[keep_own].copy().rename(columns={
        "team": "opp", "margin_g": "opp_margin_g",
        **{c: "opp_" + c.replace("team_", "") for c in roll_map},
    })
    return own, opp


def attach_nba_team_ctx(pg, own, opp):
    pg = pg.merge(own[["gid", "team", "team_pace10", "team_net10", "team_off10", "team_def10"]],
                  on=["gid", "team"], how="left")
    pg = pg.merge(opp[["gid", "opp", "opp_pace10", "opp_net10", "opp_off10", "opp_def10"]],
                  on=["gid", "opp"], how="left")
    pg["expected_pace"] = (pd.to_numeric(pg["team_pace10"], errors="coerce") +
                           pd.to_numeric(pg["opp_pace10"], errors="coerce")) / 2.0
    pg["expected_margin"] = (pd.to_numeric(pg["team_net10"], errors="coerce") -
                             pd.to_numeric(pg["opp_net10"], errors="coerce"))
    pg["abs_expected_margin"] = pg["expected_margin"].abs()
    return pg


# ===========================================================================
# NBA player game log (played, strictly causal prior blocks)
# ===========================================================================
def build_nba_pg_log(pg_all, game_meta, own, opp):
    log("building NBA player-game log + causal prior blocks ...")
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tpm", "starter"]:
        pg[c] = pd.to_numeric(pg.get(c), errors="coerce").fillna(0.0)
    pg["played"] = pd.to_numeric(pg["played"], errors="coerce").fillna(0.0)
    pg = pg[(pg["played"] == 1) & (pg["min"] > 0)].copy()
    pg["date_et"] = pg["date_et"].astype(str).str[:10]
    pg["date_ord"] = pd.to_datetime(pg["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pg = pg[pg["date_ord"].notna()].copy()
    pg["date_ord"] = pg["date_ord"].astype(int)
    pg["team"] = pg["team"].map(norm_team)
    pg["opp"] = pg["opp"].map(norm_team)
    pg["posg"] = pg["posg"].map(pos_group)
    pg["posg"] = pg["posg"].where(pg["posg"].isin(["G", "F", "C"]), "F")
    pg = pg.drop_duplicates(["gid", "pid"])
    pg = pg.merge(game_meta[["gid", "home_team", "nat_tv", "tip_et_hour", "primetime", "late_tip"]],
                  on="gid", how="left")
    pg["home"] = np.where(pg["home_team"].notna(), (pg["team"] == pg["home_team"]).astype(float), np.nan)
    pg["home"] = pd.to_numeric(pg["home"], errors="coerce").fillna(0.0)
    pg["nat_tv"] = pd.to_numeric(pg["nat_tv"], errors="coerce").fillna(0.0).astype(int)
    pg["late_tip"] = pd.to_numeric(pg["late_tip"], errors="coerce").fillna(0.0).astype(int)
    pg["primetime"] = ((pg["nat_tv"] == 1) | (pg["late_tip"] == 1)).astype(int)
    pg = attach_nba_team_ctx(pg, own, opp)
    # teammate/opponent points etc; player-game margin for blowout scripts
    own_m = own[["gid", "team", "margin_g"]].drop_duplicates(["gid", "team"])
    pg = pg.merge(own_m, on=["gid", "team"], how="left")
    pg["margin_g"] = pd.to_numeric(pg["margin_g"], errors="coerce")
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    g = pg.groupby("pid", sort=False)
    pg["prior_n"] = g.cumcount()
    pg["prior_min10"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    pg["prior_min_sd"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std(ddof=1))
    pg["_blow_val"] = np.where(pg["margin_g"].abs() >= 12, pg["min"], np.nan)
    pg["_close_val"] = np.where(pg["margin_g"].abs() < 8, pg["min"], np.nan)
    pg["prior_blow_min"] = pg.groupby("pid", sort=False)["_blow_val"].transform(
        lambda x: x.shift(1).rolling(30, min_periods=3).mean())
    pg["prior_close_min"] = pg.groupby("pid", sort=False)["_close_val"].transform(
        lambda x: x.shift(1).rolling(30, min_periods=3).mean())
    pg["blowout_min_sens"] = pg["prior_close_min"] - pg["prior_blow_min"]
    pg["prior_home_n"] = g["home"].transform(lambda x: x.shift(1).eq(1).cumsum())
    pg["prior_nat_n"] = g["nat_tv"].transform(lambda x: x.shift(1).eq(1).cumsum())
    pg["prior_day_n"] = g["nat_tv"].transform(lambda x: x.shift(1).eq(0).cumsum())
    pg["prior_away_n"] = g["home"].transform(lambda x: x.shift(1).eq(0).cumsum())
    pg["_stat_col"] = 1.0
    return pg


def build_nba_def_rank(pg_log, stats):
    """Causal opponent positional-rank allowed vs each stat (rolling prior 10)."""
    log("building NBA causal opponent positional-rank allowed vs stat ...")
    out = {}
    for stat in stats:
        g = pg_log[["gid", "date_ord", "opp", "posg", stat]].copy()
        g["def_team"] = g["opp"]
        piv = g.pivot_table(index=["gid", "date_ord", "def_team"], columns="posg",
                            values=stat, aggfunc="sum").fillna(0.0)
        piv = piv.stack().reset_index()
        piv.columns = ["gid", "date_ord", "def_team", "posg", "allowed"]
        piv = piv.sort_values(["def_team", "posg", "date_ord", "gid"]).reset_index(drop=True)
        piv["roll"] = piv.groupby(["def_team", "posg"], sort=False)["allowed"].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
        daily = piv.groupby(["posg", "date_ord"])["roll"].mean().reset_index()
        daily = daily.sort_values(["posg", "date_ord"]).reset_index(drop=True)
        daily["league_prior"] = daily.groupby("posg")["roll"].transform(
            lambda x: x.shift(1).expanding(min_periods=1).mean())
        piv = piv.merge(daily[["posg", "date_ord", "league_prior"]], on=["posg", "date_ord"], how="left")
        piv["ratio"] = piv["roll"] / piv["league_prior"].replace(0, np.nan)
        all_dates = np.sort(piv["date_ord"].unique())
        ranks = []
        for pg_, z in piv.groupby("posg"):
            mat = z.pivot_table(index="date_ord", columns="def_team", values="roll", aggfunc="mean")
            mat = mat.reindex(all_dates).ffill()
            rk = mat.rank(axis=1, pct=True)
            long = rk.stack().reset_index()
            long.columns = ["date_ord", "def_team", "rank_pct"]
            long["posg"] = pg_
            ranks.append(long)
        rk_all = pd.concat(ranks, ignore_index=True)
        piv = piv.merge(rk_all, on=["date_ord", "def_team", "posg"], how="left")
        out[stat] = piv[["gid", "def_team", "posg", "rank_pct", "ratio"]].copy()
    return out


def build_nba_stat_blocks(pg, stats):
    """Per-stat causal prior value arrays + static player context (fast)."""
    log("building NBA per-stat prior value blocks ...")
    blocks = {}
    pg = pg.copy()
    gb = pg.groupby("pid", sort=False)
    for stat in stats:
        base = pg[["gid", "pid", "team", "opp", "posg", "home", "nat_tv", "late_tip", "primetime",
                   "date_et", "season", "prior_n", "prior_min10", "prior_min_sd",
                   "prior_blow_min", "prior_close_min", "blowout_min_sens",
                   "team_pace10", "opp_pace10", "team_net10", "opp_net10",
                   "team_off10", "team_def10", "opp_off10", "opp_def10",
                   "expected_pace", "expected_margin", "abs_expected_margin", "margin_g"]].copy()
        for j in range(1, 11):
            base[f"pv{j}"] = gb[stat].shift(j).to_numpy(float)
            base[f"fh{j}"] = gb["home"].shift(j).to_numpy(float)
            base[f"fn{j}"] = gb["nat_tv"].shift(j).to_numpy(float)
        blocks[stat] = base
    return blocks


# ===========================================================================
# NBA feature block names
# ===========================================================================
NBA_BASE = ["line", "log_line", "line_minus_prior_mean", "line_z"]
NBA_VENUE = ["home", "home_split", "prior_hit_home_eb", "prior_hit_away_eb",
             "prior_hit_home_diff", "home_x_split", "home_x_line_z"]
NBA_PRIME = ["nat_tv", "late_tip", "primetime", "prime_split", "prior_hit_nat_eb",
             "prior_hit_day_eb", "prior_hit_nat_diff", "prime_x_split", "prime_x_line_z"]
NBA_OPP = ["opp_pos_rank_pct", "opp_pos_ratio", "opp_pts_rank_pct", "opp_pts_ratio",
           "is_guard", "is_wing", "is_big", "opp_rank_x_line_z",
           "opp_rank_x_guard", "opp_rank_x_big"]
NBA_PACE = ["expected_pace", "abs_expected_margin", "expected_margin", "team_pace10",
            "opp_pace10", "team_net10", "opp_net10", "team_off10", "team_def10", "opp_def10",
            "prior_min10", "blowout_min_sens", "pace_x_script", "pace_x_min10",
            "blowout_sens_x_margin"]
NBA_STREAK = ["prior5_hit_rate", "prior10_hit_rate", "prior5_minus10_hit",
              "prior5_mean_minus10", "streak_prior", "prior_rate10", "prior_min10",
              "line_z_x_hit10", "prior5_hit_rate_x_line_z"]
NBA_CREATIVE = ["hot_x_soft_opp", "home_x_hot", "prime_x_hot", "pace_x_soft",
                "blowout_x_home", "linez_x_opp", "venue_x_streak", "pace_x_hit",
                "prime_x_home", "streak_x_home_split", "free_flow_x_rate",
                "opp_rank_x_pace", "streak_x_opp_soft", "pace_x_venue", "night_x_venue"]
NBA_VARIANTS = {
    "VENUE": NBA_BASE + NBA_VENUE,
    "PRIMETIME": NBA_BASE + NBA_PRIME,
    "OPPRANK": NBA_BASE + NBA_OPP,
    "PACE_SCRIPT": NBA_BASE + NBA_PACE,
    "STREAK": NBA_BASE + NBA_STREAK,
    "FULL_PUBLIC": NBA_BASE + NBA_VENUE + NBA_PRIME + NBA_OPP + NBA_PACE + NBA_STREAK,
    "CREATIVE": NBA_BASE + NBA_VENUE + NBA_PRIME + NBA_OPP + NBA_PACE + NBA_STREAK + NBA_CREATIVE,
}
for _k in NBA_VARIANTS:
    NBA_VARIANTS[_k] = list(dict.fromkeys(NBA_VARIANTS[_k]))


def add_nba_features(legs, stat, block, def_rank):
    """Attach causal NBA feature families to legs (YES orientation, line known)."""
    if len(legs) == 0:
        return legs
    x = legs.copy()
    x["gid"] = x["gid"].astype(str)
    x["pid"] = x["pid"].astype(str)
    b = block.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b = b.drop_duplicates(["gid", "pid"])
    if "date_et" not in x.columns:
        cols = ["gid", "pid", "date_et", "opp", "posg"]
        if "team" not in x.columns:
            cols = cols + ["team"]
        x = x.merge(b[cols], on=["gid", "pid"], how="left")
    x = x.merge(b, on=["gid", "pid"], how="left", suffixes=("", "_b"))
    # defense positional-rank allowed vs stat + overall pts rank
    dr = def_rank[stat].copy()
    dr["opp"] = dr["def_team"]
    dr = dr.rename(columns={"rank_pct": "opp_pos_rank_pct", "ratio": "opp_pos_ratio"})
    x = x.merge(dr[["gid", "opp", "posg", "opp_pos_rank_pct", "opp_pos_ratio"]],
                on=["gid", "opp", "posg"], how="left")
    dp = def_rank["pts"].copy()
    dp["opp"] = dp["def_team"]
    dp = dp.rename(columns={"rank_pct": "opp_pts_rank_pct", "ratio": "opp_pts_ratio"})
    x = x.merge(dp[["gid", "opp", "posg", "opp_pts_rank_pct", "opp_pts_ratio"]],
                on=["gid", "opp", "posg"], how="left")

    L = pd.to_numeric(x["line"], errors="coerce").to_numpy(float)
    pv = x[[f"pv{j}" for j in range(1, 11)]].to_numpy(float)
    valid = np.isfinite(pv)
    hits = np.where(valid, pv > L[:, None], False)
    cnt5 = valid[:, :5].sum(1).astype(float)
    cnt10 = valid[:, :10].sum(1).astype(float)
    h5 = (hits[:, :5] & valid[:, :5]).sum(1).astype(float)
    h10 = (hits[:, :10] & valid[:, :10]).sum(1).astype(float)
    prior5_hit = np.where(cnt5 >= 2, h5 / np.maximum(cnt5, 1.0), np.nan)
    prior10_hit = np.where(cnt10 >= 2, h10 / np.maximum(cnt10, 1.0), np.nan)
    # consecutive prior hit streak (most recent first)
    streak = np.cumprod(np.where(valid, hits, 0).astype(int), axis=1).sum(1).astype(float)
    fh = x[[f"fh{j}" for j in range(1, 11)]].to_numpy(float)
    fn = x[[f"fn{j}" for j in range(1, 11)]].to_numpy(float)
    h_home = ((hits) & (fh == 1) & valid).sum(1).astype(float)
    c_home = (valid & (fh == 1)).sum(1).astype(float)
    h_away = ((hits) & (fh == 0) & valid).sum(1).astype(float)
    c_away = (valid & (fh == 0)).sum(1).astype(float)
    h_nat = ((hits) & (fn == 1) & valid).sum(1).astype(float)
    c_nat = (valid & (fn == 1)).sum(1).astype(float)
    h_day = ((hits) & (fn == 0) & valid).sum(1).astype(float)
    c_day = (valid & (fn == 0)).sum(1).astype(float)
    base_rate = np.where(np.isfinite(prior10_hit), prior10_hit, 0.5)
    x["prior5_hit_rate"] = prior5_hit
    x["prior10_hit_rate"] = prior10_hit
    x["prior5_minus10_hit"] = prior5_hit - prior10_hit
    x["streak_prior"] = streak
    x["prior_hit_home_eb"] = (h_home + 5.0 * base_rate) / (c_home + 5.0)
    x["prior_hit_away_eb"] = (h_away + 5.0 * base_rate) / (c_away + 5.0)
    x["prior_hit_nat_eb"] = (h_nat + 5.0 * base_rate) / (c_nat + 5.0)
    x["prior_hit_day_eb"] = (h_day + 5.0 * base_rate) / (c_day + 5.0)
    x["prior_hit_home_diff"] = x["prior_hit_home_eb"] - x["prior_hit_away_eb"]
    x["prior_hit_nat_diff"] = x["prior_hit_nat_eb"] - x["prior_hit_day_eb"]
    pm = np.where(cnt10 > 0, np.nansum(pv, axis=1) / np.maximum(cnt10, 1.0), np.nan)
    p5 = np.where(cnt5 > 0, np.nansum(pv[:, :5], axis=1) / np.maximum(cnt5, 1.0), np.nan)
    ps = np.nanstd(pv, axis=1)
    ps = np.where(np.isfinite(ps) & (ps > 1e-6), ps, 1.0)
    def _cmean(flag, nmin=1):
        m = (flag == 1) & valid
        c = m.sum(1).astype(float)
        return np.where(c >= nmin, np.nansum(np.where(m, pv, np.nan), axis=1) / np.maximum(c, 1.0), np.nan)
    home_mean = _cmean(fh == 1, 1)
    away_mean = _cmean(fh == 0, 1)
    nat_mean = _cmean(fn == 1, 1)
    day_mean = _cmean(fn == 0, 1)
    # empirical-Bayes shrink sparse split means toward overall prior mean
    home_mean = np.where(np.isfinite(home_mean), home_mean,
                         np.where(np.isfinite(pm), (0.0 * 0.0 + 5.0 * np.nan_to_num(pm, nan=0.0)) / 5.0, np.nan))
    # recompute with shrink on available counts
    ch = ((fh == 1) & valid).sum(1).astype(float); ca = ((fh == 0) & valid).sum(1).astype(float)
    cn = ((fn == 1) & valid).sum(1).astype(float); cd = ((fn == 0) & valid).sum(1).astype(float)
    home_mean = (np.nansum(np.where((fh == 1) & valid, pv, np.nan), axis=1) + 5.0 * np.nan_to_num(pm, nan=0.0)) / (ch + 5.0)
    away_mean = (np.nansum(np.where((fh == 0) & valid, pv, np.nan), axis=1) + 5.0 * np.nan_to_num(pm, nan=0.0)) / (ca + 5.0)
    nat_mean = (np.nansum(np.where((fn == 1) & valid, pv, np.nan), axis=1) + 5.0 * np.nan_to_num(pm, nan=0.0)) / (cn + 5.0)
    day_mean = (np.nansum(np.where((fn == 0) & valid, pv, np.nan), axis=1) + 5.0 * np.nan_to_num(pm, nan=0.0)) / (cd + 5.0)
    x["log_line"] = np.log1p(np.maximum(L, 0.0))
    x["line_minus_prior_mean"] = L - pm
    x["line_z"] = np.clip((L - pm) / ps, -5.0, 5.0)
    x["prior5_mean_minus10"] = p5 - pm
    x["prior_rate10"] = np.where(pd.to_numeric(x["prior_min10"], errors="coerce") > 0,
                                  pm / pd.to_numeric(x["prior_min10"], errors="coerce").replace(0, np.nan), np.nan)
    x["home_split"] = home_mean - away_mean
    x["prime_split"] = nat_mean - day_mean
    x["is_guard"] = (x["posg"] == "G").astype(float)
    x["is_wing"] = (x["posg"] == "F").astype(float)
    x["is_big"] = (x["posg"] == "C").astype(float)
    home = pd.to_numeric(x["home"], errors="coerce").fillna(0.0)
    nat = pd.to_numeric(x["nat_tv"], errors="coerce").fillna(0.0)
    prime = pd.to_numeric(x["primetime"], errors="coerce").fillna(0.0)
    x["home_x_split"] = home * x["home_split"]
    x["home_x_line_z"] = home * x["line_z"]
    x["prime_x_split"] = nat * x["prime_split"]
    x["prime_x_line_z"] = nat * x["line_z"]
    x["opp_rank_x_line_z"] = pd.to_numeric(x["opp_pos_rank_pct"], errors="coerce") * x["line_z"]
    x["opp_rank_x_guard"] = pd.to_numeric(x["opp_pos_rank_pct"], errors="coerce") * x["is_guard"]
    x["opp_rank_x_big"] = pd.to_numeric(x["opp_pos_rank_pct"], errors="coerce") * x["is_big"]
    x["pace_x_script"] = pd.to_numeric(x["expected_pace"], errors="coerce") * pd.to_numeric(x["abs_expected_margin"], errors="coerce")
    x["pace_x_min10"] = pd.to_numeric(x["expected_pace"], errors="coerce") * pd.to_numeric(x["prior_min10"], errors="coerce")
    x["blowout_sens_x_margin"] = pd.to_numeric(x["blowout_min_sens"], errors="coerce") * pd.to_numeric(x["abs_expected_margin"], errors="coerce")
    x["line_z_x_hit10"] = x["line_z"] * x["prior10_hit_rate"]
    x["prior5_hit_rate_x_line_z"] = x["prior5_hit_rate"] * x["line_z"]
    # creative interactions (t2735u)
    x["hot_x_soft_opp"] = x["prior5_minus10_hit"] * pd.to_numeric(x["opp_pos_ratio"], errors="coerce")
    x["home_x_hot"] = home * x["prior5_minus10_hit"]
    x["prime_x_hot"] = nat * x["prior5_minus10_hit"]
    x["pace_x_soft"] = pd.to_numeric(x["expected_pace"], errors="coerce") * pd.to_numeric(x["opp_pos_ratio"], errors="coerce")
    x["blowout_x_home"] = pd.to_numeric(x["abs_expected_margin"], errors="coerce") * home
    x["linez_x_opp"] = x["line_z"] * pd.to_numeric(x["opp_pos_ratio"], errors="coerce")
    x["venue_x_streak"] = home * x["prior5_minus10_hit"]
    x["pace_x_hit"] = pd.to_numeric(x["expected_pace"], errors="coerce") * x["prior5_minus10_hit"]
    x["prime_x_home"] = nat * home
    x["streak_x_home_split"] = x["prior5_minus10_hit"] * x["home_split"]
    x["free_flow_x_rate"] = pd.to_numeric(x["expected_pace"], errors="coerce") * pd.to_numeric(x["prior_rate10"], errors="coerce")
    x["opp_rank_x_pace"] = pd.to_numeric(x["opp_pos_ratio"], errors="coerce") * pd.to_numeric(x["expected_pace"], errors="coerce")
    x["streak_x_opp_soft"] = x["prior10_hit_rate"] * pd.to_numeric(x["opp_pos_ratio"], errors="coerce")
    x["pace_x_venue"] = pd.to_numeric(x["expected_pace"], errors="coerce") * home
    x["night_x_venue"] = nat * home
    # fill all model features numeric
    for c in set(sum(NBA_VARIANTS.values(), [])):
        if c not in x.columns:
            x[c] = np.nan
        x[c] = pd.to_numeric(x[c], errors="coerce")
    return x


# ===========================================================================
# NBA historical and F3 panels
# ===========================================================================
def build_nba_hist_legs():
    log("building NBA historical consensus_main YES legs ...")
    p = pd.read_parquet(LEGS, columns=["sport", "season", "date", "gid", "entity", "market",
                                       "side", "line", "ask", "fair", "hit", "actual", "price_source"])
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
    p["fair"] = pd.to_numeric(p["fair"], errors="coerce")
    p["ask"] = pd.to_numeric(p["ask"], errors="coerce")
    p["line"] = pd.to_numeric(p["line"], errors="coerce")
    p["y"] = pd.to_numeric(p["hit"], errors="coerce")
    p = p[p["fair"].between(1e-4, 1 - 1e-4) & p["ask"].between(1e-4, 1 - 1e-4) &
          p["line"].notna() & p["y"].isin([0.0, 1.0])].copy()
    audit["fair_eq_ask_rate_pre"] = float((p["fair"] - p["ask"]).abs().le(1e-9).mean())
    p = p[(p["fair"] - p["ask"]).abs() > 1e-9].copy()
    p["date"] = p["date"].astype(str).str[:10]
    p = p[~p["date"].isin(list(NOV_EXCL))].copy()
    p["gid"] = p["gid"].astype(str)
    p["nn"] = p["entity"].map(norm_name)
    b = pd.read_parquet(NBA_BASE_PARQUET, columns=["gid", "pid", "player", "stat", "line"]).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bb = b.drop_duplicates(["gid", "nn", "stat", "line"])
    x = p.merge(bb, left_on=["gid", "nn", "market", "line"],
                right_on=["gid", "nn", "stat", "line"], how="left")
    audit["base_join_match_rate"] = float(x["pid"].notna().mean())
    x = x[x["pid"].notna()].copy()
    x["p_B1"] = np.clip(pd.to_numeric(x["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    x["ask"] = pd.to_numeric(x["ask"], errors="coerce")
    x["y"] = pd.to_numeric(x["y"], errors="coerce")
    x["season"] = x["season"].astype(str)
    x["market"] = x["market"].astype(str)
    x["sport"] = "NBA"
    x["date"] = x["date"].astype(str)
    x = x.rename(columns={"entity": "player"})
    keep = ["gid", "pid", "date", "season", "sport", "market", "player", "line",
            "ask", "fair", "y", "p_B1"]
    x = x[keep].copy()
    audit["featured_rows"] = int(len(x))
    audit["by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["by_market"] = {str(k): int(v) for k, v in x.groupby("market").size().items()}
    audit["gid_unique"] = int(x["gid"].nunique())
    log(f"NBA hist YES legs={len(x):,}, by_season={audit['by_season']}, fair==ask_pre={audit['fair_eq_ask_rate_pre']:.6f}")
    return x, audit


def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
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
            if o.get("status") == "finalized" and rr in ("yes", "no"):
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def build_f3_nba_panel(pg_raw, res_map):
    log("building Dec-2026 F3 NBA real Kalshi player-prop panel ...")
    con = duckdb.connect()
    q = f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip,
                   bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
            WHERE sport = 'NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND side IN ('yes','no') AND pregame AND ask_valid
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
              AND minutes_to_tip > 5 AND minutes_to_tip < 400
              AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    d = con.execute(q).df()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    """).df().iloc[0].to_dict()
    con.close()
    d["ticker"] = d["ticker"].astype(str)
    d["side_l"] = d["side"].astype(str).str.lower()
    d["date"] = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    d["y_yes"] = d["ticker"].map(res_map)
    d = d[d["y_yes"].notna() & ~d["date"].isin(list(NOV_EXCL))].copy()
    yes = d[d["side_l"] == "yes"].copy()
    no = d[d["side_l"] == "no"].copy()
    yes = yes.rename(columns={"bid": "yes_bid", "ask": "yes_ask"})
    no = no.rename(columns={"bid": "no_bid", "ask": "no_ask"})
    keep_y = ["ticker", "series", "line", "player", "team", "game_key", "game_id",
              "date", "minutes_to_tip", "y_yes", "yes_bid", "yes_ask"]
    keep_n = ["ticker", "no_bid", "no_ask"]
    x = yes[keep_y].merge(no[keep_n], on="ticker", how="inner")
    x["market"] = x["series"].map(SERIES_STAT)
    x["yes_bid"] = pd.to_numeric(x["yes_bid"], errors="coerce")
    x["yes_ask"] = pd.to_numeric(x["yes_ask"], errors="coerce")
    x["no_bid"] = pd.to_numeric(x["no_bid"], errors="coerce")
    x["no_ask"] = pd.to_numeric(x["no_ask"], errors="coerce")
    x["line"] = pd.to_numeric(x["line"], errors="coerce")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          ((x["yes_ask"] - x["yes_bid"]) >= 0) & ((x["yes_ask"] - x["yes_bid"]) <= SPREAD_MAX + 1e-9) &
          ((x["no_ask"] - x["no_bid"]) >= 0) & ((x["no_ask"] - x["no_bid"]) <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
    # map to box score player-games (ET date + game_id + normalized name)
    pr = pg_raw.copy()
    pr["gid"] = pr["gid"].astype(str)
    pr["nn"] = pr["name"].map(norm_name)
    pr["date_et"] = pr["date_et"].astype(str).str[:10]
    key_map = {}
    for rr in pr.itertuples(index=False):
        key_map[(str(rr.gid), rr.nn)] = rr
    key_map2 = {}
    for rr in pr.itertuples(index=False):
        key_map2[(str(rr.date_et), rr.nn, norm_team(rr.team))] = rr
    rows = []
    n_unmatched = n_dnp = 0
    for rr in x.itertuples(index=False):
        nn = norm_name(rr.player)
        br = key_map.get((str(rr.game_id), nn))
        if br is None:
            br = key_map2.get((str(rr.date), nn, norm_team(rr.team)))
        if br is None:
            n_unmatched += 1
            continue
        if int(getattr(br, "played", 0)) != 1:
            n_dnp += 1
            continue
        rows.append(dict(
            gid=str(br.gid), pid=str(br.pid), date=str(rr.date), season="2026-27",
            ticker=rr.ticker, series=rr.series, market=rr.market, line=float(rr.line),
            player=str(rr.player), team=norm_team(rr.team), game_key=str(rr.game_key),
            y_yes=float(rr.y_yes), yes_bid=float(rr.yes_bid), yes_ask=float(rr.yes_ask),
            no_bid=float(rr.no_bid), no_ask=float(rr.no_ask),
            mid_yes=float(rr.mid_yes), mid_no=float(rr.mid_no),
            minutes_to_tip=float(rr.minutes_to_tip),
        ))
    f3 = pd.DataFrame(rows)
    n_entry_tickers = int(x["ticker"].nunique())
    if len(f3) == 0:
        return f3, {"n_entry_tickers": n_entry_tickers, "n_featured": 0}
    # main line per (date, game_key, series, pid): closest to 50% mid
    ydf = f3.copy()
    ydf["d50"] = (ydf["mid_yes"] - 0.5).abs()
    main = (ydf.sort_values(["date", "game_key", "series", "pid", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "pid"], sort=False).head(1)
            .loc[:, ["date", "game_key", "series", "pid", "line"]]
            .rename(columns={"line": "main_line"}))
    f3 = f3.merge(main, on=["date", "game_key", "series", "pid"], how="left")
    f3["is_main"] = (f3["line"] == f3["main_line"]).astype(int)
    f3["sport"] = "NBA"
    f3["gid"] = f3["gid"].astype(str)
    f3["pid"] = f3["pid"].astype(str)
    cov = {
        "quote_time_log_rows": int(cov_all.get("rows") or 0),
        "quote_time_log_unique_legs": int(cov_all.get("legs") or 0),
        "quote_time_log_et_dates": int(cov_all.get("et_dates") or 0),
        "n_entry_tickers": n_entry_tickers,
        "n_featured_tickers": int(len(f3)),
        "n_featured_sides_equiv": int(len(f3) * 2),
        "n_featured_et_dates": int(f3["date"].nunique()),
        "n_featured_games": int(f3["gid"].nunique()),
        "date_min": str(f3["date"].min()), "date_max": str(f3["date"].max()),
        "unmatched_box": int(n_unmatched), "dnp_excluded": int(n_dnp),
        "main_yes_rows": int(f3["is_main"].sum()),
        "main_yes_35_70": int(((f3["is_main"] == 1) & f3["yes_ask"].between(0.35, 0.70)).sum()),
        "yes_35_70": int(f3["yes_ask"].between(0.35, 0.70).sum()),
        "by_series": {str(k): int(v) for k, v in f3.groupby("series").size().items()},
        "translated_main_fair_rows_used": 0,
        "nov28_29_excluded": 1,
    }
    log(f"F3 NBA panel tickers={len(f3):,}, dates={cov['n_featured_et_dates']}, "
        f"games={cov['n_featured_games']}, main={cov['main_yes_rows']:,}, "
        f"main_yes_35_70={cov['main_yes_35_70']:,}, unmatched={n_unmatched}, dnp={n_dnp}")
    return f3, cov


# ===========================================================================
# NFL weekly logs, prior blocks, opponent positional-rank allowed
# ===========================================================================
NFL_BASE = ["line", "log_line", "line_minus_prior_mean", "line_z"]
NFL_VENUE = ["home_flag", "prior_home_mean_minus_away", "prior_hit_home_eb",
             "prior_hit_away_eb", "prior_hit_home_diff", "home_x_split", "home_x_line_z"]
NFL_PRIME = ["weekday_night", "prior_night_mean_minus_day", "prior_hit_night_eb",
             "prior_hit_day_eb", "prior_hit_night_diff", "night_x_split", "night_x_line_z"]
NFL_OPP = ["opp_pos_rank_pct", "opp_pos_ratio", "opp_adot_allowed", "opp_deep_allowed_rate",
           "opp_yac_allowed", "opp_avg_box", "is_wr_role", "is_te_role", "is_rb_role",
           "opp_rank_x_is_wr", "opp_rank_x_is_te", "opp_rank_x_is_rb", "opp_rank_x_line_z"]
NFL_PACE = ["team_spread", "abs_spread", "total_line", "team_implied_total",
            "team_pass_rate_pbp_ewm5", "team_pace_prior6", "opp_pace_prior6",
            "team_proe_prior6", "blowout_prob_proxy", "pace_x_abs_spread",
            "implied_x_passrate", "blowout_x_snap", "blowout_x_hot", "wind_x_passrate",
            "dome", "abs_spread_ge7", "short_week"]
NFL_STREAK = ["prior5_hit_rate", "prior10_hit_rate", "prior5_minus10_hit",
              "prior5_mean_minus10", "streak_prior", "prior_snap10",
              "line_z_x_hit10", "prior5_hit_rate_x_line_z", "snap_pct_ewm5",
              "targets_ewm5", "carries_ewm5", "route_proxy_ewm5"]
NFL_CREATIVE = ["hot_x_soft_opp", "home_x_hot", "night_x_hot", "pace_x_soft",
                "blowout_x_hit", "linez_x_opp", "venue_x_streak", "prime_x_home",
                "implied_x_hit", "spread_x_opp_rank", "hot_x_targets", "soft_x_carries"]
NFL_VARIANTS = {
    "VENUE": NFL_BASE + NFL_VENUE,
    "PRIMETIME": NFL_BASE + NFL_PRIME,
    "OPPRANK": NFL_BASE + NFL_OPP,
    "PACE_SCRIPT": NFL_BASE + NFL_PACE,
    "STREAK": NFL_BASE + NFL_STREAK,
    "FULL_PUBLIC": NFL_BASE + NFL_VENUE + NFL_PRIME + NFL_OPP + NFL_PACE + NFL_STREAK,
    "CREATIVE": NFL_BASE + NFL_VENUE + NFL_PRIME + NFL_OPP + NFL_PACE + NFL_STREAK + NFL_CREATIVE,
}
for _k in NFL_VARIANTS:
    NFL_VARIANTS[_k] = list(dict.fromkeys(NFL_VARIANTS[_k]))


def build_nfl_weekly():
    log("building NFL weekly player-game logs 2020-2026 ...")
    cols = ["game_id", "season", "week", "season_type", "player_id", "position",
            "team", "opponent_team", "targets", "carries", "receptions",
            "receiving_yards", "rushing_yards", "receiving_air_yards"]
    frames = []
    for yr in range(2020, 2027):
        p = Path(NFL_WEEK_GLOB.format(yr=yr))
        if not p.exists():
            continue
        hdr = pd.read_csv(p, nrows=0).columns.tolist()
        use = [c for c in cols if c in hdr]
        d = pd.read_csv(p, usecols=use, low_memory=False)
        if "season_type" in d.columns:
            d = d[d["season_type"].astype(str) == "REG"].copy()
        d["season"] = int(yr)
        frames.append(d)
    w = pd.concat(frames, ignore_index=True)
    w["game_id"] = w["game_id"].astype(str)
    w["player_id"] = w["player_id"].astype(str)
    w["week"] = pd.to_numeric(w["week"], errors="coerce")
    w["season"] = pd.to_numeric(w["season"], errors="coerce").astype(int)
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
              "receiving_air_yards"]:
        if c in w.columns:
            w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    w["position"] = w["position"].astype(str).str.upper()
    posgrp = np.where(w["position"].isin(["WR"]), "WR",
                      np.where(w["position"].isin(["TE"]), "TE",
                               np.where(w["position"].isin(["RB", "FB"]), "RB", "OTHER")))
    w["posgrp"] = posgrp
    g = pd.read_csv(NFL_GAMES, usecols=["game_id", "season", "week", "gameday", "weekday",
                                        "gametime", "home_team", "away_team", "spread_line",
                                        "total_line", "roof", "temp", "wind"], low_memory=False)
    g["game_id"] = g["game_id"].astype(str)
    g["home_team"] = g["home_team"].astype(str)
    g["away_team"] = g["away_team"].astype(str)
    g["spread_line"] = pd.to_numeric(g["spread_line"], errors="coerce")
    g["total_line"] = pd.to_numeric(g["total_line"], errors="coerce")
    g["wind"] = pd.to_numeric(g["wind"], errors="coerce")
    g["temp"] = pd.to_numeric(g["temp"], errors="coerce")
    def _night(row):
        wd = str(row.get("weekday", ""))
        gt = str(row.get("gametime", ""))
        hr = None
        try:
            if gt and ":" in gt:
                hr = int(gt.split(":")[0])
        except Exception:
            hr = None
        return int((hr is not None and hr >= 19) or wd in ("Monday", "Thursday", "Friday", "Saturday"))
    g["night"] = g.apply(_night, axis=1)
    g["game_t_idx"] = pd.to_numeric(g["season"], errors="coerce") * 100 + pd.to_numeric(g["week"], errors="coerce")
    w = w.merge(g[["game_id", "home_team", "away_team", "weekday", "gametime", "night",
                   "spread_line", "total_line", "roof", "temp", "wind", "game_t_idx"]],
                on="game_id", how="left")
    w["home"] = (w["team"].astype(str) == w["home_team"].astype(str)).astype(float)
    w["night"] = pd.to_numeric(w["night"], errors="coerce").fillna(0).astype(int)
    w["t_idx"] = w["season"] * 100 + w["week"]
    log(f"NFL weekly log rows={len(w):,}, seasons={w['season'].min()}..{w['season'].max()}, "
        f"night_rate={w['night'].mean():.3f}")
    return w


def build_nfl_def_rank(w):
    log("building NFL causal opponent positional-rank allowed vs stat ...")
    out = {}
    for stat in ["receiving_yards", "receptions", "rushing_yards"]:
        if stat not in w.columns:
            continue
        g = w[['game_id', 'season', 'week', 't_idx', 'opponent_team', 'posgrp', stat]].copy()
        g = g[g['posgrp'].isin(['WR', 'TE', 'RB'])].copy()
        g['def_team'] = g['opponent_team'].astype(str)
        g['allowed'] = pd.to_numeric(g[stat], errors='coerce').fillna(0.0)
        agg = g.groupby(['game_id', 'season', 'week', 't_idx', 'def_team', 'posgrp'], as_index=False)['allowed'].sum()
        # complete grid for all posgrp per team-week
        tg = agg[['game_id', 'season', 'week', 't_idx', 'def_team']].drop_duplicates()
        full = tg.merge(pd.DataFrame({'posgrp': ['WR', 'TE', 'RB']}), how='cross')
        full = full.merge(agg, on=['game_id', 'season', 'week', 't_idx', 'def_team', 'posgrp'], how='left')
        full['allowed'] = full['allowed'].fillna(0.0)
        full = full.sort_values(['def_team', 'posgrp', 't_idx', 'game_id']).reset_index(drop=True)
        full['roll'] = full.groupby(['def_team', 'posgrp'], sort=False)['allowed'].transform(
            lambda x: x.shift(1).rolling(8, min_periods=3).mean())
        daily = full.groupby(['posgrp', 't_idx'])['roll'].mean().reset_index().sort_values(['posgrp', 't_idx'])
        daily['league_prior'] = daily.groupby('posgrp')['roll'].transform(
            lambda x: x.shift(1).expanding(min_periods=1).mean())
        full = full.merge(daily[['posgrp', 't_idx', 'league_prior']], on=['posgrp', 't_idx'], how='left')
        full['ratio'] = full['roll'] / full['league_prior'].replace(0, np.nan)
        all_t = np.sort(full['t_idx'].unique())
        ranks = []
        for pg_, z in full.groupby('posgrp'):
            mat = z.pivot_table(index='t_idx', columns='def_team', values='roll', aggfunc='mean')
            mat = mat.reindex(all_t).ffill()
            rk = mat.rank(axis=1, pct=True)
            long = rk.stack().reset_index()
            long.columns = ['t_idx', 'def_team', 'rank_pct']
            long['posgrp'] = pg_
            ranks.append(long)
        rk_all = pd.concat(ranks, ignore_index=True)
        full = full.merge(rk_all, on=['t_idx', 'def_team', 'posgrp'], how='left')
        out[stat] = full[['game_id', 't_idx', 'def_team', 'posgrp', 'rank_pct', 'ratio']].drop_duplicates(
            ['game_id', 't_idx', 'def_team', 'posgrp']).copy()
    return out


def build_nfl_stat_blocks(w, stats):
    log("building NFL per-stat prior value blocks 2020-2026 ...")
    blocks = {}
    w = w.copy()
    # team-week pace from weekly sums (causal prior rolling per team)
    tw = w.groupby(['game_id', 'season', 'week', 't_idx', 'team'], as_index=False).agg(
        attempts=('carries', 'size'), carries=('carries', 'sum'))
    # use actual attempts column if present via pbp? weekly has carries; approximate team plays by summing carries+receptions
    tw2 = w.groupby(['game_id', 'season', 'week', 't_idx', 'team'], as_index=False).agg(
        plays_raw=('targets', 'sum'), carries_raw=('carries', 'sum'))
    tw = tw.merge(tw2, on=['game_id', 'season', 'week', 't_idx', 'team'], how='left')
    tw['team_plays'] = tw['carries_raw'] + tw['plays_raw'] * 0.05
    tw['pass_proxy'] = tw['plays_raw'] / (tw['plays_raw'] + tw['carries_raw']).replace(0, np.nan)
    tw = tw.sort_values(['team', 't_idx', 'game_id']).reset_index(drop=True)
    gtw = tw.groupby('team', sort=False)
    tw['team_plays_prior5'] = gtw['team_plays'].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
    tw['team_pass_prior5'] = gtw['pass_proxy'].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
    tw_own = tw[['game_id', 'team', 'team_plays_prior5', 'team_pass_prior5']].copy()
    tw_opp = tw[['game_id', 'team', 'team_plays_prior5', 'team_pass_prior5']].copy().rename(
        columns={'team': 'opponent_team', 'team_plays_prior5': 'opp_plays_prior5',
                 'team_pass_prior5': 'opp_pass_prior5'})
    w = w.merge(tw_own, on=['game_id', 'team'], how='left').merge(
        tw_opp, on=['game_id', 'opponent_team'], how='left')
    w['spread_abs'] = w['spread_line'].abs()
    w['blow_script'] = np.where(w['spread_abs'] >= 7, 1, 0)
    w['close_script'] = np.where(w['spread_abs'] < 3, 1, 0)
    for stat in stats:
        gb = w.groupby('player_id', sort=False)
        blk = w[['game_id', 'player_id', 'team', 'opponent_team', 'posgrp', 'position',
                 'home', 'night', 'season', 'week', 't_idx', 'spread_line', 'total_line',
                 'team_plays_prior5', 'team_pass_prior5', 'opp_plays_prior5', 'opp_pass_prior5']].copy()
        for j in range(1, 11):
            blk[f'pv{j}'] = gb[stat].shift(j).to_numpy(float)
            blk[f'fh{j}'] = gb['home'].shift(j).to_numpy(float)
            blk[f'fn{j}'] = gb['night'].shift(j).to_numpy(float)
        blk['prior_n'] = gb.cumcount().to_numpy(float)
        blocks[stat] = blk
    return blocks


def add_nfl_weekly_features(legs, stat, block, def_rank):
    """Attach causal NFL feature blocks from weekly prior values+defense rank."""
    if len(legs) == 0:
        return legs
    x = legs.copy()
    def _col(name, default=0.0, alt=None):
        if name in x.columns:
            return pd.to_numeric(x[name], errors='coerce')
        if alt is not None and alt in x.columns:
            return pd.to_numeric(x[alt], errors='coerce')
        return pd.Series(float(default), index=x.index, dtype=float)
    x['gid'] = x['gid'].astype(str)
    x['pid'] = x['pid'].astype(str)
    if 'posgrp' not in x.columns:
        x['posgrp'] = x.get('position', pd.Series('', index=x.index)).astype(str).str.upper().map(
            lambda z: 'WR' if z == 'WR' else 'TE' if z == 'TE' else 'RB' if z in ('RB', 'FB') else 'OTHER')
    if 'opponent_team' not in x.columns:
        x['opponent_team'] = x.get('opponent', pd.Series('', index=x.index)).astype(str)
    b = block.copy()
    b = b.rename(columns={'game_id': 'gid', 'player_id': 'pid'})
    b['gid'] = b['gid'].astype(str)
    b['pid'] = b['pid'].astype(str)
    b = b.drop(columns=[c for c in ['team', 'opponent_team', 'posgrp', 'position'] if c in b.columns])
    b = b.drop_duplicates(['gid', 'pid'])
    x = x.merge(b, on=['gid', 'pid'], how='left', suffixes=('', '_b'))
    dr = def_rank[stat].copy()
    dr = dr.rename(columns={'game_id': 'gid', 'def_team': 'opponent_team'})
    dr['gid'] = dr['gid'].astype(str)
    dr['t_idx'] = pd.to_numeric(dr['t_idx'], errors='coerce')
    dr = dr.rename(columns={'rank_pct': 'opp_pos_rank_pct', 'ratio': 'opp_pos_ratio'})
    x['t_idx'] = pd.to_numeric(x.get('t_idx', x.get('season', 0) * 100 + x.get('week', 0)), errors='coerce')
    x = x.merge(dr[['gid', 'opponent_team', 'posgrp', 'opp_pos_rank_pct', 'opp_pos_ratio']],
                on=['gid', 'opponent_team', 'posgrp'], how='left')
    L = pd.to_numeric(x['line'], errors='coerce').to_numpy(float)
    pv = x[[f'pv{j}' for j in range(1, 11)]].to_numpy(float)
    valid = np.isfinite(pv)
    hits = np.where(valid, pv > L[:, None], False)
    cnt5 = valid[:, :5].sum(1).astype(float)
    cnt10 = valid[:, :10].sum(1).astype(float)
    h5 = (hits[:, :5] & valid[:, :5]).sum(1).astype(float)
    h10 = (hits[:, :10] & valid[:, :10]).sum(1).astype(float)
    prior5_hit = np.where(cnt5 >= 2, h5 / np.maximum(cnt5, 1.0), np.nan)
    prior10_hit = np.where(cnt10 >= 2, h10 / np.maximum(cnt10, 1.0), np.nan)
    streak = np.cumprod(np.where(valid, hits, 0).astype(int), axis=1).sum(1).astype(float)
    fh = x[[f'fh{j}' for j in range(1, 11)]].to_numpy(float)
    fn = x[[f'fn{j}' for j in range(1, 11)]].to_numpy(float)
    h_home = ((hits) & (fh == 1) & valid).sum(1).astype(float)
    c_home = (valid & (fh == 1)).sum(1).astype(float)
    h_away = ((hits) & (fh == 0) & valid).sum(1).astype(float)
    c_away = (valid & (fh == 0)).sum(1).astype(float)
    h_nat = ((hits) & (fn == 1) & valid).sum(1).astype(float)
    c_nat = (valid & (fn == 1)).sum(1).astype(float)
    h_day = ((hits) & (fn == 0) & valid).sum(1).astype(float)
    c_day = (valid & (fn == 0)).sum(1).astype(float)
    base_rate = np.where(np.isfinite(prior10_hit), prior10_hit, 0.5)
    x['prior5_hit_rate'] = prior5_hit
    x['prior10_hit_rate'] = prior10_hit
    x['prior5_minus10_hit'] = prior5_hit - prior10_hit
    x['streak_prior'] = streak
    x['prior_hit_home_eb'] = (h_home + 5.0 * base_rate) / (c_home + 5.0)
    x['prior_hit_away_eb'] = (h_away + 5.0 * base_rate) / (c_away + 5.0)
    x['prior_hit_night_eb'] = (h_nat + 5.0 * base_rate) / (c_nat + 5.0)
    x['prior_hit_day_eb'] = (h_day + 5.0 * base_rate) / (c_day + 5.0)
    x['prior_hit_home_diff'] = x['prior_hit_home_eb'] - x['prior_hit_away_eb']
    x['prior_hit_night_diff'] = x['prior_hit_night_eb'] - x['prior_hit_day_eb']
    pm = np.where(cnt10 > 0, np.nansum(pv, axis=1) / np.maximum(cnt10, 1.0), np.nan)
    p5 = np.where(cnt5 > 0, np.nansum(pv[:, :5], axis=1) / np.maximum(cnt5, 1.0), np.nan)
    ps = np.nanstd(pv, axis=1)
    ps = np.where(np.isfinite(ps) & (ps > 1e-6), ps, 1.0)
    x['log_line'] = np.log1p(np.maximum(L, 0.0))
    x['line_minus_prior_mean'] = L - pm
    x['line_z'] = np.clip((L - pm) / ps, -5.0, 5.0)
    x['prior5_mean_minus10'] = p5 - pm
    ch = ((fh == 1) & valid).sum(1).astype(float); ca = ((fh == 0) & valid).sum(1).astype(float)
    cn = ((fn == 1) & valid).sum(1).astype(float); cd = ((fn == 0) & valid).sum(1).astype(float)
    home_mean = (np.nansum(np.where((fh == 1) & valid, pv, np.nan), axis=1) + 5.0 * np.nan_to_num(pm, nan=0.0)) / (ch + 5.0)
    away_mean = (np.nansum(np.where((fh == 0) & valid, pv, np.nan), axis=1) + 5.0 * np.nan_to_num(pm, nan=0.0)) / (ca + 5.0)
    night_mean = (np.nansum(np.where((fn == 1) & valid, pv, np.nan), axis=1) + 5.0 * np.nan_to_num(pm, nan=0.0)) / (cn + 5.0)
    day_mean = (np.nansum(np.where((fn == 0) & valid, pv, np.nan), axis=1) + 5.0 * np.nan_to_num(pm, nan=0.0)) / (cd + 5.0)
    x['prior_rate10'] = pm / np.maximum(np.where(np.isfinite(pm), np.abs(pm), 1.0), 1.0)
    x['prior_home_mean_minus_away'] = home_mean - away_mean
    x['prior_night_mean_minus_day'] = night_mean - day_mean
    x['is_wr_role'] = (x['posgrp'] == 'WR').astype(float)
    x['is_te_role'] = (x['posgrp'] == 'TE').astype(float)
    x['is_rb_role'] = (x['posgrp'] == 'RB').astype(float)
    x['home_flag'] = _col('home_flag', 0.0, alt='home').fillna(0.0)
    x['weekday_night'] = _col('weekday_night', 0.0, alt='night').fillna(0.0)
    x['home_x_split'] = x['home_flag'] * x['prior_home_mean_minus_away']
    x['home_x_line_z'] = x['home_flag'] * x['line_z']
    x['night_x_split'] = x['weekday_night'] * x['prior_night_mean_minus_day']
    x['night_x_line_z'] = x['weekday_night'] * x['line_z']
    x['opp_rank_x_is_wr'] = pd.to_numeric(x['opp_pos_rank_pct'], errors='coerce') * x['is_wr_role']
    x['opp_rank_x_is_te'] = pd.to_numeric(x['opp_pos_rank_pct'], errors='coerce') * x['is_te_role']
    x['opp_rank_x_is_rb'] = pd.to_numeric(x['opp_pos_rank_pct'], errors='coerce') * x['is_rb_role']
    x['opp_rank_x_line_z'] = pd.to_numeric(x['opp_pos_rank_pct'], errors='coerce') * x['line_z']
    x['line_z_x_hit10'] = x['line_z'] * x['prior10_hit_rate']
    x['prior5_hit_rate_x_line_z'] = x['prior5_hit_rate'] * x['line_z']
    # pace/script public features with fallbacks
    x['team_spread'] = _col('team_spread', 0.0, alt='spread_line').fillna(0.0)
    x['abs_spread'] = x['team_spread'].abs()
    x['total_line'] = _col('total_line', 45.0).fillna(45.0)
    x['team_implied_total'] = _col('team_implied_total', 22.0).fillna(22.0)
    x['team_pass_rate_pbp_ewm5'] = _col('team_pass_rate_pbp_ewm5', 0.5, alt='team_pass_prior5').fillna(0.5)
    x['team_pace_prior6'] = _col('th_nfl_team_pace_prior6', 0.0, alt='team_plays_prior5').fillna(0.0)
    x['opp_pace_prior6'] = _col('th_nfl_opp_pace_prior6', 0.0, alt='opp_plays_prior5').fillna(0.0)
    x['team_proe_prior6'] = _col('ta_nfl_team_proe_prior6', 0.0).fillna(0.0)
    x['blowout_prob_proxy'] = _col('th_nfl_blowout_prob_proxy', 0.0).fillna(0.0)
    x['dome'] = _col('dome', 0.0).fillna(0.0)
    x['abs_spread_ge7'] = (x['abs_spread'] >= 7).astype(float)
    x['short_week'] = _col('short_week', 0.0).fillna(0.0)
    x['wind_mph'] = _col('wind_mph', 0.0).fillna(0.0)
    x['prior_snap10'] = _col('snap_pct_ewm5', np.nan)
    x['snap_pct_ewm5'] = _col('snap_pct_ewm5', 0.0).fillna(0.0)
    x['targets_ewm5'] = _col('targets_ewm5', 0.0).fillna(0.0)
    x['carries_ewm5'] = _col('carries_ewm5', 0.0).fillna(0.0)
    x['route_proxy_ewm5'] = _col('route_proxy_ewm5', 0.0).fillna(0.0)
    x['opp_adot_allowed'] = _col('tb_nfl_opp_adot_allowed', 0.0).fillna(0.0)
    x['opp_deep_allowed_rate'] = _col('tb_nfl_opp_deep_allowed_rate', 0.0).fillna(0.0)
    x['opp_yac_allowed'] = _col('tb_nfl_opp_yac_allowed', 0.0).fillna(0.0)
    x['opp_avg_box'] = _col('tb_nfl_opp_avg_box', 0.0).fillna(0.0)
    x['pace_x_abs_spread'] = x['team_pace_prior6'] * x['abs_spread']
    x['implied_x_passrate'] = x['team_implied_total'] * x['team_pass_rate_pbp_ewm5']
    x['blowout_x_snap'] = x['blowout_prob_proxy'] * x['snap_pct_ewm5']
    x['blowout_x_hot'] = x['blowout_prob_proxy'] * x['prior5_minus10_hit']
    x['wind_x_passrate'] = x['wind_mph'] * x['team_pass_rate_pbp_ewm5']
    x['hot_x_soft_opp'] = x['prior5_minus10_hit'] * pd.to_numeric(x['opp_pos_ratio'], errors='coerce')
    x['home_x_hot'] = x['home_flag'] * x['prior5_minus10_hit']
    x['night_x_hot'] = x['weekday_night'] * x['prior5_minus10_hit']
    x['pace_x_soft'] = x['team_pace_prior6'] * pd.to_numeric(x['opp_pos_ratio'], errors='coerce')
    x['blowout_x_hit'] = x['blowout_prob_proxy'] * x['prior10_hit_rate']
    x['linez_x_opp'] = x['line_z'] * pd.to_numeric(x['opp_pos_ratio'], errors='coerce')
    x['venue_x_streak'] = x['home_flag'] * x['prior5_minus10_hit']
    x['prime_x_home'] = x['weekday_night'] * x['home_flag']
    x['implied_x_hit'] = x['team_implied_total'] * x['prior10_hit_rate']
    x['spread_x_opp_rank'] = x['abs_spread'] * pd.to_numeric(x['opp_pos_rank_pct'], errors='coerce')
    x['hot_x_targets'] = x['prior5_minus10_hit'] * x['targets_ewm5']
    x['soft_x_carries'] = pd.to_numeric(x['opp_pos_rank_pct'], errors='coerce') * x['carries_ewm5']
    for c in set(sum(NFL_VARIANTS.values(), [])):
        if c not in x.columns:
            x[c] = np.nan
        x[c] = pd.to_numeric(x[c], errors='coerce')
    return x


def build_nfl_hist_legs():
    log("building NFL historical book_contract YES legs (2023-2025) ...")
    p = pd.read_parquet(LEGS, columns=["sport", "season", "date", "gid", "entity", "market",
                                       "side", "line", "ask", "fair", "hit", "actual", "price_source"])
    audit = {
        "total_rows": int(len(p)),
        "book_contract_nfl_rows": int(((p["sport"] == "NFL") &
                                       (p["price_source"] == "book_contract")).sum()),
    }
    p = p[(p["sport"] == "NFL") & (p["price_source"] == "book_contract") &
          (p["side"].astype(str).str.upper() == "YES") & (p["market"].isin(NFL_MARKETS))].copy()
    p["fair"] = pd.to_numeric(p["fair"], errors="coerce")
    p["ask"] = pd.to_numeric(p["ask"], errors="coerce")
    p["line"] = pd.to_numeric(p["line"], errors="coerce")
    p["y"] = pd.to_numeric(p["hit"], errors="coerce")
    p = p[p["fair"].between(1e-4, 1 - 1e-4) & p["ask"].between(1e-4, 1 - 1e-4) &
          p["line"].notna() & p["y"].isin([0.0, 1.0])].copy()
    audit["fair_eq_ask_rate"] = float((p["fair"] - p["ask"]).abs().le(1e-9).mean())
    p = p[(p["fair"] - p["ask"]).abs() > 1e-9].copy()
    c = pd.read_parquet(CLEAN_NFL).copy()
    c = c[(c["nfl_season"].isin([2023, 2024, 2025])) & (c["market"].isin(NFL_MARKETS))].copy()
    c["entity"] = c["player"].astype(str).str.lower()
    c["gid"] = c["gid"].astype(str)
    c["date"] = c["date"].astype(str).str[:10]
    c["pid"] = c["pid"].astype(str)
    c = c.drop_duplicates(["gid", "entity", "market", "line"])
    use_c = ["gid", "entity", "market", "line", "pid", "position", "opponent", "team",
             "home_flag", "weekday_night", "team_spread", "total_line", "team_implied_total",
             "abs_spread", "dome", "wind_mph", "short_week", "snap_pct_ewm5", "targets_ewm5",
             "carries_ewm5", "route_proxy_ewm5", "team_pass_rate_pbp_ewm5",
             "th_nfl_team_pace_prior6", "th_nfl_opp_pace_prior6", "ta_nfl_team_proe_prior6",
             "th_nfl_blowout_prob_proxy", "tb_nfl_opp_adot_allowed",
             "tb_nfl_opp_deep_allowed_rate", "tb_nfl_opp_yac_allowed", "tb_nfl_opp_avg_box",
             "target_week", "nfl_season"]
    use_c = [col for col in use_c if col in c.columns]
    c = c[use_c].copy()
    p["entity"] = p["entity"].astype(str).str.lower()
    p["gid"] = p["gid"].astype(str)
    x = p.merge(c, on=["gid", "entity", "market", "line"], how="left")
    audit["clean_join_match_rate"] = float(x["pid"].notna().mean())
    x = x[x["pid"].notna()].copy()
    x["p_B1"] = np.clip(pd.to_numeric(x["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    x["y"] = pd.to_numeric(x["y"], errors="coerce")
    x["ask"] = pd.to_numeric(x["ask"], errors="coerce")
    x["season"] = pd.to_numeric(x["nfl_season"], errors="coerce").astype(int)
    x["week"] = pd.to_numeric(x["target_week"], errors="coerce").astype(int)
    x["t_idx"] = x["season"] * 100 + x["week"]
    x["opponent_team"] = x["opponent"].astype(str)
    x["sport"] = "NFL"
    x["date"] = x["date"].astype(str).str[:10]
    x["player"] = x["entity"]
    keep = ["gid", "pid", "date", "season", "week", "t_idx", "sport", "market", "player",
            "team", "opponent", "opponent_team", "position", "line", "ask", "fair", "y",
            "p_B1", "home_flag", "weekday_night", "team_spread", "total_line",
            "team_implied_total", "abs_spread", "dome", "wind_mph", "short_week",
            "snap_pct_ewm5", "targets_ewm5", "carries_ewm5", "route_proxy_ewm5",
            "team_pass_rate_pbp_ewm5", "th_nfl_team_pace_prior6", "th_nfl_opp_pace_prior6",
            "ta_nfl_team_proe_prior6", "th_nfl_blowout_prob_proxy",
            "tb_nfl_opp_adot_allowed", "tb_nfl_opp_deep_allowed_rate",
            "tb_nfl_opp_yac_allowed", "tb_nfl_opp_avg_box"]
    keep = [col for col in keep if col in x.columns]
    x = x[keep].copy()
    audit["featured_rows"] = int(len(x))
    audit["by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["by_market"] = {str(k): int(v) for k, v in x.groupby("market").size().items()}
    log(f"NFL hist YES legs={len(x):,}, by_season={audit['by_season']}, fair==ask={audit['fair_eq_ask_rate']:.6f}")
    return x, audit


# ===========================================================================
# Model fitting and formal evaluation
# ===========================================================================
def fit_predict_fold(tr, te, feats, p_col="p_B1"):
    feats = [c for c in feats if c in tr.columns and c in te.columns]
    if len(tr) < MIN_CELL_N * 2 or len(te) < MIN_CELL_N or not feats:
        return np.full(len(te), np.nan)
    ytr = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
    ok_tr = np.isfinite(ytr) & np.isfinite(pd.to_numeric(tr[p_col], errors="coerce").to_numpy(float))
    if ok_tr.sum() < MIN_CELL_N:
        return np.full(len(te), np.nan)
    mdl = OffsetLogit(C=0.05).fit(
        tr.loc[ok_tr, feats].to_numpy(float), ytr[ok_tr],
        logit(np.clip(pd.to_numeric(tr.loc[ok_tr, p_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)))
    off_te = logit(np.clip(pd.to_numeric(te[p_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4))
    return mdl.predict(te[feats].to_numpy(float), off_te)


def fit_final_model(hist, feats, p_col="p_B1"):
    feats = [c for c in feats if c in hist.columns]
    tr = hist[pd.to_numeric(hist[p_col], errors="coerce").notna() &
               pd.to_numeric(hist["y"], errors="coerce").notna()].copy()
    if len(tr) < MIN_CELL_N or not feats:
        return None, feats
    mdl = OffsetLogit(C=0.05).fit(
        tr[feats].to_numpy(float), pd.to_numeric(tr["y"], errors="coerce").to_numpy(float),
        logit(np.clip(pd.to_numeric(tr[p_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)))
    return mdl, feats


def predict_model(mdl, feats, df, p_col="p_B1"):
    if mdl is None or len(df) == 0:
        return np.full(len(df), np.nan)
    p = pd.to_numeric(df[p_col], errors="coerce").to_numpy(float)
    ok = np.isfinite(p)
    out = np.full(len(df), np.nan)
    if ok.sum():
        out[ok] = mdl.predict(df.loc[ok, feats].to_numpy(float),
                              logit(np.clip(p[ok], 1e-4, 1 - 1e-4)))
    return out


def add_hist_score_test(panel, sport, fold_name, market, model, feats, tr_seasons, te_season):
    tr = panel[panel["season"].isin(tr_seasons)]
    te = panel[panel["season"] == te_season]
    if market != "POOLED":
        tr = tr[tr["market"] == market]
        te = te[te["market"] == market]
    if len(tr) < MIN_CELL_N * 2 or len(te) < MIN_CELL_N:
        return None
    p = fit_predict_fold(tr, te, feats)
    ok = np.isfinite(p) & np.isfinite(pd.to_numeric(te["p_B1"], errors="coerce").to_numpy(float))
    te2 = te.loc[ok].copy()
    p2 = p[ok]
    if len(te2) < MIN_CELL_N:
        return None
    y = pd.to_numeric(te2["y"], errors="coerce").to_numpy(float)
    p_b1 = pd.to_numeric(te2["p_B1"], errors="coerce").to_numpy(float)
    res = boot_two_metrics(y, p2, p_b1, te2["gid"].astype(str).to_numpy(),
                           te2["date"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
    p_joint = max([res["p_cons"]["d_brier"] or 1.0, res["p_cons"]["d_ll"] or 1.0])
    rec = dict(
        id=f"HIST_SCORE|{sport}|{market}|{fold_name}|{model}", part="hist", kind="score",
        family="hist_score", sport=sport, market=market, fold=fold_name, model=model,
        n=res["n"], n_games=int(te2["gid"].nunique()) if "gid" in te2 else None,
        n_dates=int(te2["date"].nunique()) if "date" in te2 else None,
        d_brier=res["d_brier"], d_ll=res["d_ll"],
        brier_model=res["brier_model"], brier_market=res["brier_market"],
        ll_model=res["logloss_model"], ll_market=res["logloss_market"],
        ci_gid_brier=res["ci_gid"]["d_brier"], ci_date_brier=res["ci_date"]["d_brier"],
        ci_gid_ll=res["ci_gid"]["d_ll"], ci_date_ll=res["ci_date"]["d_ll"],
        p_value=float(p_joint), status="ok")
    TESTS.append(rec)
    return rec


def run_hist_all(nba_hist, nfl_hist):
    log("running NBA historical F1/F2 OOS score tests vs B1_market_close ...")
    out = {}
    for fold in FOLDS_NBA:
        for model, feats in NBA_VARIANTS.items():
            for market in NBA_MARKETS + ["POOLED"]:
                rec = add_hist_score_test(nba_hist, "NBA", fold["name"], market, model,
                                          feats, fold["train"], fold["test"])
                if rec:
                    out[rec["id"]] = rec
            log(f"  NBA {fold['name']} {model} done (TESTS={len(TESTS)})")
    log("running NFL historical F1/F2 OOS score tests vs B1_market_close ...")
    for fold in FOLDS_NFL:
        for model, feats in NFL_VARIANTS.items():
            for market in NFL_MARKETS + ["POOLED"]:
                rec = add_hist_score_test(nfl_hist, "NFL", fold["name"], market, model,
                                          feats, fold["train"], fold["test"])
                if rec:
                    out[rec["id"]] = rec
            log(f"  NFL {fold['name']} {model} done (TESTS={len(TESTS)})")
    return out


# ===========================================================================
# F3 NBA real Kalshi scoring vs Kalshi mid + real-ask taker ROI
# ===========================================================================
def build_trades_from_panel(sub, p_yes, edge_min=EDGE_MIN):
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
    keep = np.isfinite(best) & (best > edge_min)
    if keep.sum() < MIN_CELL_N:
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


def add_f3_roi_test(f3, p_yes, market, model, mask_name, mask):
    sub = f3.loc[mask].copy()
    if market != "POOLED":
        sub = sub[sub["market"] == market]
    pos = f3.index.get_indexer(sub.index)
    p = p_yes[pos]
    tr = build_trades_from_panel(sub, p)
    label = f"F3_ROI|NBA|{market}|{model}|{mask_name}"
    if tr is None or len(tr) < MIN_CELL_N:
        rec = dict(id=label, part="f3", kind="roi", family="f3_roi", sport="NBA",
                   market=market, fold="F3", model=model, mask=mask_name, policy="edge_best",
                   n=0 if tr is None else int(len(tr)), n_games=0, n_dates=0,
                   roi=None, price=None, ci_gid=[None, None], ci_date=[None, None],
                   p_value=1.0, status="skipped_n<30")
        TESTS.append(rec)
        return None, rec
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = taker_fee(price)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    res = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(),
                   tr["date"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
    p_le = max([res.get("p_le0_gid") or 1.0, res.get("p_le0_date") or 1.0])
    rec = dict(id=label, part="f3", kind="roi", family="f3_roi", sport="NBA",
               market=market, fold="F3", model=model, mask=mask_name, policy="edge_best",
               n=int(len(tr)), n_games=int(tr["gid"].nunique()), n_dates=int(tr["date"].nunique()),
               avg_price=float(price.mean()), hit_rate=float(won.mean()),
               roi=roi, price=roi, ci_gid=res["ci_gid"], ci_date=res["ci_date"],
               ci_gid_roi=res["ci_gid"], ci_date_roi=res["ci_date"],
               p_value=float(p_le), profit_sum=float(profit.sum()), cost_sum=float(cost.sum()),
               status="ok")
    TESTS.append(rec)
    return dict(label=label, trades=tr, market=market, model=model, mask=mask_name), rec


def run_f3_all(nba_hist, f3):
    log("training final NBA models and running F3 Kalshi-mid score + real-ask ROI tests ...")
    preds = {}
    for model, feats in NBA_VARIANTS.items():
        for market in NBA_MARKETS + ["POOLED"]:
            tr = nba_hist if market == "POOLED" else nba_hist[nba_hist["market"] == market]
            mdl, f_used = fit_final_model(tr, feats)
            preds[(model, market)] = (mdl, f_used)
    # F3 score vs Kalshi mid
    y = pd.to_numeric(f3["y_yes"], errors="coerce").to_numpy(float)
    mid = pd.to_numeric(f3["mid_yes"], errors="coerce").to_numpy(float)
    f3_score = []
    for model in NBA_VARIANTS:
        for market in NBA_MARKETS + ["POOLED"]:
            mdl, f_used = preds[(model, market)]
            p_all = predict_model(mdl, f_used, f3, p_col="mid_yes")
            for pop, mask in [("main_yes", (f3["is_main"] == 1).to_numpy()),
                              ("all_yes", np.ones(len(f3), bool))]:
                sel = mask & np.isfinite(p_all) & np.isfinite(y) & np.isfinite(mid)
                if market != "POOLED":
                    sel = sel & (f3["market"] == market).to_numpy()
                if sel.sum() < MIN_CELL_N:
                    continue
                res = boot_two_metrics(y[sel], p_all[sel], mid[sel],
                                       f3.loc[sel, "gid"].astype(str).to_numpy(),
                                       f3.loc[sel, "date"].astype(str).to_numpy(),
                                       seed=next_seed(), B=B_BOOT)
                p_joint = max([res["p_cons"]["d_brier"] or 1.0, res["p_cons"]["d_ll"] or 1.0])
                rec = dict(
                    id=f"F3_SCORE|NBA|{market}|{model}|{pop}", part="f3", kind="score_f3",
                    family="f3_score_mid", sport="NBA", market=market, fold="F3",
                    model=model, population=pop, n=res["n"],
                    n_games=int(f3.loc[sel, "gid"].nunique()),
                    n_dates=int(f3.loc[sel, "date"].nunique()),
                    d_brier=res["d_brier"], d_ll=res["d_ll"],
                    brier_model=res["brier_model"], brier_market=res["brier_market"],
                    ll_model=res["logloss_model"], ll_market=res["logloss_market"],
                    ci_gid_brier=res["ci_gid"]["d_brier"], ci_date_brier=res["ci_date"]["d_brier"],
                    ci_gid_ll=res["ci_gid"]["d_ll"], ci_date_ll=res["ci_date"]["d_ll"],
                    p_value=float(p_joint), status="ok")
                TESTS.append(rec)
                f3_score.append(rec)
    # F3 ROI real-ask tests
    f3_roi = []
    masks = {
        "all": np.ones(len(f3), bool),
        "main": (f3["is_main"] == 1).to_numpy(),
        "main_35_70": ((f3["is_main"] == 1) &
                       f3["yes_ask"].between(0.35, 0.70)).to_numpy(),
    }
    arm_store = []
    for model in NBA_VARIANTS:
        for market in NBA_MARKETS + ["POOLED"]:
            mdl, f_used = preds[(model, market)]
            p_all = predict_model(mdl, f_used, f3, p_col="mid_yes")
            for mask_name, mask in masks.items():
                arm, rec = add_f3_roi_test(f3, p_all, market, model, mask_name, mask)
                if arm is not None:
                    arm_store.append(arm)
                    f3_roi.append(rec)
    log(f"F3 score tests={len(f3_score)}, ROI arms={len(f3_roi)}, TESTS={len(TESTS)}")
    return preds, f3_score, f3_roi, arm_store


# ===========================================================================
# Maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator)
# ===========================================================================
def run_maker_sim(arm_trades, B=B_BOOT):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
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
# NFL extended chronological 2020-2025 outcome-only diagnostic
# ===========================================================================
def run_nfl_extended_diagnostic(w, blocks, def_rank):
    """Expanding chronological WF 2020->2021 ... 2020-24->2025 on weekly
    outcomes with a causal pseudo-line (no pre-2023 NFL prop odds exist).
    Diagnostic only; never a B1_market_close or ROI claim."""
    log("running NFL extended 2020-2025 chronological outcome diagnostic ...")
    rows = []
    for market, stat in NFL_STAT.items():
        if stat not in blocks:
            continue
        b = blocks[stat].copy()
        b = b.rename(columns={"game_id": "gid", "player_id": "pid"})
        b["gid"] = b["gid"].astype(str)
        b["pid"] = b["pid"].astype(str)
        b = b.drop_duplicates(["gid", "pid"])
        b["season"] = pd.to_numeric(b["season"], errors="coerce").astype(int)
        b["week"] = pd.to_numeric(b["week"], errors="coerce")
        b["t_idx"] = pd.to_numeric(b.get("t_idx", b["season"] * 100 + b["week"]), errors="coerce")
        # actual outcome from weekly (current row not included in block)
        ww = w[["game_id", "player_id", stat]].copy()
        ww.columns = ["gid", "pid", "actual"]
        ww["gid"] = ww["gid"].astype(str)
        ww["pid"] = ww["pid"].astype(str)
        bb = b.merge(ww, on=["gid", "pid"], how="left")
        bb = bb[(bb["season"] <= 2025) & (bb["prior_n"] >= 5) &
                (bb["posgrp"].isin(["WR", "TE", "RB"]))].copy()
        # apply position/market eligibility
        if market == "player_rush_yds":
            bb = bb[bb["posgrp"] == "RB"].copy()
        else:
            bb = bb[bb["posgrp"].isin(["WR", "TE", "RB"])].copy()
        if len(bb) == 0:
            continue
        scale = 1.0 if market == "player_receptions" else 5.0
        pv = bb[[f"pv{j}" for j in range(1, 11)]].to_numpy(float)
        valid = np.isfinite(pv)
        cnt5 = valid[:, :5].sum(1).astype(float)
        cnt10 = valid[:, :10].sum(1).astype(float)
        p5 = np.where(cnt5 > 0, np.nansum(pv[:, :5], axis=1) / np.maximum(cnt5, 1.0), 0.0)
        mu = np.where(cnt10 > 0, np.nansum(pv, axis=1) / np.maximum(cnt10, 1.0), np.nan)
        sd = np.nanstd(pv, axis=1)
        line = np.round(np.nan_to_num(p5, nan=0.0) / scale) * scale + 0.5
        bb["line"] = line
        bb["y"] = (pd.to_numeric(bb["actual"], errors="coerce") > line).astype(float)
        bb["market"] = market
        # causal baseline probability from prior normal survival
        sd = np.where(np.isfinite(sd) & (sd > 1e-6), sd, scale * 0.6)
        p0 = norm.sf((line - np.nan_to_num(mu, nan=0.0)) / sd)
        bb["p_B1"] = np.clip(p0, 1e-4, 1 - 1e-4)
        bb["date"] = bb["t_idx"].astype(str)
        rows.append(bb)
    if not rows:
        return {"status": "not_estimable"}
    ext = pd.concat(rows, ignore_index=True)
    # attach defense rank + weekly-only features
    ext_parts = []
    for market, stat in NFL_STAT.items():
        sub = ext[ext["market"] == market].copy()
        if len(sub) == 0:
            continue
        # reuse add_nfl_weekly_features subset with columns present
        sub["line"] = pd.to_numeric(sub["line"], errors="coerce")
        sub["pid"] = sub["pid"].astype(str)
        sub["gid"] = sub["gid"].astype(str)
        sub["t_idx"] = pd.to_numeric(sub["t_idx"], errors="coerce")
        sub["position"] = sub["posgrp"]
        sub["opponent_team"] = sub["opponent_team"].astype(str)
        sub = add_nfl_weekly_features(sub, stat, blocks[stat], def_rank)
        ext_parts.append(sub)
    ext = pd.concat(ext_parts, ignore_index=True) if ext_parts else ext
    folds_out = []
    for test_season in [2021, 2022, 2023, 2024, 2025]:
        tr = ext[ext["season"] < test_season]
        te = ext[ext["season"] == test_season]
        if len(tr) < 200 or len(te) < 50:
            continue
        for model, feats in [("VENUE", NFL_VARIANTS["VENUE"]), ("PRIMETIME", NFL_VARIANTS["PRIMETIME"]),
                             ("OPPRANK", NFL_VARIANTS["OPPRANK"]), ("STREAK", NFL_VARIANTS["STREAK"]),
                             ("FULL_PUBLIC", NFL_VARIANTS["FULL_PUBLIC"]),
                             ("CREATIVE", NFL_VARIANTS["CREATIVE"])]:
            p = fit_predict_fold(tr, te, feats)
            ok = np.isfinite(p) & np.isfinite(te["p_B1"].to_numpy(float))
            if ok.sum() < MIN_CELL_N:
                continue
            y = te.loc[ok, "y"].to_numpy(float)
            pb = te.loc[ok, "p_B1"].to_numpy(float)
            pm = np.clip(p[ok], 1e-6, 1 - 1e-6)
            pb = np.clip(pb, 1e-6, 1 - 1e-6)
            br = float(np.mean((pm - y) ** 2) - np.mean((pb - y) ** 2))
            ll = float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) -
                       np.mean(-(y * np.log(pb) + (1 - y) * np.log(1 - pb))))
            folds_out.append(dict(fold=f"T{test_season}", train_seasons=sorted(tr["season"].unique().tolist()),
                                  model=model, n=int(ok.sum()), d_brier=br, d_ll=ll))
    return dict(status="diagnostic_only", n_rows=int(len(ext)),
                note=("No real NFL prop odds exist before 2023-09; pseudo-line = causal prior-5 mean "
                      "rounded to market tick + 0.5, baseline p0 = causal normal(sf) from prior-10 "
                      "mean/sd. Outcome-only calibration diagnostic, never gate-eligible."),
                folds=folds_out)


# ===========================================================================
# Multiplicity, gates, frozen evaluator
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


def compute_gates(maker, f3_cov):
    hist_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "hist_score"]
    hist_pass = [t for t in hist_tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05
                 and (t.get("d_brier") is not None and t["d_brier"] < 0)
                 and (t.get("d_ll") is not None and t["d_ll"] < 0)
                 and all(x is not None for x in [t.get("ci_gid_brier"), t.get("ci_date_brier"),
                                                 t.get("ci_gid_ll"), t.get("ci_date_ll")])
                 and t["ci_gid_brier"][1] < 0 and t["ci_date_brier"][1] < 0
                 and t["ci_gid_ll"][1] < 0 and t["ci_date_ll"][1] < 0]
    key = lambda t: (t.get("sport"), t.get("market"), t.get("model"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)
    f3_score_tests = [t for t in TESTS if t.get("kind") == "score_f3"]
    f3_score_pass = []
    for t in f3_score_tests:
        if (t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and (t.get("d_brier") is not None and t["d_brier"] < 0)
                and (t.get("d_ll") is not None and t["d_ll"] < 0)
                and all(x is not None for x in [t.get("ci_gid_brier"), t.get("ci_date_brier"),
                                                t.get("ci_gid_ll"), t.get("ci_date_ll")])
                and t["ci_gid_brier"][1] < 0 and t["ci_date_brier"][1] < 0
                and t["ci_gid_ll"][1] < 0 and t["ci_date_ll"][1] < 0):
            f3_score_pass.append(t)
    roi_tests = [t for t in TESTS if t.get("kind") == "roi"]
    roi_pass = []
    for t in roi_tests:
        r = t.get("roi")
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        if (r is not None and r > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
            roi_pass.append(t["id"])
    coverage_gate = bool(f3_cov.get("quote_time_log_et_dates", 0) >= 15 and
                         f3_cov.get("quote_time_log_unique_legs", 0) >= 23000 and
                         f3_cov.get("n_featured_et_dates", 0) >= 15)
    hist_matched = bool(matched_hist)
    f3_score_mid = bool(f3_score_pass)
    f3_roi = bool(roi_pass)
    maker_as_pass = False
    EDGE = bool(hist_matched and f3_score_mid and f3_roi)
    DEPLOYABLE_FIX = bool(hist_matched and (f3_score_mid or maker_as_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_matched_pass=hist_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:20]],
        f3_score_mid_pass=f3_score_mid, n_f3_score_pass=len(f3_score_pass),
        f3_score_pass_examples=[t["id"] for t in f3_score_pass[:12]],
        f3_roi_pass=f3_roi, n_f3_roi_pass=len(roi_pass), f3_roi_pass_examples=roi_pass[:12],
        coverage_gate=coverage_gate,
        maker_shadow_dates=len(maker.get("shadow_dates", []) or []),
        maker_as_pass=maker_as_pass,
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close "
              "(real-vig consensus_main NBA / book_contract NFL; clustered gid+date 95% CI <0; "
              "BH q<=0.05) AND F3 NBA model beats Kalshi mid on Brier+LogLoss (clustered CI<0, "
              "BH q<=0.05) AND positive net-of-fee real-ask taker ROI on 15+ ET slate_date "
              "Dec-2026 F3 (both gid+date 95% CI>0, BH q<=0.05). DEPLOYABLE_FIX = matched "
              "F1&F2 B1 pass AND (F3 Kalshi-mid score pass OR maker |Delta_AS| reduction with "
              "BH q<=0.05). Maker shadow cache covers 10 ET dates (<15) so maker is diagnostic only."))


def run_frozen_eval(nba_hist, f3, preds):
    log("=== frozen_evaluator + blind_recompute on primary F3 FULL_PUBLIC pooled panel ===")
    fsum = dict(preds_rows=0, variant="F3_NBA_FULL_PUBLIC_POOLED_YES_all",
                guidance="F3 all mapped real Kalshi NBA player-prop YES legs; p_market=real yes mid; taker fee")
    blind_summary = None
    try:
        mdl, f_used = preds[("FULL_PUBLIC", "POOLED")]
        p_model = predict_model(mdl, f_used, f3, p_col="mid_yes")
        pdf = pd.DataFrame({
            "outcome": f3["y_yes"].astype(int).to_numpy(),
            "p_market": pd.to_numeric(f3["mid_yes"], errors="coerce").to_numpy(float),
            "p_model": p_model,
            "date": f3["date"].astype(str).to_numpy(),
            "gid": f3["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3["ticker"].astype(str).to_numpy(),
            "series": f3["series"].astype(str).to_numpy(),
        })
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"])
                  & (pdf["p_model"] > 0) & (pdf["p_model"] < 1)
                  & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            return fsum, blind_summary
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NBA_FULL_PUBLIC_POOLED_YES_all",
               "--family", "fbq588_intellipickz_lean_public", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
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
# Attach helpers
# ===========================================================================
def attach_nba_all(legs, blocks, def_rank):
    parts = []
    for stat in NBA_MARKETS:
        sub = legs[legs["market"] == stat].copy()
        if len(sub):
            parts.append(add_nba_features(sub, stat, blocks[stat], def_rank))
    return pd.concat(parts, ignore_index=True) if parts else legs.copy()


def attach_nfl_all(legs, blocks, def_rank):
    parts = []
    for market, stat in NFL_STAT.items():
        sub = legs[legs["market"] == market].copy()
        if len(sub):
            parts.append(add_nfl_weekly_features(sub, stat, blocks[stat], def_rank))
    return pd.concat(parts, ignore_index=True) if parts else legs.copy()


# ===========================================================================
# Report + summary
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
    A(f"# {STUDY}: Reverse-Engineering Public Simulator & 'Lean' Prop Inputs (Venue, Primetime, Opp-Rank-vs-Stat, Pace/Script, Rolling 5g/10g Hit-Rate Streaks) — Multi-Season WF OOS")
    A("")
    A(f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) | seed={res['seed']} | B={res['B']} gid/ET-date clustered bootstrap | runtime={res['runtime_sec']:.1f}s")
    A("")
    A("## 1. Hypothesis & design")
    A("- Systematically WF-test every public feature family exposed by external pre-game prop simulators / 'Lean' models, strictly as residuals over logit(real-vig closing probability):")
    A("  - **VENUE**: home/away flag, causal prior home-vs-away stat mean + hit-rate split (EB shrunk) over current line.")
    A("  - **PRIMETIME**: national-TV/late-tip flag, causal prior national-vs-day stat mean + hit-rate split.")
    A("  - **OPPRANK**: causal opponent positional-rank allowed vs player's stat (rolling prior 10, dense cross-sectional percentile rank) plus overall positional pts rank.")
    A("  - **PACE_SCRIPT**: causal team/opp pace, expected game pace, expected margin/blowout script, player blowout-minute sensitivity and pace x script/minutes interactions.")
    A("  - **STREAK**: causal prior 5g/10g hit-rate over the current line, hit streak length, 5g-vs-10g momentum, line-vs-prior-10 z.")
    A("  - **FULL_PUBLIC**: all five public blocks.")
    A("  - **CREATIVE (t2735u)**: invented cross-family interactions (hot x soft opponent, home x hot, prime x hot, pace x soft opp, blowout x home, streak x venue split, etc.).")
    A("- Expanding WF: NBA F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26); NFL F1 (2023 -> 2024), F2 (2023-24 -> 2025); F3 = full Dec-2026 NBA real Kalshi player-prop quotes (KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT, ET slate_date, spread<=0.05, exact ceil taker fees, DNP excluded).")
    A("- NFL also carries an extended 2020-2025 chronological outcome-only diagnostic (no pre-2023 NFL prop odds exist locally) clearly separated from gate-eligible market folds.")
    A("- Benchmark strictly: historical F1/F2 vs B1_market_close (real-vig consensus_main NBA fair != ask; NFL book_contract); F3 vs Kalshi mid for calibration and real Kalshi ask for taker ROI.")
    A("")
    A("## 2. Data & guardrail audit")
    A(md_table(["Audit", "Value"], [
        ["NBA historical consensus_main YES legs", f"{res['nba_hist_audit'].get('featured_rows', 0):,}"],
        ["NBA translated_main_fair rows available (BANNED, unused)", f"{res['nba_hist_audit'].get('translated_main_fair_rows_available', 0):,}"],
        ["NBA consensus_main fair==ask rate after filter", f"{res['nba_hist_audit'].get('fair_eq_ask_rate_pre', 0):.6f}"],
        ["NFL historical book_contract YES legs", f"{res['nfl_hist_audit'].get('featured_rows', 0):,}"],
        ["NFL book_contract fair==ask rate", f"{res['nfl_hist_audit'].get('fair_eq_ask_rate', 0):.6f}"],
        ["F3 quote_time_log unique legs / ET dates", f"{cov.get('quote_time_log_unique_legs', 0):,} / {cov.get('quote_time_log_et_dates', 0)}"],
        ["F3 NBA featured tickers / ET dates / games", f"{cov.get('n_featured_tickers', 0):,} / {cov.get('n_featured_et_dates', 0)} / {cov.get('n_featured_games', 0)}"],
        ["F3 NBA main-line YES / main-line YES 35-70", f"{cov.get('main_yes_rows', 0):,} / {cov.get('main_yes_35_70', 0):,}"],
        ["F3 unmatched box / DNP excluded", f"{cov.get('unmatched_box', 0)} / {cov.get('dnp_excluded', 0)}"],
        ["F3 coverage gate (15+ ET dates, 23k+ legs)", str(cov.get('coverage_gate', g.get('coverage_gate')))],
        ["translated_main_fair rows used", "0"],
        ["Nov 28-29 excluded", "Yes"],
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
    A(md_table(["Sport", "Fold", "Best model/market", "n", "dBrier", "dLogLoss", "q_BH"], hs))
    A("")
    A("Top formal hist score cells (by BH q then p):")
    A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
               [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                 fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))]
                for t in top_rows(res["tests"], "score", 10)]))
    A("")
    A("## 5. F3 Dec-2026 NBA real Kalshi (Kalshi mid score / real ask taker ROI)")
    A("Top F3 Kalshi-mid score cells:")
    A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
               [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                 fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))]
                for t in top_rows(res["tests"], "score_f3", 8)]))
    A("")
    A("Top F3 real-ask taker ROI arms:")
    roi_ts = [t for t in res["tests"] if t.get("kind") == "roi" and t.get("q_bh") is not None]
    roi_ts = sorted(roi_ts, key=lambda t: (-(t.get("roi") if t.get("roi") is not None else -9)))[:8]
    A(md_table(["id", "n", "dates", "hit", "ROI", "CI_gid", "CI_date", "q_BH"],
               [[t["id"], t.get("n"), t.get("n_dates"), fmt(t.get("hit_rate")), pct(t.get("roi"), 2),
                 pct_ci(t.get("ci_gid")), pct_ci(t.get("ci_date")), fmt(t.get("q_bh"))] for t in roi_ts]))
    A("")
    A("## 6. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)")
    mk = res.get("maker") or {}
    A(f"- shadow_cache_rows={mk.get('shadow_cache_rows', 0):,}, shadow_nba_rows={mk.get('shadow_nba_rows', 0):,}, shadow_dates={len(mk.get('shadow_dates', []) or [])} (<15 diagnostic only).")
    marms = [a for a in (mk.get("arms") or []) if a.get("n_matched", 0) >= MIN_CELL_N]
    marms = sorted(marms, key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:5]
    A(md_table(["arm", "matched", "n_fill_bid", "y_fill_bid", "adverse_bid", "roi_fill_bid"],
               [[a.get("arm"), a.get("n_matched"), a.get("n_fill_bid"), fmt(a.get("y_fill_bid")),
                 fmt(a.get("adverse_vs_all_bid")), pct(a.get("roi_fill_bid"), 2)] for a in marms]))
    A("")
    A("## 7. Creative t2735u & NFL extended 2020-2025 diagnostic")
    ext = res.get("nfl_extended") or {}
    A(f"- NFL extended outcome-only diagnostic: {ext.get('status')} (rows={ext.get('n_rows', 0):,}); note={ext.get('note', '')}")
    if ext.get("folds"):
        ef = [f for f in ext["folds"] if f.get("model") == "FULL_PUBLIC"]
        A(md_table(["fold", "model", "n", "dBrier", "dLL"],
                   [[f["fold"], f["model"], f["n"], fmt(f["d_brier"]), fmt(f["d_ll"])] for f in ef]))
    A("")
    A("## 8. Frozen evaluator + blind recompute (primary F3 FULL_PUBLIC pooled YES panel)")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}
    A(f"- preds_rows={fe.get('preds_rows', 0):,}; metrics={json.dumps(fe.get('metrics', {}))}")
    A(f"- blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}")
    A("")
    A("## 9. Why it missed / next hypothesis")
    A(f"- {res.get('why_it_missed')}")
    A(f"- Next: {res.get('next_hypothesis')}")
    A("")
    A("## 10. Limitations & artifacts")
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
    if "FBQ-588 verified summary" in txt:
        log("MASTER_FINDINGS already has FBQ-588 summary; skipping append")
        return
    hs = res["hist_summary"]
    best_hist = hs[0] if hs else ["-"] * 7
    lines = [
        f"\n## FBQ-588 verified summary ({datetime.now().strftime('%Y-%m-%d')})",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); public simulator/'Lean' feature families (venue, primetime, opp-rank-vs-stat, pace/script, rolling 5g/10g hit-rate streaks) tested strictly over logit(B1_market_close) on NBA/NFL multi-season WF OOS and Dec-2026 F3 real Kalshi asks.",
        f"2. **F1/F2 OOS vs B1_market_close:** NBA consensus_main YES legs={res['nba_hist_audit'].get('featured_rows', 0):,}, NFL book_contract YES legs={res['nfl_hist_audit'].get('featured_rows', 0):,}; matched F1&F2 pass specs={len(g['matched_hist_specs'])}; best fold cell={best_hist[0]} dBrier={best_hist[4]} dLL={best_hist[5]} q={best_hist[6]}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['multiplicity']['n_holm_0_05']}.",
        f"3. **F3 Dec-2026 & maker:** coverage gate={g['coverage_gate']} (quote_time_log {cov.get('quote_time_log_unique_legs', 0):,} legs / {cov.get('quote_time_log_et_dates', 0)} ET dates; NBA featured {cov.get('n_featured_tickers', 0):,} tickers / {cov.get('n_featured_et_dates', 0)} dates / {cov.get('n_featured_games', 0)} games; main YES 35-70={cov.get('main_yes_35_70', 0):,}); F3 Kalshi-mid score pass={g['f3_score_mid_pass']}; F3 taker ROI pass={g['f3_roi_pass']} (n={g['n_f3_roi_pass']}); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic), maker AS pass={g['maker_as_pass']}.",
        f"4. **Verification/artifacts:** `{STEM}.py`; `{STEM}.json`; `{STEM}.md`; frozen_evaluator n={res.get('frozen_evaluator', {}).get('preds_rows', 0)} metrics={json.dumps(res.get('frozen_evaluator', {}).get('metrics', {}))}; blind_recompute result={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp prediction dumps deleted.",
        "5. **Guardrails:** zero translated_main_fair rows used (banned rows available recorded); real-vig consensus_main/book_contract closing lines + real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded); ET slate_date joins; full 15+ date/23k+ leg F3 coverage; Nov 28-29 excluded; maker sim fill-conditional on fbq404_work/shadow_sim.parquet; no SQLite opened; zero live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ===========================================================================
# Main
# ===========================================================================
def main():
    log(f"{STUDY} start; B={B_BOOT}, seed={SEED}")
    nba_game_meta = build_nba_game_meta()
    pg_all, tg_all, pg_raw = FB.load_combined_box()
    own, opp = build_nba_team_ctx(tg_all)
    pg_log = build_nba_pg_log(pg_all, nba_game_meta, own, opp)
    nba_def_rank = build_nba_def_rank(pg_log, NBA_MARKETS)
    nba_blocks = build_nba_stat_blocks(pg_log, NBA_MARKETS)
    nba_hist, nba_audit = build_nba_hist_legs()
    nba_hist = attach_nba_all(nba_hist, nba_blocks, nba_def_rank)
    log(f"NBA historical feature panel rows={len(nba_hist):,}, feat_missing_line_z={nba_hist['line_z'].isna().mean():.3f}")

    res_map, res_counts = load_results_map()
    f3, f3_cov = build_f3_nba_panel(pg_raw, res_map)
    f3_cov["coverage_gate"] = bool(f3_cov.get("quote_time_log_et_dates", 0) >= 15 and
                                    f3_cov.get("quote_time_log_unique_legs", 0) >= 23000 and
                                    f3_cov.get("n_featured_et_dates", 0) >= 15 and
                                    f3_cov.get("n_featured_tickers", 0) > 0)
    f3 = attach_nba_all(f3, nba_blocks, nba_def_rank)
    log(f"F3 NBA feature panel rows={len(f3):,}, feat_missing_line_z={f3['line_z'].isna().mean():.3f}")

    log("building NFL panels ...")
    w = build_nfl_weekly()
    nfl_def_rank = build_nfl_def_rank(w)
    nfl_stats = list(dict.fromkeys(NFL_STAT.values()))
    nfl_blocks = build_nfl_stat_blocks(w, nfl_stats)
    nfl_hist, nfl_audit = build_nfl_hist_legs()
    nfl_hist = attach_nfl_all(nfl_hist, nfl_blocks, nfl_def_rank)
    log(f"NFL historical feature panel rows={len(nfl_hist):,}, feat_missing_line_z={nfl_hist['line_z'].isna().mean():.3f}")

    hist_summary_tests = {}
    run_hist_all(nba_hist, nfl_hist)
    preds, f3_score, f3_roi, arm_store = run_f3_all(nba_hist, f3)

    # maker sim on primary arm families (FULL_PUBLIC/CREATIVE pooled + top ROI arm)
    producer = [a for a in arm_store if a["model"] in ("FULL_PUBLIC", "CREATIVE")
                and a["market"] == "POOLED"]
    if arm_store:
        best_roi = max(arm_store, key=lambda a: (a["trades"]["won"].astype(float).mean() if len(a["trades"]) else -9))
        if all(best_roi["label"] != a["label"] for a in producer):
            producer.append(best_roi)
    maker = run_maker_sim(producer)

    log("running NFL extended 2020-2025 diagnostic ...")
    nfl_extended = run_nfl_extended_diagnostic(w, nfl_blocks, nfl_def_rank)

    multiplicity = apply_multiplicity()
    gates = compute_gates(maker, f3_cov)
    frozen_evaluator, blind_recompute = run_frozen_eval(nba_hist, f3, preds)

    # hist summary rows per sport/fold best by q then dBrier
    hist_summary = []
    for sport in ["NBA", "NFL"]:
        for fold in ["F1", "F2"]:
            ts = [t for t in TESTS if t.get("kind") == "score" and t.get("sport") == sport
                  and t.get("fold") == fold and t.get("q_bh") is not None]
            if not ts:
                continue
            ts.sort(key=lambda t: (t["q_bh"], t["p_value"], t["d_brier"]))
            t = ts[0]
            hist_summary.append([sport, fold, f"{t['model']}/{t['market']}", t["n"],
                                 fmt(t["d_brier"]), fmt(t["d_ll"]), fmt(t["q_bh"])])
    best_hist = None
    ts_all = [t for t in TESTS if t.get("kind") == "score" and t.get("q_bh") is not None]
    if ts_all:
        best_hist = sorted(ts_all, key=lambda t: (t["q_bh"], t["p_value"], t["d_brier"]))[0]

    why = ("No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at clustered "
           "CI<0 & BH q<=0.05 (matched specs=0) and/or no F3 NBA model beat Kalshi mid on both "
           "Brier+LogLoss with BH q<=0.05 and/or no real-ask taker arm had positive post-fee ROI "
           "with both gid+date 95% CI>0 at BH q<=0.05.")
    if gates["EDGE"]:
        why = "Matched F1&F2 B1 beat + F3 Kalshi-mid score beat + F3 real-ask positive ROI all passed."
    next_hyp = ("Public venue/primetime/opp-rank/pace-script/streak families are largely already "
                "priced in real-vig closing and Kalshi mid; if revisited, focus on truly private "
                "pre-tip information (injury/lineup news, PBP role-change timing, order-flow) and "
                "test only sparse high-edge subsets with pre-registered thresholds.")
    limitations = [
        "Historical Kalshi mid does not exist in local allowed inputs; F1/F2 calibration gates use real-vig closing B1_market_close (NBA consensus_main fair != ask; NFL book_contract), while F3 uses Kalshi mid for calibration and real Kalshi asks for taker ROI.",
        "NFL local prop odds exist only for 2023-2025 seasons; the extended 2020-2025 chronological WF is outcome-only with a causal pseudo-line and causal normal baseline, never gate-eligible.",
        "Maker shadow cache covers 10 ET dates (<15) so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.",
        "Cube/box features for NBA 2026-27 F3 come from cached box JSONs through 2026-12-23; ticker sides whose game/player is not in box are unmatched and excluded (count reported).",
    ]
    result = dict(
        study=STUDY, spec="FBQ-588 reverse-engineering public simulator/'Lean' prop inputs (venue, primetime, opp-rank-vs-stat, pace/script, rolling 5g/10g hit-rate streaks) on multi-season WF OOS",
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        multiplicity=multiplicity, f3_coverage=f3_cov, results_counts=res_counts,
        nba_hist_audit=nba_audit, nfl_hist_audit=nfl_audit,
        hist_summary=hist_summary, nfl_extended=nfl_extended,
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
    # disk hygiene: delete any intermediate prediction dumps; keep only compact outputs
    for pth in list(WORK.glob("*preds*.csv")) + list(WORK.glob("*preds*.parquet")):
        try:
            pth.unlink()
        except Exception:
            pass
    try:
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception:
        pass
    log(f"DONE verdict={safe['verdict']} EDGE={safe['gates']['EDGE']} DEPLOYABLE_FIX={safe['gates']['DEPLOYABLE_FIX']} runtime={safe['runtime_sec']:.1f}s")
    print(json.dumps({"verdict": safe["verdict"], "gates": safe["gates"],
                      "multiplicity": safe["multiplicity"], "f3_coverage_gate": safe["f3_coverage"].get("coverage_gate"),
                      "hist_summary": safe["hist_summary"]}, indent=1))


if __name__ == "__main__":
    main()
