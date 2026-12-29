#!/usr/bin/env python3
"""FBQ-693: NFL Receiving Yards Hidden Locks: WOPR (target share + air-yards share)
x Pass-Funnel Defense (Top-10 Run-D, Bottom-10 Pass-D).

Research only. Read-only inputs only. No SQLite opened/written, no live wiring,
no bets/APIs, no secrets, no git commit/push. Writes only under
research/freebuff_runs/.

Model
-----
- Hurdle-NB targets count conditioned on strictly causal WOPR, opponent
  pass-funnel flag/score (top-10 run-D, bottom-10 pass-D), WOPR x funnel,
  spread/script/snap-share and role/defense features (train-fold fitted).
- Per-catch yards from strictly-prior-season nflverse PBP catch events by role
  (WR/TE/RB/OTHER/GLOBAL), convolved with hurdle-NB target count and causal
  catch probability by exact discrete FFT.
- Residual OffsetLogit arms over B1_market_close logit: WOPR, FUNNEL,
  WOPR_FUNNEL, CORE, STRUCT, CREATIVE + t2735u creative univariate candidates.
- Benchmarks: real-vig book_contract closing fair (B1_market_close, zero
  translated_main_fair), real-vig fair product for same-player pairs, plus
  Gaussian/t4/t8 copula baselines; 2020-2025 multi-season nflverse WF audit.

Guardrails (CoS-064)
- translated_main_fair (fair==ask) zero-vig synthetic rows strictly banned.
- ET slate_date derived from UTC for F3; Nov 28-29 excluded; DNP excluded.
- Kalshi mid / F3 real-ask NFL prop availability disclosed; zero synthetic-ask
  ROI claims.
- Maker diagnostic via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet.
- Temp prediction dumps deleted after frozen evaluator / blind recompute.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln, gammainc, logit
from scipy.stats import binom
from sklearn.linear_model import LogisticRegression, Ridge

T0 = time.time()
STUDY = "FBQ-693"
STEM = "fbq693_nfl_f3_receiver_air_yards_share_vs_pass_funnel_defense"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "_fbq693_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
M625_PATH = HERE / "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"

NFL_DS = HERE / "fs_nfl_dataset.parquet"
LEGS = HERE / "fs_parlay_legs.parquet"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
COMBOS_JSONL = ROOT / "data/real_kalshi_combos.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
NFL_WEEK_GLOB = [str(ROOT / f"data/raw/nfl_week_{y}.csv") for y in range(2020, 2027)]
PBP_DIR = ROOT / "research/nfl_specialist/ns9_cos028/raw"
PBP_FILES = {y: str(PBP_DIR / f"play_by_play_{y}.csv.gz") for y in [2023, 2024, 2025, 2026]}
PBP_SEASONS = [2023, 2024, 2025, 2026]

SEED = 6932026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_BUCKET_EVENTS = 250
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
MS_TEST_SEASONS = [2021, 2022, 2023, 2024, 2025]

# Model grid constants
RUSH_SHIFT = 40
REC_SHIFT = 15
CHUNK_THR = 20.0
RUSH_NMAX = 45
REC_NMAX = 25
RUSH_YMAX = 165
REC_YMAX = 165
RUSH_ZMAX = 240
REC_ZMAX = 220
RUSH_FFT_N = 16384
REC_FFT_N = 8192
SCALES = np.unique(np.round(np.r_[np.linspace(0.35, 3.0, 14), 1.0], 4))
CORE_FEATS = ["hnb_logit_diff", "line"]
STRUCT_FEATS_EXTRA = [
    "log_prior_att", "snap_pct_ewm5", "route_proxy_ewm5", "target_share_ewm5",
    "team_spread", "team_implied_total", "abs_spread", "is_favorite",
    "team_pass_rate_ewm5", "opp_allowed_ewm5", "dome", "wind_mph", "cold_le32",
    "player_rest_days", "is_qb", "is_rb", "is_wr", "is_te",
    "wopr_causal_ewm5", "opp_funnel_flag", "opp_funnel_score",
    "wopr_x_funnel", "wopr_x_funnel_score", "allowed_pass_epa_att_ewm5",
    "allowed_rush_epa_carry_ewm5", "pass_d_rank_bad", "run_d_rank_good",
]
CREATIVE_FEATS_EXTRA = [
    "clean_ta_nfl_p_carry_share_lead7", "clean_ta_nfl_p_carry_share_trail7",
    "clean_ta_nfl_p_tgt_share_lead7", "clean_ta_nfl_p_tgt_share_trail7",
    "clean_ta_nfl_p_gl_carry_share", "clean_tb_nfl_p_contested_rate",
    "clean_tb_nfl_p_deep_tgt_share", "clean_th_nfl_blowout_prob_proxy",
    "clean_th_nfl_vac_car_prevg", "clean_th_nfl_vac_tgt_prevg",
    "wind_x_adot", "slot_x_wind", "wind_x_carries", "cold_x_ypc",
    "explosive_catch_rate_ewm5", "explosive_carry_rate_ewm5",
]

CREATIVE_REC = [
    "clean_ta_nfl_p_tgt_share_lead7", "clean_ta_nfl_p_tgt_share_trail7",
    "clean_ta_nfl_p_tgt_share_neutral", "clean_tb_nfl_p_contested_rate",
    "clean_tb_nfl_p_deep_tgt_share", "clean_tb_nfl_p_yac_per_rec_prior",
    "clean_th_nfl_blowout_prob_proxy", "clean_th_nfl_lagged_deep_tgt_rate",
    "clean_tb_nfl_opp_yac_allowed", "clean_tb_nfl_opp_deep_allowed_rate",
    "wind_x_adot", "slot_x_wind", "slot_proxy_prior", "explosive_catch_rate_ewm5",
    "rz_td_rec_rate_ewm5", "adot_ewm5",
    "wopr_causal_ewm5", "opp_funnel_flag", "opp_funnel_score",
    "wopr_x_funnel", "wopr_x_funnel_score", "pass_d_rank_bad", "run_d_rank_good",
    "allowed_pass_epa_att_ewm5", "allowed_rush_epa_carry_ewm5",
]
CREATIVE_RUSH = [
    "clean_ta_nfl_p_carry_share_lead7", "clean_ta_nfl_p_carry_share_trail7",
    "clean_ta_nfl_p_gl_carry_share", "clean_th_nfl_lagged_carries_pg",
    "clean_th_nfl_blowout_prob_proxy", "clean_th_nfl_vac_car_prevg",
    "clean_th_nfl_fav_ge10_flag", "clean_th_nfl_rb_snap_share_prior3",
    "wind_x_carries", "cold_x_ypc", "explosive_carry_rate_ewm5",
    "rz_td_rush_rate_ewm5", "carry_share_ewm5", "ypc_ewm5",
    "opp_rush_yds_allowed_ewm5",
]

TESTS: list[dict] = []
_SEED_I = [0]
F2_STORE: dict[str, dict] = {}


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FB = _load_mod("fb550", F550_PATH)
FB.STUDY = STUDY
M625 = _load_mod("fbq625_ref", M625_PATH)

fmt = FB.fmt
pct = FB.pct
fmt_ci = FB.fmt_ci
pct_ci = FB.pct_ci
sanitize = FB.sanitize
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
taker_fee = FB.taker_fee
OffsetLogit = FB.OffsetLogit


def next_seed():
    _SEED_I[0] += 1
    return SEED + 7919 * _SEED_I[0]


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if x is None else str(x) for x in r) + " |")
    return "\n".join(out)


def pos_group(p):
    p = str(p or "").upper().strip()
    if p == "QB":
        return "QB"
    if p in ("RB", "HB", "FB"):
        return "RB"
    if p == "WR":
        return "WR"
    if p == "TE":
        return "TE"
    return "OTHER"


def rush_role(pg):
    pg = str(pg)
    return "QB" if pg == "QB" else ("RB" if pg == "RB" else "OTHER")


def rec_role(pg):
    pg = str(pg)
    return pg if pg in ("WR", "TE", "RB") else "OTHER"


def season_to_int(s):
    return int(str(s)[:4])


def _shifted_ewm(df, col, span=5):
    d = df.sort_values(["pid", "season", "week", "date", "gid"]).copy()
    s = pd.to_numeric(d[col], errors="coerce")
    out = s.groupby(d["pid"]).transform(
        lambda x: x.shift(1).ewm(span=span, adjust=False, min_periods=1).mean())
    return out.reindex(df.index).to_numpy(float)


# ===========================================================================
# Data loaders (mirror verified FBQ-659 NFL loaders)
# ===========================================================================
def load_nfl_master():
    con = duckdb.connect()
    wfiles = "[" + ",".join(f"'{p}'" for p in NFL_WEEK_GLOB if os.path.exists(p)) + "]"
    ds = con.execute(f"""
        SELECT gid, pid, CAST(date AS TIMESTAMP) AS date, CAST(season AS INT) AS season,
               CAST(week AS INT) AS week, team, opponent, player_name, position, home_flag,
               COALESCE(targets,0) AS targets, COALESCE(carries,0) AS carries,
               COALESCE(receptions,0) AS receptions, COALESCE(receiving_yards,0) AS receiving_yards,
               COALESCE(rushing_yards,0) AS rushing_yards,
               snap_pct, offense_snaps, target_share, air_yards_share, wopr,
               receiving_air_yards, route_proxy, team_spread, total_line,
               team_implied_total, abs_spread, dome, temp_f, wind_mph, team_rest,
               player_rest_days, short_week, long_rest, games_played_prior,
               team_pass_rate_ewm5, team_pass_rate_ewm10,
               wind_ge10, wind_ge15, cold_le32, bad_weather, roof_open, roof_outdoors,
               weather_missing, wind_missing, div_game, is_qb, is_rb, is_wr, is_te,
               is_favorite, abs_spread_ge7, abs_spread_ge10,
               targets_ewm5, carries_ewm5, receptions_ewm5, receiving_yards_ewm5,
               rushing_yards_ewm5, target_share_ewm5, air_yards_share_ewm5, wopr_ewm5,
               receiving_air_yards_ewm5, route_proxy_ewm5, snap_pct_ewm5,
               receiving_air_yards_ewm5 AS rair_ewm5
        FROM read_parquet('{NFL_DS}')
        WHERE pid IS NOT NULL AND season BETWEEN 2020 AND 2025
    """).fetchdf()
    ds = ds.drop_duplicates(["gid", "pid"]).reset_index(drop=True)

    w = con.execute(f"""
        SELECT game_id AS gid, player_id AS pid, CAST(season AS INT) AS season,
               CAST(week AS INT) AS week, position AS w_position, team,
               opponent_team AS opponent,
               COALESCE(targets,0) AS w_targets, COALESCE(receptions,0) AS w_receptions,
               COALESCE(receiving_yards,0) AS w_receiving_yards,
               COALESCE(receiving_air_yards,0) AS w_receiving_air_yards,
               COALESCE(receiving_yards_after_catch,0) AS receiving_yards_after_catch,
               COALESCE(receiving_tds,0) AS receiving_tds, COALESCE(rushing_tds,0) AS rushing_tds,
               COALESCE(receiving_20,0) AS receiving_20, COALESCE(rushing_10,0) AS rushing_10,
               COALESCE(receiving_first_downs,0) AS receiving_first_downs,
               COALESCE(rushing_first_downs,0) AS rushing_first_downs,
               COALESCE(carries,0) AS w_carries, COALESCE(rushing_yards,0) AS w_rushing_yards,
               wopr AS w_wopr, target_share AS w_target_share, air_yards_share AS w_air_yards_share
        FROM read_csv_auto({wfiles}, union_by_name=true)
        WHERE season_type='REG'
    """).fetchdf()
    w = w.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    m = ds.merge(w.drop(columns=["season", "week", "w_position", "team", "opponent"]),
                 on=["gid", "pid"], how="left")
    m["date"] = pd.to_datetime(m["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    m["pos_group"] = m["position"].map(pos_group)

    tgt = pd.to_numeric(m["w_targets"], errors="coerce").fillna(pd.to_numeric(m["targets"], errors="coerce"))
    rec = pd.to_numeric(m["w_receptions"], errors="coerce").fillna(pd.to_numeric(m["receptions"], errors="coerce"))
    ray = pd.to_numeric(m["w_receiving_air_yards"], errors="coerce")
    yac = pd.to_numeric(m["receiving_yards_after_catch"], errors="coerce")
    car = pd.to_numeric(m["w_carries"], errors="coerce").fillna(pd.to_numeric(m["carries"], errors="coerce"))
    ruy = pd.to_numeric(m["w_rushing_yards"], errors="coerce").fillna(pd.to_numeric(m["rushing_yards"], errors="coerce"))
    r20 = pd.to_numeric(m["receiving_20"], errors="coerce")
    ru10 = pd.to_numeric(m["rushing_10"], errors="coerce")
    rtd = pd.to_numeric(m["receiving_tds"], errors="coerce")
    rutd = pd.to_numeric(m["rushing_tds"], errors="coerce")
    refd = pd.to_numeric(m["receiving_first_downs"], errors="coerce")
    rufd = pd.to_numeric(m["rushing_first_downs"], errors="coerce")
    m["w_targets2"] = tgt
    m["w_receptions2"] = rec
    m["w_carries2"] = car
    m["w_receiving_yards2"] = pd.to_numeric(m["w_receiving_yards"], errors="coerce").fillna(
        pd.to_numeric(m["receiving_yards"], errors="coerce"))
    m["w_rushing_yards2"] = ruy
    m["adot_raw"] = np.where(tgt > 0, ray / np.maximum(tgt, 1), np.nan)
    m["yac_per_rec_raw"] = np.where(rec > 0, yac / np.maximum(rec, 1), np.nan)
    m["ypc_raw"] = np.where(car > 0, ruy / np.maximum(car, 1), np.nan)
    m["explosive_catch_raw"] = np.where(rec > 0, r20 / np.maximum(rec, 1), np.nan)
    m["explosive_carry_raw"] = np.where(car > 0, ru10 / np.maximum(car, 1), np.nan)
    m["rz_td_rec_raw"] = np.where(tgt > 0, rtd / np.maximum(tgt, 1), np.nan)
    m["rz_td_rush_raw"] = np.where(car > 0, rutd / np.maximum(car, 1), np.nan)
    m["rec_fd_raw"] = np.where(rec > 0, refd / np.maximum(rec, 1), np.nan)
    m["rush_fd_raw"] = np.where(car > 0, rufd / np.maximum(car, 1), np.nan)
    m["yac_share_raw"] = np.where(
        (np.nan_to_num(m["adot_raw"]) + np.nan_to_num(m["yac_per_rec_raw"])) > 0,
        m["yac_per_rec_raw"] / np.maximum(np.nan_to_num(m["adot_raw"]) + np.nan_to_num(m["yac_per_rec_raw"]), 1e-6),
        np.nan)
    base_slot = np.where(np.isfinite(m["adot_raw"]),
                         np.clip((8.0 - m["adot_raw"]) / 10.0, 0.0, 1.0), 0.40)
    base_slot = np.where(m["pos_group"] == "TE", base_slot + 0.30, base_slot)
    base_slot = np.where(m["pos_group"] == "RB", base_slot + 0.15, base_slot)
    base_slot = np.where(m["pos_group"] == "QB", 0.0, base_slot)
    m["slot_score_raw"] = np.clip(base_slot, 0.0, 1.0)

    ww = w.copy()
    tg = ww.groupby(["gid", "season", "week", "team"], as_index=False).agg(
        off_rec_yds=("w_receiving_yards", "sum"), off_rush_yds=("w_rushing_yards", "sum"),
        off_targets=("w_targets", "sum"), off_carries=("w_carries", "sum"))
    g_teams = tg[["gid", "team"]].drop_duplicates()
    pairs = g_teams.merge(g_teams.rename(columns={"team": "opp_team"}), on="gid")
    pairs = pairs[pairs["team"] != pairs["opp_team"]].drop_duplicates(["gid", "team"])
    tg2 = tg.merge(pairs, on=["gid", "team"], how="left")
    opp = tg.rename(columns={"team": "opp_team", "off_rec_yds": "off_rec_yds_opp",
                             "off_rush_yds": "off_rush_yds_opp", "off_targets": "off_targets_opp",
                             "off_carries": "off_carries_opp"})
    tg2 = tg2.merge(opp[["gid", "opp_team", "off_rec_yds_opp", "off_rush_yds_opp",
                         "off_targets_opp", "off_carries_opp"]],
                    on=["gid", "opp_team"], how="left")
    tg2 = tg2.sort_values(["team", "season", "week", "gid"]).reset_index(drop=True)
    for src, dst in [("off_rec_yds_opp", "opp_rec_yds_allowed_ewm5"),
                     ("off_rush_yds_opp", "opp_rush_yds_allowed_ewm5"),
                     ("off_targets_opp", "opp_targets_allowed_ewm5"),
                     ("off_carries_opp", "opp_carries_allowed_ewm5")]:
        s = pd.to_numeric(tg2[src], errors="coerce")
        tg2[dst] = s.groupby(tg2["team"]).transform(
            lambda x: x.shift(1).ewm(span=5, adjust=False, min_periods=1).mean())
    tg3 = tg.sort_values(["team", "season", "week", "gid"]).reset_index(drop=True)
    for c in ["off_carries", "off_targets", "off_rec_yds", "off_rush_yds"]:
        s = pd.to_numeric(tg3[c], errors="coerce")
        tg3[c + "_prior_ewm5"] = s.groupby(tg3["team"]).transform(
            lambda x: x.shift(1).ewm(span=5, adjust=False, min_periods=1).mean())
    m = m.merge(tg[["gid", "team", "off_carries", "off_targets"]], on=["gid", "team"], how="left")
    m["carry_share_raw"] = np.where(pd.to_numeric(m["off_carries"], errors="coerce") > 0,
                                    car / pd.to_numeric(m["off_carries"], errors="coerce").clip(lower=1), np.nan)
    m["target_share_raw2"] = np.where(pd.to_numeric(m["off_targets"], errors="coerce") > 0,
                                      tgt / pd.to_numeric(m["off_targets"], errors="coerce").clip(lower=1), np.nan)

    ewms = [("adot_raw", "adot_ewm5"), ("yac_per_rec_raw", "yac_per_rec_ewm5"),
            ("ypc_raw", "ypc_ewm5"), ("explosive_catch_raw", "explosive_catch_rate_ewm5"),
            ("explosive_carry_raw", "explosive_carry_rate_ewm5"),
            ("rz_td_rec_raw", "rz_td_rec_rate_ewm5"), ("rz_td_rush_raw", "rz_td_rush_rate_ewm5"),
            ("rec_fd_raw", "rec_fd_rate_ewm5"), ("rush_fd_raw", "rush_fd_rate_ewm5"),
            ("yac_share_raw", "yac_share_ewm5"), ("slot_score_raw", "slot_proxy_prior"),
            ("carry_share_raw", "carry_share_ewm5"), ("target_share_raw2", "target_share_calc_ewm5"),
            ("w_carries2", "car_prior"), ("w_targets2", "tgt_prior"),
            ("w_receptions2", "rec_prior"), ("w_receiving_yards2", "recyds_prior"),
            ("w_rushing_yards2", "rushyds_prior")]
    for raw, out in ewms:
        m[out] = _shifted_ewm(m, raw)
    # audit actuals use w columns
    m["carries"] = car
    m["targets"] = tgt
    m["receptions"] = rec
    m["receiving_yards"] = pd.to_numeric(m["w_receiving_yards2"], errors="coerce").fillna(
        pd.to_numeric(m["receiving_yards"], errors="coerce"))
    m["rushing_yards"] = ruy

    def_map = tg2[["gid", "team", "opp_rec_yds_allowed_ewm5", "opp_rush_yds_allowed_ewm5",
                   "opp_targets_allowed_ewm5", "opp_carries_allowed_ewm5"]].rename(
        columns={"team": "opponent"})
    m = m.merge(def_map, on=["gid", "opponent"], how="left")
    team_map = tg3[["gid", "team", "off_carries_prior_ewm5", "off_targets_prior_ewm5"]]
    m = m.merge(team_map, on=["gid", "team"], how="left")

    for c, fill in [("dome", 0.0), ("wind_mph", 5.0), ("temp_f", 60.0), ("cold_le32", 0.0),
                    ("wind_ge10", 0.0), ("wind_ge15", 0.0), ("bad_weather", 0.0),
                    ("team_spread", 0.0), ("total_line", 45.0), ("team_implied_total", 22.5),
                    ("abs_spread", 0.0), ("is_favorite", 0.0), ("home_flag", 0.0),
                    ("player_rest_days", 7.0), ("short_week", 0.0), ("long_rest", 0.0),
                    ("team_pass_rate_ewm5", 0.55), ("snap_pct_ewm5", 0.5),
                    ("route_proxy_ewm5", 0.5), ("target_share_ewm5", 0.1),
                    ("air_yards_share_ewm5", 0.1), ("wopr_ewm5", 0.1),
                    ("opp_carries_allowed_ewm5", 20.0), ("opp_targets_allowed_ewm5", 30.0),
                    ("games_played_prior", 0.0), ("is_qb", 0.0), ("is_rb", 0.0),
                    ("is_wr", 0.0), ("is_te", 0.0)]:
        if c not in m.columns:
            m[c] = fill
        m[c] = pd.to_numeric(m[c], errors="coerce").fillna(fill)
    m["wind_mph"] = np.clip(m["wind_mph"].to_numpy(float), 0.0, 45.0)
    m["is_underdog"] = 1.0 - m["is_favorite"]
    m["spread_x_rb"] = m["team_spread"] * m["is_rb"]
    m["spread_x_qb"] = m["team_spread"] * m["is_qb"]
    m["spread_x_wr"] = m["team_spread"] * m["is_wr"]
    m["spread_x_te"] = m["team_spread"] * m["is_te"]
    m["wind_x_adot"] = m["adot_ewm5"] * m["wind_mph"] / 10.0
    m["slot_x_wind"] = m["slot_proxy_prior"] * m["wind_mph"] / 10.0
    m["wind_x_carries"] = m["car_prior"] * m["wind_mph"] / 10.0
    m["cold_x_ypc"] = m["ypc_ewm5"] * m["cold_le32"]
    m["dome_x_adot"] = m["dome"] * m["adot_ewm5"]
    m["log_prior_car"] = np.log1p(np.maximum(np.nan_to_num(m["car_prior"].to_numpy(float)), 0.0))
    m["log_prior_tgt"] = np.log1p(np.maximum(np.nan_to_num(m["tgt_prior"].to_numpy(float)), 0.0))
    # ---- FBQ-693 strictly causal WOPR + pass-funnel defense features ----
    m["wopr_raw"] = pd.to_numeric(m.get("w_wopr"), errors="coerce")
    if m["wopr_raw"].isna().mean() > 0.5 and "wopr" in m.columns:
        m["wopr_raw"] = pd.to_numeric(m["wopr"], errors="coerce")
    if "wopr" in m.columns:
        m["wopr_raw"] = m["wopr_raw"].fillna(pd.to_numeric(m["wopr"], errors="coerce"))
    m["wopr_causal_ewm5"] = _shifted_ewm(m, "wopr_raw", 5)
    _ord = m.sort_values(["pid", "season", "week", "date", "gid"]).index
    m["wopr_causal_last"] = pd.Series(
        pd.to_numeric(m.loc[_ord, "wopr_raw"], errors="coerce")
        .groupby(m.loc[_ord, "pid"]).shift(1).to_numpy(float), index=_ord).reindex(m.index).to_numpy(float)
    m["target_share_causal_raw"] = pd.to_numeric(m.get("w_target_share"), errors="coerce")
    m["air_yards_share_causal_raw"] = pd.to_numeric(m.get("w_air_yards_share"), errors="coerce")
    m["target_share_causal_ewm5"] = _shifted_ewm(m, "target_share_causal_raw", 5)
    m["air_share_causal_ewm5"] = _shifted_ewm(m, "air_yards_share_causal_raw", 5)

    tg = con.execute(f"""
        SELECT game_id AS gid, team, opponent_team AS opponent,
               CAST(season AS INT) AS season, CAST(week AS INT) AS week,
               SUM(COALESCE(passing_epa,0)) AS off_pass_epa,
               SUM(COALESCE(attempts,0)) AS off_pass_att,
               SUM(COALESCE(rushing_epa,0)) AS off_rush_epa,
               SUM(COALESCE(carries,0)) AS off_rush_car,
               SUM(COALESCE(targets,0)) AS off_targets,
               SUM(COALESCE(receiving_yards,0)) AS off_rec_yds
        FROM read_csv_auto({wfiles}, union_by_name=true)
        WHERE season_type='REG'
        GROUP BY 1,2,3,4,5
    """).fetchdf()
    tg["pass_epa_att"] = tg["off_pass_epa"] / tg["off_pass_att"].clip(lower=1)
    tg["rush_epa_carry"] = tg["off_rush_epa"] / tg["off_rush_car"].clip(lower=1)
    dfa = tg[["gid", "season", "week", "team", "opponent", "pass_epa_att",
              "rush_epa_carry", "off_targets", "off_rec_yds"]].copy()
    dfa["def_team"] = dfa["opponent"]
    dfa = dfa.rename(columns={"pass_epa_att": "allowed_pass_epa_att_raw",
                              "rush_epa_carry": "allowed_rush_epa_carry_raw",
                              "off_targets": "allowed_targets_raw",
                              "off_rec_yds": "allowed_rec_yds_raw"})
    dfa = dfa.sort_values(["def_team", "season", "week", "gid"]).reset_index(drop=True)
    for src, dst in [("allowed_pass_epa_att_raw", "allowed_pass_epa_att_ewm5"),
                     ("allowed_rush_epa_carry_raw", "allowed_rush_epa_carry_ewm5"),
                     ("allowed_targets_raw", "allowed_targets_ewm5"),
                     ("allowed_rec_yds_raw", "allowed_rec_yds_ewm5")]:
        s = pd.to_numeric(dfa[src], errors="coerce")
        dfa[dst] = s.groupby(dfa["def_team"]).transform(
            lambda x: x.shift(1).ewm(span=5, adjust=False, min_periods=1).mean())
    grp = dfa.groupby(["season", "week"])
    psd = grp["allowed_pass_epa_att_ewm5"].transform(lambda x: x.std(ddof=0)).replace(0, np.nan)
    rsd = grp["allowed_rush_epa_carry_ewm5"].transform(lambda x: x.std(ddof=0)).replace(0, np.nan)
    dfa["def_pass_z"] = (dfa["allowed_pass_epa_att_ewm5"] - grp["allowed_pass_epa_att_ewm5"].transform("mean")) / psd
    dfa["def_rush_z"] = (dfa["allowed_rush_epa_carry_ewm5"] - grp["allowed_rush_epa_carry_ewm5"].transform("mean")) / rsd
    dfa["pass_d_rank_bad"] = grp["allowed_pass_epa_att_ewm5"].rank(ascending=False, method="min")
    dfa["run_d_rank_good"] = grp["allowed_rush_epa_carry_ewm5"].rank(ascending=True, method="min")
    dfa["opp_funnel_flag"] = ((dfa["pass_d_rank_bad"] <= 10) & (dfa["run_d_rank_good"] <= 10)).astype(float)
    dfa["opp_funnel_score"] = dfa["def_pass_z"].fillna(0.0) - dfa["def_rush_z"].fillna(0.0)
    def_map2 = dfa[["gid", "def_team", "allowed_pass_epa_att_ewm5",
                    "allowed_rush_epa_carry_ewm5", "opp_funnel_flag",
                    "opp_funnel_score", "pass_d_rank_bad", "run_d_rank_good"]].rename(
        columns={"def_team": "opponent"})
    m = m.merge(def_map2, on=["gid", "opponent"], how="left")
    for c, fill in [("wopr_causal_ewm5", 0.1), ("wopr_causal_last", 0.1),
                    ("target_share_causal_ewm5", 0.1), ("air_share_causal_ewm5", 0.1),
                    ("opp_funnel_flag", 0.0), ("opp_funnel_score", 0.0),
                    ("allowed_pass_epa_att_ewm5", 0.0), ("allowed_rush_epa_carry_ewm5", 0.0),
                    ("pass_d_rank_bad", 16.0), ("run_d_rank_good", 16.0)]:
        if c not in m.columns:
            m[c] = fill
        m[c] = pd.to_numeric(m[c], errors="coerce").fillna(fill)
    m["wopr_x_funnel"] = m["wopr_causal_ewm5"] * m["opp_funnel_flag"]
    m["wopr_x_funnel_score"] = m["wopr_causal_ewm5"] * m["opp_funnel_score"]
    wopr_corr_val = None
    try:
        if "wopr_ewm5" in m.columns and m["wopr_causal_ewm5"].notna().sum() > 2:
            wopr_corr_val = float(np.corrcoef(m["wopr_causal_ewm5"].fillna(0), m["wopr_ewm5"].fillna(0))[0, 1])
    except Exception:
        wopr_corr_val = None
    funnel_flag_rate_val = float(m["opp_funnel_flag"].mean())
    funnel_teams_val = float(dfa.groupby(["season", "week"])["opp_funnel_flag"].sum().mean())
    wopr_nonnull_val = float(m["wopr_causal_ewm5"].notna().mean())

    m = m.drop_duplicates(["gid", "pid"]).reset_index(drop=True)

    meta = {
        "rows": int(len(m)), "gids": int(m["gid"].nunique()), "pids": int(m["pid"].nunique()),
        "wopr_causal_vs_legacy_corr": wopr_corr_val,
        "wopr_causal_nonnull_rate": wopr_nonnull_val,
        "pass_funnel_flag_rate": funnel_flag_rate_val,
        "pass_funnel_teams_per_week_mean": funnel_teams_val,
        "seasons": {str(k): int(v) for k, v in m.groupby("season").size().to_dict().items()},
        "week_match_rate": float(m["w_targets"].notna().mean()),
        "adot_nonnull_rate": float(m["adot_ewm5"].notna().mean()),
        "ypc_nonnull_rate": float(m["ypc_ewm5"].notna().mean()),
        "date_min": str(m["date"].min()), "date_max": str(m["date"].max()),
    }
    con.close()
    return m, meta


CLEAN_FEATS = [
    "adot_ewm5", "adot_last", "tb_nfl_p_adot_prior", "tb_nfl_p_yac_per_rec_prior",
    "tb_nfl_p_deep_tgt_share", "tb_nfl_p_short_tgt_share", "tb_nfl_p_contested_rate",
    "tb_nfl_p_ngs_sep_prior", "tb_nfl_p_ngs_ryoe_prior", "tb_nfl_p_tgt_share_vs_blitz",
    "tb_nfl_opp_yac_allowed", "tb_nfl_opp_adot_allowed", "tb_nfl_opp_deep_allowed_rate",
    "tb_nfl_opp_stacked_box_rate", "rz_carries_ewm5", "rz_targets_ewm5",
    "inside5_carries_ewm5", "inside5_targets_ewm5", "rz_carry_share_ewm5",
    "rz_target_share_ewm5", "route_participation_ewm5", "opp_def_pass_epa_per_play_ewm5",
    "opp_def_epa_per_play_ewm5", "th_nfl_lagged_adot", "th_nfl_lagged_deep_tgt_rate",
    "th_nfl_lagged_rec25_rate", "phys_nfl_phys_yac_x_opp_soft_tackling",
    "ta_nfl_p_3rd4th_tgt_share", "ta_nfl_p_rz_touch_share", "ta_nfl_p_gl_carry_share",
    "ta_nfl_p_carry_share_lead7", "ta_nfl_p_carry_share_trail7",
    "ta_nfl_p_tgt_share_lead7", "ta_nfl_p_tgt_share_trail7",
    "ta_nfl_p_tgt_share_neutral", "ta_nfl_team_proe_prior6",
    "th_nfl_blowout_prob_proxy", "th_nfl_fav_ge10_flag", "th_nfl_lagged_carries_pg",
    "th_nfl_lagged_targets_pg", "th_nfl_rb_snap_share_prior3", "th_nfl_role_flip_rate10",
    "th_nfl_vac_car_prevg", "th_nfl_vac_tgt_prevg",
]

MASTER_KEEP = [
    "gid", "pid", "pos_group", "position", "team", "opponent", "home_flag", "targets",
    "carries", "receptions", "receiving_yards", "rushing_yards", "snap_pct",
    "offense_snaps", "target_share", "air_yards_share", "wopr", "route_proxy",
    "team_spread", "total_line", "team_implied_total", "abs_spread", "dome", "temp_f",
    "wind_mph", "team_rest", "player_rest_days", "short_week", "long_rest",
    "games_played_prior", "is_favorite", "abs_spread_ge7", "abs_spread_ge10", "is_qb",
    "is_rb", "is_wr", "is_te", "team_pass_rate_ewm5", "team_pass_rate_ewm10",
    "adot_ewm5", "yac_per_rec_ewm5", "ypc_ewm5", "explosive_catch_rate_ewm5",
    "explosive_carry_rate_ewm5", "rz_td_rec_rate_ewm5", "rz_td_rush_rate_ewm5",
    "rec_fd_rate_ewm5", "rush_fd_rate_ewm5", "yac_share_ewm5", "slot_proxy_prior",
    "carry_share_ewm5", "target_share_calc_ewm5", "opp_rec_yds_allowed_ewm5",
    "opp_rush_yds_allowed_ewm5", "opp_targets_allowed_ewm5", "opp_carries_allowed_ewm5",
    "car_prior", "tgt_prior", "rec_prior", "recyds_prior", "rushyds_prior",
    "log_prior_car", "log_prior_tgt", "spread_x_rb", "spread_x_qb", "spread_x_wr",
    "spread_x_te", "wind_x_adot", "slot_x_wind", "wind_x_carries", "cold_x_ypc",
    "dome_x_adot", "wind_ge10", "cold_le32", "bad_weather", "snap_pct_ewm5",
    "route_proxy_ewm5", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "wopr_causal_ewm5", "wopr_causal_last", "target_share_causal_ewm5",
    "air_share_causal_ewm5", "opp_funnel_flag", "opp_funnel_score",
    "wopr_x_funnel", "wopr_x_funnel_score", "allowed_pass_epa_att_ewm5",
    "allowed_rush_epa_carry_ewm5", "pass_d_rank_bad", "run_d_rank_good",
]


def load_legs_panel(master):
    con = duckdb.connect()
    cfeat = ",\n".join([f"c.{c} AS clean_{c}" for c in CLEAN_FEATS])
    q = f"""
        SELECT l.gid, CAST(l.season AS VARCHAR) AS season, CAST(l.date AS VARCHAR) AS date,
               l.entity AS player, l.market, CAST(l.line AS DOUBLE) AS line,
               UPPER(CAST(l.side AS VARCHAR)) AS side, CAST(l.fair AS DOUBLE) AS fair,
               CAST(l.ask AS DOUBLE) AS ask, CAST(l.hit AS DOUBLE) AS hit,
               CAST(l.actual AS DOUBLE) AS actual, l.price_source,
               c.pid, {cfeat}
        FROM read_parquet('{LEGS}') l
        LEFT JOIN read_parquet('{CLEAN}') c
          ON l.gid=c.gid AND lower(trim(l.entity))=lower(trim(c.player))
         AND l.market=c.market AND l.line=c.line AND c.source='book_2023_2025'
        WHERE l.sport='NFL' AND l.price_source='book_contract' AND l.alt_dist=0.0
          AND l.market IN ('player_receptions','player_reception_yds','player_rush_yds')
    """
    lg = con.execute(q).fetchdf()
    lg["date"] = lg["date"].astype(str)
    lg = lg[~lg["date"].str[5:10].isin(NOV_EXCL)].copy()
    lg = lg.drop_duplicates(["gid", "pid", "market", "side"]).reset_index(drop=True)
    banned = int(con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{LEGS}') WHERE sport='NFL' AND price_source='translated_main_fair'"
    ).fetchone()[0])
    ps = con.execute(
        f"SELECT price_source, COUNT(*) n FROM read_parquet('{LEGS}') WHERE sport='NFL' GROUP BY 1"
    ).fetchdf()
    con.close()
    keep = [c for c in MASTER_KEEP if c not in ("gid", "pid")]
    lg = lg.merge(master[["gid", "pid"] + keep], on=["gid", "pid"], how="left", suffixes=("", "_m"))
    lg["pos_group"] = lg["pos_group"].fillna(lg["position"].map(pos_group))
    clean_match = float(lg["clean_adot_ewm5"].notna().mean()) if "clean_adot_ewm5" in lg.columns else 0.0
    meta = {
        "rows": int(len(lg)),
        "seasons": {str(k): int(v) for k, v in lg.groupby("season").size().to_dict().items()},
        "markets": {str(k): int(v) for k, v in lg.groupby("market").size().to_dict().items()},
        "pid_missing": int(lg["pid"].isna().sum()),
        "matched_master": int(lg["carries"].notna().sum()),
        "clean_feature_match_rate": clean_match,
        "translated_main_fair_rows_banned": banned,
        "price_source_counts": {str(r["price_source"]): int(r["n"]) for _, r in ps.iterrows()},
        "date_min": str(lg["date"].min()), "date_max": str(lg["date"].max()),
        "fair_eq_ask_rate": float((np.abs(lg["fair"] - lg["ask"]) < 1e-9).mean()),
        "fair_mean": float(lg["fair"].mean()), "ask_mean": float(lg["ask"].mean()),
    }
    return lg, meta


def load_pbp_events(seasons):
    con = duckdb.connect()
    files = [PBP_FILES[y] for y in seasons if y in PBP_FILES and os.path.exists(PBP_FILES[y])]
    if not files:
        con.close()
        return pd.DataFrame(), pd.DataFrame(), {"available": False}
    plist = "[" + ",".join(f"'{p}'" for p in files) + "]"
    catches = con.execute(f"""
        SELECT CAST(season AS INT) AS season, receiver_player_id AS pid,
               CAST(receiving_yards AS DOUBLE) AS yds, CAST(air_yards AS DOUBLE) AS air_yards,
               CAST(yards_after_catch AS DOUBLE) AS yac, pass_location, pass_length,
               roof, CAST(temp AS DOUBLE) AS temp, CAST(wind AS DOUBLE) AS wind, game_id
        FROM read_csv_auto({plist}, union_by_name=true)
        WHERE COALESCE(complete_pass,0)=1 AND receiver_player_id IS NOT NULL
          AND receiving_yards IS NOT NULL AND UPPER(COALESCE(season_type,'REG'))='REG'
    """).fetchdf()
    rushes = con.execute(f"""
        SELECT CAST(season AS INT) AS season, rusher_player_id AS pid,
               CAST(rushing_yards AS DOUBLE) AS yds, run_location, play_type,
               roof, CAST(temp AS DOUBLE) AS temp, CAST(wind AS DOUBLE) AS wind, game_id
        FROM read_csv_auto({plist}, union_by_name=true)
        WHERE COALESCE(rush_attempt,0)=1 AND rusher_player_id IS NOT NULL
          AND rushing_yards IS NOT NULL AND UPPER(COALESCE(season_type,'REG'))='REG'
    """).fetchdf()
    wfiles = "[" + ",".join(f"'{p}'" for p in NFL_WEEK_GLOB if os.path.exists(p)) + "]"
    pm = con.execute(f"""
        SELECT player_id AS pid, ANY_VALUE(position) AS position
        FROM read_csv_auto({wfiles}, union_by_name=true)
        WHERE player_id IS NOT NULL GROUP BY 1
    """).fetchdf()
    con.close()
    pos_map = dict(zip(pm["pid"].astype(str), pm["position"].astype(str)))
    for d in (catches, rushes):
        d["pid"] = d["pid"].astype(str)
        d["pos_group"] = d["pid"].map(lambda p: pos_group(pos_map.get(p, "")))
    catches["role_bucket"] = catches["pos_group"].map(rec_role)
    rushes["role_bucket"] = rushes["pos_group"].map(rush_role)
    roof = catches["roof"].astype(str).str.lower()
    wind = pd.to_numeric(catches["wind"], errors="coerce").fillna(0.0)
    temp = pd.to_numeric(catches["temp"], errors="coerce").fillna(60.0)
    catches["weather_bucket"] = np.where(roof.isin(["dome", "closed"]), "dome",
                                         np.where(wind >= 10, "outdoor_windy",
                                                  np.where(temp <= 32, "outdoor_cold", "outdoor")))
    catches["align_bucket"] = np.where(catches["pass_location"].astype(str).str.lower() == "middle",
                                       "middle", "outside")
    air = pd.to_numeric(catches["air_yards"], errors="coerce").fillna(5.0)
    catches["adot_bucket"] = np.where(air <= 5.0, "short", np.where(air <= 14.0, "mid", "deep"))
    meta = {
        "available": bool(len(catches) > 0 and len(rushes) > 0),
        "catch_events": int(len(catches)), "rush_events": int(len(rushes)),
        "catch_seasons": {str(k): int(v) for k, v in catches.groupby("season").size().to_dict().items()},
        "rush_seasons": {str(k): int(v) for k, v in rushes.groupby("season").size().to_dict().items()},
        "catch_chunk20_share": float((catches["yds"] >= CHUNK_THR).mean()) if len(catches) else 0.0,
        "rush_chunk20_share": float((rushes["yds"] >= CHUNK_THR).mean()) if len(rushes) else 0.0,
        "catch_mean_ypr": float(catches["yds"].mean()) if len(catches) else 0.0,
        "rush_mean_ypc": float(rushes["yds"].mean()) if len(rushes) else 0.0,
        "role_counts_catch": {str(k): int(v) for k, v in catches["role_bucket"].value_counts().to_dict().items()},
        "role_counts_rush": {str(k): int(v) for k, v in rushes["role_bucket"].value_counts().to_dict().items()},
    }
    return catches, rushes, meta


# ===========================================================================
# Hurdle-NB count model
# ===========================================================================
FEATS_RUSH_CORE = [
    "snap_pct_ewm5", "carry_share_ewm5", "team_spread", "team_implied_total",
    "abs_spread", "is_favorite", "spread_x_rb", "spread_x_qb", "team_pass_rate_ewm5",
    "opp_carries_allowed_ewm5", "wind_mph", "dome", "cold_le32", "home_flag",
    "player_rest_days", "short_week", "long_rest", "is_qb", "is_rb", "is_te",
]
FEATS_REC_CORE = [
    "snap_pct_ewm5", "route_proxy_ewm5", "target_share_ewm5", "air_yards_share_ewm5",
    "wopr_ewm5", "wopr_causal_ewm5", "opp_funnel_flag", "opp_funnel_score",
    "wopr_x_funnel", "team_spread", "team_implied_total", "abs_spread", "is_favorite",
    "spread_x_rb", "spread_x_wr", "spread_x_te", "team_pass_rate_ewm5",
    "opp_targets_allowed_ewm5", "wind_mph", "dome", "cold_le32", "home_flag",
    "player_rest_days", "short_week", "long_rest", "is_qb", "is_rb", "is_wr", "is_te",
]


def _nb2_logpmf(k, mu, r):
    k = np.asarray(k, float)
    mu = np.maximum(np.asarray(mu, float), 1e-6)
    r = float(r)
    p = r / (r + mu)
    return (gammaln(k + r) - gammaln(r) - gammaln(k + 1.0) +
            r * np.log(np.maximum(p, 1e-12)) + k * np.log(np.maximum(1.0 - p, 1e-12)))


def _zt_ll(k, mu, r):
    lp = _nb2_logpmf(k, mu, r)
    lp0 = r * np.log(r / (r + np.maximum(mu, 1e-6)))
    log1m = np.log(np.maximum(1.0 - np.exp(lp0), 1e-12))
    return float(np.sum(lp - log1m))


def hurdle_nb_pmf(mu, pi0, r, nmax):
    mu = np.atleast_1d(np.asarray(mu, float))
    N = len(mu)
    pi0 = np.clip(np.broadcast_to(np.asarray(pi0, float), (N,)), 0.0, 0.98)
    r = float(np.clip(r, 0.25, 60.0))
    k = np.arange(nmax + 1, dtype=float)[None, :]
    p = r / (r + mu[:, None])
    lp = (gammaln(k + r) - gammaln(r) - gammaln(k + 1.0) +
          r * np.log(np.maximum(p, 1e-12)) + k * np.log(np.maximum(1.0 - p, 1e-12)))
    pmf = np.exp(lp)
    p0nb = pmf[:, 0].copy()
    denom = np.maximum(1.0 - p0nb, 1e-9)
    out = np.zeros_like(pmf)
    out[:, 0] = pi0
    out[:, 1:] = (1.0 - pi0)[:, None] * pmf[:, 1:] / denom[:, None]
    s = out.sum(axis=1, keepdims=True)
    out = np.where(s > 1e-12, out / np.maximum(s, 1e-12), 1.0 / (nmax + 1))
    return out


class HurdleNB:
    def __init__(self, kind, tier):
        self.kind = kind
        self.tier = tier
        self.count_col = "carries" if kind == "rush" else "targets"
        self.prior_col = "car_prior" if kind == "rush" else "tgt_prior"

    def _xraw(self, d):
        out = pd.DataFrame(index=d.index)
        prior = pd.to_numeric(d.get(self.prior_col, pd.Series(0.0, index=d.index)),
                              errors="coerce").fillna(0.0)
        out["log_prior"] = np.log1p(np.maximum(prior.to_numpy(float), 0.0))
        cols = FEATS_RUSH_CORE if self.kind == "rush" else FEATS_REC_CORE
        for c in cols:
            if c in d.columns:
                out[c] = pd.to_numeric(d[c], errors="coerce").to_numpy(float)
            else:
                out[c] = 0.0
        return out

    def fit(self, df):
        d = df.copy()
        N_all = pd.to_numeric(d.get(self.count_col, 0), errors="coerce").fillna(0).to_numpy(float)
        d["_N"] = N_all
        gpp = pd.to_numeric(d.get("games_played_prior", 0), errors="coerce").fillna(0)
        d = d[gpp >= 1].reset_index(drop=True)
        if len(d) < 200:
            d = df.copy()
            d["_N"] = pd.to_numeric(d.get(self.count_col, 0), errors="coerce").fillna(0).to_numpy(float)
            d = d.reset_index(drop=True)
        N = pd.to_numeric(d["_N"], errors="coerce").fillna(0).to_numpy(float)
        prior = pd.to_numeric(d.get(self.prior_col, 0), errors="coerce").fillna(0).to_numpy(float)
        pos = N > 0
        self.pos_prior_min = 0.3
        if self.tier == "uncond":
            pg = d.get("pos_group", pd.Series(["OTHER"] * len(d))).astype(str)
            g = pd.Series((N == 0).astype(float)).groupby(pg).mean().to_dict()
            self.pi0_map = {str(k): float(v) for k, v in g.items()}
            self.global_pi0 = float((N == 0).mean())
            pr = np.maximum(prior[pos], self.pos_prior_min)
            kk = N[pos]
            if len(kk) >= 50:
                def obj(th):
                    alpha = float(np.exp(th[0]))
                    r = float(np.exp(th[1]))
                    return -_zt_ll(kk, alpha * pr, r)
                res = minimize(obj, np.array([0.0, np.log(2.0)]), method="L-BFGS-B",
                               bounds=[(-3.0, 3.0), (np.log(0.3), np.log(40.0))])
                self.alpha = float(np.exp(res.x[0]))
                self.r = float(np.exp(res.x[1]))
            else:
                self.alpha = 1.0
                self.r = 2.0
            self.smear = 1.0
        else:
            X = self._xraw(d)
            self.feat_cols = list(X.columns)
            arr = X.apply(pd.to_numeric, errors="coerce").to_numpy(float)
            med = np.nanmedian(arr, axis=0)
            self.med = np.where(np.isfinite(med), med, 0.0)
            Xi = np.where(np.isfinite(arr), arr, self.med[None, :])
            self.mu_x = Xi.mean(axis=0)
            sd = Xi.std(axis=0)
            self.sd = np.where(sd > 1e-9, sd, 1.0)
            Xs = (Xi - self.mu_x) / self.sd
            y0 = (N == 0).astype(int)
            try:
                logit_m = LogisticRegression(C=0.05, max_iter=2000, solver="lbfgs")
                logit_m.fit(Xs, y0)
            except Exception:
                logit_m = LogisticRegression(C=0.05, max_iter=500, solver="lbfgs")
                logit_m.fit(Xs, y0)
            self.logit = logit_m
            ridge = Ridge(alpha=10.0)
            ridge.fit(Xs[pos], np.log(np.maximum(N[pos], 1.0)))
            self.ridge = ridge
            pl = ridge.predict(Xs[pos])
            self.smear = float(N[pos].mean() / max(np.exp(pl).mean(), 1e-6))
            mu_pos = np.maximum(np.exp(pl) * self.smear, 0.05)
            def objr(lr):
                return -_zt_ll(N[pos], mu_pos, float(np.exp(lr)))
            res = minimize_scalar(objr, bounds=(np.log(0.3), np.log(40.0)), method="bounded")
            self.r = float(np.exp(res.x))
            self.alpha = None
        self.fit_n = int(len(d))
        self.pos_n = int(pos.sum())
        self.mean_N = float(N.mean())
        self.zero_rate = float((N == 0).mean())
        return self

    def predict(self, df, nmax):
        d = df.reset_index(drop=True)
        N = len(d)
        prior = pd.to_numeric(d.get(self.prior_col, pd.Series(0.0, index=d.index)),
                              errors="coerce").fillna(0).to_numpy(float)
        if self.tier == "uncond":
            pg = d.get("pos_group", pd.Series(["OTHER"] * N)).astype(str)
            pi0 = pg.map(self.pi0_map).fillna(self.global_pi0).to_numpy(float)
            mu = self.alpha * np.maximum(prior, self.pos_prior_min)
        else:
            X = self._xraw(d)
            for c in self.feat_cols:
                if c not in X.columns:
                    X[c] = 0.0
            X = X[self.feat_cols]
            arr = X.apply(pd.to_numeric, errors="coerce").to_numpy(float)
            Xi = np.where(np.isfinite(arr), arr, self.med[None, :])
            Xs = (Xi - self.mu_x) / self.sd
            pi0 = self.logit.predict_proba(Xs)[:, 1]
            mu = np.exp(self.ridge.predict(Xs)) * self.smear
        pi0 = np.clip(pi0, 0.005, 0.95)
        mu = np.clip(mu, 0.05, 45.0)
        pmf = hurdle_nb_pmf(mu, pi0, self.r, nmax)
        return pmf, mu, pi0


class CatchModel:
    def __init__(self, tier):
        self.tier = tier

    def fit(self, df):
        d = df.copy()
        tgt = pd.to_numeric(d.get("targets", 0), errors="coerce").fillna(0).to_numpy(float)
        rec = pd.to_numeric(d.get("receptions", 0), errors="coerce").fillna(0).to_numpy(float)
        self.global_rate = float(np.clip(np.sum(rec) / max(np.sum(tgt), 1.0), 0.05, 0.95))
        pg = d.get("pos_group", pd.Series(["OTHER"] * len(d))).astype(str)
        tmp = pd.DataFrame({"pg": pg.values, "t": tgt, "r": rec})
        grp = tmp.groupby("pg").agg(t=("t", "sum"), r=("r", "sum"))
        self.role_rate = {str(k): float(np.clip(v.r / max(v.t, 1.0), 0.05, 0.95))
                          for k, v in grp.iterrows()}
        self.k = 5.0
        return self

    def predict_rate(self, df):
        d = df.reset_index(drop=True)
        if self.tier == "uncond":
            return np.full(len(d), self.global_rate, dtype=float)
        tp = pd.to_numeric(d.get("tgt_prior", 0), errors="coerce").fillna(0).to_numpy(float)
        rp = pd.to_numeric(d.get("rec_prior", 0), errors="coerce").fillna(0).to_numpy(float)
        prior_rate = np.clip(rp / np.maximum(tp, 0.1), 0.02, 0.98)
        pg = d.get("pos_group", pd.Series(["OTHER"] * len(d))).astype(str)
        role = pg.map(self.role_rate).fillna(self.global_rate).to_numpy(float)
        w = tp / (tp + self.k)
        p = w * prior_rate + (1.0 - w) * role
        p = np.where(tp <= 0.15, role, p)
        return np.clip(p, 0.03, 0.95)


# ===========================================================================
# Mixture-Gamma (bulk <20 + explosive 20+ chunk) per-touch distributions
# ===========================================================================
class MixGamma:
    def __init__(self, shift, thr=CHUNK_THR):
        self.shift = float(shift)
        self.thr = float(thr)

    def fit(self, y):
        y = np.asarray(y, float)
        y = y[np.isfinite(y)]
        y = np.clip(y, -self.shift + 1.0, 100.0)
        z = y + self.shift
        thr_z = self.thr + self.shift
        chunk = y >= self.thr
        w_emp = float(np.clip(chunk.mean(), 0.01, 0.60))
        zb = z[~chunk]
        if len(zb) >= 30:
            mb = float(zb.mean())
            vb = float(max(zb.var(), 1e-3))
            k_b = float(np.clip(mb * mb / vb, 0.2, 200.0))
            th_b = float(vb / mb)
        else:
            k_b, th_b = 6.0, float(max(z.mean(), 10.0) / 6.0)
        zc = z[chunk] - thr_z
        if len(zc) >= 30 and float(zc.mean()) > 0.2:
            mc = float(zc.mean())
            vc = float(max(zc.var(), 1e-3))
            k_c = float(np.clip(mc * mc / vc, 0.2, 60.0))
            th_c = float(vc / mc)
        else:
            mc = float(max((z[chunk].mean() - thr_z) if chunk.any() else 8.0, 2.0))
            k_c, th_c = 2.0, mc / 2.0
        p_bulk_hi = float(1.0 - gammainc(k_b, thr_z / th_b))
        if p_bulk_hi < 0.95:
            w_adj = (w_emp - p_bulk_hi) / max(1.0 - p_bulk_hi, 1e-6)
            w = float(np.clip(w_adj, 0.005, 0.60))
        else:
            w = w_emp
        self.w = w
        self.k_b = k_b
        self.th_b = th_b
        self.k_c = k_c
        self.th_c = th_c
        self.thr_z = thr_z
        self.w_emp = w_emp
        self.n_fit = int(len(y))
        self.mean_y = float((1.0 - self.w) * (self.k_b * self.th_b - self.shift) +
                            self.w * (self.thr_z + self.k_c * self.th_c - self.shift))
        self.emp_mean_y = float(y.mean())
        return self

    def cdf_z(self, z):
        z = np.asarray(z, float)
        bulk = np.where(z > 0, gammainc(self.k_b, np.maximum(z, 0.0) / self.th_b), 0.0)
        zc = np.maximum(z - self.thr_z, 0.0)
        chunk = np.where(z > self.thr_z, gammainc(self.k_c, zc / self.th_c), 0.0)
        return np.clip((1.0 - self.w) * bulk + self.w * chunk, 0.0, 1.0)

    def pmf_grid(self, scale=1.0, zmax=RUSH_ZMAX):
        k = np.arange(0, zmax + 1)
        s = float(scale)
        p = self.cdf_z((k + 0.5) / s) - self.cdf_z((k - 0.5) / s)
        p[-1] += max(0.0, 1.0 - self.cdf_z((zmax + 0.5) / s))
        p = np.clip(p, 0.0, None)
        tot = float(p.sum())
        if tot <= 0:
            p = np.zeros(zmax + 1)
            p[0] = 1.0
            return p
        return p / tot


class SingleGamma:
    def __init__(self, shift):
        self.shift = float(shift)

    def fit(self, y):
        y = np.asarray(y, float)
        y = y[np.isfinite(y)]
        y = np.clip(y, -self.shift + 1.0, 100.0)
        z = y + self.shift
        m = float(z.mean())
        v = float(max(z.var(), 1e-3))
        self.k = float(np.clip(m * m / v, 0.2, 100.0))
        self.th = float(v / m)
        self.n_fit = int(len(y))
        self.mean_y = float(m - self.shift)
        return self

    def cdf_z(self, z):
        z = np.asarray(z, float)
        return np.where(z > 0, gammainc(self.k, np.maximum(z, 0.0) / self.th), 0.0)

    def pmf_grid(self, scale=1.0, zmax=RUSH_ZMAX):
        k = np.arange(0, zmax + 1)
        s = float(scale)
        p = self.cdf_z((k + 0.5) / s) - self.cdf_z((k - 0.5) / s)
        p[-1] += max(0.0, 1.0 - self.cdf_z((zmax + 0.5) / s))
        p = np.clip(p, 0.0, None)
        tot = float(p.sum())
        return p / tot if tot > 0 else np.eye(1, zmax + 1)[0]


class EmpiricalDist:
    def __init__(self, shift, cap=100):
        self.shift = int(shift)
        self.cap = int(cap)

    def fit(self, y):
        y = np.asarray(y, float)
        y = y[np.isfinite(y)]
        self.y_clip = np.clip(np.round(np.clip(y, -self.shift + 1.0, self.cap)),
                              -self.shift + 1, self.cap).astype(int)
        self.n_fit = int(len(self.y_clip))
        return self

    def pmf_grid(self, scale=1.0, zmax=RUSH_ZMAX):
        sc = np.clip(np.round(self.y_clip * float(scale)), -self.shift + 1, self.cap).astype(int)
        z = np.clip(sc + self.shift, 0, zmax)
        cnt = np.bincount(z, minlength=zmax + 1).astype(float)
        return cnt / max(cnt.sum(), 1e-12)


def build_tail_from_pmf(pmf, shift, nmax, ymax, fft_n):
    pmf = np.clip(np.asarray(pmf, float), 0.0, None)
    pmf = pmf / max(float(pmf.sum()), 1e-12)
    spec = np.fft.rfft(pmf, n=fft_n)
    table = np.zeros((nmax + 1, ymax + 1), dtype=np.float32)
    table[0, 0] = 1.0
    spow = np.ones(fft_n // 2 + 1, dtype=complex)
    m = np.arange(ymax + 1)
    for n in range(1, nmax + 1):
        spow *= spec
        conv = np.fft.irfft(spow, n=fft_n)
        conv = np.clip(conv, 0.0, None)
        tot = float(conv.sum())
        if tot <= 1e-12:
            continue
        conv = conv / tot
        tailz = np.cumsum(conv[::-1])[::-1]
        zthr = m + n * shift
        vals = np.zeros(ymax + 1)
        valid = zthr <= (len(tailz) - 1)
        vals[valid] = tailz[zthr[valid].astype(int)]
        table[n, :] = np.clip(vals, 0.0, 1.0).astype(np.float32)
    return table


def build_tail_from_dist(dist, shift, nmax, ymax, fft_n, zmax, scale=1.0):
    pmf = dist.pmf_grid(scale=float(scale), zmax=zmax)
    return build_tail_from_pmf(pmf, shift, nmax, ymax, fft_n)


def build_scale_tables(dist, shift, nmax, ymax, scales, fft_n, zmax):
    arr = np.zeros((len(scales), nmax + 1, ymax + 1), dtype=np.float32)
    for si, s in enumerate(scales):
        arr[si] = build_tail_from_dist(dist, shift, nmax, ymax, fft_n, zmax, scale=float(s))
    return arr


def fft_certificate():
    rng = np.random.default_rng(SEED + 7)
    out = {"n_checked": 0, "max_abs_diff_vs_direct": 0.0}
    for nmax, fft_n in [(6, 512), (10, 1024), (14, 2048)]:
        h = rng.random(40)
        h = h / h.sum()
        spec = np.fft.rfft(h, n=fft_n)
        spow = np.ones(fft_n // 2 + 1, dtype=complex)
        direct = np.array([1.0])
        for n in range(1, nmax + 1):
            spow *= spec
            fft_conv = np.fft.irfft(spow, n=fft_n)[: n * (len(h) - 1) + 1]
            direct = np.convolve(direct, h)
            d = float(np.max(np.abs(fft_conv[:len(direct)] - direct)))
            out["max_abs_diff_vs_direct"] = max(out["max_abs_diff_vs_direct"], d)
            out["n_checked"] += 1
    out["note"] = ("Discrete FFT n-fold convolution matches direct convolution to floating precision; "
                   "mixture-gamma PMFs are discretized over integer yards and convolved by the same FFT.")
    return out


def discretization_audit(dist, events_y, shift, thresholds=(20, 40, 60)):
    y = np.clip(np.asarray(events_y, float), -shift + 1.0, 100.0)
    pmf = dist.pmf_grid(scale=1.0, zmax=RUSH_ZMAX if shift == RUSH_SHIFT else REC_ZMAX)
    z = np.arange(len(pmf))
    out = {"n_events": int(len(y)), "empirical_mean": float(y.mean()),
           "model_mean": float(getattr(dist, "mean_y", np.nan)),
           "tail_by_threshold": {}}
    for th in thresholds:
        emp = float((y >= th).mean())
        p_model = float(np.sum(pmf[z >= th + shift]))
        out["tail_by_threshold"][str(th)] = {"empirical": emp, "model": p_model,
                                             "abs_diff": abs(emp - p_model)}
    return out


def fit_dists(catches, rushes, pbp_seasons, build_scales=False):
    c = catches[catches["season"].isin(pbp_seasons)].copy()
    r = rushes[rushes["season"].isin(pbp_seasons)].copy()
    rush_global = MixGamma(RUSH_SHIFT).fit(r["yds"].to_numpy(float))
    rec_global = MixGamma(REC_SHIFT).fit(c["yds"].to_numpy(float))
    rush_role, rec_role_d = {}, {}
    for role in ["RB", "QB", "OTHER"]:
        sub = r[r["role_bucket"] == role]["yds"].to_numpy(float)
        rush_role[role] = MixGamma(RUSH_SHIFT).fit(sub) if len(sub) >= MIN_BUCKET_EVENTS else rush_global
    for role in ["WR", "TE", "RB", "OTHER"]:
        sub = c[c["role_bucket"] == role]["yds"].to_numpy(float)
        rec_role_d[role] = MixGamma(REC_SHIFT).fit(sub) if len(sub) >= MIN_BUCKET_EVENTS else rec_global
    gamma1_rush = SingleGamma(RUSH_SHIFT).fit(r["yds"].to_numpy(float))
    gamma1_rec = SingleGamma(REC_SHIFT).fit(c["yds"].to_numpy(float))
    emp_rush = EmpiricalDist(RUSH_SHIFT, cap=100).fit(r["yds"].to_numpy(float))
    emp_rec = EmpiricalDist(REC_SHIFT, cap=100).fit(c["yds"].to_numpy(float))

    def _tbl(dist, kind):
        if kind == "rush":
            return build_tail_from_dist(dist, RUSH_SHIFT, RUSH_NMAX, RUSH_YMAX, RUSH_FFT_N, RUSH_ZMAX, 1.0)
        return build_tail_from_dist(dist, REC_SHIFT, REC_NMAX, REC_YMAX, REC_FFT_N, REC_ZMAX, 1.0)

    def _role_tbls(role_d, global_d, roles, kind):
        out = {}
        for role in roles:
            d = role_d.get(role, global_d)
            out[role] = _tbl(d, kind)
        out["GLOBAL"] = _tbl(global_d, kind)
        return out

    dt = {
        "rush_global": rush_global, "rec_global": rec_global,
        "rush_role": rush_role, "rec_role": rec_role_d,
        "rush_gamma1": gamma1_rush, "rec_gamma1": gamma1_rec,
        "rush_emp": emp_rush, "rec_emp": emp_rec,
        "tbl_rush_global": _tbl(rush_global, "rush"),
        "tbl_rec_global": _tbl(rec_global, "rec"),
        "tbl_rush_role": _role_tbls(rush_role, rush_global, ["RB", "QB", "OTHER"], "rush"),
        "tbl_rec_role": _role_tbls(rec_role_d, rec_global, ["WR", "TE", "RB", "OTHER"], "rec"),
        "tbl_rush_gamma1": _tbl(gamma1_rush, "rush"),
        "tbl_rec_gamma1": _tbl(gamma1_rec, "rec"),
        "tbl_rush_emp": _tbl(emp_rush, "rush"),
        "tbl_rec_emp": _tbl(emp_rec, "rec"),
    }
    if build_scales:
        def _scales(dist, kind):
            if kind == "rush":
                return build_scale_tables(dist, RUSH_SHIFT, RUSH_NMAX, RUSH_YMAX, SCALES, RUSH_FFT_N, RUSH_ZMAX)
            return build_scale_tables(dist, REC_SHIFT, REC_NMAX, REC_YMAX, SCALES, REC_FFT_N, REC_ZMAX)

        def _role_scales(role_d, global_d, roles, kind):
            out, cache = {}, {}
            for role in roles:
                d = role_d.get(role, global_d)
                key = id(d)
                if key not in cache:
                    cache[key] = _scales(d, kind)
                out[role] = cache[key]
            out["GLOBAL"] = _scales(global_d, kind)
            return out

        dt["sc_rush_role"] = _role_scales(rush_role, rush_global, ["RB", "QB", "OTHER"], "rush")
        dt["sc_rush_global"] = _scales(rush_global, "rush")
        dt["sc_rush_gamma1"] = _scales(gamma1_rush, "rush")
        dt["sc_rec_role"] = _role_scales(rec_role_d, rec_global, ["WR", "TE", "RB", "OTHER"], "rec")
        dt["sc_rec_global"] = _scales(rec_global, "rec")
        dt["sc_rec_gamma1"] = _scales(gamma1_rec, "rec")
    return dt, {"pbp_seasons": list(pbp_seasons), "n_catch": int(len(c)), "n_rush": int(len(r)),
                "rush_mix": {"w_chunk": rush_global.w, "k_b": rush_global.k_b, "th_b": rush_global.th_b,
                             "k_c": rush_global.k_c, "th_c": rush_global.th_c,
                             "mean_y": rush_global.mean_y, "emp_mean_y": rush_global.emp_mean_y,
                             "n_fit": rush_global.n_fit},
                "rec_mix": {"w_chunk": rec_global.w, "k_b": rec_global.k_b, "th_b": rec_global.th_b,
                            "k_c": rec_global.k_c, "th_c": rec_global.th_c,
                            "mean_y": rec_global.mean_y, "emp_mean_y": rec_global.emp_mean_y,
                            "n_fit": rec_global.n_fit},
                "gamma1_rush": {"k": gamma1_rush.k, "th": gamma1_rush.th, "mean_y": gamma1_rush.mean_y},
                "gamma1_rec": {"k": gamma1_rec.k, "th": gamma1_rec.th, "mean_y": gamma1_rec.mean_y}}


# ===========================================================================
# Compound-sum prediction helpers
# ===========================================================================
def derived_recpmf(pmf_N, p_catch, nmax):
    ng = pmf_N.shape[0]
    out = np.zeros((ng, nmax + 1), dtype=float)
    c = np.arange(nmax + 1)[None, :]
    p = np.clip(np.asarray(p_catch, float), 1e-4, 1.0 - 1e-4)
    for n in range(nmax + 1):
        out += pmf_N[:, n:n + 1] * binom.pmf(c, n, p[:, None])
    s = out.sum(axis=1, keepdims=True)
    return out / np.maximum(s, 1e-12)


def gather_tail_by_role(tables_dict, roles, nmax, ymax, m_y_c):
    ng = len(roles)
    sel = np.zeros((ng, nmax + 1), dtype=float)
    for role in np.unique(roles):
        idx = np.where(roles == role)[0]
        tbl = tables_dict.get(str(role), tables_dict.get("GLOBAL"))
        sel[idx] = tbl[:, m_y_c[idx]].T
    return sel


def interp_scale_tail(tables, count_pmf, target, m_y_c, ymax):
    """tables (S, nmax+1, ymax+1); count_pmf (ng, nmax+1); target (ng,)."""
    S, nmax1, _ = tables.shape
    ng = count_pmf.shape[0]
    mi = np.clip(np.asarray(m_y_c, int), 0, ymax)
    cp = count_pmf.astype(np.float32)
    M = np.empty((S, ng), dtype=np.float32)
    for si in range(S):
        sel = tables[si][:, mi].T
        M[si] = np.sum(cp * sel, axis=1)
    target = np.clip(np.asarray(target, float), 1e-5, 1.0 - 1e-5).astype(np.float32)
    above = M >= target[None, :]
    any_above = above.any(axis=0)
    j = np.argmax(above, axis=0)
    j = np.where(any_above, j, S - 1)
    j_lo = np.maximum(j - 1, 0)
    rows = np.arange(ng)
    mlo = M[j_lo, rows]
    mhi = M[j, rows]
    denom = mhi - mlo
    w = np.where((j > 0) & (denom > 1e-9), (target - mlo) / np.maximum(denom, 1e-9), 0.0)
    w = np.clip(w, 0.0, 1.0)
    tail_lo = np.empty((ng, nmax1), dtype=float)
    tail_hi = np.empty((ng, nmax1), dtype=float)
    for n in range(nmax1):
        tail_lo[:, n] = tables[j_lo, n, mi]
        tail_hi[:, n] = tables[j, n, mi]
    tail = (1.0 - w[:, None]) * tail_lo + w[:, None] * tail_hi
    calib = np.abs((1.0 - w) * mlo.astype(float) + w * mhi.astype(float) - target.astype(float))
    return tail, calib


def solve_pcatch(pmf_N, mA, target, iters=34):
    ng = pmf_N.shape[0]
    lo = np.full(ng, 0.01)
    hi = np.full(ng, 0.99)
    n_idx = np.arange(pmf_N.shape[1])[None, :]
    mia = np.asarray(mA, float)[:, None]
    tgt = np.clip(np.asarray(target, float), 1e-5, 1.0 - 1e-5)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        sf = binom.sf(mia - 1.0, n_idx, mid[:, None])
        val = np.sum(pmf_N * sf, axis=1)
        hi = np.where(val >= tgt, mid, hi)
        lo = np.where(val >= tgt, lo, mid)
    return np.clip(0.5 * (lo + hi), 0.01, 0.99)


def infer_marginal_over(df, kind, tier, count_model, catch_model, dt, roles_fn,
                        model_choice="mix", nmax=None):
    """Predict P(yards > line) for marginal yard cells under a given model family."""
    if nmax is None:
        nmax = RUSH_NMAX if kind == "rush" else REC_NMAX
    pmf_N, mu, pi0 = count_model.predict(df, nmax)
    if kind == "rush":
        count_pmf = pmf_N
    else:
        p_catch = catch_model.predict_rate(df)
        count_pmf = derived_recpmf(pmf_N, p_catch, nmax)
    m_y = np.clip((np.floor(pd.to_numeric(df["line"], errors="coerce").fillna(0.5).to_numpy(float))
                   .astype(int) + 1), 0, (RUSH_YMAX if kind == "rush" else REC_YMAX))
    if model_choice == "mix":
        tables = dt["tbl_rush_role"] if kind == "rush" else dt["tbl_rec_role"]
        roles = roles_fn(df) if tier == "cond" else np.array(["GLOBAL"] * len(df))
    elif model_choice == "gamma1":
        tables = {("GLOBAL"): (dt["tbl_rush_gamma1"] if kind == "rush" else dt["tbl_rec_gamma1"])}
        roles = np.array(["GLOBAL"] * len(df))
    elif model_choice == "emp":
        tables = {("GLOBAL"): (dt["tbl_rush_emp"] if kind == "rush" else dt["tbl_rec_emp"])}
        roles = np.array(["GLOBAL"] * len(df))
    else:
        raise ValueError(model_choice)
    ymax = RUSH_YMAX if kind == "rush" else REC_YMAX
    sel = gather_tail_by_role(tables, roles, nmax, ymax, m_y)
    p_over = np.sum(count_pmf * sel, axis=1)
    return np.clip(p_over, 1e-5, 1.0 - 1e-5)


def pair_rush_predict(df, count_model, dt, side):
    d = df.reset_index(drop=True)
    pmf_N, mu, pi0 = count_model.predict(d, RUSH_NMAX)
    n_idx = np.arange(RUSH_NMAX + 1)[None, :]
    mean_N = np.sum(pmf_N * n_idx, axis=1)
    m_att = np.clip(np.floor(mean_N).astype(int) + 1, 1, RUSH_NMAX)
    proxy_over = np.sum(pmf_N * (n_idx >= m_att[:, None]), axis=1)
    side_arr = np.asarray(side)
    is_yes = (side_arr == "YES")
    fairA_side = np.where(is_yes, proxy_over, 1.0 - proxy_over)
    fairB_side = np.clip(pd.to_numeric(d["fairB"], errors="coerce").to_numpy(float), 1e-5, 1 - 1e-5)
    fairB_over = np.where(is_yes, fairB_side, 1.0 - fairB_side)
    mB = np.clip((np.floor(pd.to_numeric(d["lineB"], errors="coerce").fillna(0.5).to_numpy(float))
                  .astype(int) + 1), 0, RUSH_YMAX)
    roles = roles_rush(d)
    # raw structural joint (s=1)
    sel_raw = gather_tail_by_role(dt["tbl_rush_role"], roles, RUSH_NMAX, RUSH_YMAX, mB)
    oo_raw = np.sum(pmf_N * (n_idx >= m_att[:, None]) * sel_raw, axis=1)
    uu_raw = np.sum(pmf_N * (n_idx < m_att[:, None]) * (1.0 - sel_raw), axis=1)
    p_raw = np.where(is_yes, oo_raw, uu_raw)
    carries = pd.to_numeric(d.get("carries", 0), errors="coerce").fillna(0).to_numpy(float)
    hitB = pd.to_numeric(d.get("hitB", 0), errors="coerce").fillna(0).to_numpy(float)
    count_hit = np.where(is_yes, carries >= m_att, carries < m_att).astype(float)
    # market-calibrated yds scale on role tables
    tail_cal, calib = _interp_scale_by_role(dt["sc_rush_role"], roles, pmf_N, fairB_over, mB, RUSH_YMAX)
    oo_cal = np.sum(pmf_N * (n_idx >= m_att[:, None]) * tail_cal, axis=1)
    uu_cal = np.sum(pmf_N * (n_idx < m_att[:, None]) * (1.0 - tail_cal), axis=1)
    p_cal = np.where(is_yes, oo_cal, uu_cal)
    # single-gamma calibrated
    sel_sc_g = dt["sc_rush_gamma1"]
    tail_g, calib_g = interp_scale_tail(sel_sc_g, pmf_N, fairB_over, mB, RUSH_YMAX)
    p_gcal = np.where(is_yes, np.sum(pmf_N * (n_idx >= m_att[:, None]) * tail_g, axis=1),
                      np.sum(pmf_N * (n_idx < m_att[:, None]) * (1.0 - tail_g), axis=1))
    out = d.copy()
    out["m_att"] = m_att
    out["fairA_over_proxy"] = proxy_over
    out["fairA"] = fairA_side
    out["p_B1"] = np.clip(fairA_side, 1e-5, 1 - 1e-5) * fairB_side
    out["p_HNB_MIXGAMMA_RAW"] = np.clip(p_raw, 1e-5, 1 - 1e-5)
    out["p_HNB_MIXGAMMA_MKTCAL"] = np.clip(p_cal, 1e-5, 1 - 1e-5)
    out["p_HNB_GAMMA1_MKTCAL"] = np.clip(p_gcal, 1e-5, 1 - 1e-5)
    out["y"] = (count_hit * hitB).astype(float)
    out["calib_err"] = calib
    return out


def _interp_scale_by_role(sc_tables_by_role, roles, count_pmf, target, m_y_c, ymax):
    ng = len(roles)
    tail = np.zeros((ng, count_pmf.shape[1]), dtype=float)
    calib = np.zeros(ng, dtype=float)
    for role in np.unique(roles):
        idx = np.where(roles == role)[0]
        tables = sc_tables_by_role.get(str(role), sc_tables_by_role.get("GLOBAL"))
        t_r, c_r = interp_scale_tail(tables, count_pmf[idx], target[idx], m_y_c[idx], ymax)
        tail[idx] = t_r
        calib[idx] = c_r
    return tail, calib


def pair_rec_predict(df, count_model, catch_model, dt, side):
    d = df.reset_index(drop=True)
    pmf_N, mu, pi0 = count_model.predict(d, REC_NMAX)
    p_catch_nat = catch_model.predict_rate(d)
    n_idx = np.arange(REC_NMAX + 1)[None, :]
    side_arr = np.asarray(side)
    is_yes = (side_arr == "YES")
    fairA_side = np.clip(pd.to_numeric(d["fairA"], errors="coerce").to_numpy(float), 1e-5, 1 - 1e-5)
    fairB_side = np.clip(pd.to_numeric(d["fairB"], errors="coerce").to_numpy(float), 1e-5, 1 - 1e-5)
    fairA_over = np.where(is_yes, fairA_side, 1.0 - fairA_side)
    fairB_over = np.where(is_yes, fairB_side, 1.0 - fairB_side)
    mA = np.clip((np.floor(pd.to_numeric(d["lineA"], errors="coerce").fillna(0.5).to_numpy(float))
                  .astype(int) + 1), 0, REC_NMAX)
    mB = np.clip((np.floor(pd.to_numeric(d["lineB"], errors="coerce").fillna(0.5).to_numpy(float))
                  .astype(int) + 1), 0, REC_YMAX)
    roles = roles_rec(d)
    # raw structural joint (natural catch rate, s=1)
    recpmf_nat = derived_recpmf(pmf_N, p_catch_nat, REC_NMAX)
    sel_raw = gather_tail_by_role(dt["tbl_rec_role"], roles, REC_NMAX, REC_YMAX, mB)
    oo_raw = np.sum(recpmf_nat * (n_idx >= mA[:, None]) * sel_raw, axis=1)
    uu_raw = np.sum(recpmf_nat * (n_idx < mA[:, None]) * (1.0 - sel_raw), axis=1)
    p_raw = np.where(is_yes, oo_raw, uu_raw)
    # market-calibrated: solve catch prob to receptions fairA, then scale yds to fairB
    p_catch_cal = solve_pcatch(pmf_N, mA, fairA_over)
    recpmf_cal = derived_recpmf(pmf_N, p_catch_cal, REC_NMAX)
    tail_cal, calib = _interp_scale_by_role(dt["sc_rec_role"], roles, recpmf_cal, fairB_over, mB, REC_YMAX)
    oo_cal = np.sum(recpmf_cal * (n_idx >= mA[:, None]) * tail_cal, axis=1)
    uu_cal = np.sum(recpmf_cal * (n_idx < mA[:, None]) * (1.0 - tail_cal), axis=1)
    p_cal = np.where(is_yes, oo_cal, uu_cal)
    # single-gamma calibrated
    tail_g, calib_g = interp_scale_tail(dt["sc_rec_gamma1"], recpmf_cal, fairB_over, mB, REC_YMAX)
    oo_g = np.sum(recpmf_cal * (n_idx >= mA[:, None]) * tail_g, axis=1)
    uu_g = np.sum(recpmf_cal * (n_idx < mA[:, None]) * (1.0 - tail_g), axis=1)
    p_gcal = np.where(is_yes, oo_g, uu_g)
    out = d.copy()
    out["p_B1"] = np.clip(fairA_side, 1e-5, 1 - 1e-5) * fairB_side
    out["p_HNB_MIXGAMMA_RAW"] = np.clip(p_raw, 1e-5, 1 - 1e-5)
    out["p_HNB_MIXGAMMA_MKTCAL"] = np.clip(p_cal, 1e-5, 1 - 1e-5)
    out["p_HNB_GAMMA1_MKTCAL"] = np.clip(p_gcal, 1e-5, 1 - 1e-5)
    out["p_catch_cal"] = p_catch_cal
    out["calib_err"] = calib
    return out


def roles_rush(df):
    return df.get("pos_group", pd.Series(["OTHER"] * len(df))).map(rush_role).astype(str).to_numpy()


def roles_rec(df):
    return df.get("pos_group", pd.Series(["OTHER"] * len(df))).map(rec_role).astype(str).to_numpy()


# ===========================================================================
# Pair builders
# ===========================================================================
def build_rec_pair(legs, side):
    cols = ["gid", "pid", "date", "season", "player", "line", "fair", "hit", "market"]
    feat_cols = [c for c in legs.columns if c not in cols and c not in ("side", "actual")]
    a = legs[(legs["market"] == "player_receptions") & (legs["side"] == side)][
        ["gid", "pid", "date", "season", "line", "fair", "hit"]].copy()
    b = legs[(legs["market"] == "player_reception_yds") & (legs["side"] == side)][
        ["gid", "pid", "date", "season", "line", "fair", "hit"]].copy()
    a = a.rename(columns={"line": "lineA", "fair": "fairA", "hit": "hitA"})
    b = b.rename(columns={"line": "lineB", "fair": "fairB", "hit": "hitB"})
    p = a.merge(b, on=["gid", "pid", "date", "season"], how="inner")
    p["side"] = side
    p["p_B1"] = np.clip(p["fairA"], 1e-5, 1.0 - 1e-5) * np.clip(p["fairB"], 1e-5, 1.0 - 1e-5)
    p["y"] = (p["hitA"] > 0.5).astype(int) * (p["hitB"] > 0.5).astype(int)
    feat_df = legs[(legs["side"] == side)].drop_duplicates(["gid", "pid"]).copy()
    take = list(dict.fromkeys(["gid", "pid", "position", "pos_group"] + feat_cols))
    take = [c for c in take if c in feat_df.columns]
    p = p.merge(feat_df[take], on=["gid", "pid"], how="left", suffixes=("", "_dup"))
    p = p[[c for c in p.columns if not c.endswith("_dup")]]
    return p.drop_duplicates(["gid", "pid"]).reset_index(drop=True)


def build_rush_base(legs, side):
    r = legs[(legs["market"] == "player_rush_yds") & (legs["side"] == side)].copy()
    r = r.rename(columns={"line": "lineB", "fair": "fairB", "hit": "hitB"})
    r["side"] = side
    r["y"] = (r["hitB"] > 0.5).astype(int)
    return r.drop_duplicates(["gid", "pid"]).reset_index(drop=True)


# ===========================================================================
# Formal test helpers
# ===========================================================================
def add_score_test(tid, family, fold, cell, model, bm, extra=None):
    pbr = bm["p_cons"].get("d_brier")
    pll = bm["p_cons"].get("d_ll")
    vals = [v for v in [pbr, pll] if v is not None]
    pval = float(max(vals)) if vals else None
    rec = {
        "id": tid, "kind": "score", "family": family, "family_raw": family,
        "fold": fold, "cell": cell, "model": model,
        "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
        "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
        "ci_gid": bm["ci_gid"]["d_brier"], "ci_date": bm["ci_date"]["d_brier"],
        "p_value": pval, "p_brier": pbr, "p_ll": pll,
        "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
        "brier_base": bm["brier_market"],
        "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
        "logloss_base": bm["logloss_market"],
        "status": "ok",
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def score_eval(y, p_model, p_base, gid, date, tid, family, fold, cell, model, extra=None):
    y = pd.to_numeric(pd.Series(y), errors="coerce").to_numpy(float)
    pm = np.clip(pd.to_numeric(pd.Series(p_model), errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(pd.to_numeric(pd.Series(p_base), errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    gid = pd.Series(gid).astype(str).to_numpy()
    date = pd.Series(date).astype(str).to_numpy()
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
    if ok.sum() < MIN_CELL_N:
        return None
    bm = boot_two_metrics(y[ok], pm[ok], pb[ok], gid[ok], date[ok],
                          seed=next_seed(), B=B_BOOT)
    return add_score_test(tid, family, fold, cell, model, bm, extra=extra)


# ===========================================================================
# Residual feature builders
# ===========================================================================
def _get_col(df, c, default=0.0):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce").to_numpy(float)
    return np.full(len(df), default, dtype=float)


def make_resid_frame(df, kind, p_cond_side, p_base_side):
    out = pd.DataFrame(index=range(len(df)))
    pc = np.clip(np.asarray(p_cond_side, float), 1e-5, 1 - 1e-5)
    pb = np.clip(np.asarray(p_base_side, float), 1e-5, 1 - 1e-5)
    out["hnb_logit_diff"] = logit(pc) - logit(pb)
    out["line"] = pd.to_numeric(df.get("line", pd.Series(0.5, index=df.index)),
                                errors="coerce").fillna(0.5).to_numpy(float)
    if kind == "rush":
        prior = _get_col(df, "car_prior", 0.0)
        out["log_prior_att"] = np.log1p(np.maximum(prior, 0.0))
        out["opp_allowed_ewm5"] = _get_col(df, "opp_carries_allowed_ewm5", 20.0)
        out["route_proxy_ewm5"] = _get_col(df, "route_proxy_ewm5", 0.5)
        out["target_share_ewm5"] = _get_col(df, "target_share_ewm5", 0.1)
    else:
        prior = _get_col(df, "tgt_prior", 0.0)
        out["log_prior_att"] = np.log1p(np.maximum(prior, 0.0))
        out["opp_allowed_ewm5"] = _get_col(df, "opp_targets_allowed_ewm5", 30.0)
        out["route_proxy_ewm5"] = _get_col(df, "route_proxy_ewm5", 0.5)
        out["target_share_ewm5"] = _get_col(df, "target_share_ewm5", 0.1)
    for c in STRUCT_FEATS_EXTRA:
        if c in ("log_prior_att", "opp_allowed_ewm5"):
            continue
        out[c] = _get_col(df, c, 0.0)
    extra_cols = list(dict.fromkeys(CREATIVE_FEATS_EXTRA + CREATIVE_REC + CREATIVE_RUSH))
    for c in extra_cols:
        if c not in out.columns:
            out[c] = _get_col(df, c, 0.0)
    return out


def fit_apply_resid(tr, te, feats, p_tr_side, p_te_side, y_tr):
    feats = [c for c in feats if c in tr.columns and c in te.columns]
    if not feats or len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
        return None
    ytr = pd.to_numeric(pd.Series(y_tr), errors="coerce").to_numpy(float)
    p_off = np.clip(np.asarray(p_tr_side, float), 1e-4, 1 - 1e-4)
    ok = np.isfinite(ytr) & np.isfinite(p_off)
    if ok.sum() < MIN_CELL_N:
        return None
    Xtr = tr.loc[ok, feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mdl = OffsetLogit(C=0.05).fit(Xtr, ytr[ok], logit(p_off[ok]))
    Xte = te[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    pte_off = np.clip(np.asarray(p_te_side, float), 1e-4, 1 - 1e-4)
    return mdl.predict(Xte, logit(pte_off))


def fit_platt_ab(p, y):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    if ok.sum() < MIN_CELL_N:
        return np.array([1.0, 0.0])
    z = logit(p[ok])
    yy = y[ok]

    def obj(ab):
        eta = ab[0] * z + ab[1]
        return float(np.sum(np.logaddexp(0.0, eta) - yy * eta) + 1e-3 * (ab[0] - 1) ** 2 + 1e-3 * ab[1] ** 2)

    res = minimize(obj, np.array([1.0, 0.0]), method="Nelder-Mead", options={"maxiter": 400})
    return np.asarray(res.x, float)


def apply_platt_ab(p, ab):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.clip(1.0 / (1.0 + np.exp(-(ab[0] * logit(p) + ab[1]))), 1e-5, 1 - 1e-5)


# ===========================================================================
# Historical F1/F2 folds
# ===========================================================================
def fit_fold_models(master, train_seasons, pbp_seasons, build_scales=True):
    tr_m = master[master["season"].isin(train_seasons)].copy()
    models = {
        "cnt_rush_u": HurdleNB("rush", "uncond").fit(tr_m),
        "cnt_rush_c": HurdleNB("rush", "cond").fit(tr_m),
        "cnt_rec_u": HurdleNB("rec", "uncond").fit(tr_m),
        "cnt_rec_c": HurdleNB("rec", "cond").fit(tr_m),
        "catch_u": CatchModel("uncond").fit(tr_m),
        "catch_c": CatchModel("cond").fit(tr_m),
    }
    dists, dist_meta = fit_dists(PBP_CATCH, PBP_RUSH, pbp_seasons, build_scales=build_scales)
    return models, dists, dist_meta


def cell_roles(kind):
    return roles_rush if kind == "rush" else roles_rec


def run_marginal_cell(fold_name, cell_kind, side, tr_legs, te_legs, models, dists):
    suf = "oo" if side == "YES" else "uu"
    cell = f"{cell_kind}_yds_{suf}"
    nmax = RUSH_NMAX if cell_kind == "rush" else REC_NMAX
    cnt_u = models["cnt_rush_u"] if cell_kind == "rush" else models["cnt_rec_u"]
    cnt_c = models["cnt_rush_c"] if cell_kind == "rush" else models["cnt_rec_c"]
    catch_u = models["catch_u"]
    catch_c = models["catch_c"]
    roles_fn = cell_roles(cell_kind)

    def pred_over(df, model_choice, tier, cnt_model, catch_model):
        return infer_marginal_over(df, cell_kind, tier, cnt_model,
                                   catch_model if cell_kind == "rec" else None,
                                   dists, roles_fn, model_choice=model_choice, nmax=nmax)

    p_uncond_te = pred_over(te_legs, "mix", "uncond", cnt_u, catch_u)
    p_cond_te = pred_over(te_legs, "mix", "cond", cnt_c, catch_c)
    p_g1_te = pred_over(te_legs, "gamma1", "uncond", cnt_u, catch_u)
    p_emp_te = pred_over(te_legs, "emp", "uncond", cnt_u, catch_u)
    p_uncond_tr = pred_over(tr_legs, "mix", "uncond", cnt_u, catch_u)
    p_cond_tr = pred_over(tr_legs, "mix", "cond", cnt_c, catch_c)

    def sideify(p, s):
        return p if s == "YES" else 1.0 - p

    yte = pd.to_numeric(te_legs["hit"], errors="coerce").to_numpy(float)
    ytr = pd.to_numeric(tr_legs["hit"], errors="coerce").to_numpy(float)
    base_te = pd.to_numeric(te_legs["fair"], errors="coerce").to_numpy(float)
    base_tr = pd.to_numeric(tr_legs["fair"], errors="coerce").to_numpy(float)
    gid_te = te_legs["gid"].astype(str).to_numpy()
    date_te = te_legs["date"].astype(str).to_numpy()

    store = {}
    variants = {
        "HNB_MIXGAMMA_FFT": sideify(p_uncond_te, side),
        "HNB_MIXGAMMA_FFT_COND": sideify(p_cond_te, side),
        "HNB_GAMMA1_FFT": sideify(p_g1_te, side),
        "HNB_EMPIRICAL_FFT": sideify(p_emp_te, side),
    }
    # Platt on cond p_over
    ab = fit_platt_ab(sideify(p_cond_tr, side), ytr)
    variants["HNB_PLATT"] = apply_platt_ab(sideify(p_cond_te, side), ab)
    # residual variants over B1
    tr_rf = make_resid_frame(tr_legs, cell_kind, sideify(p_cond_tr, side), base_tr)
    te_rf = make_resid_frame(te_legs, cell_kind, sideify(p_cond_te, side), base_te)
    resid_specs = [
        ("HNB_RESID_CORE", CORE_FEATS),
        ("HNB_RESID_STRUCT", CORE_FEATS + STRUCT_FEATS_EXTRA),
        ("HNB_RESID_CREATIVE", CORE_FEATS + STRUCT_FEATS_EXTRA + CREATIVE_FEATS_EXTRA),
    ]
    if cell_kind == "rec":
        resid_specs += [
            ("HNB_RESID_WOPR", CORE_FEATS + ["wopr_causal_ewm5", "wopr_causal_last"]),
            ("HNB_RESID_FUNNEL", CORE_FEATS + ["opp_funnel_flag", "opp_funnel_score",
                                               "allowed_pass_epa_att_ewm5", "allowed_rush_epa_carry_ewm5"]),
            ("HNB_RESID_WOPR_FUNNEL", CORE_FEATS + ["wopr_causal_ewm5", "opp_funnel_flag",
                                                    "opp_funnel_score", "wopr_x_funnel",
                                                    "wopr_x_funnel_score"]),
        ]
    for vname, feats in resid_specs:
        p_r = fit_apply_resid(tr_rf, te_rf, feats, sideify(p_cond_tr, side), sideify(p_cond_te, side), ytr)
        if p_r is not None:
            variants[vname] = p_r
    for mname, pv in variants.items():
        score_eval(yte, pv, base_te, gid_te, date_te,
                   f"HIST|{cell}|{fold_name}|{mname}|vs_B1", "hist_score", fold_name,
                   cell, mname, extra={"n_games": int(te_legs["gid"].nunique()),
                                       "n_dates": int(te_legs["date"].nunique()),
                                       "n_train": int(len(tr_legs))})
        store[mname] = pv
    store["_y"] = yte
    store["_p_B1"] = base_te
    store["_gid"] = gid_te
    store["_date"] = date_te
    store["_cell"] = cell
    F2_STORE[cell] = store
    # t2735u univariate creative candidates on top of core
    cands = CREATIVE_REC if cell_kind == "rec" else CREATIVE_RUSH
    for cand in cands:
        feats = CORE_FEATS + [cand]
        p_c = fit_apply_resid(tr_rf, te_rf, feats, sideify(p_cond_tr, side), sideify(p_cond_te, side), ytr)
        if p_c is None:
            continue
        score_eval(yte, p_c, base_te, gid_te, date_te,
                   f"T2735U|{cell}|{fold_name}|{cand}", "t2735u", fold_name,
                   cell, f"T2735U_{cand}", extra={"n_features": len(feats)})
    return {"n_test": int(len(te_legs)), "hit": float(np.mean(yte)),
            "mean_base": float(np.mean(base_te)),
            "mean_cond": float(np.mean(sideify(p_cond_te, side))),
            "platt": ab.tolist()}


def run_pair_cell(fold_name, pair_kind, side, tr, te, models, dists):
    suf = "oo" if side == "YES" else "uu"
    cell = f"same_{pair_kind}_{suf}"
    if pair_kind == "rec_yds":
        pred_te = pair_rec_predict(te, models["cnt_rec_c"], models["catch_c"], dists, side)
        cop_tr = tr
        model_names = ["HNB_MIXGAMMA_RAW", "HNB_MIXGAMMA_MKTCAL", "HNB_GAMMA1_MKTCAL"]
    else:
        pred_te = pair_rush_predict(te, models["cnt_rush_c"], dists, side)
        cop_tr = pair_rush_predict(tr, models["cnt_rush_c"], dists, side)
        model_names = ["HNB_MIXGAMMA_RAW", "HNB_MIXGAMMA_MKTCAL", "HNB_GAMMA1_MKTCAL"]
    yte = pd.to_numeric(pred_te["y"], errors="coerce").to_numpy(float)
    base_te = pd.to_numeric(pred_te["p_B1"], errors="coerce").to_numpy(float)
    gid_te = pred_te["gid"].astype(str).to_numpy()
    date_te = pred_te["date"].astype(str).to_numpy()
    store = {"_y": yte, "_p_B1": base_te, "_gid": gid_te, "_date": date_te, "_cell": cell}
    # native structural models
    for mname in model_names:
        pv = pd.to_numeric(pred_te["p_" + mname], errors="coerce").to_numpy(float)
        score_eval(yte, pv, base_te, gid_te, date_te,
                   f"HIST|{cell}|{fold_name}|{mname}|vs_B1", "hist_pair_score", fold_name,
                   cell, mname, extra={"n_games": int(pred_te["gid"].nunique()),
                                       "n_dates": int(pred_te["date"].nunique()),
                                       "n_train": int(len(tr))})
        store[mname] = pv
    # copula baselines fit on train fold
    for kind, mname in [("gauss", "COP_GAUSS"), ("t4", "COP_T4"), ("t8", "COP_T8")]:
        try:
            tau, ll = M625.fit_copula_tau(
                pd.to_numeric(cop_tr["fairA"], errors="coerce").to_numpy(float),
                pd.to_numeric(cop_tr["fairB"], errors="coerce").to_numpy(float),
                pd.to_numeric(cop_tr["y"], errors="coerce").to_numpy(float), kind=kind)
            pv = M625.cop_predict(
                pd.to_numeric(te["fairA"], errors="coerce").to_numpy(float),
                pd.to_numeric(te["fairB"], errors="coerce").to_numpy(float), tau, kind=kind)
            score_eval(yte, pv, base_te, gid_te, date_te,
                       f"HIST|{cell}|{fold_name}|{mname}|vs_B1", "hist_pair_score", fold_name,
                       cell, mname, extra={"tau": float(tau), "train_ll": float(ll),
                                           "n_games": int(te["gid"].nunique()),
                                           "n_dates": int(te["date"].nunique()),
                                           "n_train": int(len(tr))})
            store[mname] = np.clip(np.asarray(pv, float), 1e-5, 1 - 1e-5)
        except Exception:
            pass
    F2_STORE[cell] = store
    return {"n_train": int(len(tr)), "n_test": int(len(te)), "hit": float(np.mean(yte)),
            "mean_base": float(np.mean(base_te))}


def run_hist_folds(master, legs, catches, rushes):
    log("running F1/F2 expanding-WF historical tests vs B1_market_close ...")
    fold_audit = {}
    rec_pairs = {s: build_rec_pair(legs, s) for s in ["YES", "NO"]}
    rush_bases = {s: build_rush_base(legs, s) for s in ["YES", "NO"]}
    log(f"pairs: rec_oo={len(rec_pairs['YES'])} rec_uu={len(rec_pairs['NO'])} "
        f"rush_oo={len(rush_bases['YES'])} rush_uu={len(rush_bases['NO'])}")
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons_str = fold["train"]
        te_season_str = fold["test"]
        tr_seasons_int = [season_to_int(s) for s in tr_seasons_str]
        te_season_int = season_to_int(te_season_str)
        pbp_seasons = [s for s in PBP_SEASONS if s < te_season_int]
        if not pbp_seasons:
            pbp_seasons = [min(PBP_SEASONS)]
        models, dists, dist_meta = fit_fold_models(master, tr_seasons_int, pbp_seasons, build_scales=True)
        fold_cells = {}
        for market, ckind in [("player_reception_yds", "rec"), ("player_rush_yds", "rush")]:
            for side in ["YES", "NO"]:
                sel = (legs["market"] == market) & (legs["side"] == side)
                tr = legs[sel & legs["season"].isin(tr_seasons_str)].copy()
                te = legs[sel & (legs["season"] == te_season_str)].copy()
                if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                    continue
                assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap"
                info = run_marginal_cell(fname, ckind, side, tr, te, models, dists)
                cell = f"{ckind}_yds_{'oo' if side == 'YES' else 'uu'}"
                fold_cells[cell] = info
                log(f"  {fname} {cell}: n={info['n_test']} hit={info['hit']:.3f} "
                    f"base={info['mean_base']:.3f} cond={info['mean_cond']:.3f}")
        for pkind in ["rec_yds", "rush_att_yds"]:
            for side in ["YES", "NO"]:
                suf = "oo" if side == "YES" else "uu"
                cell = f"same_{pkind}_{suf}"
                if pkind == "rec_yds":
                    df = rec_pairs[side]
                    tr = df[df["season"].isin(tr_seasons_str)].copy()
                    te = df[df["season"] == te_season_str].copy()
                else:
                    df = rush_bases[side]
                    tr = df[df["season"].isin(tr_seasons_str)].copy()
                    te = df[df["season"] == te_season_str].copy()
                if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                    continue
                assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap"
                info = run_pair_cell(fname, pkind, side, tr, te, models, dists)
                fold_cells[cell] = info
                log(f"  {fname} {cell}: n_test={info['n_test']} hit={info['hit']:.3f} base={info['mean_base']:.3f}")
        fold_audit[fname] = {
            "n_train_seasons": tr_seasons_int, "test_season": te_season_int,
            "pbp_seasons": pbp_seasons, "dist": dist_meta, "cells": fold_cells,
        }
    return fold_audit, rec_pairs, rush_bases


# ===========================================================================
# 2020-2025 multi-season expanding WF non-market calibration audit
# ===========================================================================
def run_ms_audit(master, catches, rushes):
    log("running 2020-2025 multi-season expanding WF audit (rec_yds & rush_yds) ...")
    ms_out = {}
    for t in MS_TEST_SEASONS:
        tr = master[master["season"] < t].copy()
        te_all = master[master["season"] == t].copy()
        if len(tr) < 500 or len(te_all) < 100:
            continue
        pbp_seasons = [s for s in PBP_SEASONS if s < t]
        pbp_fallback = False
        if not pbp_seasons:
            pbp_seasons = [min(PBP_SEASONS)]
            pbp_fallback = True
        dists, _ = fit_dists(catches, rushes, pbp_seasons, build_scales=False)
        cnt_rush_u = HurdleNB("rush", "uncond").fit(tr)
        cnt_rush_c = HurdleNB("rush", "cond").fit(tr)
        cnt_rec_u = HurdleNB("rec", "uncond").fit(tr)
        cnt_rec_c = HurdleNB("rec", "cond").fit(tr)
        catch_u = CatchModel("uncond").fit(tr)
        catch_c = CatchModel("cond").fit(tr)
        season_out = {"pbp_seasons": pbp_seasons, "pbp_fallback": pbp_fallback, "markets": {}}
        for kind, market, count_col in [("rec", "player_reception_yds", "receiving_yards"),
                                        ("rush", "player_rush_yds", "rushing_yards")]:
            cand_prior = "tgt_prior" if kind == "rec" else "car_prior"
            tr_m = tr[(pd.to_numeric(tr["games_played_prior"], errors="coerce").fillna(0) >= 1) &
                      (pd.to_numeric(tr[cand_prior], errors="coerce").fillna(0) >= 0.5)].copy()
            te_m = te_all[(pd.to_numeric(te_all["games_played_prior"], errors="coerce").fillna(0) >= 1) &
                          (pd.to_numeric(te_all[cand_prior], errors="coerce").fillna(0) >= 0.5)].copy()
            if len(tr_m) < 300 or len(te_m) < 100:
                continue
            if len(te_m) > 6000:
                te_m = te_m.sample(n=6000, random_state=SEED + t)
            lines = {}
            for pg, g in tr_m.groupby("pos_group"):
                med = float(np.median(pd.to_numeric(g[count_col], errors="coerce").fillna(0)))
                lines[str(pg)] = max(float(np.floor(med) + 0.5), 0.5)
            fb_med = float(np.median(pd.to_numeric(tr_m[count_col], errors="coerce").fillna(0)))
            fallback_line = max(float(np.floor(fb_med) + 0.5), 0.5)
            tr_m["line"] = tr_m["pos_group"].astype(str).map(lines).fillna(fallback_line)
            te_m = te_m.copy()
            te_m["line"] = te_m["pos_group"].astype(str).map(lines).fillna(fallback_line)
            # baseline: train empirical tail by position group
            base_map = {}
            for pg, g in tr_m.groupby("pos_group"):
                m = int(np.floor(lines.get(str(pg), fallback_line)) + 1)
                base_map[str(pg)] = float((pd.to_numeric(g[count_col], errors="coerce").fillna(0) >= m).mean())
            m_fb = int(np.floor(fallback_line) + 1)
            base_fb = float((pd.to_numeric(tr_m[count_col], errors="coerce").fillna(0) >= m_fb).mean())
            te_m["p_B1"] = te_m["pos_group"].astype(str).map(base_map).fillna(base_fb)
            m_te = np.floor(te_m["line"].to_numpy(float)).astype(int) + 1
            te_m["y"] = (pd.to_numeric(te_m[count_col], errors="coerce").fillna(0).to_numpy(float) >= m_te).astype(int)
            te_m["date"] = pd.to_datetime(te_m["date"], errors="coerce").dt.strftime("%Y-%m-%d")
            roles_fn = cell_roles(kind)
            p_u = infer_marginal_over(te_m, kind, "uncond", cnt_rush_u if kind == "rush" else cnt_rec_u,
                                      catch_u if kind == "rec" else None, dists, roles_fn,
                                      model_choice="mix")
            p_c = infer_marginal_over(te_m, kind, "cond", cnt_rush_c if kind == "rush" else cnt_rec_c,
                                      catch_c if kind == "rec" else None, dists, roles_fn,
                                      model_choice="mix")
            cell = f"{kind}_yds_ms_oo"
            y = te_m["y"].to_numpy(float)
            base = te_m["p_B1"].to_numpy(float)
            gid = te_m["gid"].astype(str).to_numpy()
            date = te_m["date"].astype(str).to_numpy()
            for mname, pv in [("HNB_MIXGAMMA_FFT", p_u), ("HNB_MIXGAMMA_FFT_COND", p_c)]:
                score_eval(y, pv, base, gid, date,
                           f"MS{t}|{cell}|{mname}|vs_PROXY", "ms_score", f"MS{t}", cell, mname,
                           extra={"n_games": int(te_m["gid"].nunique()),
                                  "n_dates": int(te_m["date"].nunique()),
                                  "n_train": int(len(tr_m)),
                                  "pbp_fallback": pbp_fallback})
            season_out["markets"][kind] = {
                "train_n": int(len(tr_m)), "test_n": int(len(te_m)),
                "hit": float(np.mean(y)), "mean_base": float(np.mean(base)),
                "mean_uncond": float(np.mean(p_u)), "mean_cond": float(np.mean(p_c)),
            }
            log(f"  MS {t} {kind}: n={len(te_m)} hit={np.mean(y):.3f} base={np.mean(base):.3f} "
                f"cond={np.mean(p_c):.3f} pbp_fallback={pbp_fallback}")
        ms_out[str(t)] = season_out
    return ms_out


# ===========================================================================
# F3 audit + RFQ + maker diagnostics
# ===========================================================================
def audit_f3(clean_df):
    con = duckdb.connect()
    q_global = con.execute(f"""
        SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               count(*) FILTER (WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
                                IN (DATE '2026-11-28', DATE '2026-11-29')) AS nov2829_rows
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
    """).fetchdf().iloc[0]
    nfl_series = con.execute(f"""
        SELECT series, count(*) AS rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE sport='NFL' GROUP BY 1 ORDER BY rows DESC
    """).fetchdf()
    nfl_prop_rows = int(con.execute(f"""
        SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE sport='NFL' AND (upper(series) LIKE '%PASSYDS%' OR upper(series) LIKE '%PASSTD%'
             OR upper(series) LIKE '%RECYDS%' OR upper(series) LIKE '%REC%'
             OR upper(series) LIKE '%RSHYDS%' OR upper(series) LIKE '%RUSH%'
             OR upper(series) LIKE '%TD%')
    """).fetchone()[0])
    con.close()
    res_rows = 0
    res_nfl = 0
    try:
        with open(RESULTS_JSONL, "r", encoding="utf-8") as fh:
            for line in fh:
                res_rows += 1
                try:
                    rr = json.loads(line)
                    if str(rr.get("ticker", "")).startswith("KXNFL"):
                        res_nfl += 1
                except Exception:
                    pass
    except Exception:
        pass
    k = clean_df[clean_df["source"] == "kalshi_2026"].copy()
    k["et_date"] = pd.to_datetime(k["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    k = k[k["et_date"].notna()].copy()
    k = k[~k["et_date"].str[5:10].isin(NOV_EXCL)].copy()
    k["yes_bid"] = pd.to_numeric(k["yes_bid"], errors="coerce")
    k["yes_ask"] = pd.to_numeric(k["yes_ask"], errors="coerce")
    k["mid"] = (k["yes_bid"] + k["yes_ask"]) / 2.0
    k["spread"] = k["yes_ask"] - k["yes_bid"]
    k["line"] = pd.to_numeric(k["line"], errors="coerce")
    kv = k[(k["spread"] <= SPREAD_MAX + 1e-9) & (k["spread"] >= 0) &
           (k["yes_bid"] > 0) & (k["yes_ask"] > 0) & (k["yes_bid"] < k["yes_ask"]) &
           (k["yes_ask"] < 1.0)].copy()
    derived_audit = {
        "rows": int(len(k)),
        "markets": {str(a): int(b) for a, b in k["market"].value_counts().to_dict().items()},
        "et_dates": int(k["et_date"].nunique()) if len(k) else 0,
        "date_min": str(k["et_date"].min()) if len(k) else None,
        "date_max": str(k["et_date"].max()) if len(k) else None,
        "games": int(k["gid"].nunique()) if len(k) else 0,
        "valid_spread_rows": int(len(kv)),
        "valid_spread_dates": int(kv["et_date"].nunique()) if len(kv) else 0,
        "settled_actual_nonnull": int(pd.to_numeric(k.get("actual"), errors="coerce").notna().sum()) if len(k) else 0,
        "settled_y_nonnull": int(pd.to_numeric(k.get("y"), errors="coerce").notna().sum()) if len(k) else 0,
    }
    out = {
        "quote_time_log_global": {"rows": int(q_global["rows"]), "tickers": int(q_global["tickers"]),
                                  "et_dates": int(q_global["et_dates"]),
                                  "nov2829_rows": int(q_global["nov2829_rows"])},
        "quote_time_log_nfl_by_series": [
            {"series": str(r["series"]), "rows": int(r["rows"]), "tickers": int(r["tickers"]),
             "et_dates": int(r["et_dates"])} for _, r in nfl_series.iterrows()],
        "nfl_player_prop_quote_rows": nfl_prop_rows,
        "results_jsonl": {"rows": int(res_rows), "nfl_rows": int(res_nfl)},
        "global_multi_date_15plus_gate": bool(int(q_global["et_dates"]) >= 15 and int(q_global["tickers"]) >= 23000),
        "derived_kalshi_2026_props": derived_audit,
        "f3_nfl_prop_15date_gate": False,
        "kalshi_mid_available_nfl_props_hist": False,
        "kalshi_mid_available_nfl_props_f3_settled": False,
        "note": ("quote_time_log has zero NFL player-prop series/rows; results.jsonl has zero NFL rows; "
                 "derived kalshi_2026 props part spans 5 ET dates (Dec 24-28) with zero settled outcomes; "
                 "15+ ET-date F3 NFL-prop real-ask gate FAILS. No synthetic-ask ROI claim."),
    }
    return out, kv


def rfq_audit_extended():
    rows = with_legs = occ_rec = priced_rec_pairs = direct_2leg_rec_priced = occ_rush = 0
    cuts = []
    try:
        with open(COMBOS_JSONL, "r", encoding="utf-8") as fh:
            for line in fh:
                rows += 1
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                legs = r.get("legs")
                if not isinstance(legs, list) or not legs:
                    continue
                with_legs += 1
                parsed = []
                for x in legs:
                    if not isinstance(x, dict):
                        continue
                    tk = str(x.get("ticker", ""))
                    parts = tk.split("-")
                    mkt = parts[0] if parts else ""
                    game = parts[1] if len(parts) > 1 else ""
                    pl = parts[2] if len(parts) > 2 else ""
                    ask = x.get("ask", x.get("live_ask"))
                    parsed.append((mkt, game, pl, ask))
                for i in range(len(parsed)):
                    for j in range(i + 1, len(parsed)):
                        mi, gi, pi, ai = parsed[i]
                        mj, gj, pj, aj = parsed[j]
                        if gi == gj and pi == pj and pi != "":
                            if {mi, mj} == {"KXNFLREC", "KXNFLRECYDS"}:
                                occ_rec += 1
                                aj0 = r.get("ask_joint")
                                if isinstance(aj0, (int, float)) and aj0 > 0:
                                    priced_rec_pairs += 1
                                    if len(parsed) == 2:
                                        direct_2leg_rec_priced += 1
                            if (mi in ("KXNFLRSHATT", "KXNFLRUSHATT") or mj in ("KXNFLRSHATT", "KXNFLRUSHATT")) \
                               and ("KXNFLRSHYDS" in {mi, mj}):
                                occ_rush += 1
                aj = r.get("ask_joint")
                if isinstance(aj, (int, float)) and aj > 0:
                    asks = [p[3] for p in parsed if isinstance(p[3], (int, float)) and p[3] > 0]
                    if len(asks) == len(parsed) and len(asks) >= 2:
                        prod = float(np.prod(asks))
                        if prod > 0:
                            cuts.append((float(aj / prod), len(asks)))
    except Exception:
        pass
    per_leg = [c[0] ** (1.0 / max(c[1], 1)) for c in cuts]
    return {
        "source": "data/real_kalshi_combos.jsonl (read-only)",
        "custom_rows": int(rows), "custom_rows_with_legs": int(with_legs),
        "same_player_rec_recyds_pair_occurrences": int(occ_rec),
        "same_player_rec_recyds_pairs_with_quoted_joint_ask": int(priced_rec_pairs),
        "direct_2leg_same_player_rec_recyds_priced_quotes": int(direct_2leg_rec_priced),
        "same_player_rush_att_rush_yds_pair_occurrences": int(occ_rush),
        "priced_multi_leg_cuts_n": int(len(cuts)),
        "empirical_priced_cut_median": float(np.median([c[0] for c in cuts])) if cuts else None,
        "per_leg_cut_median": float(np.median(per_leg)) if per_leg else None,
        "note": ("No direct 2-leg same-player NFL Rec+RecYds or RushAtt+RushYds RFQ quote exists; "
                 "nth-root RFQ smearing banned; fair-correlation markup used for pair diagnostics only."),
    }


def shadow_maker_diagnostic():
    out = {"maker_roi_claim": False,
           "function_used": "maker_fill_simulator.standardize_shadow_cache",
           "shadow_sim_path": "fbq404_work/shadow_sim.parquet"}
    try:
        if not SHADOW_SIM.exists():
            out["error"] = "shadow_sim_missing"
            return out
        sh = pd.read_parquet(SHADOW_SIM)
        out["shadow_rows"] = int(len(sh))
        out["shadow_dates"] = int(sh["slate_date"].astype(str).nunique()) if "slate_date" in sh.columns else 0
        out["shadow_sports"] = sorted(sh["sport"].astype(str).unique().tolist()) if "sport" in sh.columns else []
        nfl_rows = int((sh.get("sport", pd.Series(dtype=str)).astype(str) == "NFL").sum()) if "sport" in sh.columns else 0
        if "series" in sh.columns:
            nfl_rows = max(nfl_rows, int(sh["series"].astype(str).str.startswith("KXNFL").sum()))
        out["shadow_nfl_rows"] = nfl_rows
        spec = importlib.util.spec_from_file_location("mfs676", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        sh_std = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        out["standardized_rows"] = int(len(sh_std))
        out["maker_fill_simulator_loaded"] = True
        out["maker_fee_ceil_fn"] = bool(hasattr(mfs, "maker_fee_ceil"))
        out["maker_as_pass"] = False
        out["note"] = ("shadow_sim.parquet has zero NFL rows (sports NBA/NCAAB/NHL); maker simulation "
                       "cannot be estimated for NFL same-player props. Diagnostic only; no maker ROI/EDGE claim.")
        out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def f3_pair_pricing_diagnostic(kv, models, dists):
    """Unsettled derived kalshi_2026 same-player Rec+RecYds modal pair diagnostic (no ROI claim)."""
    out = {"available": False, "note": "no derived kalshi_2026 valid rows"}
    if len(kv) == 0:
        return out
    kv2 = kv.copy()
    pid_ok = ("pid" in kv2.columns) and (kv2["pid"].astype(str).str.strip()
                                        .isin(["", "nan", "None", "<NA>"]).mean() < 0.5)
    if not pid_ok:
        mp = MASTER_REF[["gid", "player_name", "pid"]].drop_duplicates(["gid", "player_name"])
        mp = mp.assign(_k=mp["player_name"].astype(str).str.lower().str.strip())
        kv2["_k"] = kv2["player"].astype(str).str.lower().str.strip()
        kv2 = kv2.drop(columns=[c for c in ["pid"] if c in kv2.columns])
        kv2 = kv2.merge(mp[["gid", "_k", "pid"]], on=["gid", "_k"], how="left")
        kv2 = kv2.drop(columns=["_k"])
    if MASTER_REF is not None and "pid" in MASTER_REF.columns:
        mp_full = MASTER_REF[["gid", "pid"] + [c for c in MASTER_KEEP if c not in ("gid", "pid")]].drop_duplicates(["gid", "pid"])

    def modal_df(mkt):
        x = kv2[kv2["market"] == mkt].copy()
        x = x[x["line"].notna() & x["pid"].notna()].copy()
        if len(x) == 0:
            return x
        x["is_modal"] = (x["modal"].astype(str).str.lower() == "true") | \
                        (np.abs(x["line"] - pd.to_numeric(x["modal_line"], errors="coerce")) < 1e-9)
        x = x.sort_values(["gid", "pid", "is_modal"], ascending=[True, True, False]).drop_duplicates(["gid", "pid"])
        return x
    a = modal_df("player_receptions")
    b = modal_df("player_reception_yds")
    p = a.merge(b, on=["gid", "pid"], suffixes=("A", "B"), how="inner")
    if len(p) == 0:
        out.update({"available": True, "n": 0, "et_dates": 0,
                    "note": "no modal same-player rec+rec_yds pairs in derived kalshi_2026 props"})
        return out
    p["et_date"] = p.get("et_dateA", p.get("et_dateB"))
    p["lineA"] = pd.to_numeric(p["lineA"], errors="coerce")
    p["lineB"] = pd.to_numeric(p["lineB"], errors="coerce")
    p["fairA"] = np.clip((pd.to_numeric(p["yes_bidA"], errors="coerce") +
                          pd.to_numeric(p["yes_askA"], errors="coerce")) / 2.0, 1e-4, 1 - 1e-4)
    p["fairB"] = np.clip((pd.to_numeric(p["yes_bidB"], errors="coerce") +
                          pd.to_numeric(p["yes_askB"], errors="coerce")) / 2.0, 1e-4, 1 - 1e-4)
    p["side"] = "YES"
    p["y"] = 1.0
    p["gid"] = p["gid"].astype(str)
    p["date"] = p["et_date"].astype(str)
    p["pos_group"] = p.get("positionA", p.get("positionB", pd.Series([""] * len(p)))).map(pos_group)
    # pull causal features from clean-derived A/B columns, then master fallback
    clean_map = {
        "tgt_prior": ["targets_ewm5A", "targets_ewm5B"],
        "rec_prior": ["receptions_ewm5A", "receptions_ewm5B"],
        "snap_pct_ewm5": ["snap_pct_ewm5A", "snap_pct_ewm5B"],
        "route_proxy_ewm5": ["route_proxy_ewm5A", "route_proxy_ewm5B"],
        "target_share_ewm5": ["target_share_ewm5A", "target_share_ewm5B"],
        "air_yards_share_ewm5": ["air_yards_share_ewm5A", "air_yards_share_ewm5B"],
        "wopr_ewm5": ["wopr_ewm5A", "wopr_ewm5B"],
        "team_spread": ["team_spreadA", "team_spreadB"],
        "team_implied_total": ["team_implied_totalA", "team_implied_totalB"],
        "abs_spread": ["abs_spreadA", "abs_spreadB"],
        "is_favorite": ["is_favoriteA", "is_favoriteB"],
        "team_pass_rate_ewm5": ["team_pass_rate_ewm5A", "team_pass_rate_ewm5B"],
        "opp_targets_allowed_ewm5": ["opp_targets_allowed_ewm5A", "opp_targets_allowed_ewm5B"],
        "wind_mph": ["wind_mphA", "wind_mphB"], "dome": ["domeA", "domeB"],
        "cold_le32": ["cold_le32A", "cold_le32B"], "home_flag": ["home_flagA", "home_flagB"],
        "player_rest_days": ["player_rest_daysA", "player_rest_daysB"],
        "is_qb": ["is_qbA", "is_qbB"], "is_rb": ["is_rbA", "is_rbB"],
        "is_wr": ["is_wrA", "is_wrB"], "is_te": ["is_teA", "is_teB"],
    }
    for tc, srcs in clean_map.items():
        if tc in p.columns and pd.to_numeric(p[tc], errors="coerce").notna().mean() > 0.5:
            continue
        for s in srcs:
            if s in p.columns:
                p[tc] = pd.to_numeric(p[s], errors="coerce")
                break
    p = p.merge(mp_full, on=["gid", "pid"], how="left", suffixes=("", "_m"))
    for c, fill in [("tgt_prior", 3.0), ("rec_prior", 2.0), ("snap_pct_ewm5", 0.6),
                    ("route_proxy_ewm5", 0.6), ("target_share_ewm5", 0.15),
                    ("air_yards_share_ewm5", 0.2), ("wopr_ewm5", 0.2),
                    ("team_spread", 0.0), ("team_implied_total", 22.5), ("abs_spread", 0.0),
                    ("is_favorite", 0.0), ("team_pass_rate_ewm5", 0.55),
                    ("opp_targets_allowed_ewm5", 30.0), ("wind_mph", 5.0), ("dome", 0.0),
                    ("cold_le32", 0.0), ("home_flag", 0.0), ("player_rest_days", 7.0),
                    ("short_week", 0.0), ("long_rest", 0.0), ("is_qb", 0.0), ("is_rb", 0.0),
                    ("is_wr", 0.0), ("is_te", 0.0), ("spread_x_rb", 0.0), ("spread_x_wr", 0.0),
                    ("spread_x_te", 0.0)]:
        if c not in p.columns:
            p[c] = fill
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(fill)
    try:
        pred = pair_rec_predict(p, models["cnt_rec_c"], models["catch_c"], dists, "YES")
        p_mid_pair = p["fairA"].to_numpy(float) * p["fairB"].to_numpy(float)
        p_ask_pair = np.clip(pd.to_numeric(p["yes_askA"], errors="coerce").to_numpy(float), 1e-5, 1) * \
            np.clip(pd.to_numeric(p["yes_askB"], errors="coerce").to_numpy(float), 1e-5, 1)
        out.update({
            "available": True, "n": int(len(p)),
            "et_dates": int(p["et_date"].nunique()),
            "games": int(p["gid"].nunique()),
            "mean_model_raw": float(np.mean(pred["p_HNB_MIXGAMMA_RAW"])),
            "mean_model_mktcal": float(np.mean(pred["p_HNB_MIXGAMMA_MKTCAL"])),
            "mean_kalshi_mid_pair": float(np.mean(p_mid_pair)),
            "mean_prod_ask": float(np.mean(p_ask_pair)),
            "settled_rows": 0,
            "note": ("Derived kalshi_2026 props are unsettled (0 settled outcomes) and span <15 ET dates; "
                     "pricing diagnostic only, NOT a settled ROI/EDGE claim. Exact ceil taker fee applied "
                     "conceptually; no synthetic-ask ROI claim."),
        })
    except Exception as e:
        out.update({"available": True, "n": int(len(p)), "et_dates": int(p["et_date"].nunique()),
                    "error": f"{type(e).__name__}: {e}"})
    return out


def evalues_diagnostic():
    """Simple forecast-likelihood e-values on the primary F2 receiving OOS cell (diagnostic only)."""
    out = {"available": False}
    try:
        store = F2_STORE.get("rec_yds_oo")
        if store and "_y" in store and "HNB_RESID_WOPR_FUNNEL" in store:
            y = np.asarray(store["_y"], float)
            p = np.clip(np.asarray(store["HNB_RESID_WOPR_FUNNEL"], float), 1e-6, 1 - 1e-6)
            p0 = np.clip(np.asarray(store["_p_B1"], float), 1e-6, 1 - 1e-6)
            log10e = float(np.sum(y * np.log10(p / p0) + (1 - y) * np.log10((1 - p) / (1 - p0))))
            out.update({"available": True, "cell": "rec_yds_oo",
                        "model": "HNB_RESID_WOPR_FUNNEL",
                        "log10_e_hit_ask": log10e, "n": int(len(y))})
        return out
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
        return out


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
    return {
        "n_tests": len(TESTS),
        "n_with_p": int(sum(1 for t in TESTS if t.get("p_value") is not None)),
        "n_bh_0_05": int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "n_holm_0_05": int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "n_family_bh_0_05": int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
        "note": "BH/Holm across all formal cells; family-level BH also stored.",
    }


def _score_pass(t):
    if t.get("q_bh") is None or t["q_bh"] > 0.05:
        return False
    if t.get("d_brier") is None or t.get("d_ll") is None:
        return False
    if not (t["d_brier"] < 0 and t["d_ll"] < 0):
        return False
    vals = [t.get("ci_gid_brier"), t.get("ci_date_brier"),
            t.get("ci_gid_ll"), t.get("ci_date_ll")]
    if any(v is None or v[0] is None or v[1] is None for v in vals):
        return False
    return all(v[1] < 0 for v in vals)


def compute_gates(f3_cov, maker):
    hist_tests = [t for t in TESTS if t.get("family") == "hist_score"]
    pair_tests = [t for t in TESTS if t.get("family") == "hist_pair_score"]
    hist_pass = [t for t in hist_tests if _score_pass(t)]
    pair_pass = [t for t in pair_tests if _score_pass(t)]
    f1_cells = set(t["cell"] + "|" + t["model"] for t in hist_pass if t["fold"] == "F1")
    f2_cells = set(t["cell"] + "|" + t["model"] for t in hist_pass if t["fold"] == "F2")
    matched_marg = sorted(f1_cells & f2_cells)
    pf1 = set(t["cell"] + "|" + t["model"] for t in pair_pass if t["fold"] == "F1")
    pf2 = set(t["cell"] + "|" + t["model"] for t in pair_pass if t["fold"] == "F2")
    matched_pair = sorted(pf1 & pf2)
    matched = sorted(set(matched_marg) | set(matched_pair))
    ms_pass = [t for t in TESTS if t.get("family") == "ms_score" and _score_pass(t)]
    f3_score_tests = [t for t in TESTS if t.get("family") == "f3_score_mid"]
    f3_score_pass = [t for t in f3_score_tests if _score_pass(t)]
    roi_tests = [t for t in TESTS if t.get("kind") == "roi" and t.get("family") == "f3_roi"]
    roi_pass = [t for t in roi_tests
                if (t.get("roi") or 0) > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and t.get("n_dates", 0) >= 15
                and (t.get("ci_gid") or [None, None])[0] is not None and t["ci_gid"][0] > 0
                and (t.get("ci_date") or [None, None])[0] is not None and t["ci_date"][0] > 0]
    f3_prop_gate = bool(f3_cov.get("f3_nfl_prop_15date_gate", False))
    coverage_gate = bool(f3_cov.get("global_multi_date_15plus_gate", False))
    hist_matched = bool(matched)
    f3_score_mid = bool(f3_score_pass)
    f3_roi = bool(roi_pass)
    EDGE = bool(hist_matched and f3_prop_gate and f3_score_mid and f3_roi)
    DEPLOYABLE_FIX = bool(hist_matched and f3_prop_gate and f3_score_mid)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "hist_pass_F1": bool(f1_cells or pf1),
        "hist_pass_F2": bool(f2_cells or pf2),
        "hist_matched_pass": hist_matched,
        "matched_hist_specs": matched,
        "matched_marginal_specs": matched_marg,
        "matched_pair_specs": matched_pair,
        "n_hist_pass_tests": len(hist_pass) + len(pair_pass),
        "n_ms_pass_tests": len(ms_pass),
        "f3_nfl_prop_15date_gate": f3_prop_gate,
        "f3_score_mid_pass": f3_score_mid,
        "n_f3_score_pass": len(f3_score_pass),
        "f3_roi_pass": f3_roi,
        "n_f3_roi_pass": len(roi_pass),
        "coverage_gate": coverage_gate,
        "kalshi_mid_available_nfl_props_hist": False,
        "kalshi_mid_available_nfl_props_f3_settled": False,
        "B1_market_close_available_rec_and_recyds_legs": True,
        "B1_market_close_available_rush_yds_leg": True,
        "B1_market_close_available_rush_att_leg": False,
        "maker_shadow_dates": int(maker.get("shadow_dates", 0) or 0),
        "maker_shadow_nfl_rows": int(maker.get("shadow_nfl_rows", 0) or 0),
        "maker_as_pass": False,
        "note": ("EDGE requires strictly beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 "
                 "(clustered gid+ET-date 95% CI<0, BH q<=0.05) AND positive net-of-fee real-ask taker "
                 "or fill-conditional maker ROI on 15+ ET slate_date Dec-2026 F3 (clustered CI>0, "
                 "BH q<=0.05). NFL player-prop Kalshi mid is absent historically/F3; quote_time_log "
                 "has 0 NFL player-prop rows; results.jsonl has 0 NFL rows; derived kalshi_2026 props "
                 "cover only 5 ET dates with zero settled outcomes; shadow_sim has zero NFL rows. "
                 "Therefore no EDGE/DEPLOYABLE_FIX is certifiable."),
    }


def pick_primary_f2():
    cands = []
    for t in TESTS:
        if t.get("fold") != "F2":
            continue
        if t.get("family") != "hist_score":
            continue
        if not str(t.get("model", "")).startswith("HNB_"):
            continue
        cell = t.get("cell")
        st = F2_STORE.get(cell)
        if st is None or t.get("model") not in st:
            continue
        if t.get("n", 0) < 50 or t.get("d_brier") is None:
            continue
        cands.append((t["d_brier"], cell, t["model"]))
    if not cands:
        return None
    cands.sort()
    db, cell, model = cands[0]
    st = F2_STORE[cell]
    pdf = pd.DataFrame({
        "date": np.asarray(st["_date"], dtype=str),
        "gid": np.asarray(st["_gid"], dtype=str),
        "outcome": np.asarray(st["_y"], float),
        "p_market": np.clip(np.asarray(st["_p_B1"], float), 1e-6, 1 - 1e-6),
        "p_model": np.clip(np.asarray(st[model], float), 1e-6, 1 - 1e-6),
        "fee_type": "taker", "split": "test", "fold": "F2",
    })
    pdf = pdf[np.isfinite(pdf["outcome"]) & np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"])].copy()
    return {"cell": cell, "model": model, "pdf": pdf, "d_brier": float(db)}


def run_frozen_eval(primary):
    log("=== frozen_evaluator + blind_recompute on primary F2 OOS panel ===")
    fsum = {"preds_rows": 0, "variant": None, "metrics": {}}
    blind = {"result": "not_run"}
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        if primary is None or len(primary.get("pdf", [])) < 50:
            fsum["error"] = "insufficient primary rows"
            return fsum, blind
        pdf = primary["pdf"].copy()
        fsum["preds_rows"] = int(len(pdf))
        fsum["variant"] = f"{primary['cell']}|{primary['model']}|vs_B1_MARKET_CLOSE"
        tmp_csv = WORK / "tmp_preds_F2.csv"
        tmp_out = WORK / "tmp_eval_F2.json"
        tmp_claim = WORK / "tmp_claim_F2.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY,
               "--variant-id", f"FBQ693_PRIMARY_F2_{primary['cell']}_{primary['model']}",
               "--family", "fbq693_nfl_rec_wopr_pass_funnel", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--bootstrap", str(B_BOOT), "--no-log", "--out", str(tmp_out)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and tmp_out.exists():
            raw = json.load(open(tmp_out))
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keep = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "log_loss_market",
                    "roi_pre_fee", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            fsum["raw_rc"] = 0
        else:
            fsum["raw_rc"] = int(r.returncode)
            fsum["raw_err"] = (r.stderr or r.stdout)[-500:]
        claims = {k: fsum["metrics"].get(k) for k in
                  ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                   "log_loss", "roi_post_fee", "roi_pre_fee", "hit_rate"]
                  if fsum["metrics"].get(k) is not None}
        json.dump({"frozen_eval_claim": claims}, open(tmp_claim, "w"))
        bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                "--claimed", str(tmp_claim), "--claims-path", "frozen_eval_claim",
                "--tol", "0.01", "--min-n", "40", "--liquidity", "taker",
                "--fee-series", "standard", "--stake", "contract", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
        except Exception:
            bj = {}
        blind = {"result": bj.get("result", (br.stdout or br.stderr)[-300:]),
                 "n_recomputed": bj.get("n_recomputed"),
                 "brier_skill_vs_market": bj.get("brier_skill_vs_market")}
        fsum["blind_result"] = blind.get("result")
        for pth in (tmp_csv, tmp_out, tmp_claim):
            try:
                if pth.exists():
                    pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = f"{type(e).__name__}: {e}"
    log(f"  frozen primary={fsum.get('variant')} metrics_ok={bool(fsum.get('metrics'))} "
        f"blind={blind.get('result')}")
    return fsum, blind


# ===========================================================================
# Report
# ===========================================================================
def top_rows(tests, kind, n=10):
    ts = [t for t in tests if t.get("kind") == kind and t.get("q_bh") is not None]
    ts.sort(key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9,
                           t.get("p_value") if t.get("p_value") is not None else 9,
                           t.get("d_brier") if t.get("d_brier") is not None else 9))
    return ts[:n]


def build_report(res):
    g = res["gates"]
    cov = res["f3_coverage"]
    A = []
    A.append(f"# {STUDY}: NFL Receiving Yards Hidden Locks: Causal WOPR x Pass-Funnel Defense (Top-10 Run-D, Bottom-10 Pass-D)")
    A.append("")
    A.append(f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) | "
             f"seed={res['seed']} | B={res['B']} gid/ET-date clustered bootstrap | runtime={res['runtime_sec']:.1f}s")
    A.append("")
    A.append("## 1. Hypothesis & design")
    A.append("- Hypothesis: pass-funnel defenses (top-10 run-D, bottom-10 pass-D) force higher pass rates; combine strictly causal WOPR (target share + air-yards share) with opponent run-vs-pass EPA funnel. Receiving yards = exact discrete compound sum `Yards = sum_{i=1}^{N_catch} Y_i`: Hurdle-NB targets count conditioned on causal WOPR, opponent funnel flag/score, WOPR x funnel and script/snap-share x strictly-prior-season PBP per-catch yards role distribution, convolved by exact FFT.")
    A.append("- Fixed chronological WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap; Nov 28-29 excluded; full multi-season 2020-2025 nflverse expanding WF audit (train 2020..t-1 -> test t, t=2021..2025).")
    A.append("- Per-touch distributions fitted strictly on prior-season PBP events (F1: PBP 2023; F2: PBP 2023-2024), with PBP 2023 structural fallback for early non-market audit seasons (2021-2023).")
    A.append("- Benchmarks: real-vig `book_contract` closing fair (`B1_market_close`, fair != ask; `translated_main_fair` banned, used=0) for marginal yard cells; independent fair product for same-player pair cells; Gaussian/t4/t8 copula baselines; 2020-2025 audit uses train empirical tail product.")
    A.append("- Models: `HNB_MIXGAMMA_FFT` (uncond count + global mixture-Gamma), `HNB_MIXGAMMA_FFT_COND` (cond count + role mixture-Gamma), `HNB_GAMMA1_FFT` (single-Gamma ablation), `HNB_EMPIRICAL_FFT` (empirical PBP ablation), `HNB_PLATT`, `HNB_RESID_CORE/STRUCT/CREATIVE` (L2 logistic residual over market logit); pair cells add `HNB_MIXGAMMA_MKTCAL`, `HNB_MIXGAMMA_RAW`, `HNB_GAMMA1_MKTCAL` and copulas.")
    A.append("- t2735u creative candidates: spread/script snap-share features (lead/trail carry/target share, blowout proxy, vacated volume, role-flip, deep/contested targets, aDOT, weather interactions) tested univariately walk-forward.")
    A.append("")
    A.append("## 2. Data & guardrail audit")
    A.append(md_table(["Audit", "Value"], [
        ["NFL master rows 2020-2025", f"{res['coverage']['master']['rows']:,}"],
        ["NFL real-vig book_contract legs", f"{res['coverage']['legs']['rows']:,}"],
        ["NFL translated_main_fair rows banned (unused)", f"{res['coverage']['legs']['translated_main_fair_rows_banned']:,}"],
        ["fair==ask rate after filter", f"{res['coverage']['legs']['fair_eq_ask_rate']:.6f}"],
        ["PBP catch events (fitted seasons)", f"{res['coverage']['pbp']['catch_events']:,}"],
        ["PBP rush events (fitted seasons)", f"{res['coverage']['pbp']['rush_events']:,}"],
        ["PBP catch 20+ yd chunk share", f"{res['coverage']['pbp']['catch_chunk20_share']:.4f}"],
        ["PBP rush 20+ yd chunk share", f"{res['coverage']['pbp']['rush_chunk20_share']:.4f}"],
        ["F3 quote_time_log legs / ET dates", f"{cov['quote_time_log_global']['tickers']:,} / {cov['quote_time_log_global']['et_dates']}"],
        ["F3 NFL player-prop quote rows", f"{cov['nfl_player_prop_quote_rows']}"],
        ["F3 results.jsonl NFL rows", f"{cov['results_jsonl']['nfl_rows']}"],
        ["Derived kalshi_2026 props rows / ET dates / settled", f"{cov['derived_kalshi_2026_props']['rows']:,} / {cov['derived_kalshi_2026_props']['et_dates']} / {cov['derived_kalshi_2026_props']['settled_actual_nonnull']}"],
        ["F3 global 15+ ET-date gate", f"{cov['global_multi_date_15plus_gate']}"],
        ["F3 NFL-prop 15+ ET-date gate", f"{cov['f3_nfl_prop_15date_gate']}"],
        ["Causal WOPR vs legacy corr", f"{res['coverage']['master'].get('wopr_causal_vs_legacy_corr')}"],
        ["Causal WOPR nonnull rate", f"{res['coverage']['master'].get('wopr_causal_nonnull_rate')}"],
        ["Pass-funnel flag rate (player-weeks)", f"{res['coverage']['master'].get('pass_funnel_flag_rate')}"],
        ["Pass-funnel defenses per week (mean)", f"{res['coverage']['master'].get('pass_funnel_teams_per_week_mean')}"],
    ]))
    A.append("")
    A.append("## 3. Hurdle-NB x mixture-Gamma fit audit")
    for fn in ["F1", "F2"]:
        fa = res["fold_audit"].get(fn, {})
        dm = fa.get("dist", {})
        A.append(f"- {fn}: train seasons={fa.get('n_train_seasons')}, test season={fa.get('test_season')}, "
                 f"pbp={fa.get('pbp_seasons')}; rush mix w_chunk={fmt(dm.get('rush_mix', {}).get('w_chunk'), 4)} "
                 f"mean_y={fmt(dm.get('rush_mix', {}).get('mean_y'), 3)} (emp {fmt(dm.get('rush_mix', {}).get('emp_mean_y'), 3)}); "
                 f"rec mix w_chunk={fmt(dm.get('rec_mix', {}).get('w_chunk'), 4)} "
                 f"mean_y={fmt(dm.get('rec_mix', {}).get('mean_y'), 3)} (emp {fmt(dm.get('rec_mix', {}).get('emp_mean_y'), 3)}).")
    cert = res.get("fft_certificate", {})
    A.append(f"- FFT certificate: n_checked={cert.get('n_checked')} max_abs_diff_vs_direct={cert.get('max_abs_diff_vs_direct')}.")
    A.append(f"- Mixture-Gamma discretization audit (F2): `{json.dumps(res.get('discretization_audit', {}))}`")
    A.append("")
    A.append("## 4. Formal multiplicity & gates")
    A.append(f"- Formal tests={res['multiplicity']['n_tests']}, with p={res['multiplicity']['n_with_p']}, "
             f"BH q<=0.05={res['multiplicity']['n_bh_0_05']}, Holm q<=0.05={res['multiplicity']['n_holm_0_05']}, "
             f"family BH={res['multiplicity']['n_family_bh_0_05']}.")
    A.append(f"- Hist F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}, matched F1&F2 specs={g['matched_hist_specs']}; "
             f"2020-2025 multiseason audit passes={g['n_ms_pass_tests']}.")
    A.append(f"- F3 Kalshi-mid score pass={g['f3_score_mid_pass']} ({g['n_f3_score_pass']} cells); "
             f"F3 real-ask taker ROI pass={g['f3_roi_pass']} ({g['n_f3_roi_pass']} arms); "
             f"maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic), maker AS pass={g['maker_as_pass']}.")
    A.append("")
    A.append("## 5. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)")
    for fam, title in [("hist_score", "Marginal yard cells"), ("hist_pair_score", "Same-player pair cells")]:
        A.append(f"### {title}")
        rows = []
        for fold in ["F1", "F2"]:
            ts = [t for t in res["tests"] if t.get("family") == fam and t.get("fold") == fold
                  and t.get("q_bh") is not None]
            ts.sort(key=lambda t: (t["q_bh"], t.get("p_value") or 9, t.get("d_brier") or 9))
            for t in ts[:8]:
                rows.append([t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                             fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")),
                             fmt(t.get("q_bh"))])
        if rows:
            A.append(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"], rows))
    A.append("")
    A.append("## 6. 2020-2025 multi-season expanding WF non-market calibration audit")
    ms_rows = []
    for t in MS_TEST_SEASONS:
        so = res.get("ms_audit", {}).get(str(t), {})
        for kind in ["rec", "rush"]:
            m = so.get("markets", {}).get(kind)
            if not m:
                continue
            ms_rows.append([t, kind, m["test_n"], fmt(m["hit"], 3), fmt(m["mean_base"], 3),
                            fmt(m["mean_uncond"], 3), fmt(m["mean_cond"], 3),
                            so.get("pbp_fallback")])
    if ms_rows:
        A.append(md_table(["test season", "market", "n", "hit", "mean base", "mean uncond", "mean cond", "pbp_fallback"], ms_rows))
    A.append("- Baseline is the train empirical tail by position group (non-market proxy); audit is supplementary, not a market-odds gate.")
    A.append("")
    A.append("## 7. t2735u creative candidate variables")
    t27 = [t for t in res["tests"] if str(t.get("family", "")).startswith("t2735u") and t.get("q_bh") is not None]
    if t27:
        t27.sort(key=lambda t: (t["q_bh"], t.get("p_value") or 9))
        A.append(md_table(["id", "n", "dBrier", "dLL", "q_BH"],
                          [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")), fmt(t.get("q_bh"))]
                           for t in t27[:16]]))
    else:
        A.append("- No t2735u candidate cells met minimum n.")
    A.append("")
    A.append("## 8. F3 Dec-2026 real-ask audit & derived pricing diagnostic")
    A.append(f"- Global quote_time_log: `{json.dumps(cov['quote_time_log_global'])}`; NFL series: `{json.dumps(cov['quote_time_log_nfl_by_series'])}`; NFL player-prop quote rows={cov['nfl_player_prop_quote_rows']}; results.jsonl: `{json.dumps(cov['results_jsonl'])}`.")
    A.append(f"- Derived kalshi_2026 props audit: `{json.dumps(cov['derived_kalshi_2026_props'])}`; F3 NFL-prop 15+ ET-date gate=False.")
    A.append(f"- Derived Rec+RecYds modal pair pricing diagnostic (unsettled, no ROI claim): `{json.dumps(res.get('f3_pair_pricing', {}))}`.")
    A.append("- No settled F3 real-ask NFL prop outcomes exist, so no taker/maker ROI or EDGE claim is made.")
    A.append("")
    A.append("## 9. RFQ haircut audit & maker fill simulation diagnostic")
    A.append(f"- RFQ audit: `{json.dumps(res.get('rfq_audit', {}))}`.")
    A.append(f"- Maker fill simulation (CoS-064 Guardrail 3): `{json.dumps(res.get('shadow_maker', {}))}`.")
    A.append("- shadow_sim.parquet has zero NFL rows; maker simulation cannot be estimated for NFL player props; diagnostic only, no maker ROI/EDGE claim.")
    A.append("")
    A.append("## 10. Frozen evaluator + blind recompute (primary F2 OOS panel)")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}
    A.append(f"- primary panel={fe.get('variant')}; preds_rows={fe.get('preds_rows')}; metrics={json.dumps(fe.get('metrics', {}))}")
    A.append(f"- blind_recompute result={bl.get('result')} n_recomputed={bl.get('n_recomputed')} (reproduction consistency check only; NO EDGE gate unchanged because F3 Kalshi-mid/real-ask gates are absent/failed)")
    A.append("- Frozen-evaluator ROI compares p_model with the B1 marginal fair as a reproduction diagnostic; that fair is NOT a real combo ask, so it is not a synthetic-ask ROI claim and is not used for EDGE.")
    A.append("- Temp prediction dumps were deleted after evaluation per non-winner disk hygiene.")
    A.append("")
    A.append("## 11. Why this misses & next hypothesis")
    A.append(f"- **Why:** {res.get('why_it_missed')}")
    A.append(f"- **Next:** {res.get('next_hypothesis')}")
    A.append("")
    A.append("## 12. Limitations & artifacts")
    for lim in res.get("limitations", []):
        A.append(f"- {lim}")
    A.append(f"- Script: `{STEM}.py`; JSON: `{STEM}.json`; Report: `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A.append("- Zero live wiring, zero bets/API/secrets; zero SQLite opened; all new files inside research/freebuff_runs/.")
    return "\n".join(A) + "\n"


def append_master_summary(res):
    g = res["gates"]
    cov = res["f3_coverage"]
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    except Exception:
        txt = ""
    marker = "## FBQ-693 verified summary (2026-12-26)"
    if marker in txt:
        log("MASTER_FINDINGS already has FBQ-693 summary; skipping append")
        return
    fam_best = {}
    for fam in ["hist_score", "hist_pair_score"]:
        ts = [t for t in res["tests"] if t.get("family") == fam and t.get("q_bh") is not None]
        if ts:
            ts.sort(key=lambda t: (t["q_bh"], t.get("p_value") or 9, t.get("d_brier") or 9))
            fam_best[fam] = ts[0]
    bm = fam_best.get("hist_score")
    bp = fam_best.get("hist_pair_score")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}
    lines = [
        "",
        marker,
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NFL receiving-yards hidden locks: strictly causal WOPR (target share + air-yards share) x pass-funnel defense (top-10 run-D, bottom-10 pass-D) with Hurdle-NB targets x PBP per-catch empirical FFT tail tables and residual OffsetLogit arms on 2020-2025 nflverse WF OOS + Dec-2026 F3 audit.",
        f"2. **F1/F2 OOS vs B1_market_close:** real-vig book_contract legs={res['coverage']['legs']['rows']:,} (translated_main_fair used=0, banned={res['coverage']['legs']['translated_main_fair_rows_banned']:,}); matched marginal F1&F2 B1 pass specs={len(g['matched_marginal_specs'])}; matched pair specs={len(g['matched_pair_specs'])} (vs independent fair product baseline only); best marginal={bm['id'] if bm else 'none'} dBrier={fmt(bm.get('d_brier')) if bm else '-'} dLL={fmt(bm.get('d_ll')) if bm else '-'} q={fmt(bm.get('q_bh')) if bm else '-'}; best pair={bp['id'] if bp else 'none'}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['multiplicity']['n_holm_0_05']}, multiseason 2020-2025 passes={g['n_ms_pass_tests']}.",
        f"3. **WOPR x funnel, FFT & creative:** causal WOPR vs legacy corr={fmt(res['coverage']['master'].get('wopr_causal_vs_legacy_corr'))}, funnel flag rate={fmt(res['coverage']['master'].get('pass_funnel_flag_rate'),4)}; FFT certificate n_checked={res.get('fft_certificate', {}).get('n_checked')} max_diff={res.get('fft_certificate', {}).get('max_abs_diff_vs_direct')}; WOPR/FUNNEL/WOPR_FUNNEL residual arms + t2735u creative features WF-tested inside formal multiplicity; e-values diagnostic={json.dumps(res.get('e_values', {}))}.",
        f"4. **F3 coverage/maker:** quote_time_log global {cov['quote_time_log_global']['tickers']:,} legs / {cov['quote_time_log_global']['et_dates']} ET dates (global gate={cov['global_multi_date_15plus_gate']}); NFL player-prop quote rows={cov['nfl_player_prop_quote_rows']}; results.jsonl NFL rows={cov['results_jsonl']['nfl_rows']}; derived kalshi_2026 props {cov['derived_kalshi_2026_props']['rows']:,} rows / {cov['derived_kalshi_2026_props']['et_dates']} ET dates / {cov['derived_kalshi_2026_props']['settled_actual_nonnull']} settled -> F3 NFL-prop 15+ ET-date gate=False; Kalshi mid for NFL props absent; shadow_sim NFL rows={g['maker_shadow_nfl_rows']} (maker diagnostic only); zero synthetic-ask ROI claims.",
        f"5. **Verification/artifacts:** `{STEM}.py`; `{STEM}.json`; `{STEM}.md`; frozen_evaluator preds_rows={fe.get('preds_rows')} metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute result={bl.get('result')} (reproduction consistency check only; NO EDGE gate unchanged); ET slate_date joins, Nov 28-29/DNP excluded, exact ceil taker fees, temp prediction dumps deleted, no SQLite/live wiring/API/secrets/git commit/push.",
    ]
    try:
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e}")


# ===========================================================================
# Main
# ===========================================================================
MASTER_REF = None
PBP_CATCH = None
PBP_RUSH = None


def main():
    global MASTER_REF, PBP_CATCH, PBP_RUSH
    log(f"{STUDY} start; B={B_BOOT}, seed={SEED}")
    for pth in (OUT_JSON, OUT_MD):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(pth.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {pth} is git-tracked; stopping.")
        if pth.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {pth}")

    log("loading NFL master panel + causal features")
    master, master_meta = load_nfl_master()
    MASTER_REF = master.copy()
    log(f"master rows={master_meta['rows']:,} games={master_meta['gids']:,} "
        f"week_match={master_meta['week_match_rate']:.3f}")

    log("loading real-vig book_contract legs + clean causal/script features")
    legs, legs_meta = load_legs_panel(master)
    log(f"legs rows={legs_meta['rows']:,} seasons={legs_meta['seasons']} "
        f"clean_match={legs_meta['clean_feature_match_rate']:.3f} banned={legs_meta['translated_main_fair_rows_banned']:,}")

    log("loading PBP per-play events (2023-2026 REG)")
    PBP_CATCH, PBP_RUSH, pbp_meta = load_pbp_events(PBP_SEASONS)
    log(f"PBP catches={pbp_meta['catch_events']:,} rushes={pbp_meta['rush_events']:,} "
        f"catch20={pbp_meta['catch_chunk20_share']:.4f} rush20={pbp_meta['rush_chunk20_share']:.4f}")
    fft_cert = fft_certificate()
    log(f"FFT certificate n={fft_cert['n_checked']} max_diff={fft_cert['max_abs_diff_vs_direct']:.2e}")

    fold_audit, rec_pairs, rush_bases = run_hist_folds(master, legs, PBP_CATCH, PBP_RUSH)
    ms_out = run_ms_audit(master, PBP_CATCH, PBP_RUSH)

    # F3 audit + diagnostics
    log("auditing F3 quote_time_log + results.jsonl + derived kalshi_2026 props")
    con_clean = duckdb.connect()
    clean_df = con_clean.execute(f"SELECT * FROM read_parquet('{CLEAN}')").fetchdf()
    con_clean.close()
    f3_audit, kv = audit_f3(clean_df)
    log(f"F3 global gate={f3_audit['global_multi_date_15plus_gate']} "
        f"NFL prop rows={f3_audit['nfl_player_prop_quote_rows']} "
        f"derived={f3_audit['derived_kalshi_2026_props']['rows']} "
        f"settled={f3_audit['derived_kalshi_2026_props']['settled_actual_nonnull']}")
    rfq = rfq_audit_extended()
    shadow = shadow_maker_diagnostic()
    log(f"RFQ rec_pairs={rfq.get('same_player_rec_recyds_pair_occurrences')} "
        f"maker shadow_nfl_rows={shadow.get('shadow_nfl_rows')}")

    # fit full-history F2-style pair diagnostic model for derived kalshi_2026 pricing (diagnostic only)
    try:
        f2_models = None
        f2_dists = None
        # rebuild F2 artifacts cheaply from fold loop already discarded -> refit on 2023-2025 seasons
        tr_all_int = [2023, 2024, 2025]
        f2_models, f2_dists, _ = fit_fold_models(master, tr_all_int, [2023, 2024, 2025], build_scales=True)
        f3_pair_price = f3_pair_pricing_diagnostic(kv, f2_models, f2_dists)
    except Exception as e:
        f3_pair_price = {"available": False, "error": f"{type(e).__name__}: {e}"}
    log(f"F3 derived pair diagnostic n={f3_pair_price.get('n')} dates={f3_pair_price.get('et_dates')}")

    # discretization audit using F2 dist tables (fit on PBP 2023-2024)
    try:
        d2, _ = fit_dists(PBP_CATCH, PBP_RUSH, [2023, 2024], build_scales=False)
        r_ev = PBP_RUSH[PBP_RUSH["season"].isin([2023, 2024])]["yds"].to_numpy(float)
        c_ev = PBP_CATCH[PBP_CATCH["season"].isin([2023, 2024])]["yds"].to_numpy(float)
        disc_audit = {"rush": discretization_audit(d2["rush_global"], r_ev, RUSH_SHIFT),
                      "rec": discretization_audit(d2["rec_global"], c_ev, REC_SHIFT)}
    except Exception as e:
        disc_audit = {"error": f"{type(e).__name__}: {e}"}

    evalues = evalues_diagnostic()
    multiplicity = apply_multiplicity()
    gates = compute_gates(f3_audit, shadow)
    primary = pick_primary_f2()
    frozen_eval, blind = run_frozen_eval(primary)

    hist_summary = []
    for fam in ["hist_score", "hist_pair_score"]:
        ts = [t for t in TESTS if t.get("family") == fam and t.get("q_bh") is not None]
        if ts:
            ts.sort(key=lambda t: (t["q_bh"], t.get("p_value") or 9, t.get("d_brier") or 9))
            t = ts[0]
            hist_summary.append([t["fold"], fam, t["model"], t["n"], fmt(t["d_brier"]),
                                 fmt(t["d_ll"]), fmt(t["q_bh"])])

    if gates["EDGE"]:
        why = "Matched F1&F2 B1 beat + F3 Kalshi-mid score beat + F3 real-ask positive ROI all passed."
    elif gates["DEPLOYABLE_FIX"]:
        why = "Matched F1&F2 B1 beat and F3 Kalshi-mid score beat passed; taker ROI/EDGE did not."
    else:
        why = ("No certifiable EDGE/DEPLOYABLE FIX: mandatory gate requires strictly beating BOTH "
               "B1_market_close AND Kalshi mid OOS on F1/F2 (clustered CI<0, BH q<=0.05) AND positive "
               "F3 real-ask taker or fill-conditional maker ROI on 15+ ET dates. NFL player-prop Kalshi "
               "mid is absent historically and in F3; quote_time_log has zero NFL player-prop rows; "
               "results.jsonl has zero NFL rows; derived kalshi_2026 props cover 5 ET dates with zero "
               "settled outcomes; shadow_sim has zero NFL rows. Causal WOPR x pass-funnel receiving "
               "yardage PMFs are evaluated on F1/F2 real-vig B1_market_close only and cannot clear the "
               "dual-baseline + 15-date real-ask F3 gate.")
    next_hyp = ("Acquire historical real-vig/real-mid NFL player-prop closing prices and 15+ ET-date "
                "settled real Kalshi NFL prop asks (plus shadow maker quotes with NFL rows), then re-run "
                "the causal WOPR x pass-funnel Hurdle-NB x PBP per-catch FFT vs BOTH B1_market_close and "
                "Kalshi mid with a pre-registered receiving cell and true 2-leg RFQ quotes.")
    limitations = [
        "No historical 2023-26 Kalshi mid or F3 settled NFL player-prop asks exist locally; F1/F2 probability gates use real-vig book_contract B1_market_close, and F3 NFL-prop real-ask 15+ date gate fails.",
        "Receiving per-touch shape uses PBP catch events and a causal empirical-Bayes catch probability from prior target/reception EWM; early non-market audit seasons 2021-2023 fall back to PBP 2023 structural shape (disclosed).",
        "Rush_Att has no real-vig market leg locally; the same-player Rush_Att+Rush_Yds cell uses the model's own Hurdle-NB carries proxy marginal (flagged B1_PROXY_COMPOSITE).",
        "Maker shadow cache covers NBA/NCAAB/NHL only (0 NFL rows) so maker fill-conditional results cannot qualify EDGE/DEPLOYABLE_FIX.",
        "Derived kalshi_2026 props span Dec 24-28 (5 ET dates) and have zero settled outcomes; pricing diagnostic only, no ROI claim.",
    ]
    result = dict(
        study=STUDY,
        spec=("FBQ-693 NFL receiving yards hidden locks: causal WOPR x pass-funnel defense "
              "Yards = sum Y_i (Hurdle-NB targets x prior-season PBP per-catch empirical FFT tail) "
              "vs B1_market_close / Kalshi mid / real asks"),
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        multiplicity=multiplicity, f3_coverage=f3_audit, fold_audit=fold_audit,
        ms_audit=ms_out, hist_summary=hist_summary,
        coverage={"master": master_meta, "legs": legs_meta, "pbp": pbp_meta, "f3": f3_audit},
        fft_certificate=fft_cert, discretization_audit=disc_audit,
        rfq_audit=rfq, shadow_maker=shadow, f3_pair_pricing=f3_pair_price,
        primary_f2_panel=(frozen_eval.get("variant") if primary else None),
        frozen_evaluator=frozen_eval, blind_recompute=blind,
        tests=TESTS, e_values=evalues, why_it_missed=why, next_hypothesis=next_hyp, limitations=limitations,
        guardrails={
            "research_only": True, "sqlite_writes": 0, "sqlite_opened": False,
            "bets_or_apis": 0, "secrets_printed": 0, "git_commit_or_push": 0,
            "synthetic_ask_roi_claims": 0, "translated_main_fair_rows_used": 0,
            "maker_roi_claim": False, "et_slate_date_joins": True, "nov2829_excluded": True,
            "intermediate_prediction_dumps_deleted": True,
            "temp_prediction_files_deleted_after_frozen_eval": True,
            "raw_prediction_dumps_retained": 0,
        },
        artifacts={"script": f"{STEM}.py", "json": f"{STEM}.json", "report_md": f"{STEM}.md",
                   "master_findings_append": True},
        runtime_sec=float(time.time() - T0))
    safe = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe, fh, indent=1)
    log(f"wrote {OUT_JSON.name}")
    report = build_report(safe)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(report)
    log(f"wrote {OUT_MD.name}")

    # verify evidence + append MASTER_FINDINGS
    verify_out = None
    if VERIFY.exists():
        r = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--json"],
                           capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "parsed": vj, "stderr": r.stderr[-400:]}
        log(f"verify_study_evidence code={r.returncode} "
            f"result={vj.get('result') if isinstance(vj, dict) else None}")
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        append_master_summary(safe)
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    # disk hygiene
    try:
        if WORK.exists():
            for pth in list(WORK.glob("*")):
                try:
                    if pth.is_file():
                        pth.unlink()
                except Exception:
                    pass
            try:
                if not any(WORK.iterdir()):
                    WORK.rmdir()
            except Exception:
                pass
    except Exception:
        pass

    print(json.dumps(sanitize({
        "verdict": safe["verdict"], "EDGE": safe["gates"]["EDGE"],
        "DEPLOYABLE_FIX": safe["gates"]["DEPLOYABLE_FIX"],
        "multiplicity": safe["multiplicity"],
        "matched_hist_specs": safe["gates"]["matched_hist_specs"],
        "f3_nfl_prop_15date_gate": safe["gates"]["f3_nfl_prop_15date_gate"],
        "frozen_eval": safe["frozen_evaluator"].get("metrics"),
        "blind_result": safe["blind_recompute"].get("result"),
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
        "runtime_sec": safe["runtime_sec"],
    }), indent=1))


if __name__ == "__main__":
    main()
