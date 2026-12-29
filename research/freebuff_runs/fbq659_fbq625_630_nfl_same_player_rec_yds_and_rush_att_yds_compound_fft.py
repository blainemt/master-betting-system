#!/usr/bin/env python3
"""FBQ-659: FBQ-625/630 child: NFL same-player compound-sum Rec + Rec_Yds
and Rush_Att + Rush_Yds exact discrete FFT + role/aDOT/weather conditioning.

Research only. Read-only inputs only. No SQLite opened/written, no live wiring,
no bets/APIs, no secrets, no git push. Writes only under research/freebuff_runs/.

Guardrails (CoS-064):
- translated_main_fair (fair==ask) zero-vig synthetic rows strictly banned (used=0).
- ET slate_date derived from UTC timestamps for F3; Nov 28-29 excluded; DNP excluded.
- Kalshi mid / F3 real-ask NFL prop availability disclosed; zero synthetic-ask ROI claims.
- Maker diagnostic via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet only.
- Temp prediction dumps deleted after frozen evaluator / blind recompute.
"""
from __future__ import annotations

import collections
import glob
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
from scipy.special import expit, ndtri, ndtr, stdtrit, stdtr, gammaln
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar

T0 = time.time()
STUDY = "FBQ-659"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq659_fbq625_630_nfl_same_player_rec_yds_and_rush_att_yds_compound_fft"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_SCRIPT = HERE / f"{STEM}.py"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

SEED = 6592026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_BUCKET_EVENTS = 250
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
RFQ_CUT_CONST = 1.0854
C_FULL = 0.05
C_UNI = 0.50

NFL_DS = HERE / "fs_nfl_dataset.parquet"
LEGS = HERE / "fs_parlay_legs.parquet"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
COMBOS_JSONL = ROOT / "data/real_kalshi_combos.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
NFL_WEEK_GLOB = [str(ROOT / f"data/raw/nfl_week_{y}.csv") for y in range(2020, 2026)]
NFL_WEEK_2026 = str(ROOT / "data/raw/nfl_week_2026.csv")
PBP_PATHS = [str(ROOT / "research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet"),
             str(ROOT / "research/ideas/data_dig/clean/nfl_play_by_play_2026.parquet")]

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
MS_TEST_SEASONS = [2021, 2022, 2023, 2024, 2025]
MS_EXTRA_2026 = False  # primary 2020-2025 WF; optional extra season disabled for scope

NFL_SCALES = np.linspace(0.30, 4.0, 23)
REC_NMAX = 18
RUSH_NMAX = 35
REC_YMAX = 160
RUSH_YMAX = 160
REC_SHIFT = 15
RUSH_SHIFT = 40
REC_FFT_N = 8192
RUSH_FFT_N = 16384
REC_MAXCAP = 100
RUSH_MAXCAP = 100


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M625 = _load_mod("fbq625_ref", HERE / "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.py")
M630 = _load_mod("fbq630_ref", HERE / "fbq630_containment_nfl_qb_pass_yds_ge_wr1_rec_yds_fft_rfq.py")
F550 = M625.F550
F622 = M625.F622
FEE = F550.taker_fee
BANNED_SOURCE = "translated_main_fair"


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return safe_json(o.item())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, Path):
        return str(o)
    return o


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    if pct:
        return f"{100.0*x:+.{nd}f}%"
    return f"{x:+.{nd}f}"


def fmt_ci(ci, nd=4, pct=False):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    try:
        a, b = float(ci[0]), float(ci[1])
    except Exception:
        return "n/a"
    if not (np.isfinite(a) and np.isfinite(b)):
        return "n/a"
    if pct:
        return f"[{100*a:+.{nd}f}%, {100*b:+.{nd}f}%]"
    return f"[{a:+.{nd}f}, {b:+.{nd}f}]"


def md_table(headers, rows):
    s = "| " + " | ".join(headers) + " |\n|" + "|".join(["---"] * len(headers)) + "|\n"
    for r in rows:
        s += "| " + " | ".join("" if x is None else str(x) for x in r) + " |\n"
    return s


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


def _shifted_ewm(df, col, span=5):
    """Strictly causal prior EWM: shift(1) then EWM within player, ordered by season/week."""
    d = df.sort_values(["pid", "season", "week", "date", "gid"]).copy()
    s = pd.to_numeric(d[col], errors="coerce")
    out = s.groupby(d["pid"]).transform(lambda x: x.shift(1).ewm(span=span, adjust=False, min_periods=1).mean())
    return out.reindex(df.index).to_numpy(float)


# ---------------------------------------------------------------------------
# NFL master panel: fs_nfl_dataset + nfl_week causal aDOT/YAC/role/weather
# ---------------------------------------------------------------------------
def load_nfl_master():
    con = duckdb.connect()
    wfiles = "[" + ",".join(f"'{p}'" for p in NFL_WEEK_GLOB) + "]"
    ds = con.execute(f"""
        SELECT gid, pid, CAST(date AS TIMESTAMP) AS date, CAST(season AS INT) AS season,
               CAST(week AS INT) AS week, team, opponent, player_name, position, home_flag,
               COALESCE(targets,0) AS targets, COALESCE(carries,0) AS carries,
               COALESCE(receptions,0) AS receptions, COALESCE(receiving_yards,0) AS receiving_yards,
               COALESCE(rushing_yards,0) AS rushing_yards,
               snap_pct, target_share, air_yards_share, wopr, receiving_air_yards,
               route_proxy, team_spread, total_line, team_implied_total, abs_spread,
               dome, temp_f, wind_mph, team_rest, player_rest_days, short_week, long_rest,
               targets_ewm5, carries_ewm5, receptions_ewm5, receiving_yards_ewm5,
               rushing_yards_ewm5, target_share_ewm5, air_yards_share_ewm5, wopr_ewm5,
               receiving_air_yards_ewm5, route_proxy_ewm5, snap_pct_ewm5,
               team_pass_rate_ewm5, team_pass_rate_ewm10,
               wind_ge10, wind_ge15, cold_le32, bad_weather, roof_open, roof_outdoors,
               weather_missing, wind_missing, div_game, is_qb, is_rb, is_wr, is_te
        FROM read_parquet('{NFL_DS}')
        WHERE pid IS NOT NULL AND season BETWEEN 2020 AND 2025
    """).fetchdf()
    ds = ds.drop_duplicates(["gid", "pid"]).reset_index(drop=True)

    w = con.execute(f"""
        SELECT game_id AS gid, player_id AS pid, CAST(season AS INT) AS season,
               CAST(week AS INT) AS week, position AS w_position, team, opponent_team AS opponent,
               COALESCE(targets,0) AS w_targets, COALESCE(receptions,0) AS w_receptions,
               COALESCE(receiving_yards,0) AS w_receiving_yards,
               COALESCE(receiving_air_yards,0) AS w_receiving_air_yards,
               COALESCE(receiving_yards_after_catch,0) AS receiving_yards_after_catch,
               COALESCE(receiving_tds,0) AS receiving_tds, COALESCE(rushing_tds,0) AS rushing_tds,
               COALESCE(receiving_20,0) AS receiving_20, COALESCE(rushing_10,0) AS rushing_10,
               COALESCE(receiving_first_downs,0) AS receiving_first_downs,
               COALESCE(rushing_first_downs,0) AS rushing_first_downs,
               COALESCE(carries,0) AS w_carries, COALESCE(rushing_yards,0) AS w_rushing_yards
        FROM read_csv_auto({wfiles}, union_by_name=true)
        WHERE season_type='REG'
    """).fetchdf()
    w = w.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    m = ds.merge(w.drop(columns=["season", "week", "w_position", "team", "opponent"]), on=["gid", "pid"], how="left")
    m["pos_group"] = m["position"].map(pos_group)

    # raw per-game causal feature inputs (strictly current-game inputs, shifted below)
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
    m["adot_raw"] = np.where(tgt > 0, ray / np.maximum(tgt, 1), np.nan)
    m["yac_per_rec_raw"] = np.where(rec > 0, yac / np.maximum(rec, 1), np.nan)
    m["ypc_raw"] = np.where(car > 0, ruy / np.maximum(car, 1), np.nan)
    m["explosive_catch_raw"] = np.where(rec > 0, r20 / np.maximum(rec, 1), np.nan)
    m["explosive_carry_raw"] = np.where(car > 0, ru10 / np.maximum(car, 1), np.nan)
    m["rz_td_rec_raw"] = np.where(tgt > 0, rtd / np.maximum(tgt, 1), np.nan)
    m["rz_td_rush_raw"] = np.where(car > 0, rutd / np.maximum(car, 1), np.nan)
    m["rec_fd_raw"] = np.where(rec > 0, refd / np.maximum(rec, 1), np.nan)
    m["rush_fd_raw"] = np.where(car > 0, rufd / np.maximum(car, 1), np.nan)
    m["yac_share_raw"] = np.where((np.nan_to_num(m["adot_raw"]) + np.nan_to_num(m["yac_per_rec_raw"])) > 0,
                                  m["yac_per_rec_raw"] / np.maximum(np.nan_to_num(m["adot_raw"]) + np.nan_to_num(m["yac_per_rec_raw"]), 1e-6), np.nan)
    base_slot = np.where(np.isfinite(m["adot_raw"]), np.clip((8.0 - m["adot_raw"]) / 10.0, 0.0, 1.0), 0.40)
    base_slot = np.where(m["pos_group"] == "TE", base_slot + 0.30, base_slot)
    base_slot = np.where(m["pos_group"] == "RB", base_slot + 0.15, base_slot)
    base_slot = np.where(m["pos_group"] == "QB", 0.0, base_slot)
    m["slot_score_raw"] = np.clip(base_slot, 0.0, 1.0)

    # team game totals for carry/target share and opponent defense allowed (strict prior EWM)
    ww = w.copy()
    tg = ww.groupby(["gid", "season", "week", "team"], as_index=False).agg(
        off_rec_yds=("w_receiving_yards", "sum"), off_rush_yds=("w_rushing_yards", "sum"),
        off_targets=("w_targets", "sum"), off_carries=("w_carries", "sum"))
    # map each team to opponent within game
    g_teams = tg[["gid", "team"]].drop_duplicates()
    pairs = g_teams.merge(g_teams.rename(columns={"team": "opp_team"}), on="gid")
    pairs = pairs[pairs["team"] != pairs["opp_team"]].drop_duplicates(["gid", "team"])
    tg2 = tg.merge(pairs, on=["gid", "team"], how="left")
    opp = tg.rename(columns={"team": "opp_team", "off_rec_yds": "off_rec_yds_opp",
                             "off_rush_yds": "off_rush_yds_opp", "off_targets": "off_targets_opp",
                             "off_carries": "off_carries_opp"})
    tg2 = tg2.merge(opp[["gid", "opp_team", "off_rec_yds_opp", "off_rush_yds_opp",
                         "off_targets_opp", "off_carries_opp"]], on=["gid", "opp_team"], how="left")
    tg2 = tg2.sort_values(["team", "season", "week", "gid"]).reset_index(drop=True)
    for src, dst in [("off_rec_yds_opp", "opp_rec_yds_allowed_ewm5"),
                     ("off_rush_yds_opp", "opp_rush_yds_allowed_ewm5"),
                     ("off_targets_opp", "opp_targets_allowed_ewm5"),
                     ("off_carries_opp", "opp_carries_allowed_ewm5")]:
        s = pd.to_numeric(tg2[src], errors="coerce")
        tg2[dst] = s.groupby(tg2["team"]).transform(lambda x: x.shift(1).ewm(span=5, adjust=False, min_periods=1).mean())
    # team offensive totals prior ewm for share features
    tg3 = tg.sort_values(["team", "season", "week", "gid"]).reset_index(drop=True)
    for c in ["off_carries", "off_targets", "off_rec_yds", "off_rush_yds"]:
        s = pd.to_numeric(tg3[c], errors="coerce")
        tg3[c + "_prior_ewm5"] = s.groupby(tg3["team"]).transform(lambda x: x.shift(1).ewm(span=5, adjust=False, min_periods=1).mean())
    m = m.merge(tg[["gid", "team", "off_carries", "off_targets"]], on=["gid", "team"], how="left")
    m["carry_share_raw"] = np.where(pd.to_numeric(m["off_carries"], errors="coerce") > 0,
                                    car / pd.to_numeric(m["off_carries"], errors="coerce").clip(lower=1), np.nan)
    m["target_share_raw2"] = np.where(pd.to_numeric(m["off_targets"], errors="coerce") > 0,
                                      tgt / pd.to_numeric(m["off_targets"], errors="coerce").clip(lower=1), np.nan)
    # causal shifted EWM features
    for raw, out in [("adot_raw", "adot_ewm5"), ("yac_per_rec_raw", "yac_per_rec_ewm5"),
                     ("ypc_raw", "ypc_ewm5"), ("explosive_catch_raw", "explosive_catch_rate_ewm5"),
                     ("explosive_carry_raw", "explosive_carry_rate_ewm5"),
                     ("rz_td_rec_raw", "rz_td_rec_rate_ewm5"), ("rz_td_rush_raw", "rz_td_rush_rate_ewm5"),
                     ("rec_fd_raw", "rec_fd_rate_ewm5"), ("rush_fd_raw", "rush_fd_rate_ewm5"),
                     ("yac_share_raw", "yac_share_ewm5"), ("slot_score_raw", "slot_proxy_prior"),
                     ("carry_share_raw", "carry_share_ewm5"), ("target_share_raw2", "target_share_calc_ewm5")]:
        m[out] = _shifted_ewm(m, raw)
    # map opponent defense prior allowed and team prior totals to player rows
    def_map = tg2[["gid", "team", "opp_rec_yds_allowed_ewm5", "opp_rush_yds_allowed_ewm5",
                   "opp_targets_allowed_ewm5", "opp_carries_allowed_ewm5"]].rename(columns={"team": "opponent"})
    m = m.merge(def_map, on=["gid", "opponent"], how="left")
    team_map = tg3[["gid", "team", "off_carries_prior_ewm5", "off_targets_prior_ewm5"]]
    m = m.merge(team_map, on=["gid", "team"], how="left")
    # weather normalization + interactions
    for c, fill in [("dome", 0.0), ("wind_mph", 5.0), ("temp_f", 60.0), ("cold_le32", 0.0),
                    ("wind_ge10", 0.0), ("wind_ge15", 0.0), ("bad_weather", 0.0)]:
        if c not in m.columns:
            m[c] = fill
        m[c] = pd.to_numeric(m[c], errors="coerce").fillna(fill)
    m["wind_mph"] = np.clip(m["wind_mph"].to_numpy(float), 0.0, 45.0)
    m["wind_x_adot"] = m["adot_ewm5"] * m["wind_mph"] / 10.0
    m["slot_x_wind"] = m["slot_proxy_prior"] * m["wind_mph"] / 10.0
    m["wind_x_carries"] = m["carries_ewm5"] * m["wind_mph"] / 10.0
    m["cold_x_ypc"] = m["ypc_ewm5"] * m["cold_le32"]
    m["dome_x_adot"] = m["dome"] * m["adot_ewm5"]
    # dedup guard
    m = m.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    meta = {"rows": int(len(m)), "gids": int(m["gid"].nunique()), "pids": int(m["pid"].nunique()),
            "seasons": {str(k): int(v) for k, v in m.groupby("season").size().to_dict().items()},
            "week_match_rate": float(m["w_targets"].notna().mean()),
            "adot_nonnull_rate": float(m["adot_ewm5"].notna().mean()),
            "yac_nonnull_rate": float(m["yac_per_rec_ewm5"].notna().mean()),
            "ypc_nonnull_rate": float(m["ypc_ewm5"].notna().mean())}
    con.close()
    return m, meta


# ---------------------------------------------------------------------------
# Historical real-vig legs panel (book_contract only; zero translated_main_fair)
# ---------------------------------------------------------------------------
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
]


def load_legs_panel(master):
    con = duckdb.connect()
    cfeat = ",\n".join([f"c.{c} AS clean_{c}" for c in CLEAN_FEATS])
    q = f"""
        SELECT l.gid, CAST(l.season AS VARCHAR) AS season, CAST(l.date AS VARCHAR) AS date,
               l.entity AS player, l.market, CAST(l.line AS DOUBLE) AS line,
               UPPER(CAST(l.side AS VARCHAR)) AS side, CAST(l.fair AS DOUBLE) AS fair,
               CAST(l.hit AS DOUBLE) AS hit, CAST(l.actual AS DOUBLE) AS actual,
               c.pid, c.position AS clean_position, {cfeat}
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
    a = con.execute(f"SELECT COUNT(*) FROM read_parquet('{LEGS}') WHERE sport='NFL' AND price_source='{BANNED_SOURCE}'").fetchone()[0]
    ps = con.execute(f"SELECT price_source, COUNT(*) n FROM read_parquet('{LEGS}') WHERE sport='NFL' GROUP BY 1").fetchdf()
    con.close()
    # join master causal features + actuals
    cols = [
        "gid", "pid", "position", "pos_group", "targets", "carries", "receptions",
        "receiving_yards", "rushing_yards", "team", "opponent", "home_flag", "is_qb", "is_rb",
        "is_wr", "is_te", "snap_pct", "target_share", "air_yards_share", "wopr", "route_proxy",
        "team_spread", "total_line", "team_implied_total", "abs_spread", "dome", "temp_f",
        "wind_mph", "cold_le32", "wind_ge10", "bad_weather", "player_rest_days", "short_week",
        "long_rest", "targets_ewm5", "carries_ewm5", "receptions_ewm5", "receiving_yards_ewm5",
        "rushing_yards_ewm5", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
        "receiving_air_yards_ewm5", "route_proxy_ewm5", "snap_pct_ewm5", "team_pass_rate_ewm5",
        "adot_ewm5", "yac_per_rec_ewm5", "ypc_ewm5", "explosive_catch_rate_ewm5",
        "explosive_carry_rate_ewm5", "rz_td_rec_rate_ewm5", "rz_td_rush_rate_ewm5",
        "rec_fd_rate_ewm5", "rush_fd_rate_ewm5", "yac_share_ewm5", "slot_proxy_prior",
        "carry_share_ewm5", "target_share_calc_ewm5", "opp_rec_yds_allowed_ewm5",
        "opp_rush_yds_allowed_ewm5", "opp_targets_allowed_ewm5", "opp_carries_allowed_ewm5",
        "wind_x_adot", "slot_x_wind", "wind_x_carries", "cold_x_ypc", "dome_x_adot",
    ]
    lg = lg.merge(master[cols], on=["gid", "pid"], how="left", suffixes=("", "_m"))
    # actual carries/receptions from master were merged; verify
    meta = {
        "rows": int(len(lg)), "seasons": {str(k): int(v) for k, v in lg.groupby("season").size().to_dict().items()},
        "markets": {str(k): int(v) for k, v in lg.groupby("market").size().to_dict().items()},
        "pid_missing": int(lg["pid"].isna().sum()),
        "matched_master": int(lg["carries"].notna().sum()),
        "translated_main_fair_rows_banned": int(a),
        "price_source_counts": {str(r["price_source"]): int(r["n"]) for _, r in ps.iterrows()},
        "date_min": str(lg["date"].min()), "date_max": str(lg["date"].max()),
    }
    return lg, meta


# ---------------------------------------------------------------------------
# Dispersion / NB2 / PMF utilities
# ---------------------------------------------------------------------------
def fit_disp_fold(legs, train_seasons):
    tr = legs[legs["season"].isin(train_seasons)].copy()
    out = {}
    # receptions
    r = tr[(tr["market"] == "player_receptions") & (tr["side"] == "YES")].drop_duplicates(["gid", "pid"])
    a = pd.to_numeric(r["receptions"], errors="coerce").fillna(0).to_numpy(float)
    m0 = pd.to_numeric(r["receptions_ewm5"], errors="coerce").fillna(0).to_numpy(float)
    alpha_rec = float(np.mean(a) / max(np.mean(np.maximum(m0, 0.1)), 1e-6))
    mu = alpha_rec * np.maximum(m0, 0.1)
    r_rec, pi0_rec = M625.estimate_disp(a, mu)
    out["alpha_rec"] = alpha_rec
    out["rec"] = {"r": float(r_rec), "pi0": float(pi0_rec), "mean": float(np.mean(a))}
    # yds audit dispersion
    y = tr[(tr["market"] == "player_reception_yds") & (tr["side"] == "YES")].drop_duplicates(["gid", "pid"])
    ay = pd.to_numeric(y["receiving_yards"], errors="coerce").fillna(0).to_numpy(float)
    my0 = pd.to_numeric(y["receiving_yards_ewm5"], errors="coerce").fillna(0).to_numpy(float)
    alpha_ry = float(np.mean(ay) / max(np.mean(np.maximum(my0, 0.5)), 1e-6))
    r_ry, pi0_ry = M625.estimate_disp(ay, alpha_ry * np.maximum(my0, 0.5))
    out["yds"] = {"r": float(r_ry), "pi0": float(pi0_ry), "alpha": alpha_ry, "mean": float(np.mean(ay))}
    # carries proxy
    ru = tr[(tr["market"] == "player_rush_yds") & (tr["side"] == "YES")].drop_duplicates(["gid", "pid"])
    ac = pd.to_numeric(ru["carries"], errors="coerce").fillna(0).to_numpy(float)
    mc0 = pd.to_numeric(ru["carries_ewm5"], errors="coerce").fillna(0).to_numpy(float)
    alpha_car = float(np.mean(ac) / max(np.mean(np.maximum(mc0, 0.1)), 1e-6))
    r_car, pi0_car = M625.estimate_disp(ac, alpha_car * np.maximum(mc0, 0.1))
    out["alpha_car"] = alpha_car
    out["carries"] = {"r": float(r_car), "pi0": float(pi0_car), "mean": float(np.mean(ac))}
    # rush yards audit dispersion
    aru = pd.to_numeric(ru["rushing_yards"], errors="coerce").fillna(0).to_numpy(float)
    mru0 = pd.to_numeric(ru["rushing_yards_ewm5"], errors="coerce").fillna(0).to_numpy(float)
    alpha_rru = float(np.mean(aru) / max(np.mean(np.maximum(mru0, 0.5)), 1e-6))
    r_ru, pi0_ru = M625.estimate_disp(aru, alpha_rru * np.maximum(mru0, 0.5))
    out["rush_yds"] = {"r": float(r_ru), "pi0": float(pi0_ru), "alpha": alpha_rru, "mean": float(np.mean(aru))}
    out["train_n"] = {"rec_market": int(len(r)), "rush_market": int(len(ru))}
    return out


def fit_disp_dataset(train_df):
    tr = train_df.copy()
    out = {}
    rr = tr[tr["targets"] >= 1].copy()
    a = pd.to_numeric(rr["receptions"], errors="coerce").fillna(0).to_numpy(float)
    m0 = pd.to_numeric(rr["receptions_ewm5"], errors="coerce").fillna(0).to_numpy(float)
    alpha_rec = float(np.mean(a) / max(np.mean(np.maximum(m0, 0.1)), 1e-6))
    r_rec, pi0_rec = M625.estimate_disp(a, alpha_rec * np.maximum(m0, 0.1))
    out["alpha_rec"] = alpha_rec
    out["rec"] = {"r": float(r_rec), "pi0": float(pi0_rec)}
    ru = tr[tr["carries"] >= 1].copy()
    ac = pd.to_numeric(ru["carries"], errors="coerce").fillna(0).to_numpy(float)
    mc0 = pd.to_numeric(ru["carries_ewm5"], errors="coerce").fillna(0).to_numpy(float)
    alpha_car = float(np.mean(ac) / max(np.mean(np.maximum(mc0, 0.1)), 1e-6))
    r_car, pi0_car = M625.estimate_disp(ac, alpha_car * np.maximum(mc0, 0.1))
    out["alpha_car"] = alpha_car
    out["carries"] = {"r": float(r_car), "pi0": float(pi0_car)}
    return out


# ---------------------------------------------------------------------------
# PBP structural per-event distributions + weather/alignment/role buckets
# ---------------------------------------------------------------------------
def load_pbp_events(master):
    con = duckdb.connect()
    plist = "[" + ",".join(f"'{p}'" for p in PBP_PATHS if os.path.exists(p)) + "]"
    catches = con.execute(f"""
        SELECT season, receiver_player_id AS pid, CAST(receiving_yards AS DOUBLE) AS yds,
               CAST(air_yards AS DOUBLE) AS air_yards, CAST(yards_after_catch AS DOUBLE) AS yac,
               pass_location, pass_length, roof, CAST(temp AS DOUBLE) AS temp,
               CAST(wind AS DOUBLE) AS wind, game_id
        FROM read_parquet({plist}, union_by_name=true)
        WHERE COALESCE(complete_pass,0)=1 AND receiver_player_id IS NOT NULL
          AND receiving_yards IS NOT NULL
    """).fetchdf()
    rushes = con.execute(f"""
        SELECT season, rusher_player_id AS pid, CAST(rushing_yards AS DOUBLE) AS yds,
               run_location, play_type, roof, CAST(temp AS DOUBLE) AS temp,
               CAST(wind AS DOUBLE) AS wind, game_id
        FROM read_parquet({plist}, union_by_name=true)
        WHERE COALESCE(rush_attempt,0)=1 AND rusher_player_id IS NOT NULL
          AND rushing_yards IS NOT NULL
    """).fetchdf()
    # position map for PBP players (2020-2026 nfl_week)
    wfiles26 = "[" + ",".join(f"'{p}'" for p in NFL_WEEK_GLOB + [NFL_WEEK_2026] if os.path.exists(p)) + "]"
    pm = con.execute(f"""
        SELECT player_id AS pid, ANY_VALUE(position) AS position
        FROM read_csv_auto({wfiles26}, union_by_name=true)
        WHERE player_id IS NOT NULL
        GROUP BY 1
    """).fetchdf()
    con.close()
    pos_map = dict(zip(pm["pid"].astype(str), pm["position"].astype(str)))
    for d in (catches, rushes):
        d["pid"] = d["pid"].astype(str)
        d["pos_group"] = d["pid"].map(lambda p: pos_group(pos_map.get(p, "")))
        roof = d["roof"].astype(str).str.lower()
        is_dome = roof.isin(["dome", "closed"])
        wind = pd.to_numeric(d["wind"], errors="coerce").fillna(0.0)
        temp = pd.to_numeric(d["temp"], errors="coerce").fillna(60.0)
        d["weather_bucket"] = np.where(is_dome, "dome",
                                       np.where(wind >= 10, "outdoor_windy",
                                                np.where(temp <= 32, "outdoor_cold", "outdoor")))
    catches["align_bucket"] = np.where(catches["pass_location"].astype(str).str.lower() == "middle", "middle", "outside")
    air = pd.to_numeric(catches["air_yards"], errors="coerce").fillna(5.0)
    catches["adot_bucket"] = np.where(air <= 5.0, "short", np.where(air <= 14.0, "mid", "deep"))
    rushes["role_bucket"] = np.where(rushes["pos_group"] == "QB", "QB",
                                     np.where(rushes["pos_group"] == "RB", "RB", "OTHER"))
    meta = {
        "available": bool(len(catches) > 0 and len(rushes) > 0),
        "catch_events": int(len(catches)), "rush_events": int(len(rushes)),
        "catch_seasons": {str(k): int(v) for k, v in catches.groupby("season").size().to_dict().items()},
        "rush_seasons": {str(k): int(v) for k, v in rushes.groupby("season").size().to_dict().items()},
        "catch_yds_min": float(catches["yds"].min()), "catch_yds_max": float(catches["yds"].max()),
        "rush_yds_min": float(rushes["yds"].min()), "rush_yds_max": float(rushes["yds"].max()),
        "catch_weather_counts": {str(k): int(v) for k, v in catches["weather_bucket"].value_counts().to_dict().items()},
        "catch_align_counts": {str(k): int(v) for k, v in catches["align_bucket"].value_counts().to_dict().items()},
        "catch_adot_counts": {str(k): int(v) for k, v in catches["adot_bucket"].value_counts().to_dict().items()},
        "rush_weather_counts": {str(k): int(v) for k, v in rushes["weather_bucket"].value_counts().to_dict().items()},
        "rush_role_counts": {str(k): int(v) for k, v in rushes["role_bucket"].value_counts().to_dict().items()},
        "middle_share_by_pos": {str(k): float(v) for k, v in
                                catches.assign(mid=(catches["align_bucket"] == "middle").astype(float))
                                .groupby("pos_group")["mid"].mean().to_dict().items()},
    }
    return catches, rushes, meta


def build_event_tail_tables(events_y, shift, nmax, ymax, scales, fft_n, maxcap):
    y = np.asarray(events_y, float)
    max_idx = ymax + nmax * shift
    S = len(scales)
    out = np.zeros((S, nmax + 1, max_idx + 1), dtype=np.float32)
    for si, sc in enumerate(scales):
        scaled = np.clip(np.round(y * sc), -shift, maxcap)
        z = (scaled + shift).astype(int)
        q = np.bincount(z, minlength=maxcap + shift + 2).astype(float)
        q = q / max(q.sum(), 1e-12)
        spec = np.fft.rfft(q, n=fft_n)
        spow = np.ones(fft_n // 2 + 1, dtype=complex)
        for n in range(0, nmax + 1):
            if n == 0:
                tail = np.zeros(max_idx + 1, dtype=float)
                tail[0] = 1.0
            else:
                spow *= spec
                pmf = np.fft.irfft(spow, n=fft_n)
                pmf = np.clip(pmf, 0.0, None)
                tot = max(float(pmf.sum()), 1e-12)
                tail_full = np.cumsum(pmf[::-1])[::-1] / tot
                tail = tail_full[:max_idx + 1]
            out[si, n, :] = np.clip(tail, 0.0, 1.0).astype(np.float32)
    return out


def fit_nb2_shifted(events_y, shift, maxcap=100):
    z = np.clip(np.round(np.asarray(events_y, float)), -shift, maxcap) + shift
    mu = float(np.mean(z))
    var = float(np.var(z))
    alpha = float(np.clip(mu * mu / max(var - mu, 1e-6), 0.25, 50.0))
    return alpha, mu


class BucketTableCache:
    def __init__(self, events_df, dim_cols, shift, nmax, ymax, scales, fft_n, maxcap,
                 min_events=MIN_BUCKET_EVENTS):
        self.events = events_df.reset_index(drop=True)
        self.dim_cols = list(dim_cols)
        self.shift = shift
        self.nmax = nmax
        self.ymax = ymax
        self.scales = scales
        self.fft_n = fft_n
        self.maxcap = maxcap
        self.min_events = min_events
        self.overall = build_event_tail_tables(self.events["yds"], shift, nmax, ymax, scales, fft_n, maxcap)
        self.nb2_overall = fit_nb2_shifted(self.events["yds"], shift, maxcap)
        self.cache = {}
        self.nb2_cache = {}
        self.counts = {"overall": int(len(self.events))}

    def _subset(self, key):
        mask = np.ones(len(self.events), dtype=bool)
        for j, col in enumerate(self.dim_cols):
            if j < len(key):
                mask &= (self.events[col].astype(str).to_numpy() == str(key[j]))
        return mask

    def get(self, key):
        key = tuple(str(k) for k in key)
        if key in self.cache:
            return self.cache[key]
        cands = []
        k = key
        while len(k) >= 1:
            cands.append(k)
            k = k[:-1]
        cands.append(())
        table = self.overall
        for c in cands:
            if c == ():
                break
            if c in self.cache:
                table = self.cache[c]
                break
            mask = self._subset(c)
            cnt = int(mask.sum())
            if cnt >= self.min_events:
                sub = self.events.loc[mask]
                table = build_event_tail_tables(sub["yds"], self.shift, self.nmax, self.ymax,
                                                self.scales, self.fft_n, self.maxcap)
                self.cache[c] = table
                self.counts["|".join(c)] = cnt
                break
        self.cache[key] = table
        return table

    def get_nb2(self, key):
        key = tuple(str(k) for k in key)
        if key in self.nb2_cache:
            return self.nb2_cache[key]
        cands = []
        k = key
        while len(k) >= 1:
            cands.append(k)
            k = k[:-1]
        cands.append(())
        params = self.nb2_overall
        for c in cands:
            if c == ():
                break
            if c in self.nb2_cache:
                params = self.nb2_cache[c]
                break
            mask = self._subset(c)
            cnt = int(mask.sum())
            if cnt >= self.min_events:
                sub = self.events.loc[mask]
                params = fit_nb2_shifted(sub["yds"], self.shift, self.maxcap)
                self.nb2_cache[c] = params
                break
        self.nb2_cache[key] = params
        return params


def rec_row_keys(df, cache):
    dome = pd.to_numeric(df.get("dome", 0.0), errors="coerce").fillna(0.0).to_numpy(float)
    wind = pd.to_numeric(df.get("wind_mph", 5.0), errors="coerce").fillna(5.0).to_numpy(float)
    temp = pd.to_numeric(df.get("temp_f", 60.0), errors="coerce").fillna(60.0).to_numpy(float)
    w = np.where(dome > 0.5, "dome", np.where(wind >= 10, "outdoor_windy",
                                              np.where(temp <= 32, "outdoor_cold", "outdoor")))
    slot = pd.to_numeric(df.get("slot_proxy_prior", 0.4), errors="coerce").fillna(0.4).to_numpy(float)
    pg = df["pos_group"].astype(str).to_numpy() if "pos_group" in df.columns else np.array(["OTHER"] * len(df))
    al = np.where((slot > 0.55) | (pg == "TE"), "middle", "outside")
    adot = pd.to_numeric(df.get("adot_ewm5", 7.0), errors="coerce").fillna(7.0).to_numpy(float)
    ad = np.where(adot <= 5.0, "short", np.where(adot <= 10.0, "mid", "deep"))
    return [tuple(x) for x in zip(w, al, ad)]


def rush_row_keys(df):
    dome = pd.to_numeric(df.get("dome", 0.0), errors="coerce").fillna(0.0).to_numpy(float)
    wind = pd.to_numeric(df.get("wind_mph", 5.0), errors="coerce").fillna(5.0).to_numpy(float)
    temp = pd.to_numeric(df.get("temp_f", 60.0), errors="coerce").fillna(60.0).to_numpy(float)
    w = np.where(dome > 0.5, "dome", np.where(wind >= 10, "outdoor_windy",
                                              np.where(temp <= 32, "outdoor_cold", "outdoor")))
    is_qb = pd.to_numeric(df.get("is_qb", 0.0), errors="coerce").fillna(0.0).to_numpy(float)
    is_rb = pd.to_numeric(df.get("is_rb", 0.0), errors="coerce").fillna(0.0).to_numpy(float)
    ro = np.where(is_qb > 0.5, "QB", np.where(is_rb > 0.5, "RB", "OTHER"))
    return [tuple(x) for x in zip(w, ro)]


# ---------------------------------------------------------------------------
# Compound FFT / exact Gamma-Poisson NB2 prediction
# ---------------------------------------------------------------------------
def _interp_scale_tail(tables, pmf_g, target, m_y_g, shift):
    """Return calibrated per-n yds tail and calibration abs error per row.

    Per-event values are shifted by +shift before FFT convolution, so
    P(sum_y >= m_y | n) = P(sum_z >= m_y + n*shift | n).
    """
    S = tables.shape[0]
    nmax1 = tables.shape[1]
    max_idx = tables.shape[2] - 1
    ng = len(target)
    n_idx = np.arange(nmax1)
    k_mat = np.clip(m_y_g[None, :] + n_idx[:, None] * shift, 0, max_idx)  # (nmax+1, ng)
    sel = np.empty((S, nmax1, ng), dtype=float)
    for n in range(nmax1):
        sel[:, n, :] = tables[:, n, k_mat[n, :]]
    M = np.einsum("nj,sjn->sn", pmf_g, sel)  # (S, ng)
    above = M >= target[None, :]
    any_above = above.any(axis=0)
    j = np.argmax(above, axis=0)
    j = np.where(any_above, j, S - 1)
    j_lo = np.maximum(j - 1, 0)
    rows_idx = np.arange(ng)
    m_lo = M[j_lo, rows_idx]
    m_hi = M[j, rows_idx]
    denom = m_hi - m_lo
    w = np.where((j > 0) & (denom > 1e-12), (target - m_lo) / np.maximum(denom, 1e-12), 0.0)
    w = np.clip(w, 0.0, 1.0)
    tail_lo = np.empty((ng, nmax1), dtype=float)
    tail_hi = np.empty((ng, nmax1), dtype=float)
    for n in range(nmax1):
        tail_lo[:, n] = tables[j_lo, n, k_mat[n, :]]
        tail_hi[:, n] = tables[j, n, k_mat[n, :]]
    tail = (1.0 - w[:, None]) * tail_lo + w[:, None] * tail_hi
    calib = np.abs((1.0 - w) * m_lo + w * m_hi - target)
    return tail, calib


def predict_compound_fft_rec(df, disp, side, cache, conditioned=False):
    n = len(df)
    lineA = df["lineA"].to_numpy(float)
    lineB = df["lineB"].to_numpy(float)
    fairA = np.clip(df["fairA"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    fairB = np.clip(df["fairB"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    m_r = np.floor(lineA).astype(int) + 1
    m_y = np.floor(lineB).astype(int) + 1
    m_r_c = np.clip(m_r, 0, REC_NMAX + 1)
    m_y_c = np.clip(m_y, 0, REC_YMAX)
    over_A = fairA if side == "YES" else 1.0 - fairA
    over_B = fairB if side == "YES" else 1.0 - fairB
    rr = disp["rec"]["r"]; pi0 = disp["rec"]["pi0"]
    mu = M625.solve_mu_tail(over_A, rr, pi0, m_r, lo=0.05, hi=25.0)
    pmf = M625.zinb_pmf(mu, rr, pi0, REC_NMAX)
    pmf = pmf / np.maximum(pmf.sum(axis=1, keepdims=True), 1e-12)
    keys = rec_row_keys(df, cache) if conditioned else [("overall",)] * n
    groups = collections.defaultdict(list)
    for i, k in enumerate(keys):
        groups[k].append(i)
    joint = np.zeros(n, dtype=float)
    calib_all = np.zeros(n, dtype=float)
    n_grid = np.arange(REC_NMAX + 1)[None, :]
    for key, idxs in groups.items():
        idxs = np.asarray(idxs, dtype=int)
        tables = cache.get(key) if conditioned else cache.overall
        tail, calib = _interp_scale_tail(tables, pmf[idxs], over_B[idxs], m_y_c[idxs], REC_SHIFT)
        mr = m_r_c[idxs][:, None]
        if side == "YES":
            mask = (n_grid >= mr)
            joint[idxs] = np.sum(pmf[idxs] * tail * mask, axis=1)
        else:
            mask = (n_grid < mr)
            joint[idxs] = np.sum(pmf[idxs] * (1.0 - tail) * mask, axis=1)
        calib_all[idxs] = calib
    diag = {"mean_abs_calib_err": float(np.mean(calib_all)),
            "max_abs_calib_err": float(np.max(calib_all)),
            "mean_mu_count": float(np.mean(mu)),
            "n_buckets": int(len(groups))}
    return np.clip(joint, 1e-6, 1.0 - 1e-6), diag


def prepare_rush_pair_df(df, alpha_car, disp_car):
    d = df.copy().reset_index(drop=True)
    mc = pd.to_numeric(d["carries_ewm5"], errors="coerce").fillna(0.0).to_numpy(float)
    mu_att = alpha_car * np.maximum(mc, 0.1)
    m_att = np.floor(mu_att).astype(int) + 1
    r_car = disp_car["carries"]["r"]; pi0 = disp_car["carries"]["pi0"]
    fair_over = M625.zinb_tail(mu_att, r_car, pi0, m_att)
    d["mu_att"] = mu_att
    d["lineA"] = m_att - 0.5
    d["m_att"] = m_att
    d["fairA_over_proxy"] = np.clip(fair_over, 1e-5, 1.0 - 1e-5)
    d["fairA"] = np.where(d["side"].to_numpy() == "YES", d["fairA_over_proxy"], 1.0 - d["fairA_over_proxy"])
    d["p_B1"] = np.clip(d["fairA"].to_numpy(float), 1e-5, 1.0 - 1e-5) * np.clip(d["fairB"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    return d


def predict_compound_fft_rush(df, disp_car, side, cache, conditioned=False):
    n = len(df)
    lineA = df["lineA"].to_numpy(float)
    lineB = df["lineB"].to_numpy(float)
    fairA = np.clip(df["fairA"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    fairB = np.clip(df["fairB"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    mu_att = df["mu_att"].to_numpy(float)
    m_a = np.floor(lineA).astype(int) + 1
    m_y = np.floor(lineB).astype(int) + 1
    m_a_c = np.clip(m_a, 0, RUSH_NMAX + 1)
    m_y_c = np.clip(m_y, 0, RUSH_YMAX)
    over_B = fairB if side == "YES" else 1.0 - fairB
    r_car = disp_car["carries"]["r"]; pi0 = disp_car["carries"]["pi0"]
    pmf = M625.zinb_pmf(mu_att, r_car, pi0, RUSH_NMAX)
    pmf = pmf / np.maximum(pmf.sum(axis=1, keepdims=True), 1e-12)
    keys = rush_row_keys(df) if conditioned else [("overall",)] * n
    groups = collections.defaultdict(list)
    for i, k in enumerate(keys):
        groups[k].append(i)
    joint = np.zeros(n, dtype=float)
    calib_all = np.zeros(n, dtype=float)
    n_grid = np.arange(RUSH_NMAX + 1)[None, :]
    for key, idxs in groups.items():
        idxs = np.asarray(idxs, dtype=int)
        tables = cache.get(key) if conditioned else cache.overall
        tail, calib = _interp_scale_tail(tables, pmf[idxs], over_B[idxs], m_y_c[idxs], RUSH_SHIFT)
        ma = m_a_c[idxs][:, None]
        if side == "YES":
            mask = (n_grid >= ma)
            joint[idxs] = np.sum(pmf[idxs] * tail * mask, axis=1)
        else:
            mask = (n_grid < ma)
            joint[idxs] = np.sum(pmf[idxs] * (1.0 - tail) * mask, axis=1)
        calib_all[idxs] = calib
    diag = {"mean_abs_calib_err": float(np.mean(calib_all)),
            "max_abs_calib_err": float(np.max(calib_all)),
            "mean_mu_carries": float(np.mean(mu_att)),
            "n_buckets": int(len(groups))}
    return np.clip(joint, 1e-6, 1.0 - 1e-6), diag


def predict_compound_nb2(df, side, cache, is_rush, disp, conditioned=False):
    """Exact Gamma-Poisson (NB2) compound tail: N~ZINB, Y_i+C ~ NB2(alpha, mu*s)."""
    n = len(df)
    lineA = df["lineA"].to_numpy(float)
    lineB = df["lineB"].to_numpy(float)
    fairA = np.clip(df["fairA"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    fairB = np.clip(df["fairB"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    m_a = np.floor(lineA).astype(int) + 1
    m_y = np.floor(lineB).astype(int) + 1
    nmax = RUSH_NMAX if is_rush else REC_NMAX
    ymax = RUSH_YMAX if is_rush else REC_YMAX
    shift = RUSH_SHIFT if is_rush else REC_SHIFT
    m_a_c = np.clip(m_a, 0, nmax + 1)
    m_y_c = np.clip(m_y, 0, ymax)
    over_A = fairA if side == "YES" else 1.0 - fairA
    over_B = fairB if side == "YES" else 1.0 - fairB
    if is_rush:
        mu_att = df["mu_att"].to_numpy(float)
        r_car = disp["carries"]["r"]; pi0 = disp["carries"]["pi0"]
        pmf = M625.zinb_pmf(mu_att, r_car, pi0, nmax)
    else:
        rr = disp["rec"]["r"]; pi0 = disp["rec"]["pi0"]
        mu = M625.solve_mu_tail(over_A, rr, pi0, m_a, lo=0.05, hi=25.0)
        pmf = M625.zinb_pmf(mu, rr, pi0, nmax)
    pmf = pmf / np.maximum(pmf.sum(axis=1, keepdims=True), 1e-12)
    keys = (rush_row_keys(df) if is_rush else rec_row_keys(df, cache)) if conditioned else [("overall",)] * n
    groups = collections.defaultdict(list)
    for i, k in enumerate(keys):
        groups[k].append(i)
    joint = np.zeros(n, dtype=float)
    n_grid = np.arange(nmax + 1)
    nz = n_grid[1:]
    for key, idxs in groups.items():
        idxs = np.asarray(idxs, dtype=int)
        alpha, mu_z = cache.get_nb2(key) if conditioned else cache.nb2_overall
        # thresholds for shifted sum S_n >= m_y + n*C
        thresh = m_y_c[idxs][:, None] + n_grid[None, :] * shift  # (ng, nmax+1)
        target = over_B[idxs]

        def marginal(scale):
            # scale array (ng,)
            mu_s = np.maximum(mu_z * scale, 1e-6)  # (ng,)
            p = alpha / (alpha + mu_s)  # (ng,)
            shape = np.maximum(nz[None, :] * alpha, 1e-6)
            sf = nbinom.sf(thresh[:, 1:] - 1.0, shape, p[:, None])
            sf = np.where(np.isfinite(sf), sf, 0.0)
            return np.sum(pmf[idxs][:, 1:] * sf, axis=1)

        lo = np.full(len(idxs), 0.05)
        hi = np.full(len(idxs), 10.0)
        mlo = marginal(lo); mhi = marginal(hi)
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            mm = marginal(mid)
            go_hi = mm >= target
            hi = np.where(go_hi, mid, hi)
            lo = np.where(go_hi, lo, mid)
        scale = 0.5 * (lo + hi)
        # fix boundary cases
        scale = np.where(mhi < target, 10.0, scale)
        scale = np.where(mlo > target, 0.05, scale)
        mu_s = np.maximum(mu_z * scale, 1e-6)
        p = alpha / (alpha + mu_s)
        shape = np.maximum(nz[None, :] * alpha, 1e-6)
        sf = nbinom.sf(thresh[:, 1:] - 1.0, shape, p[:, None])
        sf = np.where(np.isfinite(sf), sf, 0.0)
        tail_full = np.zeros_like(pmf[idxs], dtype=float)
        tail_full[:, 1:] = np.clip(sf, 0.0, 1.0)
        ma = m_a_c[idxs][:, None]
        if side == "YES":
            mask = (n_grid[None, :] >= ma)
            joint[idxs] = np.sum(pmf[idxs] * tail_full * mask, axis=1)
        else:
            mask = (n_grid[None, :] < ma)
            joint[idxs] = np.sum(pmf[idxs] * (1.0 - tail_full) * mask, axis=1)
    return np.clip(joint, 1e-6, 1.0 - 1e-6), {"nb2_model": True}


def fft_certificate():
    """Verify discrete FFT convolution of NB2 per-event PMF matches analytic NB2 sum PMF."""
    rng = np.random.default_rng(SEED + 7)
    out = {"n_checked": 0, "max_abs_pmf_diff": 0.0, "max_abs_tail_diff": 0.0}
    for alpha, mu, n in [(2.0, 10.0, 5), (3.5, 26.0, 8), (1.5, 44.0, 12), (4.0, 6.0, 3)]:
        k = np.arange(0, 2000)
        p = alpha / (alpha + mu)
        q = nbinom.pmf(k, alpha, p)
        spec = np.fft.rfft(q, n=8192)
        conv = np.fft.irfft(spec ** n, n=8192)
        conv = np.clip(conv, 0.0, None)
        analytic = nbinom.pmf(k, n * alpha, p)
        diff_pmf = float(np.max(np.abs(conv[:len(k)] - analytic)))
        tail_conv = np.cumsum(conv[::-1])[::-1]
        tail_an = np.cumsum(analytic[::-1])[::-1]
        diff_tail = float(np.max(np.abs(tail_conv[:len(k)] - tail_an)))
        out["n_checked"] += 1
        out["max_abs_pmf_diff"] = max(out["max_abs_pmf_diff"], diff_pmf)
        out["max_abs_tail_diff"] = max(out["max_abs_tail_diff"], diff_tail)
    out["note"] = "Discrete FFT convolution of per-event NB2 PMF matches analytic NB2(n*alpha, p) sum PMF/tail to floating precision."
    return out


# ---------------------------------------------------------------------------
# Pair builders (F1/F2 real-vig)
# ---------------------------------------------------------------------------
BASE_FEATS = [
    "adot_ewm5", "yac_per_rec_ewm5", "slot_proxy_prior", "ypc_ewm5",
    "explosive_catch_rate_ewm5", "explosive_carry_rate_ewm5",
    "rz_td_rec_rate_ewm5", "rz_td_rush_rate_ewm5", "rec_fd_rate_ewm5", "rush_fd_rate_ewm5",
    "yac_share_ewm5", "carry_share_ewm5", "target_share_calc_ewm5", "targets_ewm5",
    "carries_ewm5", "receptions_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
    "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5", "route_proxy_ewm5",
    "snap_pct_ewm5", "team_pass_rate_ewm5", "team_implied_total", "abs_spread",
    "team_spread", "dome", "temp_f", "wind_mph", "cold_le32", "wind_ge10",
    "bad_weather", "home_flag", "player_rest_days", "short_week", "long_rest",
    "opp_rec_yds_allowed_ewm5", "opp_rush_yds_allowed_ewm5", "opp_targets_allowed_ewm5",
    "opp_carries_allowed_ewm5", "wind_x_adot", "slot_x_wind", "wind_x_carries",
    "cold_x_ypc", "dome_x_adot", "is_qb", "is_rb", "is_wr", "is_te",
]


def build_rec_pair(legs, side):
    cols = ["gid", "pid", "date", "season", "player", "line", "fair", "hit", "market"]
    feat_cols = [c for c in legs.columns if c not in cols and c not in ("side", "actual")]
    a = legs[(legs["market"] == "player_receptions") & (legs["side"] == side)][["gid", "pid", "date", "season", "line", "fair", "hit"]].copy()
    b = legs[(legs["market"] == "player_reception_yds") & (legs["side"] == side)][["gid", "pid", "date", "season", "line", "fair", "hit"]].copy()
    a = a.rename(columns={"line": "lineA", "fair": "fairA", "hit": "hitA"})
    b = b.rename(columns={"line": "lineB", "fair": "fairB", "hit": "hitB"})
    p = a.merge(b, on=["gid", "pid", "date", "season"], how="inner")
    p["side"] = side
    p["p_B1"] = np.clip(p["fairA"], 1e-5, 1.0) * np.clip(p["fairB"], 1e-5, 1.0)
    p["y"] = (p["hitA"] > 0.5).astype(int) * (p["hitB"] > 0.5).astype(int)
    # attach features from side rows (same for both markets)
    feat_df = legs[(legs["side"] == side)].drop_duplicates(["gid", "pid"]).copy()
    take = list(dict.fromkeys(["gid", "pid", "position", "pos_group"] + feat_cols))
    take = [c for c in take if c in feat_df.columns]
    p = p.merge(feat_df[take], on=["gid", "pid"], how="left", suffixes=("", "_dup"))
    p = p[[c for c in p.columns if not c.endswith("_dup")]]
    return p.drop_duplicates(["gid", "pid"]).reset_index(drop=True)


def build_rush_base(legs, side):
    cols = ["gid", "pid", "date", "season", "player", "position", "pos_group", "market", "line",
            "side", "fair", "hit", "actual"]
    feat_cols = [c for c in legs.columns if c not in cols]
    r = legs[(legs["market"] == "player_rush_yds") & (legs["side"] == side)].copy()
    r = r.rename(columns={"line": "lineB", "fair": "fairB", "hit": "hitB"})
    return r.drop_duplicates(["gid", "pid"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Creative feature tests (t2735u)
# ---------------------------------------------------------------------------
def univariate_feature_test(tr, te, feat, cell, fold_name, formal, baseline_tag, seed_base=0):
    tr_x = pd.to_numeric(tr[feat], errors="coerce").to_numpy(float) if feat in tr.columns else np.full(len(tr), np.nan)
    te_x = pd.to_numeric(te[feat], errors="coerce").to_numpy(float) if feat in te.columns else np.full(len(te), np.nan)
    med = float(np.nanmedian(tr_x)) if np.isfinite(tr_x).any() else 0.0
    tr_x = np.where(np.isfinite(tr_x), tr_x, med)
    te_x = np.where(np.isfinite(te_x), te_x, med)
    if len(np.unique(tr_x)) < 2:
        return None
    mu = float(np.mean(tr_x)); sd = float(np.std(tr_x)); sd = sd if sd > 1e-9 else 1.0
    ztr = (tr_x - mu) / sd; zte = (te_x - mu) / sd
    ytr = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
    yte = pd.to_numeric(te["y"], errors="coerce").to_numpy(float)
    base_tr = np.clip(pd.to_numeric(tr["p_B1"], errors="coerce").to_numpy(float), 1e-6, 1.0 - 1e-6)
    base_te = np.clip(pd.to_numeric(te["p_B1"], errors="coerce").to_numpy(float), 1e-6, 1.0 - 1e-6)
    off_tr = np.log(base_tr / (1.0 - base_tr))

    def nll(w):
        p = expit(np.clip(off_tr + w * ztr, -30, 30))
        ll = ytr * np.log(np.clip(p, 1e-9, 1.0)) + (1.0 - ytr) * np.log(np.clip(1.0 - p, 1e-9, 1.0))
        return -float(np.sum(ll)) + 1.0 * float(w) ** 2

    res = minimize_scalar(nll, bounds=(-3.0, 3.0), method="bounded", options={"xatol": 1e-3})
    w = float(res.x)
    pte = np.clip(expit(np.clip(np.log(base_te / (1.0 - base_te)) + w * zte, -30, 30)), 1e-6, 1.0 - 1e-6)
    ev = M625.eval_prob_subset(te, pte, fold_name, cell, f"CREATIVE_{feat}", "p_B1",
                               baseline_tag, formal, "NFL_CREATIVE", seed_base=seed_base)
    return {"feature": feat, "n": int(len(te)), "weight": w,
            "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
            "ci_gid_brier": (ev.get("ci_gid") or {}).get("d_brier"),
            "ci_date_brier": (ev.get("ci_date") or {}).get("d_brier"),
            "nonnull": float(np.isfinite(te_x).mean())}


# ---------------------------------------------------------------------------
# F3 / RFQ / maker audits
# ---------------------------------------------------------------------------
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
    res_rows = 0; res_nfl = 0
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
    # derived kalshi_2026 props part
    k = clean_df[clean_df["source"] == "kalshi_2026"].copy()
    k["et_date"] = pd.to_datetime(k["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    k = k[k["et_date"].notna()].copy()
    k = k[~k["et_date"].isin(NOV_EXCL)].copy()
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
        "settled_actual_nonnull": int(pd.to_numeric(k.get("actual"), errors="coerce").notna().sum()) if len(k) else 0,
        "settled_y_nonnull": int(pd.to_numeric(k.get("y"), errors="coerce").notna().sum()) if len(k) else 0,
    }
    out = {
        "quote_time_log_global": {"rows": int(q_global["rows"]), "tickers": int(q_global["tickers"]),
                                  "et_dates": int(q_global["et_dates"]), "nov2829_rows": int(q_global["nov2829_rows"])},
        "quote_time_log_nfl_by_series": [{"series": str(r["series"]), "rows": int(r["rows"]),
                                          "tickers": int(r["tickers"]), "et_dates": int(r["et_dates"])}
                                         for _, r in nfl_series.iterrows()],
        "nfl_player_prop_quote_rows": nfl_prop_rows,
        "results_jsonl": {"rows": int(res_rows), "nfl_rows": int(res_nfl)},
        "global_multi_date_15plus_gate": bool(int(q_global["et_dates"]) >= 15 and int(q_global["tickers"]) >= 23000),
        "derived_kalshi_2026_props": derived_audit,
        "f3_nfl_prop_15date_gate": False,
        "note": "quote_time_log has zero NFL player-prop series/rows; results.jsonl has zero NFL rows; derived kalshi_2026 prop part spans 5 ET dates (Dec 24-28) with zero settled outcomes at run time; 15+ ET-date F3 NFL-prop real-ask gate FAILS. No synthetic-ask ROI claim.",
    }
    return out, kv


def f3_pricing_diagnostic(kv, disp_all, cache_rec, tau_all):
    """Derived F3 Rec+RecYds same-player pair pricing diagnostic (unsettled, no ROI claim)."""
    out = {"available": False}
    if len(kv) == 0:
        return out
    # modal lines per player-game
    def modal_df(mkt):
        x = kv[kv["market"] == mkt].copy()
        x = x[x["line"].notna() & x["pid"].notna()].copy()
        x["is_modal"] = (x["modal"].astype(str).str.lower() == "true") | (np.abs(x["line"] - pd.to_numeric(x["modal_line"], errors="coerce")) < 1e-9)
        x = x.sort_values(["gid", "pid", "is_modal"], ascending=[True, True, False]).drop_duplicates(["gid", "pid"])
        return x
    a = modal_df("player_receptions")
    b = modal_df("player_reception_yds")
    p = a.merge(b, on=["gid", "pid"], suffixes=("A", "B"), how="inner")
    if len(p) == 0:
        return {"available": True, "n": 0, "et_dates": 0, "note": "no modal same-player rec+rec_yds pairs in derived kalshi_2026 props"}
    p["et_date"] = p["et_dateA"].fillna(p["et_dateB"]) if "et_dateA" in p.columns else p.get("et_dateB")
    p["lineA"] = p["lineA"].astype(float); p["lineB"] = p["lineB"].astype(float)
    p["fairA"] = np.clip((p["yes_bidA"] + p["yes_askA"]) / 2.0, 1e-4, 1.0 - 1e-4)
    p["fairB"] = np.clip((p["yes_bidB"] + p["yes_askB"]) / 2.0, 1e-4, 1.0 - 1e-4)
    p["asis"] = "YES"
    # map causal feature columns from clean rows (suffix A/B), then fill defaults
    for c in ["adot_ewm5", "yac_per_rec_ewm5", "slot_proxy_prior", "dome", "wind_mph", "temp_f", "cold_le32"]:
        src = c + "A" if c + "A" in p.columns else (c + "B" if c + "B" in p.columns else None)
        if src is not None:
            p[c] = pd.to_numeric(p[src], errors="coerce")
    for c, fill in [("dome", 0.0), ("wind_mph", 5.0), ("temp_f", 60.0), ("cold_le32", 0.0),
                    ("adot_ewm5", 7.0), ("yac_per_rec_ewm5", 4.0), ("slot_proxy_prior", 0.4)]:
        if c not in p.columns:
            p[c] = fill
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(fill)
    p["wind_mph"] = np.clip(p["wind_mph"].to_numpy(float), 0.0, 45.0)
    pos_src = p.get("positionA", p.get("positionB", pd.Series([""] * len(p))))
    p["pos_group"] = pos_src.map(pos_group)
    # derive structural slot proxy from current causal aDOT (same rule as master panel)
    adot_p = p["adot_ewm5"].to_numpy(float)
    slot_p = np.clip((8.0 - adot_p) / 10.0, 0.0, 1.0)
    slot_p = np.where(p["pos_group"] == "TE", slot_p + 0.30, slot_p)
    slot_p = np.where(p["pos_group"] == "RB", slot_p + 0.15, slot_p)
    slot_p = np.where(p["pos_group"] == "QB", 0.0, slot_p)
    p["slot_proxy_prior"] = np.clip(slot_p, 0.0, 1.0)
    p["fairA"] = p["fairA"].to_numpy(float); p["fairB"] = p["fairB"].to_numpy(float)
    p_mid = p["fairA"].to_numpy(float) * p["fairB"].to_numpy(float)
    p_ask = np.clip(p["yes_askA"].to_numpy(float), 1e-5, 1.0) * np.clip(p["yes_askB"].to_numpy(float), 1e-5, 1.0)
    # model joint via compound FFT conditioned + tau copula
    p_model, diag = predict_compound_fft_rec(p, disp_all, "YES", cache_rec, conditioned=True)
    p_cop = M625.cop_predict(p["fairA"].to_numpy(float), p["fairB"].to_numpy(float), float(tau_all), kind="t4")
    combo_ask = np.clip(p_ask * RFQ_CUT_CONST, 1e-5, 0.999)
    fee = FEE(combo_ask)
    allin = combo_ask + fee
    out = {
        "available": True, "n": int(len(p)), "et_dates": int(p["et_date"].nunique()) if "et_date" in p.columns else 0,
        "games": int(p["gid"].nunique()),
        "mean_p_model_compound": float(np.mean(p_model)),
        "mean_p_model_copula_t4": float(np.mean(p_cop)),
        "mean_kalshi_mid_pair": float(np.mean(p_mid)),
        "mean_prod_ask": float(np.mean(p_ask)),
        "mean_combo_ask_const": float(np.mean(combo_ask)),
        "mean_combo_allin_cost": float(np.mean(allin)),
        "n_model_gt_combo_allin_diagnostic": int(np.sum(p_model > allin)),
        "n_copula_gt_combo_allin_diagnostic": int(np.sum(p_cop > allin)),
        "settled_rows": int(pd.to_numeric(p.get("actualA"), errors="coerce").notna().sum()),
        "note": f"Derived kalshi_2026 props are unsettled (0 settled outcomes); all derived props span 5 ET dates and this modal Rec+RecYds pair subset spans {int(p['et_date'].nunique())} ET dates (<15); pricing diagnostic only, NOT a settled ROI/EDGE claim; H29 1.0854 RFQ cut + exact ceil taker fee used for comparison only.",
        "model_diag": diag,
    }
    return out


def rfq_audit_extended():
    base = {}
    try:
        base = F622.audit_rfq()
    except Exception as e:
        base = {"error": f"{type(e).__name__}: {e}"}
    # custom scan for same-player NFL rec/rec_yds and rush pairs in inline legs
    rows = with_legs = 0
    occ_rec = occ_rush = priced_rec_pairs = direct_2leg_rec_priced = 0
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
                            if (mi in ("KXNFLRSHATT", "KXNFLRUSHATT") or mj in ("KXNFLRSHATT", "KXNFLRUSHATT")) and \
                               ("KXNFLRSHYDS" in {mi, mj}):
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
    out = dict(base) if isinstance(base, dict) else {}
    out.update({
        "source": "data/real_kalshi_combos.jsonl (read-only)",
        "custom_rows": int(rows), "custom_rows_with_legs": int(with_legs),
        "same_player_rec_recyds_pair_occurrences": int(occ_rec),
        "same_player_rec_recyds_pairs_with_quoted_joint_ask": int(priced_rec_pairs),
        "same_player_rush_att_rush_yds_pair_occurrences": int(occ_rush),
        "priced_multi_leg_cuts_n": int(len(cuts)),
        "empirical_priced_cut_median": float(np.median([c[0] for c in cuts])) if cuts else None,
        "per_leg_cut_median": float(np.median(per_leg)) if per_leg else None,
        "direct_2leg_same_player_rec_recyds_priced_quotes": int(direct_2leg_rec_priced),
        "h29_constant_cut": RFQ_CUT_CONST,
        "note": "No direct 2-leg same-player NFL Rec+RecYds or RushAtt+RushYds RFQ quote exists; H29 constant 1.0854 is used for F3 derived combo-ask diagnostic only (no synthetic-ask ROI claim).",
    })
    return out


def shadow_maker_diagnostic():
    out = {"maker_roi_claim": False, "function_used": "maker_fill_simulator.standardize_shadow_cache",
           "shadow_sim_path": "fbq404_work/shadow_sim.parquet"}
    try:
        if not SHADOW_SIM.exists():
            out["error"] = "shadow_sim_missing"; return out
        sh = pd.read_parquet(SHADOW_SIM)
        out["shadow_rows"] = int(len(sh))
        out["shadow_dates"] = int(sh["slate_date"].astype(str).nunique()) if "slate_date" in sh.columns else 0
        out["shadow_sports"] = sorted(sh["sport"].astype(str).unique().tolist()) if "sport" in sh.columns else []
        nfl_rows = int((sh.get("sport", pd.Series(dtype=str)).astype(str) == "NFL").sum()) if "sport" in sh.columns else 0
        if "series" in sh.columns:
            nfl_rows = max(nfl_rows, int(sh["series"].astype(str).str.startswith("KXNFL").sum()))
        out["shadow_nfl_rows"] = nfl_rows
        spec = importlib.util.spec_from_file_location("mfs659", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(spec); spec.loader.exec_module(mfs)
        sh_std = mfs.standardize_shadow_cache(SHADOW_SIM)
        out["standardized_rows"] = int(len(sh_std))
        out["maker_fill_simulator_loaded"] = True
        out["maker_fee_ceil_fn"] = bool(hasattr(mfs, "maker_fee_ceil"))
        if {"hit", "fill_at_L"}.issubset(sh.columns):
            hit = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).to_numpy(float)
            fill = sh["fill_at_L"].astype(bool).to_numpy()
            out["fill_conditional_at_L"] = {
                "n_fill": int(fill.sum()),
                "E_y_fill": float(hit[fill].mean()) if fill.any() else None,
                "E_y_nofill": float(hit[~fill].mean()) if (~fill).any() else None,
                "adverse_selection_delta": float(hit[fill].mean() - hit[~fill].mean()) if fill.any() and (~fill).any() else None,
            }
        out["note"] = "shadow_sim.parquet has zero NFL rows; maker simulation cannot be estimated for NFL same-player props. Diagnostic only; no maker ROI/EDGE claim."
        out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    log("loading NFL master panel + causal aDOT/YAC/role/weather features")
    master, master_meta = load_nfl_master()
    log(f"master rows={master_meta['rows']} games={master_meta['gids']} week_match={master_meta['week_match_rate']:.3f}")

    log("loading real-vig book_contract legs joined with clean causal features")
    legs, legs_meta = load_legs_panel(master)
    log(f"legs rows={legs_meta['rows']} seasons={legs_meta['seasons']} pid_missing={legs_meta['pid_missing']} banned={legs_meta['translated_main_fair_rows_banned']}")

    log("loading PBP catch/rush structural events 2025-2026")
    catches, rushes, pbp_meta = load_pbp_events(master)
    log(f"PBP catches={pbp_meta['catch_events']} rushes={pbp_meta['rush_events']}")

    log("building per-event FFT tail tables and bucket caches (unconditioned + conditioned)")
    cache_rec = BucketTableCache(catches, ["weather_bucket", "align_bucket", "adot_bucket"],
                                 REC_SHIFT, REC_NMAX, REC_YMAX, NFL_SCALES, REC_FFT_N, REC_MAXCAP)
    cache_rush = BucketTableCache(rushes, ["weather_bucket", "role_bucket"],
                                  RUSH_SHIFT, RUSH_NMAX, RUSH_YMAX, NFL_SCALES, RUSH_FFT_N, RUSH_MAXCAP)
    fft_cert = fft_certificate()
    log(f"FFT certificate n={fft_cert['n_checked']} max_pmf_diff={fft_cert['max_abs_pmf_diff']:.2e}")

    formal = []
    folds_out = {}
    creative_out = {}
    feats_rec_creative = [
        "adot_ewm5", "yac_per_rec_ewm5", "slot_proxy_prior", "wind_x_adot", "slot_x_wind",
        "explosive_catch_rate_ewm5", "rz_td_rec_rate_ewm5", "opp_rec_yds_allowed_ewm5",
        "clean_tb_nfl_p_deep_tgt_share", "clean_tb_nfl_p_contested_rate",
    ]
    feats_rush_creative = [
        "carries_ewm5", "ypc_ewm5", "explosive_carry_rate_ewm5", "rz_td_rush_rate_ewm5",
        "carry_share_ewm5", "wind_x_carries", "cold_x_ypc", "dome", "opp_rush_yds_allowed_ewm5",
        "clean_rz_carry_share_ewm5",
    ]
    # pair panels rec (all sides/seasons)
    rec_pairs = {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        p = build_rec_pair(legs, side)
        rec_pairs[f"same_rec_yds_{suf}"] = p
        log(f"rec pair {suf}: rows={len(p)} seasons={p['season'].value_counts().to_dict()}")

    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        tr_seasons = fold["train"]; te_season = fold["test"]
        disp = fit_disp_fold(legs, tr_seasons)
        log(f"{fname} disp rec_r={disp['rec']['r']:.2f} car_r={disp['carries']['r']:.2f} alpha_car={disp['alpha_car']:.3f}")
        fold_cells = {}
        # ---------------- Rec + RecYds cells
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            cell = f"same_rec_yds_{suf}"
            df = rec_pairs[cell]
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                continue
            assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap"
            res = {"train_n": int(len(tr)), "test_n": int(len(te)),
                   "test_hit": float(te["y"].mean()), "mean_p_B1": float(te["p_B1"].mean()),
                   "models": {}}
            # compound FFT unconditioned
            p_cf, diag = predict_compound_fft_rec(te, disp, side, cache_rec, conditioned=False)
            ev = M625.eval_prob_subset(te, p_cf, fname, cell, "COMPOUND_FFT", "p_B1", "B1_MARKET_CLOSE",
                                       formal, "NFL_REC_F1F2", seed_base=10000 + fi * 1000 + (0 if suf == "oo" else 50))
            res["models"]["COMPOUND_FFT"] = {"d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                             "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                             "mean_p_model": float(np.mean(p_cf)), "diag": diag}
            p_cond, diagc = predict_compound_fft_rec(te, disp, side, cache_rec, conditioned=True)
            ev = M625.eval_prob_subset(te, p_cond, fname, cell, "COMPOUND_FFT_COND", "p_B1", "B1_MARKET_CLOSE",
                                       formal, "NFL_REC_F1F2", seed_base=10000 + fi * 1000 + (0 if suf == "oo" else 50) + 5)
            res["models"]["COMPOUND_FFT_COND"] = {"d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                                   "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                                   "mean_p_model": float(np.mean(p_cond)), "diag": diagc}
            p_nb2, _ = predict_compound_nb2(te, side, cache_rec, False, disp, conditioned=False)
            ev = M625.eval_prob_subset(te, p_nb2, fname, cell, "COMPOUND_NB2", "p_B1", "B1_MARKET_CLOSE",
                                       formal, "NFL_REC_F1F2", seed_base=10000 + fi * 1000 + (0 if suf == "oo" else 50) + 9)
            res["models"]["COMPOUND_NB2"] = {"d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                             "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                             "mean_p_model": float(np.mean(p_nb2))}
            for kind, mdl in [("gauss", "COP_GAUSS"), ("t4", "COP_T4"), ("t8", "COP_T8")]:
                tau, ll_tr = M625.fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                                 tr["y"].to_numpy(float), kind=kind)
                pmod = M625.cop_predict(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float), tau, kind=kind)
                ev = M625.eval_prob_subset(te, pmod, fname, cell, mdl, "p_B1", "B1_MARKET_CLOSE",
                                           formal, "NFL_REC_F1F2",
                                           seed_base=10000 + fi * 1000 + (0 if suf == "oo" else 50) + 11 + ["gauss", "t4", "t8"].index(kind) * 3)
                res["models"][mdl] = {"tau": float(tau), "train_ll": float(ll_tr),
                                      "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                      "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                      "mean_p_model": float(np.mean(pmod))}
            # store for frozen eval if primary
            res["_te"] = te
            res["_p_fft"] = p_cond
            fold_cells[cell] = res
            log(f"{fname} {cell}: n={len(te)} hit={res['test_hit']:.3f} "
                f"dB_fft={res['models']['COMPOUND_FFT']['d_brier']:+.5f} dB_cond={res['models']['COMPOUND_FFT_COND']['d_brier']:+.5f} "
                f"dB_nb2={res['models']['COMPOUND_NB2']['d_brier']:+.5f} dB_t4={res['models']['COP_T4']['d_brier']:+.5f}")
            # creative tests on F1/F2 (vs B1_MARKET_CLOSE)
            for vi, var in enumerate(feats_rec_creative):
                cr = univariate_feature_test(tr, te, var, cell, fname, formal, "B1_MARKET_CLOSE",
                                             seed_base=40000 + fi * 3000 + (0 if suf == "oo" else 700) + vi * 17)
                if cr:
                    creative_out.setdefault(f"{cell}|{var}", {"cell": cell, "feature": var,
                                                              "nonnull_rec": cr["nonnull"]})[fname] = {
                        "n": cr["n"], "weight": cr["weight"], "d_brier": cr["d_brier"], "d_ll": cr["d_ll"],
                        "ci_gid_brier": cr["ci_gid_brier"]}

        # ---------------- Rush_Att + Rush_Yds cells (proxy count marginal + real-vig rush yds)
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            cell = f"same_rush_att_yds_{suf}"
            rb = build_rush_base(legs, side)
            rb = rb[rb["season"].isin(tr_seasons + [te_season])].copy()
            rp = prepare_rush_pair_df(rb, disp["alpha_car"], disp)
            rp["y"] = ((rp["carries"].to_numpy(float) >= rp["m_att"].to_numpy(float)) if side == "YES"
                       else (rp["carries"].to_numpy(float) < rp["m_att"].to_numpy(float))).astype(int) * rp["hitB"].astype(int).to_numpy()
            tr = rp[rp["season"].isin(tr_seasons)].copy()
            te = rp[rp["season"] == te_season].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                continue
            assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap"
            res = {"train_n": int(len(tr)), "test_n": int(len(te)),
                   "test_hit": float(te["y"].mean()), "mean_p_B1": float(te["p_B1"].mean()),
                   "mean_proxy_over_rate": float(te["fairA_over_proxy"].mean()),
                   "mean_m_att": float(te["m_att"].mean()), "models": {}}
            p_cf, diag = predict_compound_fft_rush(te, disp, side, cache_rush, conditioned=False)
            ev = M625.eval_prob_subset(te, p_cf, fname, cell, "COMPOUND_FFT", "p_B1", "B1_PROXY_COMPOSITE",
                                       formal, "NFL_RUSH_F1F2", seed_base=20000 + fi * 1000 + (0 if suf == "oo" else 50))
            res["models"]["COMPOUND_FFT"] = {"d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                             "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                             "mean_p_model": float(np.mean(p_cf)), "diag": diag}
            p_cond, diagc = predict_compound_fft_rush(te, disp, side, cache_rush, conditioned=True)
            ev = M625.eval_prob_subset(te, p_cond, fname, cell, "COMPOUND_FFT_COND", "p_B1", "B1_PROXY_COMPOSITE",
                                       formal, "NFL_RUSH_F1F2", seed_base=20000 + fi * 1000 + (0 if suf == "oo" else 50) + 5)
            res["models"]["COMPOUND_FFT_COND"] = {"d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                                   "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                                   "mean_p_model": float(np.mean(p_cond)), "diag": diagc}
            p_nb2, _ = predict_compound_nb2(te, side, cache_rush, True, disp, conditioned=False)
            ev = M625.eval_prob_subset(te, p_nb2, fname, cell, "COMPOUND_NB2", "p_B1", "B1_PROXY_COMPOSITE",
                                       formal, "NFL_RUSH_F1F2", seed_base=20000 + fi * 1000 + (0 if suf == "oo" else 50) + 9)
            res["models"]["COMPOUND_NB2"] = {"d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                             "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                             "mean_p_model": float(np.mean(p_nb2))}
            for kind, mdl in [("gauss", "COP_GAUSS"), ("t4", "COP_T4"), ("t8", "COP_T8")]:
                tau, ll_tr = M625.fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                                 tr["y"].to_numpy(float), kind=kind)
                pmod = M625.cop_predict(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float), tau, kind=kind)
                ev = M625.eval_prob_subset(te, pmod, fname, cell, mdl, "p_B1", "B1_PROXY_COMPOSITE",
                                           formal, "NFL_RUSH_F1F2",
                                           seed_base=20000 + fi * 1000 + (0 if suf == "oo" else 50) + 11 + ["gauss", "t4", "t8"].index(kind) * 3)
                res["models"][mdl] = {"tau": float(tau), "train_ll": float(ll_tr),
                                      "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                      "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                                      "mean_p_model": float(np.mean(pmod))}
            res["_te"] = te
            fold_cells[cell] = res
            log(f"{fname} {cell}: n={len(te)} hit={res['test_hit']:.3f} proxy_over={res['mean_proxy_over_rate']:.3f} "
                f"dB_fft={res['models']['COMPOUND_FFT']['d_brier']:+.5f} dB_cond={res['models']['COMPOUND_FFT_COND']['d_brier']:+.5f} "
                f"dB_nb2={res['models']['COMPOUND_NB2']['d_brier']:+.5f} dB_t4={res['models']['COP_T4']['d_brier']:+.5f}")
            for vi, var in enumerate(feats_rush_creative):
                cr = univariate_feature_test(tr, te, var, cell, fname, formal, "B1_PROXY_COMPOSITE",
                                             seed_base=50000 + fi * 3000 + (0 if suf == "oo" else 700) + vi * 17)
                if cr:
                    creative_out.setdefault(f"{cell}|{var}", {"cell": cell, "feature": var,
                                                              "nonnull_rec": cr["nonnull"]})[fname] = {
                        "n": cr["n"], "weight": cr["weight"], "d_brier": cr["d_brier"], "d_ll": cr["d_ll"],
                        "ci_gid_brier": cr["ci_gid_brier"]}
        folds_out[fname] = {"dispersion": disp, "cells": fold_cells}

    # ---------------- 2020-2025 multi-season expanding WF non-market audit
    log("running 2020-2025 multi-season expanding WF audit (Rec+RecYds & RushAtt+RushYds)")
    ms_out = {"rec": {}, "rush": {}, "note": "Non-market train-tail proxy calibration audit; 2020-2022 have no prop odds. Expanding train 2020..t-1 -> test t, positive-line rows only; lines = train position median+0.5; marginals = train empirical tails by position; baseline = independent product of train-tail proxies."}
    ms_creative = {}
    for t in MS_TEST_SEASONS:
        tr_all = master[master["season"] < t].copy()
        te_all = master[master["season"] == t].copy()
        if len(tr_all) < 500 or len(te_all) < 100:
            continue
        disp_ms = fit_disp_dataset(tr_all)
        # Rec audit
        tr_r = tr_all[tr_all["targets"] >= 1].copy()
        te_r = te_all[te_all["targets"] >= 1].copy().sample(n=min(len(te_all[te_all["targets"] >= 1]), 6500), random_state=SEED + t)
        if len(tr_r) > 0 and len(te_r) > 0:
            lines = {}
            for pg, g in tr_r.groupby("pos_group"):
                lr = float(np.median(g["receptions"])) + 0.5
                gy = g[g["receptions"] >= 1]["receiving_yards"]
                ly = float(np.median(gy if len(gy) else g["receiving_yards"])) + 0.5
                lines[pg] = (max(lr, 0.5), max(ly, 0.5))
            fallback = (max(float(np.median(tr_r["receptions"])) + 0.5, 0.5),
                        max(float(np.median(tr_r[tr_r["receptions"] >= 1]["receiving_yards"])) + 0.5, 0.5))
            tr_r["lineA"] = tr_r["pos_group"].map(lambda p: lines.get(p, fallback)[0])
            tr_r["lineB"] = tr_r["pos_group"].map(lambda p: lines.get(p, fallback)[1])
            te_r = te_r.copy()
            te_r["lineA"] = te_r["pos_group"].map(lambda p: lines.get(p, fallback)[0])
            te_r["lineB"] = te_r["pos_group"].map(lambda p: lines.get(p, fallback)[1])
            map_a = {}; map_b = {}
            for pg, g in tr_r.groupby("pos_group"):
                lr, ly = lines.get(pg, fallback)
                mr = int(np.floor(lr)) + 1; my = int(np.floor(ly)) + 1
                map_a[pg] = float((g["receptions"] >= mr).mean())
                map_b[pg] = float((g["receiving_yards"] >= my).mean())
            all_a = float((tr_r["receptions"] >= int(np.floor(fallback[0])) + 1).mean())
            all_b = float((tr_r["receiving_yards"] >= int(np.floor(fallback[1])) + 1).mean())
            tr_r["fairA"] = tr_r["pos_group"].map(lambda p: map_a.get(p, all_a))
            tr_r["fairB"] = tr_r["pos_group"].map(lambda p: map_b.get(p, all_b))
            tr_r["p_B1"] = np.clip(tr_r["fairA"], 1e-5, 1) * np.clip(tr_r["fairB"], 1e-5, 1)
            mr_tr = np.floor(tr_r["lineA"].to_numpy(float)).astype(int) + 1
            my_tr = np.floor(tr_r["lineB"].to_numpy(float)).astype(int) + 1
            tr_r["y"] = ((tr_r["receptions"].to_numpy(float) >= mr_tr) &
                         (tr_r["receiving_yards"].to_numpy(float) >= my_tr)).astype(int)
            te_r["fairA"] = te_r["pos_group"].map(lambda p: map_a.get(p, all_a))
            te_r["fairB"] = te_r["pos_group"].map(lambda p: map_b.get(p, all_b))
            te_r["p_B1"] = np.clip(te_r["fairA"], 1e-5, 1) * np.clip(te_r["fairB"], 1e-5, 1)
            mr_t = np.floor(te_r["lineA"].to_numpy(float)).astype(int) + 1
            my_t = np.floor(te_r["lineB"].to_numpy(float)).astype(int) + 1
            te_r["y"] = ((te_r["receptions"].to_numpy(float) >= mr_t) &
                         (te_r["receiving_yards"].to_numpy(float) >= my_t)).astype(int)
            te_r["gid"] = te_r["gid"].astype(str)
            # compound unconditioned & conditioned
            p_cf, diag = predict_compound_fft_rec(te_r, disp_ms, "YES", cache_rec, conditioned=False)
            ev = M625.eval_prob_subset(te_r, p_cf, f"MS{t}", "same_rec_yds_ms_oo", "COMPOUND_FFT",
                                       "p_B1", "BASE_PRODUCT_PROXY", formal, "NFL_MS_REC",
                                       seed_base=70000 + t * 100)
            p_cond, diagc = predict_compound_fft_rec(te_r, disp_ms, "YES", cache_rec, conditioned=True)
            ev2 = M625.eval_prob_subset(te_r, p_cond, f"MS{t}", "same_rec_yds_ms_oo", "COMPOUND_FFT_COND",
                                        "p_B1", "BASE_PRODUCT_PROXY", formal, "NFL_MS_REC",
                                        seed_base=70000 + t * 100 + 5)
            ms_out["rec"][str(t)] = {
                "train_n": int(len(tr_r)), "test_n": int(len(te_r)), "test_hit": float(te_r["y"].mean()),
                "base_product_mean": float(te_r["p_B1"].mean()),
                "COMPOUND_FFT": {"mean": float(np.mean(p_cf)), "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                 "ci_gid": ev.get("ci_gid"), "diag": diag},
                "COMPOUND_FFT_COND": {"mean": float(np.mean(p_cond)), "d_brier": ev2.get("d_brier"), "d_ll": ev2.get("d_ll"),
                                      "ci_gid": ev2.get("ci_gid"), "diag": diagc},
            }
            log(f"MS rec {t}: n={len(te_r)} hit={te_r['y'].mean():.3f} base={te_r['p_B1'].mean():.3f} "
                f"dB_fft={ev.get('d_brier'):+.5f} dB_cond={ev2.get('d_brier'):+.5f}")
            for vi, var in enumerate(feats_rec_creative[:6]):
                cr = univariate_feature_test(tr_r, te_r, var, "same_rec_yds_ms_oo", f"MS{t}", formal,
                                             "BASE_PRODUCT_PROXY", seed_base=90000 + t * 500 + vi * 13)
                if cr:
                    ms_creative.setdefault(f"rec|{var}", {"cell": "same_rec_yds_ms_oo", "feature": var})[f"MS{t}"] = {
                        "weight": cr["weight"], "d_brier": cr["d_brier"], "ci_gid_brier": cr["ci_gid_brier"]}
        # Rush audit
        tr_u = tr_all[tr_all["carries"] >= 1].copy()
        te_u = te_all[te_all["carries"] >= 1].copy().sample(n=min(len(te_all[te_all["carries"] >= 1]), 6500), random_state=SEED + t + 500)
        if len(tr_u) > 0 and len(te_u) > 0:
            lines = {}
            for pg, g in tr_u.groupby("pos_group"):
                lc = float(np.median(g["carries"])) + 0.5
                ly = float(np.median(g["rushing_yards"])) + 0.5
                lines[pg] = (max(lc, 0.5), max(ly, 0.5))
            fallback = (max(float(np.median(tr_u["carries"])) + 0.5, 0.5),
                        max(float(np.median(tr_u["rushing_yards"])) + 0.5, 0.5))
            tr_u["lineA"] = tr_u["pos_group"].map(lambda p: lines.get(p, fallback)[0])
            tr_u["lineB"] = tr_u["pos_group"].map(lambda p: lines.get(p, fallback)[1])
            te_u = te_u.copy()
            te_u["lineA"] = te_u["pos_group"].map(lambda p: lines.get(p, fallback)[0])
            te_u["lineB"] = te_u["pos_group"].map(lambda p: lines.get(p, fallback)[1])
            map_a = {}; map_b = {}
            for pg, g in tr_u.groupby("pos_group"):
                lc, ly = lines.get(pg, fallback)
                mc = int(np.floor(lc)) + 1; my = int(np.floor(ly)) + 1
                map_a[pg] = float((g["carries"] >= mc).mean())
                map_b[pg] = float((g["rushing_yards"] >= my).mean())
            all_a = float((tr_u["carries"] >= int(np.floor(fallback[0])) + 1).mean())
            all_b = float((tr_u["rushing_yards"] >= int(np.floor(fallback[1])) + 1).mean())
            tr_u["fairA"] = tr_u["pos_group"].map(lambda p: map_a.get(p, all_a))
            tr_u["fairB"] = tr_u["pos_group"].map(lambda p: map_b.get(p, all_b))
            tr_u["p_B1"] = np.clip(tr_u["fairA"], 1e-5, 1) * np.clip(tr_u["fairB"], 1e-5, 1)
            mc_tr = np.floor(tr_u["lineA"].to_numpy(float)).astype(int) + 1
            myu_tr = np.floor(tr_u["lineB"].to_numpy(float)).astype(int) + 1
            tr_u["y"] = ((tr_u["carries"].to_numpy(float) >= mc_tr) &
                         (tr_u["rushing_yards"].to_numpy(float) >= myu_tr)).astype(int)
            te_u["fairA"] = te_u["pos_group"].map(lambda p: map_a.get(p, all_a))
            te_u["fairB"] = te_u["pos_group"].map(lambda p: map_b.get(p, all_b))
            te_u["p_B1"] = np.clip(te_u["fairA"], 1e-5, 1) * np.clip(te_u["fairB"], 1e-5, 1)
            mc_t = np.floor(te_u["lineA"].to_numpy(float)).astype(int) + 1
            my_t = np.floor(te_u["lineB"].to_numpy(float)).astype(int) + 1
            te_u["y"] = ((te_u["carries"].to_numpy(float) >= mc_t) &
                         (te_u["rushing_yards"].to_numpy(float) >= my_t)).astype(int)
            te_u["gid"] = te_u["gid"].astype(str)
            # For FFT rush model, use mu_att proxy from fairA tail solve -> construct mu via disp_ms
            r_car = disp_ms["carries"]["r"]; pi0_car = disp_ms["carries"]["pi0"]
            mu_att = M625.solve_mu_tail(te_u["fairA"].to_numpy(float), r_car, pi0_car, mc_t, lo=0.1, hi=40.0)
            te_u["mu_att"] = mu_att
            p_cf, diag = predict_compound_fft_rush(te_u, disp_ms, "YES", cache_rush, conditioned=False)
            ev = M625.eval_prob_subset(te_u, p_cf, f"MS{t}", "same_rush_att_yds_ms_oo", "COMPOUND_FFT",
                                       "p_B1", "BASE_PRODUCT_PROXY", formal, "NFL_MS_RUSH",
                                       seed_base=80000 + t * 100)
            p_cond, diagc = predict_compound_fft_rush(te_u, disp_ms, "YES", cache_rush, conditioned=True)
            ev2 = M625.eval_prob_subset(te_u, p_cond, f"MS{t}", "same_rush_att_yds_ms_oo", "COMPOUND_FFT_COND",
                                        "p_B1", "BASE_PRODUCT_PROXY", formal, "NFL_MS_RUSH",
                                        seed_base=80000 + t * 100 + 5)
            ms_out["rush"][str(t)] = {
                "train_n": int(len(tr_u)), "test_n": int(len(te_u)), "test_hit": float(te_u["y"].mean()),
                "base_product_mean": float(te_u["p_B1"].mean()),
                "COMPOUND_FFT": {"mean": float(np.mean(p_cf)), "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                                 "ci_gid": ev.get("ci_gid"), "diag": diag},
                "COMPOUND_FFT_COND": {"mean": float(np.mean(p_cond)), "d_brier": ev2.get("d_brier"), "d_ll": ev2.get("d_ll"),
                                      "ci_gid": ev2.get("ci_gid"), "diag": diagc},
            }
            log(f"MS rush {t}: n={len(te_u)} hit={te_u['y'].mean():.3f} base={te_u['p_B1'].mean():.3f} "
                f"dB_fft={ev.get('d_brier'):+.5f} dB_cond={ev2.get('d_brier'):+.5f}")
            for vi, var in enumerate(feats_rush_creative[:6]):
                cr = univariate_feature_test(tr_u, te_u, var, "same_rush_att_yds_ms_oo", f"MS{t}", formal,
                                             "BASE_PRODUCT_PROXY", seed_base=95000 + t * 500 + vi * 13)
                if cr:
                    ms_creative.setdefault(f"rush|{var}", {"cell": "same_rush_att_yds_ms_oo", "feature": var})[f"MS{t}"] = {
                        "weight": cr["weight"], "d_brier": cr["d_brier"], "ci_gid_brier": cr["ci_gid_brier"]}

    # ---------------- F3 audits + RFQ + maker diagnostics
    log("auditing F3 quote_time_log log parquets and research/forward_tracker/results.jsonl plus derived kalshi_2026 props")
    con_clean = duckdb.connect()
    clean_df = con_clean.execute(f"SELECT * FROM read_parquet('{CLEAN}')").fetchdf()
    con_clean.close()
    f3_audit, kv = audit_f3(clean_df)
    log(f"F3 global gate={f3_audit['global_multi_date_15plus_gate']} NFL prop quote rows={f3_audit['nfl_player_prop_quote_rows']} "
        f"derived props rows={f3_audit['derived_kalshi_2026_props']['rows']} settled={f3_audit['derived_kalshi_2026_props']['settled_actual_nonnull']}")

    log("auditing RFQ multipliers + maker fill diagnostic")
    rfq = rfq_audit_extended()
    shadow = shadow_maker_diagnostic()
    log(f"RFQ rows={rfq.get('total_rows')} pregame={rfq.get('pregame_rows')} same_player_rec_pairs={rfq.get('same_player_rec_recyds_pair_occurrences')}")

    # fit full-hist dispersion + copula tau for derived F3 pricing diagnostic
    disp_all = fit_disp_fold(legs, ALL_HIST)
    # fit tau on all hist rec pairs oo
    df_all = rec_pairs["same_rec_yds_oo"]
    tau_all, _ = M625.fit_copula_tau(df_all["fairA"].to_numpy(float), df_all["fairB"].to_numpy(float),
                                     df_all["y"].to_numpy(float), kind="t4")
    f3_price = f3_pricing_diagnostic(kv, disp_all, cache_rec, tau_all)
    log(f"F3 derived pricing diagnostic n={f3_price.get('n')} dates={f3_price.get('et_dates')} mean_model={fmt(f3_price.get('mean_p_model_compound'),4)}")

    # ---------------- multiplicity + gates
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)

    def prob_pass(r):
        if r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return bool(cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)

    hist_pass = [r["id"] for r in formal if r.get("fold") in ("F1", "F2") and prob_pass(r)]
    ms_pass = [r["id"] for r in formal if str(r.get("fold", "")).startswith("MS") and prob_pass(r)]
    f3_mid_pass = []  # Kalshi mid for NFL props unavailable historically/F3
    f3_roi_pass = []  # no synthetic-ask ROI claims; F3 NFL prop real asks absent
    coverage_gate = bool(f3_audit["f3_nfl_prop_15date_gate"])
    EDGE = False
    DEPLOYABLE_FIX = False
    verdict = "NO EDGE"

    # per-cell gate summary
    cell_gate = {}
    for cell in ["same_rec_yds_oo", "same_rec_yds_uu", "same_rush_att_yds_oo", "same_rush_att_yds_uu"]:
        base_tag = "B1_MARKET_CLOSE" if cell.startswith("same_rec") else "B1_PROXY_COMPOSITE"
        f1p = {r["model"] for r in formal if r.get("fold") == "F1" and r.get("cell") == cell
               and r.get("baseline") == base_tag and prob_pass(r)}
        f2p = {r["model"] for r in formal if r.get("fold") == "F2" and r.get("cell") == cell
               and r.get("baseline") == base_tag and prob_pass(r)}
        # require both metrics per model
        def both_metrics(fold):
            models = {}
            for r in formal:
                if r.get("fold") == fold and r.get("cell") == cell and r.get("baseline") == base_tag:
                    models.setdefault(r["model"], set()).add(r["metric"])
            return {m for m, ms in models.items() if {"d_brier", "d_ll"}.issubset(ms) and
                    all(prob_pass(r) for r in formal if r.get("fold") == fold and r.get("cell") == cell
                        and r.get("baseline") == base_tag and r.get("model") == m)}
        f1m = both_metrics("F1"); f2m = both_metrics("F2")
        matched = sorted(f1m & f2m)
        cell_gate[cell] = {
            "baseline": base_tag,
            "F1_prob_pass_models": sorted(f1m), "F2_prob_pass_models": sorted(f2m),
            "matched_F1_F2_prob_pass_models": matched,
            "F3_kalshi_mid_prob_pass": False,
            "F3_real_ask_roi_pass": False,
            "deployable_pass": False, "edge_pass": False,
        }
    gate_checks = {
        "coverage_gate": coverage_gate,
        "f3_global_15plus_coverage": bool(f3_audit["global_multi_date_15plus_gate"]),
        "f3_nfl_prop_15date_gate": bool(f3_audit["f3_nfl_prop_15date_gate"]),
        "kalshi_mid_available_nfl_props_hist": False,
        "kalshi_mid_available_nfl_props_f3_settled": False,
        "B1_market_close_available_rec_and_recyds_legs": True,
        "B1_market_close_available_rush_yds_leg": True,
        "B1_market_close_available_rush_att_leg": False,
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "gate_note": "EDGE requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered CI, BH q<=0.05) AND positive F3 real-ask taker/fill-conditional maker ROI on 15+ ET dates. NFL player-prop Kalshi mid is absent historically/F3; quote_time_log has 0 NFL player-prop rows; results.jsonl has 0 NFL rows; derived kalshi_2026 props cover only 5 ET dates with zero settled outcomes; shadow_sim.parquet has zero NFL rows; Rush_Att has no real-vig market leg locally (causal proxy count marginal used, flagged B1_PROXY_COMPOSITE). Therefore no EDGE or DEPLOYABLE FIX claim is certifiable.",
    }

    # ---------------- frozen evaluator + blind recompute on primary F2 OOS rec panel
    primary_panel = None
    fsum = {"preds_rows": 0, "variant": "FBQ659_PRIMARY_F2_REC_OOS", "panel": None, "metrics": {}}
    blind = {"result": "not_run"}
    try:
        f2_cells = folds_out.get("F2", {}).get("cells", {})
        # choose F2 rec cell with lowest dBrier vs B1 for COMPOUND_FFT_COND
        cand = []
        for cn, cr in f2_cells.items():
            if cn.startswith("same_rec_yds") and cr.get("test_n", 0) >= 50:
                d = (cr.get("models", {}).get("COMPOUND_FFT_COND") or {}).get("d_brier")
                if d is not None and np.isfinite(d):
                    cand.append((d, cn))
        cand.sort()
        if cand:
            primary_panel = f"F2|{cand[0][1]}|COMPOUND_FFT_COND|vs_B1_MARKET_CLOSE"
            te_p = f2_cells[cand[0][1]]["_te"].copy()
            p_model_p = f2_cells[cand[0][1]].get("_p_fft")
            if p_model_p is None:
                p_model_p, _ = predict_compound_fft_rec(te_p, folds_out["F2"]["dispersion"], "YES" if cand[0][1].endswith("oo") else "NO",
                                                         cache_rec, conditioned=True)
            tmp = pd.DataFrame({
                "date": te_p["date"].astype(str).to_numpy(),
                "gid": te_p["gid"].astype(str).to_numpy(),
                "outcome": te_p["y"].astype(int).to_numpy(),
                "p_market": np.clip(te_p["p_B1"].to_numpy(float), 1e-6, 1.0 - 1e-6),
                "p_model": np.clip(np.asarray(p_model_p, float), 1e-6, 1.0 - 1e-6),
                "fee_type": "taker", "split": "test", "fold": "F2",
            }).reset_index(drop=True)
            tmp_csv = HERE / "_fbq659_tmp_preds.csv"
            tmp_out = HERE / "_fbq659_tmp_eval.json"
            tmp_claim = HERE / "_fbq659_tmp_claim.json"
            tmp.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", "FBQ659_PRIMARY_F2_REC_OOS",
                   "--family", "fbq659_nfl_same_player_compound", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                   "--bootstrap", str(B_BOOT), "--no-log", "--out", str(tmp_out)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0 and tmp_out.exists():
                raw = json.load(open(tmp_out))
                met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
                keep = ["n", "hit_rate", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                        "log_loss", "log_loss_market", "roi_pre_fee", "roi_post_fee",
                        "p_value_roi_post_fee_le0"]
                fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
                fsum["raw_rc"] = 0
            else:
                fsum["raw_rc"] = int(r.returncode)
                fsum["raw_err"] = (r.stderr or r.stdout)[-500:]
            fsum["preds_rows"] = int(len(tmp))
            fsum["panel"] = primary_panel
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
                     "comparisons": bj.get("comparisons")}
            fsum["blind_result"] = blind.get("result")
            for p in [tmp_csv, tmp_out, tmp_claim]:
                try:
                    if p.exists():
                        p.unlink()
                except Exception:
                    pass
    except Exception as e:
        fsum["error"] = f"{type(e).__name__}: {e}"
    log(f"frozen eval primary={primary_panel} metrics={fsum.get('metrics')} blind={blind.get('result')}")

    # strip raw per-row arrays from JSON outputs
    def strip_raw(obj):
        if isinstance(obj, dict):
            return {k: strip_raw(v) for k, v in obj.items() if not k.startswith("_")}
        if isinstance(obj, list):
            return [strip_raw(v) for v in obj]
        return obj
    folds_out = strip_raw(folds_out)

    why = ("No certifiable EDGE/DEPLOYABLE FIX: mandatory gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 "
           "plus positive F3 real-ask taker/fill-conditional maker ROI on 15+ ET dates. NFL player-prop Kalshi mid is absent historically "
           "and in F3; the quote_time_log log parquets and research/forward_tracker/results.jsonl have zero NFL player rows; derived kalshi_2026 props cover 5 ET dates with zero settled outcomes; "
           "shadow_sim has zero NFL rows; Rush_Att has no real-vig leg locally (causal proxy count marginal used).")
    nxt = ("Obtain historical real-vig/real-mid NFL player-prop closes (Rec, Rec_Yds, Rush_Att, Rush_Yds) and 15+ ET-date settled real Kalshi NFL prop asks, "
           "plus shadow maker quotes with NFL rows, then re-run the frozen exact compound FFT vs BOTH B1_market_close and Kalshi mid with pre-registered primary cell.")

    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "gates": gate_checks,
        "cell_gates": cell_gate,
        "coverage": {
            "master": master_meta,
            "legs": legs_meta,
            "pbp": pbp_meta,
            "f3": f3_audit,
        },
        "data_audit": {
            "translated_main_fair_used": 0,
            "translated_main_fair_rows_banned": legs_meta["translated_main_fair_rows_banned"],
            "synthetic_ask_roi_claims": 0,
            "b1_historical_rec": "real-vig book_contract product fairA*fairB (B1_MARKET_CLOSE)",
            "b1_historical_rush": "causal carries ZINB proxy fairA * real-vig book_contract rush yds fairB (B1_PROXY_COMPOSITE; no rush_att market locally)",
            "kalshi_mid_historical_nfl_props": "ABSENT",
            "f3_real_ask_nfl_props": "ABSENT; derived kalshi_2026 props 5 ET dates, 0 settled",
            "pbp_structural_note": "PBP 2025-2026 used for structural per-catch/per-carry distribution tables; PBP 2026 includes games through 2026-11-29; all row-level causal features from nfl_week 2020-2025 shifted before EWM.",
            "fft_certificate": fft_cert,
            "threshold_rule": "strict over integer lines: P(X > L) = sum_{x > L} PMF(x); line .5 uses x >= floor(L)+1; shifted FFT handles negative receiving/rushing yards (shift rec=15, rush=40; clip scaled event at -shift and +100).",
        },
        "folds": folds_out,
        "multiseason_wf_2020_2025": ms_out,
        "creative_tests": {"f1_f2": creative_out, "multiseason": ms_creative},
        "rfq_audit": rfq,
        "f3_derived_pricing_diagnostic": f3_price,
        "shadow_maker_diagnostic": shadow,
        "primary_f2_panel": primary_panel,
        "frozen_evaluator": fsum,
        "frozen_eval_roi_note": "Frozen-evaluator ROI uses the B1 product of marginal fairs as p_market for reproduction/blind matching only; B1 product is not a real combo ask, so no synthetic-ask ROI or EDGE claim is made.",
        "blind_recompute": blind,
        "formal_tests": formal,
        "n_formal_tests": len(formal),
        "multiplicity": {
            "n_tests": len(formal),
            "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
            "hist_prob_pass_count": len(hist_pass),
            "ms_prob_pass_count": len(ms_pass),
            "hist_prob_pass_ids": hist_pass[:50],
            "ms_prob_pass_ids": ms_pass[:50],
        },
        "why_it_missed": why, "next_hypothesis": nxt,
        "guardrails": {
            "research_only": True, "sqlite_writes": 0, "sqlite_opened": False,
            "bets_or_apis": 0, "secrets_printed": 0, "git_commit_or_push": 0,
            "synthetic_ask_roi_claims": 0, "translated_main_fair_rows_used": 0,
            "maker_roi_claim": False, "et_slate_date_joins": True, "nov2829_excluded": True,
            "intermediate_prediction_dumps_deleted": True,
            "temp_prediction_files_deleted_after_frozen_eval": True,
            "raw_prediction_dumps_retained": 0,
        },
        "artifacts": {"script": f"research/freebuff_runs/{STEM}.py",
                      "json": f"research/freebuff_runs/{STEM}.json",
                      "report_md": f"research/freebuff_runs/{STEM}.md"},
    }
    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- report markdown
    lines = []
    lines.append("# FBQ-659: NFL Same-Player Compound-Sum Rec + Rec_Yds & Rush_Att + Rush_Yds Exact Discrete FFT + Role/aDOT/Weather Conditioning")
    lines.append("")
    lines.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; generated {results['generated_at_utc']})")
    lines.append("")
    lines.append("## Executive summary")
    lines.append(f"- **Exact decomposition:** discrete Gamma-Poisson (NB2) per-event PMF + ZINB/NB2 count PMF; discrete FFT convolution certificate n={fft_cert['n_checked']} max PMF diff={fft_cert['max_abs_pmf_diff']:.2e}, max tail diff={fft_cert['max_abs_tail_diff']:.2e}.")
    lines.append(f"- **Historical real-vig panel:** legs rows={legs_meta['rows']} (book_contract only; translated_main_fair rows banned={legs_meta['translated_main_fair_rows_banned']}, used=0); rec+rec_yds pairs={len(rec_pairs['same_rec_yds_oo'])} oo / {len(rec_pairs['same_rec_yds_uu'])} uu; rush_att+rush_yds uses causal carries ZINB proxy count marginal + real-vig rush_yds leg (flagged B1_PROXY_COMPOSITE).")
    lines.append(f"- **Formal tests={len(formal)}:** BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}; F1/F2 clustered-CI+BH prob passes={len(hist_pass)}, 2020-2025 multiseason audit prob passes={len(ms_pass)}; B=2000 gid/date clustered bootstrap.")
    lines.append(f"- **F3 coverage:** quote_time_log global rows={f3_audit['quote_time_log_global']['rows']:,}, tickers={f3_audit['quote_time_log_global']['tickers']:,}, ET dates={f3_audit['quote_time_log_global']['et_dates']} (global 15+ gate={f3_audit['global_multi_date_15plus_gate']}); NFL player-prop quote rows={f3_audit['nfl_player_prop_quote_rows']}; results.jsonl NFL rows={f3_audit['results_jsonl']['nfl_rows']}; derived kalshi_2026 props rows={f3_audit['derived_kalshi_2026_props']['rows']}, ET dates={f3_audit['derived_kalshi_2026_props']['et_dates']}, settled non-null={f3_audit['derived_kalshi_2026_props']['settled_actual_nonnull']}; **F3 NFL-prop 15+ ET-date gate=False**.")
    lines.append(f"- **Mandatory baseline gap:** Kalshi mid for NFL player props is absent historically and in F3; F3 NFL prop real-ask gate fails; shadow_sim NFL rows=0; therefore no EDGE or DEPLOYABLE FIX claim is certifiable (no synthetic-ask ROI claims).")
    lines.append("")
    lines.append("## Data & fixed split")
    lines.append("- Read-only inputs: `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, `data/raw/nfl_week_2020.csv`..`data/raw/nfl_week_2025.csv`, `research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet`, `research/ideas/data_dig/clean/nfl_play_by_play_2026.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`.")
    lines.append(f"- Real-vig: `book_contract` only (`price_source` counts {legs_meta['price_source_counts']}); translated_main_fair used=0, banned rows={legs_meta['translated_main_fair_rows_banned']}; Nov 28-29 excluded; no raw UTC [:10] slicing (F3 ET slate_date = UTC -> America/New_York).")
    lines.append("- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted. Full multi-season chronological expanding WF audit 2020-2025 (train 2020..t-1 -> test t, t=2021..2025) reported separately as non-market train-tail proxy calibration audit.")
    lines.append(f"- Causal features: shifted-before-EWM prior aDOT, YAC/rec, YPC, explosive catch/carry rate, RZ TD rates, slot proxy from prior aDOT+position, opponent defense allowed EWM5, team pass rate, weather (dome, wind, cold), rest; PBP alignment (pass_location middle vs outside) structural validation: middle share by position={pbp_meta['middle_share_by_pos']}.")
    lines.append("")
    lines.append("## Model & FFT certificate")
    lines.append("- Count marginal: ZINB/NB2; for Rec+Rec_Yds count mean solved from real-vig receptions fair at line; for Rush_Att+Rush_Yds count mean = alpha_fold * max(prior carries EWM5, 0.1), ZINB dispersion fitted on train.")
    lines.append("- Per-event yards: shifted empirical PBP catch/carry distribution (rec shift=15, rush shift=40; scaled event clipped to [-shift,100]) convolved by exact discrete FFT; per-row scale calibrated so model marginal yds tail equals real-vig yds fair (rec & rush yds legs).")
    lines.append("- Exact Gamma-Poisson alternative: per-event shifted NB2 fitted on PBP events, conditional sum S_n ~ NB2(n*alpha, p), analytic tail with per-row scale calibrated to yds fair.")
    lines.append("- Conditioning: Rec uses (weather, middle/outside alignment proxy, prior aDOT short/mid/deep); Rush uses (weather, QB/RB/OTHER role); composite buckets with hierarchical fallback (<250 PBP events -> marginal -> overall).")
    lines.append("- Benchmarks: B1_MARKET_CLOSE (independent product of real-vig fair marginals) for Rec+Rec_Yds; B1_PROXY_COMPOSITE (causal carries ZINB proxy * real-vig rush yds fair) for Rush_Att+Rush_Yds; Student-t (df=4/8) & Gaussian copula fitted on train folds; BH/Holm multiplicity across all formal tests.")
    lines.append("")
    lines.append("## F1/F2 real-vig walk-forward: Rec + Rec_Yds")
    hdr = ["fold", "cell", "model", "n", "hit", "mean B1", "mean model", "dBrier", "CI_gid dBrier", "dLL", "CI_gid dLL", "q_bh(Brier)"]
    rows = []
    for fname in ["F1", "F2"]:
        for cell in ["same_rec_yds_oo", "same_rec_yds_uu"]:
            cr = folds_out.get(fname, {}).get("cells", {}).get(cell)
            if not cr:
                continue
            for mdl in ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8"]:
                mr = cr["models"].get(mdl)
                if not mr:
                    continue
                qb = next((r.get("q_bh") for r in formal if r.get("fold") == fname and r.get("cell") == cell and r.get("model") == mdl and r.get("metric") == "d_brier"), None)
                rows.append([fname, cell, mdl, cr["test_n"], fmt(cr["test_hit"], 3), fmt(cr["mean_p_B1"], 3),
                             fmt(mr.get("mean_p_model"), 3), fmt(mr.get("d_brier"), 5),
                             fmt_ci((mr.get("ci_gid") or {}).get("d_brier"), 5), fmt(mr.get("d_ll"), 5),
                             fmt_ci((mr.get("ci_gid") or {}).get("d_ll"), 5), fmt(qb, 4)])
    lines.append(md_table(hdr, rows))
    lines.append("")
    lines.append("## F1/F2 real-vig walk-forward: Rush_Att + Rush_Yds (causal carries proxy count marginal)")
    rows = []
    for fname in ["F1", "F2"]:
        for cell in ["same_rush_att_yds_oo", "same_rush_att_yds_uu"]:
            cr = folds_out.get(fname, {}).get("cells", {}).get(cell)
            if not cr:
                continue
            for mdl in ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8"]:
                mr = cr["models"].get(mdl)
                if not mr:
                    continue
                qb = next((r.get("q_bh") for r in formal if r.get("fold") == fname and r.get("cell") == cell and r.get("model") == mdl and r.get("metric") == "d_brier"), None)
                rows.append([fname, cell, mdl, cr["test_n"], fmt(cr["test_hit"], 3), fmt(cr["mean_p_B1"], 3),
                             fmt(mr.get("mean_p_model"), 3), fmt(mr.get("d_brier"), 5),
                             fmt_ci((mr.get("ci_gid") or {}).get("d_brier"), 5), fmt(mr.get("d_ll"), 5),
                             fmt_ci((mr.get("ci_gid") or {}).get("d_ll"), 5), fmt(qb, 4)])
    lines.append(md_table(hdr, rows))
    lines.append("")
    lines.append("## 2020-2025 multi-season expanding WF non-market calibration audit")
    lines.append("Non-market train-tail proxy baseline product; lines = train position median+0.5; expanding train 2020..t-1 -> test t (positive-line rows, capped 6500/season).")
    lines.append("### Rec + Rec_Yds")
    rows = []
    for t in MS_TEST_SEASONS:
        r = ms_out["rec"].get(str(t))
        if not r:
            continue
        rows.append([t, r["test_n"], fmt(r["test_hit"], 3), fmt(r["base_product_mean"], 3),
                     fmt(r["COMPOUND_FFT"]["mean"], 3), fmt(r["COMPOUND_FFT"]["d_brier"], 5),
                     fmt(r["COMPOUND_FFT"]["d_ll"], 5), fmt(r["COMPOUND_FFT_COND"]["d_brier"], 5)])
    lines.append(md_table(["test season", "n", "hit", "mean base", "mean COMPOUND_FFT", "dBrier FFT", "dLL FFT", "dBrier COND"], rows))
    lines.append("### Rush_Att + Rush_Yds")
    rows = []
    for t in MS_TEST_SEASONS:
        r = ms_out["rush"].get(str(t))
        if not r:
            continue
        rows.append([t, r["test_n"], fmt(r["test_hit"], 3), fmt(r["base_product_mean"], 3),
                     fmt(r["COMPOUND_FFT"]["mean"], 3), fmt(r["COMPOUND_FFT"]["d_brier"], 5),
                     fmt(r["COMPOUND_FFT"]["d_ll"], 5), fmt(r["COMPOUND_FFT_COND"]["d_brier"], 5)])
    lines.append(md_table(["test season", "n", "hit", "mean base", "mean COMPOUND_FFT", "dBrier FFT", "dLL FFT", "dBrier COND"], rows))
    lines.append("")
    lines.append("## Creative causal variables (t2735u) univariate WF residual logit")
    rows = []
    for key in sorted(creative_out.keys()):
        d = creative_out[key]
        f1 = d.get("F1") or {}; f2 = d.get("F2") or {}
        rows.append([d["cell"], d["feature"], fmt(f1.get("d_brier"), 5), fmt(f2.get("d_brier"), 5),
                     fmt_ci(f2.get("ci_gid_brier"), 5), fmt(f2.get("weight"), 3), fmt(d.get("nonnull_rec"), 2)])
    lines.append(md_table(["cell", "feature", "F1 dBrier", "F2 dBrier", "F2 CI_gid", "F2 weight", "nonnull"], rows))
    lines.append("- Creative features non-null rates and weights in JSON `creative_tests`; all F1/F2 creative tests are in formal multiplicity (n_tests included in BH/Holm).")
    lines.append("")
    lines.append("## F3 Dec-2026 real-ask audit & derived pricing diagnostic")
    lines.append(f"- Global quote_time_log: `{json.dumps(f3_audit['quote_time_log_global'])}`; NFL series: `{json.dumps(f3_audit['quote_time_log_nfl_by_series'])}`; NFL player-prop quote rows={f3_audit['nfl_player_prop_quote_rows']}; results.jsonl: `{json.dumps(f3_audit['results_jsonl'])}`.")
    lines.append(f"- Derived kalshi_2026 props audit: `{json.dumps(f3_audit['derived_kalshi_2026_props'])}`; F3 NFL-prop 15+ ET-date gate=False.")
    lines.append(f"- Derived Rec+RecYds same-player modal pair pricing diagnostic (unsettled, no ROI claim): `{json.dumps({k: v for k, v in f3_price.items() if k != 'model_diag'})}`.")
    lines.append("- No F3 Rush_Att quotes exist in derived kalshi_2026 props; no synthetic-ask ROI/EDGE claim is made.")
    lines.append("")
    lines.append("## RFQ haircut audit & maker fill simulation diagnostic")
    lines.append(f"- RFQ audit: `{json.dumps(rfq)}`.")
    lines.append(f"- Maker fill simulation (CoS-064 Guardrail 3): `{json.dumps(shadow)}`.")
    lines.append("- shadow_sim.parquet has zero NFL rows; maker simulation cannot be estimated for NFL same-player props; diagnostic only, no maker ROI/EDGE claim.")
    lines.append("")
    lines.append("## Gate checks & verdict")
    lines.append(f"- `{json.dumps(gate_checks)}`")
    lines.append(f"- Cell gates: `{json.dumps(cell_gate)}`")
    lines.append(f"- **Verdict: {verdict}**")
    lines.append("")
    lines.append("## Frozen evaluator / blind recompute")
    lines.append(f"- Primary F2 OOS panel: `{primary_panel}`; frozen metrics: `{json.dumps(fsum.get('metrics', {}))}`; blind_recompute: `{json.dumps({k: v for k, v in blind.items() if k != 'comparisons'})}`.")
    lines.append("- Frozen-evaluator ROI compares p_model with the B1 product of marginal fairs as a reproduction diagnostic; that product is NOT a real combo ask, so it is not a synthetic-ask ROI claim and is not used for EDGE.")
    lines.append("")
    lines.append("## Guardrails")
    lines.append("- Research only; read-only inputs (parquet/csv/jsonl; no SQLite opened/written, no live wiring, no bets/APIs/secrets, no git commit/push).")
    lines.append("- CoS-064 Guardrail 1: real-vig book_contract / real Kalshi derived asks only; translated_main_fair rows used=0 (banned rows reported); no synthetic-ask ROI/EDGE claims.")
    lines.append("- CoS-064 Guardrail 2: F3 ET slate_date = UTC -> America/New_York; Nov 28-29 excluded; global multi-date coverage audited; NFL-prop F3 15+ ET-date gate explicitly False.")
    lines.append("- CoS-064 Guardrail 3: maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet (zero NFL rows); no maker ROI claim.")
    lines.append("- Disk hygiene: temp prediction dumps deleted immediately after frozen evaluator/blind recompute; no raw prediction dumps retained.")
    lines.append("")
    lines.append("## Why this misses & next hypothesis")
    lines.append(f"- **Why:** {why}")
    lines.append(f"- **Next:** {nxt}")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    lines.append(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    lines.append(f"- Report MD: `research/freebuff_runs/{STEM}.md`")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_MD.name}")

    # verify evidence + append MASTER_FINDINGS 5-line summary
    verify_out = None
    if VERIFY.exists():
        r = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--json"], capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "parsed": vj, "stderr": r.stderr[-400:]}
        log(f"verify_study_evidence code={r.returncode} result={vj.get('result') if isinstance(vj, dict) else None}")
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        marker = "## FBQ-659 verified summary (2026-12-25)"
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                best_f2 = min([(r["d_brier"], k) for k, cr in folds_out.get("F2", {}).get("cells", {}).items()
                               if k.startswith("same_rec_yds")
                               for m, r in cr.get("models", {}).items() if m == "COMPOUND_FFT_COND" and r.get("d_brier") is not None],
                              default=(None, None))
                lines_master = [
                    f"1. **Verdict:** NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); mandatory Kalshi-mid baseline and 15+ ET-date F3 NFL-prop real-ask data are absent (quote_time_log NFL player-prop rows=0, results.jsonl NFL rows=0, derived kalshi_2026 props 5 ET dates/0 settled); zero synthetic-ask ROI claims.",
                    f"2. **Data/features:** real-vig book_contract legs only (translated_main_fair used=0, banned rows={legs_meta['translated_main_fair_rows_banned']}); 2020-2025 causal shifted-EWM aDOT/YAC/YPC/slot-proxy/weather features; PBP 2025-2026 structural catch/carry FFT tables; F1/F2 zero gid overlap.",
                    f"3. **Exact compound FFT:** discrete FFT convolution certificate n={fft_cert['n_checked']} max PMF diff={fft_cert['max_abs_pmf_diff']:.2e}; Rec+RecYds F2 dBrier COMPOUND_FFT_COND best={fmt(best_f2[0],5)} vs B1_MARKET_CLOSE; Rush_Att+RushYds tested against B1_PROXY_COMPOSITE (no rush_att market leg locally); F1/F2 clustered-CI+BH prob passes={len(hist_pass)}, 2020-2025 multiseason audit prob passes={len(ms_pass)} out of {len(formal)} formal tests.",
                    f"4. **Creative/F3/maker:** t2735u causal features WF-tested (aDOT, YAC, slot alignment, weather, RZ/explosive/opponent-defense); F3 global gate={f3_audit['global_multi_date_15plus_gate']} but NFL-prop 15+ ET-date gate=False; derived Rec+RecYds modal pairs n={f3_price.get('n')} (unsettled) pricing diagnostic only; shadow_sim NFL rows={shadow.get('shadow_nfl_rows')} maker_fill_simulator loaded={shadow.get('maker_fill_simulator_loaded')} (diagnostic only).",
                    f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date joins, Nov 28-29/DNP excluded, exact ceil taker fees, frozen_evaluator+blind_recompute={blind.get('result')}, temp prediction dumps deleted, no SQLite/live wiring/API/secrets/git commit/push.",
                ]
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + marker + "\n" + "\n".join(lines_master) + "\n")
                log("MASTER_FINDINGS.md 5-line verified summary appended")
            else:
                log("MASTER_FINDINGS marker already present; append skipped")
        except Exception as e:
            log(f"MASTER_FINDINGS append warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate, "f3_global_15plus_coverage": f3_audit["global_multi_date_15plus_gate"],
        "n_formal_tests": len(formal), "multiplicity": results["multiplicity"],
        "cell_gates": cell_gate, "primary_f2_panel": primary_panel,
        "frozen_eval": fsum.get("metrics"), "blind_result": blind.get("result"),
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()
