#!/usr/bin/env python3
"""FBQ-605: Monotonic Rational-Quadratic Spline CDF Network Enforcing Strict
Cross-Rung Arbitrage-Free Probabilities Across Full Kalshi Ladders.

Research only. Zero live wiring, no bets/APIs/secrets, no git commit/push.
Read-only derived parquet/JSONL/DuckDB scans. Writes only under
research/freebuff_runs/ (script, metrics JSON, report MD, 5-line MASTER append).
Raw prediction dumps are never retained; frozen_evaluator temp CSV is deleted.

Method
------
For every ladder (game total/spread or player prop ladder) we extract pre-tip
lines l_k and market probabilities q_k (real-vig B1_market_close fair for
historical F1/F2; real Kalshi YES mid for Dec-2026 F3).  A robust per-ladder
IRLS fit of logit(q_k) = a + b*l_k gives the market-implied location/scale
anchor u_k = a + b*l_k (q_anchor = sigmoid(u_k)).

The neural CDF model maps the anchor through a monotone rational-quadratic
spline (RQS, Durkan et al.) on [0,1] with per-ladder parameters produced by a
small MLP from pre-tip causal ladder/context features:
    u_adj = (u - loc(x)) / exp(logscale(x))
    p_k   = RQS_{theta(x)}( sigmoid(u_adj) )
All rungs of a ladder share the same spline parameters and RQS is strictly
increasing, so model probabilities are strictly monotone in line: zero quantile
crossings by construction.  Models: ANCHOR (smoothed market), GLOBAL_RQS
(global monotone recalibration), LOCSCALE_FEAT (location/scale residual only),
RQS_CDF_FEAT, RQS_CDF_CREATIVE (adds t2735u creative PBP/ladder interactions).

Guardrails (CoS-064):
 1. Zero translated_main_fair rows used in any score/ROI/EDGE claim.  F1/F2 use
    real-vig consensus_main (NBA, fair!=ask), book_contract (NFL/NHL),
    book_game_contract (NCAAB); F3 uses real Kalshi YES/NO quotes (spread<=0.05)
    and exact ceil taker fees.
 2. ET slate_date from UTC via America/New_York; Nov 28-29 excluded; full F3
    coverage audit on quote_time_log + results.jsonl (>=15 ET dates, >=23k legs).
 3. Maker diagnostics use maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
    (strict min ask <= L at bid and bid+1c); shadow dates=10<15 => diagnostic only.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import duckdb
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy.special import expit, logit
from scipy.stats import norm

torch.set_num_threads(4)

T0 = time.time()
STUDY = "FBQ-605"
STEM = "fbq605_ml_monotonic_spline_neural_cdf_ladder_consistency"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq605_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
LEGS = HERE / "fs_parlay_legs.parquet"
CLEAN_NFL = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NHL_CONTRACT = HERE / "fs_nhl_contracts_features.parquet"
NCAAB_FEAT = HERE / "fs_ncaab_features.parquet"
FS_NFL_D = HERE / "fs_nfl_dataset.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
FB550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"

SEED = 6052026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
EDGE_MIN = 0.01
OUTLIER_TAU = 0.20
NOV_EXCL_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
K_BINS = 6
SMOKE = "--smoke" in sys.argv

# ---------------------------------------------------------------------------
# Reuse verified FBQ-550 primitives (bootstrap, fees, multiplicity, sanitize).
# ---------------------------------------------------------------------------
_spec = importlib.util.spec_from_file_location("fb550", str(FB550_PATH))
FB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FB)
FB.STUDY = STUDY

sigmoid = FB.sigmoid
taker_fee = FB.taker_fee
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
sanitize = FB.sanitize
fmt = FB.fmt
fmt_ci = FB.fmt_ci
pct = FB.pct
pct_ci = FB.pct_ci
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi

TESTS: list[dict] = []
_SEED_CTR = [0]
WORK.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# Sport / market / fold configuration
# ---------------------------------------------------------------------------
PRICE_SOURCE = {
    "NBA": "consensus_main",
    "NHL": "book_contract",
    "NFL": "book_contract",
    "NCAAB": "book_game_contract",
}
HIST_MARKETS = {
    "NBA": ["pts", "reb", "ast", "tpm"],
    "NHL": ["player_points", "player_shots_on_goal"],
    "NFL": ["player_reception_yds", "player_receptions", "player_rush_yds"],
    "NCAAB": ["moneyline", "spread", "total"],
}
F3_SERIES_MAP = {
    "KXNBAPTS": ("NBA", "pts"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "player_points"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
    "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"),
}
F3_MARKETS = {
    "NBA": ["pts", "reb", "ast", "tpm"],
    "NHL": ["player_points"],
    "NCAAB": ["total", "spread", "moneyline"],
    "NFL": [],
}
FOLDS = {
    "NBA": [{"name": "F1", "train": ["2023-24"], "test": "2024-25"},
            {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"}],
    "NHL": [{"name": "F1", "train": ["2023-24"], "test": "2024-25"},
            {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"}],
    "NFL": [{"name": "F1", "train": ["2023-24"], "test": "2024-25"},
            {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"}],
    "NCAAB": [{"name": "F2", "train": ["2024-25"], "test": "2025-26"}],
}
MODELS = ["ANCHOR", "GLOBAL_RQS", "LOCSCALE_FEAT", "RQS_CDF_FEAT", "RQS_CDF_CREATIVE"]

F_FEATS = [
    "f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20",
    "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_tz",
    "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
    "f_n_prior", "f_alt_line", "f_prior_miss", "f_line_vs_modal", "f_ewm5_stat",
    "f_ewm5_usage", "f_target_share", "f_wopr", "f_route", "f_snap", "f_spread",
    "f_total", "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp", "f_is_qb",
    "f_is_rb", "f_is_wr", "f_is_te", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts",
    "f_rate_prior", "f_rate_prior3", "f_toi_trend", "f_backup", "f_close_ml",
    "f_close_tot", "f_team_gf10", "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10",
    "f_p_model", "f_p_market", "f_early", "f_min_games", "f_tempo", "f_pred_tempo",
    "f_neutral", "f_is_conf", "f_home_games", "f_away_games", "f_home_cont", "f_away_cont",
]

NFL_EXTRA = [
    "team_spread", "total_line", "team_implied_total", "abs_spread", "dome", "wind_mph",
    "short_week", "player_rest_days", "snap_pct_ewm5", "targets_ewm5", "carries_ewm5",
    "receptions_ewm5", "receiving_yards_ewm10", "rushing_yards_ewm10", "target_share_ewm5",
    "air_yards_share_ewm5", "wopr_ewm5", "route_proxy_ewm5", "adot_ewm5",
    "rec_epa_per_target_ewm5", "rz_target_share_ewm5", "rz_carry_share_ewm5",
    "inside5_target_share_ewm5", "inside5_carry_share_ewm5", "team_pass_rate_pbp_ewm5",
    "opp_def_epa_per_play_ewm5", "opp_def_pass_epa_per_play_ewm5",
    "phys_nfl_phys_trench_pass_mismatch", "phys_nfl_phys_wr_size_vs_opp_cb",
    "phys_nfl_phys_rb_power_x_light_box", "ta_nfl_team_proe_prior6",
    "ta_nfl_p_rz_touch_share", "ta_nfl_p_tgt_share_neutral", "tb_nfl_p_adot_prior",
    "tb_nfl_p_deep_tgt_share", "tb_nfl_p_yac_per_rec_prior", "tb_nfl_opp_adot_allowed",
    "tb_nfl_opp_yac_allowed", "th_nfl_blowout_prob_proxy", "th_nfl_team_pace_prior6",
    "th_nfl_opp_pace_prior6", "th_nfl_vac_tgt_prevg", "th_nfl_vac_car_prevg",
    "th_nfl_rec_dud50_12", "th_nfl_rush_yds_dud50_12", "th_nfl_td_zero_rate12",
    "th_nfl_low_snap_tail_rate10", "th_nfl_snap_mean10", "th_nfl_role_promo_spike_risk",
    "kalshi_vac_tgt_prevg",
]
NHL_EXTRA = [
    "pos_D", "home", "rest", "b2b", "three_in_four", "tz_shift", "east_shift",
    "travel_km", "trip_idx", "homecoming", "backup", "goalie_b2b", "g_workload",
    "pdo10", "sh10", "shot_minus_goal", "close_p_ml", "close_tot", "n_prior",
    "team_rest_roll", "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_team_gf10", "opp_team_ga10", "player_rest", "toi_prior", "pp_toi_prior",
    "pp_share_prior", "shifts_prior", "ppg_prior", "toi_prior3", "pp_toi_prior3",
    "pp_share_prior3", "toi_trend", "pp_share_trend", "goal_rate60_prior",
    "goal_rate60_prior3", "assist_rate60_prior", "point_rate60_prior",
    "point_rate60_prior3", "sog_rate60_prior", "sog_rate60_prior3", "has_pp_history",
    "pp_unit_share_prior", "opp_rest", "opp_b2b",
]
NCAAB_EXTRA = [
    "neutral", "predicted_tempo", "min_games", "home_prior_games", "away_prior_games",
    "home_continuity", "away_continuity", "is_conf", "is_nonconf",
]

CTX_BASE = {
    "NFL": [
        "f_alt_line", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share",
        "f_wopr", "f_route", "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread",
        "f_rest", "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te",
    ] + ["nf_" + c for c in NFL_EXTRA],
    "NHL": [
        "f_b2b", "f_opp_b2b", "f_alt_line", "f_rest", "f_toi", "f_pp_toi", "f_pp_share",
        "f_shifts", "f_rate_prior", "f_rate_prior3", "f_toi_trend", "f_backup",
        "f_close_ml", "f_close_tot", "f_team_gf10", "f_team_ga10", "f_opp_team_gf10",
        "f_opp_team_ga10",
    ] + ["nc_" + c for c in NHL_EXTRA],
    "NBA": [
        "f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20",
        "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_tz",
        "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
        "f_n_prior", "f_alt_line",
    ],
    "NCAAB": [
        "f_early", "f_min_games", "f_pred_tempo", "f_neutral", "f_is_conf", "f_home_games",
        "f_away_games", "f_home_cont", "f_away_cont", "f_p_model", "f_p_market",
    ] + ["ng_" + c for c in NCAAB_EXTRA],
}

UNIV_FEATS = [
    "line_mean", "line_abs_mean", "log_n_rungs", "line_span", "ladder_q_mean",
    "ladder_q_std", "ladder_q_range", "ladder_q_median", "resid_mean", "resid_std",
    "resid_absmean", "resid_absmax", "nonmono_frac", "nonmono_cnt", "halfspread_mean",
    "anc_abs_b", "anc_log_abs_scale", "anc_b_sign", "anchor_fit_rmse", "tail_asym",
    "ladder_q_skew", "line_gap_mean", "line_span_rel",
]

CREATIVE_FEATS = {
    "NFL": [
        "cr_ewm5_x_line", "cr_target_x_line", "cr_wopr_x_line", "cr_snap_x_line",
        "cr_spread_x_line", "cr_rest_x_target", "cr_vac_tgt_x_line", "cr_rz_tgt_x_line",
        "cr_adot_x_line", "cr_passrate_x_line", "cr_wind_x_line", "cr_blowout_x_line",
    ],
    "NHL": [
        "cr_pp_x_line", "cr_toi_x_line", "cr_rate_x_line", "cr_rate3_x_line",
        "cr_b2b_x_line", "cr_rest_x_toi", "cr_gf_x_line", "cr_sog_rate_x_line",
        "cr_pptoi_x_line", "cr_shifts_x_line", "cr_close_tot_x_line", "cr_travel_x_line",
    ],
    "NBA": [
        "cr_z_x_line", "cr_mean_x_line", "cr_sd_x_line", "cr_pctmin_x_line",
        "cr_b2b_x_rest", "cr_blowout_x_line", "cr_pace_x_line", "cr_dvp_x_line",
        "cr_priorover_x_line", "cr_minmean_x_line", "cr_alt_x_line", "cr_f3_x_line",
    ],
    "NCAAB": [
        "cr_tempo_x_line", "cr_modelprob_x_line", "cr_modeldis_x_line",
        "cr_neutral_x_line", "cr_conf_x_line", "cr_rest_x_modelprob",
        "cr_mingames_x_line", "cr_cont_x_line", "cr_ptempo_x_line", "cr_nonconf_x_line",
    ],
}
CREATIVE_UNIV = [
    "cru_resid_x_lognrungs", "cru_nonmono_x_span", "cru_tail_x_qrange",
    "cru_scale_x_qstd", "cru_halfspread_x_nrungs", "cru_qmean_x_scale",
    "cru_anchorerr_x_span",
]


# ---------------------------------------------------------------------------
# Results map / F3 coverage audit
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            v = str(r.get("result", "")).lower()
            if v in ("yes", "no"):
                res[str(r["ticker"])] = v
                counts[v] += 1
            elif v == "scalar":
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    return res, counts


def audit_f3_coverage(res_map):
    con = duckdb.connect()
    con.execute("set threads=4")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    q = f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
          timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT count(DISTINCT ticker||'|'||side) AS legs,
             count(DISTINCT ticker) AS tickers,
             count(DISTINCT gid) AS games,
             count(DISTINCT sd) AS et_dates,
             min(sd) AS dmin, max(sd) AS dmax
      FROM b
      WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29')
    """
    tot = con.execute(q).fetchdf().iloc[0].to_dict()
    q2 = f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
          timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT sport, count(DISTINCT ticker||'|'||side) AS legs,
             count(DISTINCT gid) AS games, count(DISTINCT sd) AS dates
      FROM b
      WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29')
      GROUP BY 1 ORDER BY 1
    """
    by_sport = con.execute(q2).fetchdf()
    con.close()
    tot = {k: (str(v) if k in ("dmin", "dmax") else int(v)) for k, v in tot.items()}
    tot["by_sport"] = by_sport.to_dict(orient="records")
    tot["coverage_gate"] = bool(tot.get("et_dates", 0) >= 15 and tot.get("legs", 0) >= 23000)
    return tot


# ---------------------------------------------------------------------------
# Historical panels
# ---------------------------------------------------------------------------
def _clean_hist_base(df, sport, audit):
    df = df.copy()
    for c in ["line", "ask", "fair", "hit"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    audit["raw_rows"] = int(len(df))
    df["date"] = df["date"].astype(str).str[:10]
    df = df[~df["date"].str[5:10].isin(list(NOV_EXCL_MMDD))].copy()
    audit["after_nov_excl"] = int(len(df))
    df = df[df["fair"].between(1e-4, 1 - 1e-4) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["line"].notna() & df["hit"].isin([0, 1])].copy()
    audit["fair_eq_ask_rows_removed"] = int((df["fair"] - df["ask"]).abs().le(1e-9).sum())
    df = df[(df["fair"] - df["ask"]).abs() > 1e-9].copy()
    audit["featured_rows"] = int(len(df))
    df["gid"] = df["gid"].astype(str)
    df["season"] = df["season"].astype(str)
    df["market"] = df["market"].astype(str)
    df["entity_l"] = df["entity"].astype(str).str.lower()
    if sport == "NCAAB":
        df["ladder_id"] = df["gid"] + "|" + df["market"]
        df["gid_join"] = df["gid"]
    else:
        df["ladder_id"] = df["gid"] + "|" + df["market"] + "|" + df["entity_l"]
    df["p_mkt"] = np.clip(df["fair"].to_numpy(float), 1e-4, 1 - 1e-4)
    df["y"] = df["hit"].astype(float)
    df["halfspread"] = np.clip((df["ask"] - df["fair"]).to_numpy(float), -0.5, 0.5)
    df["sport"] = sport
    return df


def load_hist_panel(sport):
    log(f"loading {sport} historical real-vig panel ...")
    audit = {"sport": sport, "price_source": PRICE_SOURCE[sport]}
    con = duckdb.connect()
    con.execute("set threads=4")
    cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line",
            "ask", "fair", "hit", "price_source"] + F_FEATS
    col_sql = ", ".join(['"%s"' % c for c in cols])
    mkts = HIST_MARKETS[sport]
    mkt_sql = ", ".join("'%s'" % m for m in mkts)
    q = f"""
      SELECT {col_sql}
      FROM read_parquet('{LEGS}')
      WHERE sport = '{sport}' AND price_source = '{PRICE_SOURCE[sport]}'
        AND side = 'YES' AND market IN ({mkt_sql})
    """
    raw = con.execute(q).fetchdf()
    # audit banned translated rows available
    if sport == "NBA":
        audit["translated_main_fair_rows_available"] = int(con.execute(
            f"SELECT count(*) FROM read_parquet('{LEGS}') WHERE sport='NBA' AND price_source='translated_main_fair' AND side='YES'"
        ).fetchone()[0])
    con.close()
    audit["translated_main_fair_rows_used"] = 0
    df = _clean_hist_base(raw, sport, audit)

    # merge extra causal pre-tip features
    if sport == "NFL":
        c = pd.read_parquet(CLEAN_NFL, columns=["gid", "player", "market", "line", "nfl_season"] + NFL_EXTRA)
        c = c[c["nfl_season"].isin([2023, 2024, 2025])].copy()
        c["gid"] = c["gid"].astype(str)
        c["entity_l"] = c["player"].astype(str).str.lower()
        c["line"] = pd.to_numeric(c["line"], errors="coerce")
        c = c.drop_duplicates(["gid", "entity_l", "market", "line"])
        c = c.rename(columns={x: "nf_" + x for x in NFL_EXTRA})
        df = df.merge(c[["gid", "entity_l", "market", "line"] + ["nf_" + x for x in NFL_EXTRA]],
                      on=["gid", "entity_l", "market", "line"], how="left")
        audit["extra_merge_match_rate"] = float(df["nf_team_spread"].notna().mean())
    elif sport == "NHL":
        c = pd.read_parquet(NHL_CONTRACT, columns=["gid", "player", "market", "line", "season"] + NHL_EXTRA)
        c = c[c["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
        c["gid"] = c["gid"].astype(str)
        c["entity_l"] = c["player"].astype(str).str.lower()
        c["line"] = pd.to_numeric(c["line"], errors="coerce")
        c = c.drop_duplicates(["gid", "entity_l", "market", "line"])
        c = c.rename(columns={x: "nc_" + x for x in NHL_EXTRA})
        df = df.merge(c[["gid", "entity_l", "market", "line"] + ["nc_" + x for x in NHL_EXTRA]],
                      on=["gid", "entity_l", "market", "line"], how="left")
        audit["extra_merge_match_rate"] = float(df["nc_toi_prior"].notna().mean())
    elif sport == "NCAAB":
        c = pd.read_parquet(NCAAB_FEAT, columns=["game_id", "season"] + NCAAB_EXTRA)
        c = c[c["season"] == 2026].copy() if False else c.copy()
        c["game_id"] = c["game_id"].astype(str)
        c = c.drop_duplicates("game_id")
        c = c.rename(columns={x: "ng_" + x for x in NCAAB_EXTRA})
        df = df.merge(c[["game_id"] + ["ng_" + x for x in NCAAB_EXTRA]],
                      left_on="gid", right_on="game_id", how="left")
        audit["extra_merge_match_rate"] = float(df["ng_predicted_tempo"].notna().mean())
    # ensure context columns exist
    for c in CTX_BASE[sport]:
        if c not in df.columns:
            df[c] = np.nan
    df = add_ladder_features(df, sport, source="hist")
    df = add_creative(df, sport)
    audit["by_season"] = {str(k): int(v) for k, v in df.groupby("season").size().items()}
    audit["by_market"] = {str(k): int(v) for k, v in df.groupby("market").size().items()}
    audit["gid_unique"] = int(df["gid"].nunique())
    audit["ladders"] = int(df["ladder_id"].nunique())
    audit["multi_rung_ladders"] = int((df.groupby("ladder_id").size() >= 2).sum())
    audit["nonmono_rung_rate"] = float(df["rung_nonmono"].mean())
    audit["outlier_rung_rate"] = float(df["outlier_rung"].mean())
    audit["ladder_summary"] = _ladder_audit(df)
    log(f"  {sport} hist rows={len(df):,} ladders={audit['ladders']:,} "
        f"multi={audit['multi_rung_ladders']:,} extra_match={audit.get('extra_merge_match_rate','-')}")
    return df, audit


def _ladder_audit(df):
    sz = df.groupby("ladder_id").size()
    return {
        "ladders": int(len(sz)),
        "mean_rungs": float(sz.mean()) if len(sz) else 0.0,
        "median_rungs": float(sz.median()) if len(sz) else 0.0,
        "max_rungs": int(sz.max()) if len(sz) else 0,
        "ladders_ge2": int((sz >= 2).sum()),
        "rungs": int(len(df)),
        "q_market_monotonic_violation_rung_rate": float(df["rung_nonmono"].mean()) if len(df) else 0.0,
        "outlier_rung_rate": float(df["outlier_rung"].mean()) if len(df) else 0.0,
    }


# ---------------------------------------------------------------------------
# Anchor fit + ladder features + creative features
# ---------------------------------------------------------------------------
def add_ladder_features(df, sport, source="hist"):
    df = df.copy().reset_index(drop=True)
    N = len(df)
    if N == 0:
        for c in UNIV_FEATS + ["u_anchor", "anchor_resid", "p_anchor", "rung_nonmono", "outlier_rung"]:
            df[c] = np.nan
        return df
    codes, uniq = pd.factorize(df["ladder_id"].astype(str), sort=False)
    G = len(uniq)
    l = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
    q = np.clip(pd.to_numeric(df["p_mkt"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    hs = np.clip(pd.to_numeric(df.get("halfspread", pd.Series(0.0, index=df.index)),
                              errors="coerce").fillna(0.0).to_numpy(float), -0.5, 0.5)
    z = logit(q)
    w = np.ones(N, float)
    b_fb = -0.05
    if "market" in df.columns:
        ladder_mkt = df.groupby(codes)["market"].first().astype(str).to_numpy()
    else:
        ladder_mkt = np.array(["NA"] * G)
    S0 = Sx = Sy = Sxx = Sxy = den = None
    b_raw = np.full(G, b_fb, float)
    ok = np.zeros(G, bool)
    a_g = np.zeros(G, float)
    b_g = np.full(G, b_fb, float)
    for _ in range(6):
        S0 = np.bincount(codes, weights=w, minlength=G)
        Sx = np.bincount(codes, weights=w * l, minlength=G)
        Sy = np.bincount(codes, weights=w * z, minlength=G)
        Sxx = np.bincount(codes, weights=w * l * l, minlength=G)
        Sxy = np.bincount(codes, weights=w * l * z, minlength=G)
        den = S0 * Sxx - Sx * Sx
        b_raw = np.full(G, b_fb, float)
        ok = den > 1e-8
        b_raw[ok] = (S0[ok] * Sxy[ok] - Sx[ok] * Sy[ok]) / den[ok]
        good = ok & np.isfinite(b_raw) & (b_raw < -1e-3)
        b_g = np.where(good, b_raw, b_fb)
        a_g = (Sy - b_g * Sx) / np.maximum(S0, 1e-9)
        u = a_g[codes] + b_g[codes] * l
        r = z - u
        ar = np.abs(r)
        w = np.where(ar <= 0.5, 1.0, 0.5 / np.maximum(ar, 1e-9))
    # market-specific fallback slope from valid multi-rung ladders (unsupervised quote shape only)
    good = ok & np.isfinite(b_raw) & (b_raw < -1e-3)
    fb_map = {}
    for mk in np.unique(ladder_mkt):
        vals = b_raw[good & (ladder_mkt == mk)]
        fb_map[mk] = float(np.median(vals)) if len(vals) else b_fb
    b_fb_arr = np.array([fb_map.get(mk, b_fb) for mk in ladder_mkt], float)
    bad = ~good
    if bad.any():
        b_g = np.where(good, b_raw, b_fb_arr)
        a_g = (Sy - b_g * Sx) / np.maximum(S0, 1e-9)
    u = a_g[codes] + b_g[codes] * l
    r = z - u
    p_anchor = np.clip(expit(u), 1e-6, 1 - 1e-6)
    df["u_anchor"] = u
    df["anchor_resid"] = r
    df["p_anchor"] = p_anchor

    # non-monotonic rung detection relative to ladder fit slope (sort by line first)
    t = pd.DataFrame({"orig": np.arange(N), "code": codes, "l": l, "q": q, "b": b_g[codes]})
    t = t.sort_values(["code", "l"], kind="mergesort").reset_index(drop=True)
    t["prev_q"] = t.groupby("code")["q"].shift(1)
    t["prev_l"] = t.groupby("code")["l"].shift(1)
    has_prev_s = t["prev_q"].notna() & ((t["l"] - t["prev_l"]).abs() > 1e-9)
    viol_s = has_prev_s & (
        ((t["b"] < 0) & (t["q"] > t["prev_q"] + 1e-6)) |
        ((t["b"] > 0) & (t["q"] < t["prev_q"] - 1e-6)))
    rung_nonmono = np.zeros(N, bool)
    rung_nonmono[t["orig"].to_numpy(int)] = viol_s.to_numpy(bool)
    has_prev = np.zeros(N, bool)
    has_prev[t["orig"].to_numpy(int)] = has_prev_s.to_numpy(bool)
    df["rung_nonmono"] = rung_nonmono
    df["outlier_rung"] = ((np.abs(r) >= OUTLIER_TAU) | rung_nonmono)

    # vectorized ladder aggregates
    cnt = np.bincount(codes, minlength=G).astype(float)
    cnt_safe = np.maximum(cnt, 1.0)
    l_mean = np.bincount(codes, weights=l, minlength=G) / cnt_safe
    l_abs_mean = np.bincount(codes, weights=np.abs(l), minlength=G) / cnt_safe
    l_min = np.full(G, np.inf); l_max = np.full(G, -np.inf)
    np.minimum.at(l_min, codes, l); np.maximum.at(l_max, codes, l)
    q_mean = np.bincount(codes, weights=q, minlength=G) / cnt_safe
    q2_mean = np.bincount(codes, weights=q * q, minlength=G) / cnt_safe
    q3_mean = np.bincount(codes, weights=q * q * q, minlength=G) / cnt_safe
    q_var = np.maximum(q2_mean - q_mean ** 2, 0.0)
    q_std = np.sqrt(q_var)
    q_med = pd.Series(q).groupby(codes).median().reindex(range(G)).to_numpy(float)
    q_min = pd.Series(q).groupby(codes).min().reindex(range(G)).to_numpy(float)
    q_max = pd.Series(q).groupby(codes).max().reindex(range(G)).to_numpy(float)
    r_mean = np.bincount(codes, weights=r, minlength=G) / cnt_safe
    r2_mean = np.bincount(codes, weights=r * r, minlength=G) / cnt_safe
    r_std = np.sqrt(np.maximum(r2_mean - r_mean ** 2, 0.0))
    r_absmean = np.bincount(codes, weights=np.abs(r), minlength=G) / cnt_safe
    r_absmax = pd.Series(np.abs(r)).groupby(codes).max().reindex(range(G)).to_numpy(float)
    hs_mean = np.bincount(codes, weights=hs, minlength=G) / cnt_safe
    # skew (third central moment) for n>=3
    m3 = q3_mean - 3.0 * q_mean * q2_mean + 2.0 * q_mean ** 3
    with np.errstate(all="ignore"):
        skew = np.where((cnt >= 3) & (q_std > 1e-9), m3 / np.maximum(q_std ** 3, 1e-12), 0.0)
    # adjacent line gap + violations per ladder
    srt = pd.DataFrame({"code": codes, "l": l, "q": q}).sort_values(["code", "l"])
    srt["gap"] = srt.groupby("code")["l"].diff()
    gap_sum = srt.groupby("code")["gap"].sum().reindex(range(G)).fillna(0.0).to_numpy(float)
    pair_cnt = srt.groupby("code")["gap"].count().reindex(range(G)).fillna(0).to_numpy(float)
    gap_mean = np.where(pair_cnt > 0, gap_sum / np.maximum(pair_cnt, 1), 0.0)
    vv = pd.DataFrame({"code": codes, "viol": df["rung_nonmono"].to_numpy(float),
                       "pair": has_prev.astype(float)})
    vg = vv.groupby("code").sum().reindex(range(G)).fillna(0.0)
    nonmono_cnt = vg["viol"].to_numpy(float)
    nonmono_frac = np.where(vg["pair"].to_numpy(float) > 0,
                            nonmono_cnt / np.maximum(vg["pair"].to_numpy(float), 1.0), 0.0)
    line_span = l_max - l_min
    attrs = {
        "n_rungs": cnt, "line_mean": l_mean, "line_abs_mean": l_abs_mean,
        "line_span": line_span, "log_n_rungs": np.log1p(cnt),
        "line_span_rel": line_span / (np.abs(l_mean) + 1.0),
        "ladder_q_mean": q_mean, "ladder_q_std": q_std,
        "ladder_q_range": q_max - q_min, "ladder_q_median": q_med,
        "resid_mean": r_mean, "resid_std": r_std, "resid_absmean": r_absmean,
        "resid_absmax": r_absmax, "anchor_fit_rmse": np.sqrt(r2_mean),
        "halfspread_mean": hs_mean, "ladder_q_skew": skew,
        "line_gap_mean": gap_mean, "nonmono_frac": nonmono_frac,
        "nonmono_cnt": nonmono_cnt,
        "tail_asym": (q_max - q_med) - (q_med - q_min),
        "anc_abs_b": np.abs(b_g), "anc_log_abs_scale": np.log1p(1.0 / np.maximum(np.abs(b_g), 1e-4)),
        "anc_b_sign": np.sign(b_g),
    }
    for dst, arr in attrs.items():
        df[dst] = arr[codes]
    return df


def _col(df, c):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce")
    return pd.Series(np.nan, index=df.index, dtype=float)


def add_creative(df, sport):
    df = df.copy()
    lm = _col(df, "line_mean")
    # universal creative ladder-shape interactions
    df["cru_resid_x_lognrungs"] = _col(df, "resid_absmean") * _col(df, "log_n_rungs")
    df["cru_nonmono_x_span"] = _col(df, "nonmono_frac") * _col(df, "line_span")
    df["cru_tail_x_qrange"] = _col(df, "tail_asym") * _col(df, "ladder_q_range")
    df["cru_scale_x_qstd"] = _col(df, "anc_log_abs_scale") * _col(df, "ladder_q_std")
    df["cru_halfspread_x_nrungs"] = _col(df, "halfspread_mean") * _col(df, "n_rungs")
    df["cru_qmean_x_scale"] = _col(df, "ladder_q_mean") * _col(df, "anc_log_abs_scale")
    df["cru_anchorerr_x_span"] = _col(df, "anchor_fit_rmse") * _col(df, "line_span")
    if sport == "NFL":
        df["cr_ewm5_x_line"] = _col(df, "f_ewm5_stat") * lm
        df["cr_target_x_line"] = _col(df, "f_target_share") * lm
        df["cr_wopr_x_line"] = _col(df, "f_wopr") * lm
        df["cr_snap_x_line"] = _col(df, "f_snap") * lm
        df["cr_spread_x_line"] = _col(df, "f_abs_spread") * lm
        df["cr_rest_x_target"] = _col(df, "f_rest") * _col(df, "f_target_share")
        df["cr_vac_tgt_x_line"] = _col(df, "nf_th_nfl_vac_tgt_prevg") * lm
        df["cr_rz_tgt_x_line"] = _col(df, "nf_ta_nfl_p_rz_touch_share") * lm
        df["cr_adot_x_line"] = _col(df, "nf_tb_nfl_p_adot_prior") * lm
        df["cr_passrate_x_line"] = _col(df, "nf_team_pass_rate_pbp_ewm5") * lm
        df["cr_wind_x_line"] = _col(df, "f_wind") * lm
        df["cr_blowout_x_line"] = _col(df, "nf_th_nfl_blowout_prob_proxy") * lm
    elif sport == "NHL":
        df["cr_pp_x_line"] = _col(df, "f_pp_share") * lm
        df["cr_toi_x_line"] = _col(df, "f_toi") * lm
        df["cr_rate_x_line"] = _col(df, "f_rate_prior") * lm
        df["cr_rate3_x_line"] = _col(df, "f_rate_prior3") * lm
        df["cr_b2b_x_line"] = _col(df, "f_b2b") * lm
        df["cr_rest_x_toi"] = _col(df, "f_rest") * _col(df, "f_toi")
        df["cr_gf_x_line"] = _col(df, "f_team_gf10") * lm
        df["cr_sog_rate_x_line"] = _col(df, "nc_sog_rate60_prior") * lm
        df["cr_pptoi_x_line"] = _col(df, "f_pp_toi") * lm
        df["cr_shifts_x_line"] = _col(df, "f_shifts") * lm
        df["cr_close_tot_x_line"] = _col(df, "f_close_tot") * lm
        df["cr_travel_x_line"] = _col(df, "nc_travel_km") * lm
    elif sport == "NBA":
        df["cr_z_x_line"] = _col(df, "f_z") * lm
        df["cr_mean_x_line"] = _col(df, "f_mean") * lm
        df["cr_sd_x_line"] = _col(df, "f_sd") * lm
        df["cr_pctmin_x_line"] = _col(df, "f_pct_min24") * lm
        df["cr_b2b_x_rest"] = _col(df, "f_b2b") * _col(df, "f_rest_days")
        df["cr_blowout_x_line"] = _col(df, "f_blowout") * lm
        df["cr_pace_x_line"] = _col(df, "f_pace") * lm
        df["cr_dvp_x_line"] = _col(df, "f_dvp") * lm
        df["cr_priorover_x_line"] = _col(df, "f_prior_over") * lm
        df["cr_minmean_x_line"] = _col(df, "f_min_mean") * lm
        df["cr_alt_x_line"] = _col(df, "f_alt_line") * lm
        df["cr_f3_x_line"] = _col(df, "f_three_in_four") * lm
    elif sport == "NCAAB":
        df["cr_tempo_x_line"] = _col(df, "f_pred_tempo") * lm
        df["cr_modelprob_x_line"] = _col(df, "f_p_model") * lm
        df["cr_modeldis_x_line"] = (_col(df, "f_p_model") - _col(df, "f_p_market")) * lm
        df["cr_neutral_x_line"] = _col(df, "ng_neutral") * lm
        df["cr_conf_x_line"] = _col(df, "f_is_conf") * lm
        df["cr_rest_x_modelprob"] = (_col(df, "f_home_games") - _col(df, "f_away_games")) * _col(df, "f_p_model")
        df["cr_mingames_x_line"] = _col(df, "f_min_games") * lm
        df["cr_cont_x_line"] = _col(df, "f_home_cont") * lm
        df["cr_ptempo_x_line"] = _col(df, "ng_predicted_tempo") * lm
        df["cr_nonconf_x_line"] = _col(df, "ng_is_nonconf") * lm
    for c in CREATIVE_FEATS[sport] + CREATIVE_UNIV:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    return df


# ---------------------------------------------------------------------------
# F3 snapshot panel (all rungs of each ladder from one pre-tip snapshot)
# ---------------------------------------------------------------------------
def build_f3_panel(res_map):
    log("building F3 Dec-2026 snapshot ladder panel ...")
    con = duckdb.connect()
    con.execute("set threads=4")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    ser_sql = ", ".join("'%s'" % s for s in F3_SERIES_MAP)
    q = f"""
    WITH quotes AS (
      SELECT t.*,
        ROW_NUMBER() OVER (PARTITION BY t.ticker, t.snapshot_id ORDER BY t.snapshot_ts_utc DESC) rn
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      WHERE t.side = 'yes' AND t.pregame AND t.ask_valid
        AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
        AND t.yes_bid > 0 AND t.yes_ask > 0 AND t.yes_ask < 1
        AND t.no_bid > 0 AND t.no_ask > 0 AND t.no_ask < 1
        AND (t.yes_ask - t.yes_bid) >= 0 AND (t.yes_ask - t.yes_bid) <= {SPREAD_MAX}
        AND (t.no_ask - t.no_bid) >= 0 AND (t.no_ask - t.no_bid) <= {SPREAD_MAX}
        AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
        AND t.series IN ({ser_sql})
    ),
    qs AS (SELECT * FROM quotes WHERE rn = 1),
    pick AS (
      SELECT game_key, sport, snapshot_id,
        ROW_NUMBER() OVER (PARTITION BY game_key, sport
                           ORDER BY abs(minutes_to_tip - 60), snapshot_ts_utc) rn
      FROM qs
    )
    SELECT t.ticker, t.sport, t.series, t.line, t.player, t.team,
           t.game_key AS gid, t.game_id, t.snapshot_id, t.snapshot_ts_utc,
           t.game_start_utc, t.minutes_to_tip, t.yes_bid, t.yes_ask, t.no_bid,
           t.no_ask, t.volume, t.open_interest, t.yes_p_raw, t.model_p_raw,
           t.model_p, t.proj_minutes, t.injury_status, t.main_line_rank,
           t.model_age_min, t.kalshi_title, t.yes_sub_title,
           timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date,
           r.result
    FROM qs t
    JOIN pick p ON t.game_key = p.game_key AND t.sport = p.sport
               AND t.snapshot_id = p.snapshot_id AND p.rn = 1
    JOIN res r USING(ticker)
    WHERE r.result IN ('yes', 'no')
    """
    d = con.execute(q).fetchdf()
    con.close()
    if len(d) == 0:
        return pd.DataFrame(), {}
    d["ticker"] = d["ticker"].astype(str)
    d["sport"] = d["series"].map(lambda s: F3_SERIES_MAP[s][0])
    d["market"] = d["series"].map(lambda s: F3_SERIES_MAP[s][1])
    d["date"] = pd.to_datetime(d["slate_date"]).dt.strftime("%Y-%m-%d")
    d = d[d["date"].between("2026-12-01", "2026-12-31")].copy()
    d = d[~d["date"].str[5:10].isin(list(NOV_EXCL_MMDD))].copy()
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip",
              "volume", "open_interest", "yes_p_raw", "model_p", "proj_minutes"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["mid_yes"] = 0.5 * (d["yes_bid"] + d["yes_ask"])
    d["p_mkt"] = np.clip(d["mid_yes"], 1e-4, 1 - 1e-4)
    d["y"] = (d["result"].astype(str) == "yes").astype(float)
    d["y_yes"] = d["y"]
    d["halfspread"] = np.clip(0.5 * (d["yes_ask"] - d["yes_bid"]), 0.0, 0.5)
    d["gid"] = d["gid"].astype(str)

    # ladder key
    def _ladder_key(r):
        if r["sport"] in ("NBA", "NHL") and r["series"] in ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"):
            return f"{r['gid']}|{r['series']}|{str(r['player'])}"
        if r["series"] in ("KXNCAAMBSPREAD", "KXNCAAMBGAME"):
            suf = str(r["ticker"]).rsplit("-", 1)[-1]
            team = re.sub(r"\d+$", "", suf)
            return f"{r['gid']}|{r['series']}|{team}"
        return f"{r['gid']}|{r['series']}"

    d["ladder_id"] = d.apply(_ladder_key, axis=1)
    d = d[d["line"].notna()].copy()
    # context column placeholders (median-imputed for features without F3 source)
    all_ctx = sorted(set(sum([CTX_BASE[s] for s in ["NBA", "NHL", "NCAAB"]], [])))
    miss = [c for c in all_ctx if c not in d.columns]
    if miss:
        d = pd.concat([d, pd.DataFrame({c: np.nan for c in miss}, index=d.index)], axis=1)
    for sp in ["NBA", "NHL", "NCAAB"]:
        m = d["sport"] == sp
        if not m.any():
            continue
        if sp == "NCAAB":
            d["f_p_model"] = np.where(d["yes_p_raw"].notna(), d["yes_p_raw"],
                                      d["model_p"]).astype(float)
            d["f_p_market"] = d["mid_yes"].astype(float)
            # join pregame NCAAB game features on game_id when present
            nf = pd.read_parquet(NCAAB_FEAT, columns=["game_id", "season"] + NCAAB_EXTRA)
            nf = nf[nf["season"] == 2027].copy()
            nf["game_id"] = nf["game_id"].astype(str)
            nf = nf.drop_duplicates("game_id").rename(columns={x: "ng_" + x for x in NCAAB_EXTRA})
            d["game_id_s"] = d["game_id"].astype(str)
            d = d.merge(nf[["game_id"] + ["ng_" + x for x in NCAAB_EXTRA]],
                        left_on="game_id_s", right_on="game_id", how="left",
                        suffixes=("", "_ngjoin"))
            # drop duplicate game_id col created by merge if any
            if "game_id_ngjoin" in d.columns:
                pass
            d["f_pred_tempo"] = d["ng_predicted_tempo"]
            d["f_neutral"] = d["ng_neutral"]
            d["f_is_conf"] = d["ng_is_conf"]
            d["f_min_games"] = d["ng_min_games"]
            d["f_home_games"] = d["ng_home_prior_games"]
            d["f_away_games"] = d["ng_away_prior_games"]
            d["f_home_cont"] = d["ng_home_continuity"]
            d["f_away_cont"] = d["ng_away_continuity"]
    # add ladder features per sport separately (anchor fit per ladder)
    parts = []
    for sp in ["NBA", "NHL", "NCAAB"]:
        sub = d[d["sport"] == sp].copy()
        if len(sub) == 0:
            continue
        sub = add_ladder_features(sub, sp, source="f3")
        sub = add_creative(sub, sp)
        parts.append(sub)
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    audit = {
        "featured_tickers": int(len(out)),
        "featured_games": int(out["gid"].nunique()) if len(out) else 0,
        "featured_et_dates": int(out["date"].nunique()) if len(out) else 0,
        "date_min": out["date"].min() if len(out) else None,
        "date_max": out["date"].max() if len(out) else None,
        "by_sport_series": out.groupby(["sport", "series"]).agg(
            tickers=("ticker", "count"), games=("gid", "nunique"),
            dates=("date", "nunique")).reset_index().to_dict(orient="records") if len(out) else [],
        "outlier_rung_rate": float(out["outlier_rung"].mean()) if len(out) else 0.0,
        "nonmono_rung_rate": float(out["rung_nonmono"].mean()) if len(out) else 0.0,
        "ladder_summary": _ladder_audit(out),
        "per_sport_ladders": {sp: _ladder_audit(out[out["sport"] == sp]) for sp in sorted(out["sport"].unique())} if len(out) else {},
    }
    log(f"  F3 panel tickers={len(out):,}, games={audit['featured_games']}, dates={audit['featured_et_dates']}, "
        f"nonmono={audit['nonmono_rung_rate']:.3f}, outlier={audit['outlier_rung_rate']:.3f}")
    return out, audit


# ---------------------------------------------------------------------------
# Monotonic Rational-Quadratic Spline CDF network
# ---------------------------------------------------------------------------
class SplineCDFNet(nn.Module):
    def __init__(self, n_feat, mode="rqs_feat", K=K_BINS, hidden=16):
        super().__init__()
        self.mode = mode
        self.K = K
        self.eps = 1e-4
        if mode == "global_rqs":
            self.w_raw = nn.Parameter(torch.zeros(K))
            self.h_raw = nn.Parameter(torch.zeros(K))
            init_d = float(np.log(np.expm1(1.0 - 1e-3)))
            self.d_raw = nn.Parameter(torch.full((K + 1,), init_d))
        else:
            self.net = nn.Sequential(
                nn.Linear(n_feat, hidden), nn.SiLU(),
                nn.Linear(hidden, hidden), nn.SiLU(),
                nn.Linear(hidden, 3 * K + 3),
            )
            last = self.net[-1]
            nn.init.zeros_(last.weight)
            with torch.no_grad():
                bias = torch.zeros(3 * K + 3)
                # [loc, logscale, w(K), h(K), d(K+1)]
                init_d = float(np.log(np.expm1(1.0 - 1e-3)))
                bias[2 + 2 * K: 2 + 3 * K + 1] = init_d
                last.bias.copy_(bias)

    def _rqs_from_q(self, q, w_raw, h_raw, d_raw, idx=None):
        # q: (N,); w_raw/h_raw: (L,K), d_raw:(L,K+1); idx: (N,) ladder index or None (L=1)
        K = self.K
        eps = self.eps
        L = w_raw.shape[0]
        w = eps + (1.0 - K * eps) * F.softmax(w_raw, dim=1)
        h = eps + (1.0 - K * eps) * F.softmax(h_raw, dim=1)
        d = F.softplus(d_raw) + 1e-3
        zeros = torch.zeros((L, 1), dtype=w.dtype)
        cumx = torch.cat([zeros, torch.cumsum(w, dim=1)[:, :-1]], dim=1)
        cumy = torch.cat([zeros, torch.cumsum(h, dim=1)[:, :-1]], dim=1)
        out = torch.zeros_like(q)
        for i in range(K):
            if idx is None:
                x0 = cumx[0, i]; wi = w[0, i]; y0 = cumy[0, i]; hi = h[0, i]
                di = d[0, i]; dj = d[0, i + 1]
            else:
                x0 = cumx[idx, i]; wi = w[idx, i]; y0 = cumy[idx, i]; hi = h[idx, i]
                di = d[idx, i]; dj = d[idx, i + 1]
            xi = torch.clamp((q - x0) / torch.clamp(wi, min=1e-6), 0.0, 1.0)
            s = hi / torch.clamp(wi, min=1e-6)
            num = s * xi * xi + di * xi * (1.0 - xi)
            den = s + (di + dj - 2.0 * s) * xi * (1.0 - xi)
            yi = y0 + hi * num / torch.clamp(den, min=1e-6)
            if i < K - 1:
                mask = ((q >= x0) & (q < x0 + wi)).to(q.dtype)
            else:
                mask = (q >= x0).to(q.dtype)
            out = out + mask * yi
        return torch.clamp(out, 1e-6, 1 - 1e-6)

    def forward(self, u, X=None, li=None):
        if self.mode == "global_rqs":
            q = torch.clamp(torch.sigmoid(torch.clamp(u, -12, 12)), 1e-6, 1 - 1e-6)
            w_raw = self.w_raw.unsqueeze(0)
            h_raw = self.h_raw.unsqueeze(0)
            d_raw = self.d_raw.unsqueeze(0)
            return self._rqs_from_q(q, w_raw, h_raw, d_raw, idx=None)
        out = self.net(X)
        K = self.K
        loc = 1.5 * torch.tanh(out[:, 0])
        logscale = 0.7 * torch.tanh(out[:, 1])
        w_raw = out[:, 2: 2 + K]
        h_raw = out[:, 2 + K: 2 + 2 * K]
        d_raw = out[:, 2 + 2 * K: 2 + 3 * K + 1]
        u_adj = (u - loc[li]) / torch.exp(logscale[li])
        q = torch.clamp(torch.sigmoid(torch.clamp(u_adj, -12, 12)), 1e-6, 1 - 1e-6)
        if self.mode == "locscale_feat":
            return q
        return self._rqs_from_q(q, w_raw, h_raw, d_raw, idx=li)

    def reg_penalty(self):
        K = self.K
        if self.mode == "global_rqs":
            w = self.eps + (1.0 - K * self.eps) * F.softmax(self.w_raw, dim=0)
            h = self.eps + (1.0 - K * self.eps) * F.softmax(self.h_raw, dim=0)
            d = F.softplus(self.d_raw) + 1e-3
            return (torch.mean(torch.log(w * K) ** 2) + torch.mean(torch.log(h * K) ** 2)
                    + torch.mean((d - 1.0) ** 2))
        out = self.net[-1].bias.unsqueeze(0)  # not used; return zero (weight decay handles)
        return torch.zeros((), dtype=torch.float32)


def _prep_design(Xtr, Xte, feats):
    Xtr = np.asarray(Xtr, dtype=float)
    Xte = np.asarray(Xte, dtype=float)
    if Xtr.ndim == 1:
        Xtr = Xtr.reshape(-1, 1)
    if Xte.ndim == 1:
        Xte = Xte.reshape(-1, 1)
    with np.errstate(all="ignore"):
        med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    dead = ~np.isfinite(sd) | (sd < 1e-8)
    sd = np.where(dead, 1.0, sd)
    Ztr = np.clip((Xtr - mu) / sd, -5.0, 5.0)
    Zte = np.clip((Xte - mu) / sd, -5.0, 5.0)
    Ztr[:, dead] = 0.0
    Zte[:, dead] = 0.0
    Ztr = np.where(np.isfinite(Ztr), Ztr, 0.0)
    Zte = np.where(np.isfinite(Zte), Zte, 0.0)
    return Ztr.astype(np.float32), Zte.astype(np.float32), {"mu": mu, "sd": sd, "med": med, "dead": dead}


def _ladder_arrays(df, feats):
    codes, uniq = pd.factorize(df["ladder_id"].astype(str), sort=False)
    G = len(uniq)
    X = pd.DataFrame(df[feats].apply(pd.to_numeric, errors="coerce")).groupby(codes, sort=True).mean()
    X = X.reindex(range(G)).to_numpy(float)
    u = pd.to_numeric(df["u_anchor"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
    return codes.astype(np.int64), X, u.astype(np.float32), y.astype(np.float32), G


def _date_val_split(df, frac=0.2):
    dates = sorted(df["date"].astype(str).unique().tolist())
    if len(dates) >= 5:
        n_val = max(1, int(round(len(dates) * frac)))
        val_dates = set(dates[-n_val:])
        return df[~df["date"].astype(str).isin(val_dates)], df[df["date"].astype(str).isin(val_dates)]
    return df, df.iloc[0:0]


class LadderModel:
    def __init__(self, model_name, feats, seed=0):
        self.model_name = model_name
        self.feats = list(feats)
        self.seed = int(seed)
        self.net = None
        self.stats = None

    def fit(self, tr_df):
        if self.model_name == "ANCHOR":
            return self
        if len(tr_df) == 0:
            return self
        tr_fit, val_df = _date_val_split(tr_df)
        if len(tr_fit) < 20:
            tr_fit = tr_df
            val_df = tr_df.iloc[0:0]
        tr_codes, Xtr, u_tr, y_tr, G_tr = _ladder_arrays(tr_fit, self.feats)
        _, Xte, u_val, y_val, G_val = _ladder_arrays(val_df, self.feats) if len(val_df) else (None, None, None, None, 0)
        if len(val_df):
            Xtr_s, Xval_s, stats = _prep_design(Xtr, Xte, self.feats)
        else:
            Xtr_s, _, stats = _prep_design(Xtr, Xtr, self.feats)
            Xval_s = None
        self.stats = stats
        torch.manual_seed(self.seed)
        np.random.seed(self.seed)
        mode = ("global_rqs" if self.model_name == "GLOBAL_RQS" else
                "locscale_feat" if self.model_name == "LOCSCALE_FEAT" else "rqs_feat")
        n_feat = Xtr_s.shape[1]
        self.net = SplineCDFNet(n_feat, mode=mode, K=K_BINS, hidden=16)
        u_t = torch.from_numpy(u_tr)
        y_t = torch.from_numpy(y_tr)
        li_t = torch.from_numpy(tr_codes)
        X_t = torch.from_numpy(Xtr_s)
        if len(val_df):
            u_v = torch.from_numpy(u_val)
            y_v = torch.from_numpy(y_val)
            li_v = torch.from_numpy(_ladder_arrays(val_df, self.feats)[0])
            X_v = torch.from_numpy(Xval_s)
        lr = 0.05 if mode == "global_rqs" else 0.012
        max_epochs = 140 if mode == "global_rqs" else 180
        wd = 5e-4 if mode != "global_rqs" else 0.0
        opt = torch.optim.AdamW(self.net.parameters(), lr=lr, weight_decay=wd)
        best_state = None
        best_loss = float("inf")
        patience = 0
        spline_w = 0.001 if mode == "global_rqs" else 0.02
        loc_w = 0.001 if mode != "global_rqs" else 0.0
        for ep in range(max_epochs):
            self.net.train()
            opt.zero_grad()
            if mode == "global_rqs":
                p = self.net(u_t)
            else:
                p = self.net(u_t, X_t, li_t)
            loss = F.binary_cross_entropy(torch.clamp(p, 1e-6, 1 - 1e-6), y_t)
            reg = spline_w * self.net.reg_penalty() if mode != "locscale_feat" else torch.zeros(())
            if mode != "global_rqs" and mode != "locscale_feat":
                out = self.net.net(X_t)
                loc = 1.5 * torch.tanh(out[:, 0])
                ls = 0.7 * torch.tanh(out[:, 1])
                reg = reg + loc_w * (torch.mean(loc ** 2) + torch.mean(ls ** 2))
            (loss + reg).backward()
            torch.nn.utils.clip_grad_norm_(self.net.parameters(), 5.0)
            opt.step()
            if len(val_df):
                self.net.eval()
                with torch.no_grad():
                    if mode == "global_rqs":
                        pv = self.net(u_v)
                    else:
                        pv = self.net(u_v, X_v, li_v)
                    vloss = float(F.binary_cross_entropy(torch.clamp(pv, 1e-6, 1 - 1e-6), y_v))
                if vloss < best_loss - 1e-6:
                    best_loss = vloss
                    best_state = {k: v.detach().clone() for k, v in self.net.state_dict().items()}
                    patience = 0
                else:
                    patience += 1
                    if patience >= 18 and ep > 20:
                        break
        if best_state is not None:
            self.net.load_state_dict(best_state)
        self.net.eval()
        return self

    def predict(self, df):
        if self.model_name == "ANCHOR":
            return pd.to_numeric(df["p_anchor"], errors="coerce").to_numpy(float)
        if self.net is None or len(df) == 0:
            return np.full(len(df), np.nan, float)
        codes, X, u, _, G = _ladder_arrays(df, self.feats)
        _, X_s, _ = _prep_design(X, X, self.feats) if self.stats is None else (None, None, None)
        mu, sd, med, dead = self.stats["mu"], self.stats["sd"], self.stats["med"], self.stats["dead"]
        Xf = np.where(np.isfinite(X), X, med[None, :])
        Z = np.clip((Xf - mu) / sd, -5.0, 5.0)
        Z[:, dead] = 0.0
        Z = np.where(np.isfinite(Z), Z, 0.0).astype(np.float32)
        with torch.no_grad():
            u_t = torch.from_numpy(np.asarray(u, dtype=np.float32))
            if self.net.mode == "global_rqs":
                p = self.net(u_t).numpy()
            else:
                p = self.net(u_t, torch.from_numpy(Z), torch.from_numpy(codes)).numpy()
        return np.clip(p.astype(float), 1e-6, 1 - 1e-6)


def _sport_feats(sport, creative=False, pooled=False):
    base = list(dict.fromkeys(CTX_BASE[sport] + UNIV_FEATS))
    if pooled:
        base = list(dict.fromkeys(["market_code"] + base))
    if not creative:
        return base
    cr = list(dict.fromkeys(CREATIVE_UNIV + CREATIVE_FEATS[sport]))
    feats = list(dict.fromkeys(base + cr))
    return feats


# let's have only one feats list per sport: fit creative models with all feats? No:
# BASE feats = CTX + UNIV; CREATIVE feats = BASE + CREATIVE_UNIV + sport creative.

def prepare_cell_df(df, feats):
    d = df.copy()
    for c in feats:
        if c not in d.columns:
            d[c] = np.nan
    return d


# ---------------------------------------------------------------------------
# Historical F1/F2 score tests
# ---------------------------------------------------------------------------
def add_hist_score_test(panel, sport, fold_name, market, model, feats, tr_seasons, te_season):
    tr = panel[panel["season"].isin(tr_seasons)]
    te = panel[panel["season"] == te_season]
    if market != "POOLED":
        tr = tr[tr["market"] == market]
        te = te[te["market"] == market]
    else:
        tr = tr.copy(); te = te.copy()
        mkt_order = HIST_MARKETS[sport]
        tr["market_code"] = tr["market"].map({m: i for i, m in enumerate(mkt_order)}).fillna(0)
        te["market_code"] = te["market"].map({m: i for i, m in enumerate(mkt_order)}).fillna(0)
    if len(tr) < MIN_CELL_N * 2 or len(te) < MIN_CELL_N:
        return None
    feats_used = list(feats)
    tr_p = prepare_cell_df(tr, feats_used)
    te_p = prepare_cell_df(te, feats_used)
    mdl = LadderModel(model, feats_used, seed=next_seed()).fit(tr_p)
    p = mdl.predict(te_p)
    y = pd.to_numeric(te_p["y"], errors="coerce").to_numpy(float)
    pm = pd.to_numeric(te_p["p_mkt"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(pm) & np.isfinite(y)
    if ok.sum() < MIN_CELL_N:
        return None
    te2 = te_p.loc[ok].copy()
    res = boot_two_metrics(y[ok], p[ok], pm[ok],
                           te2["gid"].astype(str).to_numpy(),
                           te2["date"].astype(str).to_numpy(),
                           seed=next_seed(), B=B_BOOT)
    p_joint = max([res["p_cons"]["d_brier"] or 1.0, res["p_cons"]["d_ll"] or 1.0])
    rec = dict(
        id=f"HIST_SCORE|{sport}|{market}|{fold_name}|{model}", part="hist", kind="score",
        family="hist_score", sport=sport, market=market, fold=fold_name, model=model,
        population="all_yes", n=res["n"], n_games=int(te2["gid"].nunique()),
        n_dates=int(te2["date"].nunique()),
        train_gid_test_gid_overlap=int(len(set(tr["gid"].astype(str)) & set(te2["gid"].astype(str)))),
        d_brier=res["d_brier"], d_ll=res["d_ll"],
        brier_model=res["brier_model"], brier_market=res["brier_market"],
        ll_model=res["logloss_model"], ll_market=res["logloss_market"],
        ci_gid_brier=res["ci_gid"]["d_brier"], ci_date_brier=res["ci_date"]["d_brier"],
        ci_gid_ll=res["ci_gid"]["d_ll"], ci_date_ll=res["ci_date"]["d_ll"],
        p_value=float(p_joint), status="ok",
    )
    TESTS.append(rec)
    return rec


def run_hist_all(panels):
    log("running historical F1/F2 OOS score tests vs B1_market_close ...")
    out = {}
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        panel = panels[sport]
        for fold in FOLDS[sport]:
            for model in MODELS:
                creative = model in ("RQS_CDF_CREATIVE",)
                feats = _sport_feats(sport, creative=creative, pooled=False)
                for market in HIST_MARKETS[sport] + ["POOLED"]:
                    if market == "POOLED":
                        feats_m = _sport_feats(sport, creative=creative, pooled=True)
                    else:
                        feats_m = feats
                    rec = add_hist_score_test(panel, sport, fold["name"], market, model,
                                              feats_m, fold["train"], fold["test"])
                    if rec:
                        out[rec["id"]] = rec
            log(f"  {sport} {fold['name']} done TESTS={len(TESTS)}")
    return out


# ---------------------------------------------------------------------------
# F3 final model training, predictions, score & ROI tests
# ---------------------------------------------------------------------------
def train_final_predict_f3(sport, hist, f3, te_market):
    feats_base = _sport_feats(sport, creative=False, pooled=(te_market == "POOLED"))
    feats_creative = _sport_feats(sport, creative=True, pooled=(te_market == "POOLED"))
    out = {}
    if len(f3) == 0:
        return out
    f3_sub = f3[f3["market"].astype(str) == te_market] if te_market != "POOLED" else f3
    if len(f3_sub) == 0:
        return out
    tr = hist if te_market == "POOLED" else hist[hist["market"].astype(str) == te_market]
    if len(tr) < MIN_CELL_N or len(f3_sub) < MIN_CELL_N:
        return out
    if te_market == "POOLED":
        mkt_order = HIST_MARKETS[sport]
        tr = tr.copy()
        tr["market_code"] = tr["market"].map({m: i for i, m in enumerate(mkt_order)}).fillna(0)
        f3_sub = f3_sub.copy()
        f3_sub["market_code"] = f3_sub["market"].map({m: i for i, m in enumerate(mkt_order)}).fillna(0)
    for model in MODELS:
        feats = feats_creative if model == "RQS_CDF_CREATIVE" else feats_base
        tr_p = prepare_cell_df(tr, feats)
        te_p = prepare_cell_df(f3_sub, feats)
        mdl = LadderModel(model, feats, seed=next_seed()).fit(tr_p)
        p = mdl.predict(te_p)
        out[(model, te_market)] = (p, f3_sub.index.to_numpy())
    return out


def _fill_f3_pred_array(n_rows, idx, p):
    arr = np.full(n_rows, np.nan, float)
    arr[idx] = p
    return arr


def _build_trades_from_panel(sub, p_yes, edge_min=EDGE_MIN):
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
    sy = s_yes[keep]
    tr["side"] = np.where(sy, "yes", "no")
    tr["price"] = np.where(sy, ya[keep], na[keep])
    tr["won"] = np.where(sy, yv[keep] > 0.5, yv[keep] < 0.5)
    tr["model_side_p"] = np.where(sy, p[keep], 1.0 - p[keep])
    tr = tr[(tr["price"] > 0) & (tr["price"] < 1) & tr["price"].notna()].copy()
    if len(tr) < MIN_CELL_N:
        return None
    return tr.reset_index(drop=True)


def _roi_test(tr, label, meta):
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = taker_fee(price)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    res = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(),
                   tr["date"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
    p_le = max([res.get("p_le0_gid") or 1.0, res.get("p_le0_date") or 1.0])
    rec = dict(id=label, part="f3", kind="roi", family="f3_roi", **meta,
               n=int(len(tr)), n_games=int(tr["gid"].nunique()),
               n_dates=int(tr["date"].nunique()),
               avg_price=float(price.mean()), hit_rate=float(won.mean()),
               roi=roi, price=roi, ci_gid=res["ci_gid"], ci_date=res["ci_date"],
               ci_gid_roi=res["ci_gid"], ci_date_roi=res["ci_date"],
               p_value=float(p_le), profit_sum=float(profit.sum()),
               cost_sum=float(cost.sum()), status="ok")
    TESTS.append(rec)
    return rec


def run_f3_all(f3, f3_preds):
    log("running F3 Kalshi-mid score + real-ask taker ROI + outlier tests ...")
    f3_score, f3_roi, arm_store = [], [], []
    if f3 is None or len(f3) == 0:
        return f3_score, f3_roi, arm_store
    n = len(f3)
    y_all = f3["y_yes"].to_numpy(float)
    mid_all = f3["mid_yes"].to_numpy(float)
    ask_all = f3["yes_ask"].to_numpy(float)
    mkt_mask_out = f3["outlier_rung"].to_numpy(bool)
    for sport in sorted(f3["sport"].unique()):
        smask = (f3["sport"] == sport).to_numpy()
        markets = F3_MARKETS.get(sport, [])
        preds = f3_preds.get(sport, {})
        # F3 score vs Kalshi mid
        for model in MODELS:
            for market in markets + ["POOLED"]:
                p_all = preds.get((model, market))
                if p_all is None:
                    continue
                for pop_name, base_mask in [
                    ("all_yes", np.ones(n, bool)),
                    ("yes_35_70", (ask_all >= 0.35) & (ask_all <= 0.70)),
                    ("outlier_rungs", mkt_mask_out),
                ]:
                    sel = smask & base_mask & np.isfinite(p_all) & np.isfinite(y_all) & np.isfinite(mid_all)
                    if market != "POOLED":
                        sel = sel & (f3["market"].astype(str) == market).to_numpy()
                    if sel.sum() < MIN_CELL_N:
                        continue
                    res = boot_two_metrics(y_all[sel], p_all[sel], mid_all[sel],
                                           f3.loc[sel, "gid"].astype(str).to_numpy(),
                                           f3.loc[sel, "date"].astype(str).to_numpy(),
                                           seed=next_seed(), B=B_BOOT)
                    p_joint = max([res["p_cons"]["d_brier"] or 1.0, res["p_cons"]["d_ll"] or 1.0])
                    rec = dict(
                        id=f"F3_SCORE|{sport}|{market}|{model}|{pop_name}", part="f3",
                        kind="score_f3", family="f3_score_mid", sport=sport,
                        market=market, fold="F3", model=model, population=pop_name,
                        n=res["n"], n_games=int(f3.loc[sel, "gid"].nunique()),
                        n_dates=int(f3.loc[sel, "date"].nunique()),
                        d_brier=res["d_brier"], d_ll=res["d_ll"],
                        brier_model=res["brier_model"], brier_market=res["brier_market"],
                        ll_model=res["logloss_model"], ll_market=res["logloss_market"],
                        ci_gid_brier=res["ci_gid"]["d_brier"],
                        ci_date_brier=res["ci_date"]["d_brier"],
                        ci_gid_ll=res["ci_gid"]["d_ll"],
                        ci_date_ll=res["ci_date"]["d_ll"],
                        p_value=float(p_joint), status="ok",
                    )
                    TESTS.append(rec)
                    f3_score.append(rec)
        # F3 real-ask taker ROI
        for model in MODELS:
            for market in markets + ["POOLED"]:
                p_all = preds.get((model, market))
                if p_all is None:
                    continue
                for mask_name, base_mask in [
                    ("all", np.ones(n, bool)),
                    ("ask_35_70", (ask_all >= 0.35) & (ask_all <= 0.70)),
                    ("outlier_rungs", mkt_mask_out),
                ]:
                    sel = smask & base_mask & np.isfinite(p_all)
                    if market != "POOLED":
                        sel = sel & (f3["market"].astype(str) == market).to_numpy()
                    if sel.sum() < MIN_CELL_N:
                        continue
                    sub = f3.loc[sel].copy()
                    tr = _build_trades_from_panel(sub, p_all[sel])
                    label = f"F3_ROI|{sport}|{market}|{model}|{mask_name}"
                    if tr is None or len(tr) < MIN_CELL_N:
                        rec = dict(id=label, part="f3", kind="roi", family="f3_roi",
                                   sport=sport, market=market, fold="F3", model=model,
                                   mask=mask_name, policy="edge_best", n=0,
                                   n_games=0, n_dates=0, roi=None, price=None,
                                   ci_gid=[None, None], ci_date=[None, None],
                                   p_value=1.0, status="skipped_n<30")
                        TESTS.append(rec)
                        continue
                    rec = _roi_test(tr, label, dict(sport=sport, market=market, fold="F3",
                                                    model=model, mask=mask_name,
                                                    policy="edge_best"))
                    f3_roi.append(rec)
                    arm_store.append(dict(label=label, trades=tr, market=market,
                                          model=model, mask=mask_name, sport=sport))
        # Outlier-rung anchor strategy (strict smooth-CDF vs market residual)
        for market in markets + ["POOLED"]:
            for tau in [OUTLIER_TAU]:
                sel = smask & (np.abs(f3["anchor_resid"].to_numpy(float)) >= tau)
                if market != "POOLED":
                    sel = sel & (f3["market"].astype(str) == market).to_numpy()
                if sel.sum() < MIN_CELL_N:
                    continue
                sub = f3.loc[sel].copy()
                resid = sub["anchor_resid"].to_numpy(float)
                buy_yes = resid < 0
                price = np.where(buy_yes, sub["yes_ask"].to_numpy(float),
                                 sub["no_ask"].to_numpy(float))
                won = np.where(buy_yes, sub["y_yes"].to_numpy(float) > 0.5,
                               sub["y_yes"].to_numpy(float) < 0.5)
                fee = taker_fee(price)
                profit = np.where(won, 1.0 - price, -price) - fee
                cost = price + fee
                tr = sub.copy()
                tr["price"] = price
                tr["won"] = won
                tr["side"] = np.where(buy_yes, "yes", "no")
                tr = tr[(tr["price"] > 0) & (tr["price"] < 1)].copy()
                if len(tr) < MIN_CELL_N:
                    continue
                label = f"F3_OUTLIER_ROI|{sport}|{market}|tau{tau:.2f}"
                rec = _roi_test(tr, label, dict(sport=sport, market=market, fold="F3",
                                                model="ANCHOR_RESID", mask="outlier_tau",
                                                policy="fade_market_vs_anchor"))
                f3_roi.append(rec)
                arm_store.append(dict(label=label, trades=tr, market=market,
                                      model="ANCHOR_RESID", mask="outlier_tau", sport=sport))
        log(f"  F3 {sport} score={len(f3_score)} roi={len(f3_roi)} TESTS={len(TESTS)}")
    return f3_score, f3_roi, arm_store


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (diagnostic only; shadow dates<15)
# ---------------------------------------------------------------------------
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
        return dict(error=str(e), arms=[], shadow_cache_rows=0, shadow_dates=[])
    sh = sh[sh["side"].astype(str).str.lower().isin(["yes", "no"])].copy()
    arms_out = []
    # keep only primary-model arms to limit diagnostic compute
    use_arms = [a for a in arm_trades if a["model"] in ("RQS_CDF_FEAT", "RQS_CDF_CREATIVE", "ANCHOR_RESID")]
    for arm in use_arms[:24]:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
                 "L_1c", "fill_1c", "ask", "sport"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                                "ask": "_sh_ask", "sport": "_sh_sport"})
        m = tr.copy()
        m["side"] = m["side"].astype(str).str.lower()
        m["ticker"] = m["ticker"].astype(str)
        sm["ticker"] = sm["ticker"].astype(str)
        sm["side"] = sm["side"].astype(str).str.lower()
        m = m.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        rec_arm = dict(arm=arm["label"], market=arm["market"], model=arm["model"],
                       mask=arm["mask"], sport=arm.get("sport"),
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
        if "model_side_p" in m.columns:
            m["model_p"] = m["model_side_p"].astype(float)
        else:
            m["model_p"] = np.nan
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
    return dict(
        arms=arms_out, shadow_cache_rows=int(len(sh)),
        n_maker_arms_matched=sum(1 for a in arms_out if a.get("n_matched", 0) >= MIN_CELL_N),
        shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
        note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
              "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
              "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. Shadow cache covers "
              "10 ET dates (<15) -> maker diagnostics only, never sole basis for EDGE."),
    )


# ---------------------------------------------------------------------------
# Multiplicity, gates, frozen evaluator
# ---------------------------------------------------------------------------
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
        note="BH/Holm across all formal cells; family-level BH also stored.",
    )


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


def compute_gates(maker, f3_cov, combined_dates):
    hist_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "hist_score"]
    hist_pass = [t for t in hist_tests if _score_pass(t)]
    f1_specs = {(t["sport"], t["market"], t["model"]) for t in hist_pass if t["fold"] == "F1"}
    f2_specs = {(t["sport"], t["market"], t["model"]) for t in hist_pass if t["fold"] == "F2"}
    matched = sorted(f1_specs & f2_specs)
    f3_score_tests = [t for t in TESTS if t.get("kind") == "score_f3"]
    f3_score_pass = [t for t in f3_score_tests if _score_pass(t)]
    roi_tests = [t for t in TESTS if t.get("kind") == "roi"]
    roi_pass = []
    for t in roi_tests:
        r = t.get("roi")
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        if (r is not None and r > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and cig[0] is not None and cig[0] > 0
                and cid[0] is not None and cid[0] > 0):
            roi_pass.append(t["id"])
    coverage_gate = bool(f3_cov.get("et_dates", 0) >= 15 and
                         f3_cov.get("legs", 0) >= 23000 and
                         combined_dates >= 15)
    hist_matched_B1 = bool(matched)
    historical_kalshi_mid_available = False  # local allowed inputs have no historical Kalshi mid
    hist_matched_both = bool(hist_matched_B1 and historical_kalshi_mid_available)
    f3_score_mid = bool(f3_score_pass)
    f3_roi = bool(roi_pass)
    shadow_dates = maker.get("shadow_dates", []) or []
    maker_as_pass = False  # shadow dates=10 <15 => diagnostic only
    strict_EDGE = bool(hist_matched_both and f3_score_mid and f3_roi and coverage_gate)
    strict_DEPLOY = bool(hist_matched_both and (f3_score_mid or maker_as_pass) and coverage_gate)
    # informative B1-proxy flags (historical Kalshi mid unavailable)
    proxy_EDGE = bool(hist_matched_B1 and f3_score_mid and f3_roi and coverage_gate)
    proxy_DEPLOY = bool(hist_matched_B1 and (f3_score_mid or maker_as_pass) and coverage_gate)
    verdict = "EDGE" if strict_EDGE else ("DEPLOYABLE FIX" if strict_DEPLOY else "NO EDGE")
    return dict(
        EDGE=strict_EDGE, DEPLOYABLE_FIX=strict_DEPLOY, verdict=verdict,
        hist_pass_F1_B1=bool(f1_specs), hist_pass_F2_B1=bool(f2_specs),
        hist_matched_B1_pass=hist_matched_B1,
        historical_kalshi_mid_available=historical_kalshi_mid_available,
        hist_matched_both_baselines_pass=hist_matched_both,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched[:30]],
        f3_score_mid_pass=f3_score_mid, n_f3_score_pass=len(f3_score_pass),
        f3_score_pass_examples=[t["id"] for t in f3_score_pass[:12]],
        f3_roi_pass=f3_roi, n_f3_roi_pass=len(roi_pass),
        f3_roi_pass_examples=roi_pass[:15],
        coverage_gate=coverage_gate,
        maker_shadow_dates=len(shadow_dates),
        maker_as_pass=maker_as_pass,
        proxy_EDGE_if_hist_Kalshi_mid_were_available=proxy_EDGE,
        proxy_DEPLOYABLE_if_hist_Kalshi_mid_were_available=proxy_DEPLOY,
        note=("Strict gate = matched F1&F2 OOS joint Brier+LogLoss improvement vs BOTH "
              "B1_market_close AND Kalshi mid (clustered gid+date 95% CI<0, BH q<=0.05) AND "
              "F3 model beats Kalshi mid + positive net-of-fee real-ask taker (or fill-conditional "
              "maker) ROI on 15+ ET slate_date Dec-2026 F3 with full coverage gate. Historical "
              "Kalshi mid is unavailable locally, so strict historical both-baseline pass=False; "
              "B1-only proxy flags are reported for transparency. Maker shadow cache covers 10 ET "
              "dates (<15) so maker is diagnostic only."),
    )


def run_frozen_eval(f3, f3_preds):
    log("=== frozen_evaluator + blind_recompute on primary combined F3 RQS_CDF_CREATIVE panel ===")
    fsum = dict(preds_rows=0, variant="F3_ALLSPORTS_RQS_CDF_CREATIVE_PERMARKET_YES_all",
                guidance="Combined F3 mapped real Kalshi YES legs; p_market=real mid; RQS CDF primary model")
    blind_summary = None
    try:
        if f3 is None or len(f3) == 0:
            return fsum, blind_summary
        n = len(f3)
        p_use = np.full(n, np.nan, float)
        for sport in sorted(f3["sport"].unique()):
            sm = (f3["sport"] == sport).to_numpy()
            preds = f3_preds.get(sport, {})
            for market in F3_MARKETS.get(sport, []):
                arr = preds.get(("RQS_CDF_CREATIVE", market))
                if arr is not None:
                    sel = sm & (f3["market"].astype(str).to_numpy() == market) & np.isfinite(arr)
                    p_use[sel] = arr[sel]
            pool = preds.get(("RQS_CDF_CREATIVE", "POOLED"))
            if pool is not None:
                sel = sm & np.isfinite(pool) & ~np.isfinite(p_use)
                p_use[sel] = pool[sel]
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(f3["y_yes"], errors="coerce").to_numpy(),
            "p_market": pd.to_numeric(f3["mid_yes"], errors="coerce").to_numpy(float),
            "p_model": p_use,
            "date": f3["date"].astype(str).to_numpy(),
            "gid": f3["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3["ticker"].astype(str).to_numpy(),
            "sport": f3["sport"].astype(str).to_numpy(),
            "market": f3["market"].astype(str).to_numpy(),
        })
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"]) &
                  np.isfinite(pdf["outcome"]) & (pdf["p_model"] > 0) & (pdf["p_model"] < 1)
                  & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            return fsum, blind_summary
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY,
               "--variant-id", "F3_ALLSPORTS_RQS_CDF_CREATIVE_PERMARKET_YES_all",
               "--family", "fbq605_monotonic_spline_cdf",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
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
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind_summary = bj
        for pth in [tmp_csv, outj, WORK / "tmp_claimed.json"]:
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


# ---------------------------------------------------------------------------
# NFL 2020-2025 chronological pseudo-line diagnostic
# ---------------------------------------------------------------------------
def run_nfl_extended_diagnostic():
    log("building NFL extended 2020-2025 chronological pseudo-line diagnostic ...")
    try:
        d = pd.read_parquet(FS_NFL_D).copy()
        d["gid"] = d["gid"].astype(str)
        d["pid"] = d["pid"].astype(str)
        d["season"] = pd.to_numeric(d["season"], errors="coerce")
        d["week"] = pd.to_numeric(d["week"], errors="coerce")
        d = d[d["season"].between(2020, 2025)].copy()
        stat_map = {"player_reception_yds": "receiving_yards",
                    "player_receptions": "receptions",
                    "player_rush_yds": "rushing_yards"}
        rows = []
        for market, stat in stat_map.items():
            x = d[d["position"].astype(str).str.upper().isin(["WR", "TE", "RB", "FB"])].copy()
            if market == "player_rush_yds":
                x = x[x["position"].astype(str).str.upper().isin(["RB", "FB"])].copy()
            x = x.sort_values(["pid", "season", "week", "gid"]).reset_index(drop=True)
            gb = x.groupby("pid", sort=False)
            x["prior_n"] = gb.cumcount()
            x["prior_mean"] = gb[stat].transform(lambda s: s.shift(1).expanding(min_periods=3).mean())
            x["prior_sd"] = gb[stat].transform(lambda s: s.shift(1).expanding(min_periods=3).std(ddof=1))
            x = x[(x["prior_n"] >= 5) & x["prior_mean"].notna()].copy()
            scale = 1.0 if market == "player_receptions" else 5.0
            x["line"] = np.round(x["prior_mean"] / scale) * scale + 0.5
            x["y"] = (pd.to_numeric(x[stat], errors="coerce") > x["line"]).astype(float)
            sd = x["prior_sd"].where(x["prior_sd"] > 1e-6, scale * 0.6)
            x["p_mkt"] = np.clip(norm.sf((x["line"] - x["prior_mean"]) / sd), 1e-4, 1 - 1e-4)
            x["market"] = market
            x["date"] = (x["season"].astype(int) * 100 + x["week"].fillna(0).astype(int)).astype(str)
            x["ladder_id"] = x["gid"] + "|" + x["market"] + "|" + x["pid"]
            x["gid"] = x["gid"].astype(str)
            x["halfspread"] = 0.0
            # causal features already in fs_nfl_dataset
            for c in ["targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
                      "receptions_ewm5", "receptions_ewm10", "receiving_yards_ewm5",
                      "receiving_yards_ewm10", "rushing_yards_ewm5", "rushing_yards_ewm10",
                      "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5",
                      "wopr_ewm5", "route_proxy_ewm5", "team_spread", "total_line",
                      "team_implied_total", "abs_spread", "dome", "wind_mph", "short_week",
                      "home_flag", "player_rest_days", "team_rest", "is_qb", "is_rb",
                      "is_wr", "is_te"]:
                x["ext_" + c] = pd.to_numeric(x[c], errors="coerce") if c in x.columns else np.nan
            x = add_ladder_features(x, "NFL", source="ext")
            rows.append(x)
        ext = pd.concat(rows, ignore_index=True)
        feats = ["ext_targets_ewm5", "ext_carries_ewm5", "ext_receptions_ewm5",
                 "ext_receiving_yards_ewm10", "ext_rushing_yards_ewm10", "ext_snap_pct_ewm5",
                 "ext_target_share_ewm5", "ext_wopr_ewm5", "ext_route_proxy_ewm5",
                 "ext_team_spread", "ext_total_line", "ext_abs_spread", "ext_home_flag",
                 "ext_player_rest_days", "ext_is_wr", "ext_is_rb", "ext_is_te"] + UNIV_FEATS
        folds_out = []
        for test_season in [2021, 2022, 2023, 2024, 2025]:
            tr = ext[ext["season"] < test_season].copy()
            te = ext[ext["season"] == test_season].copy()
            if len(tr) < 200 or len(te) < 50:
                continue
            for model in ["GLOBAL_RQS", "RQS_CDF_FEAT"]:
                if model == "RQS_CDF_FEAT":
                    f = list(dict.fromkeys(["market_code"] + feats))
                    tr2, te2 = tr.copy(), te.copy()
                    mo = list(stat_map.keys())
                    tr2["market_code"] = tr2["market"].map({m: i for i, m in enumerate(mo)}).fillna(0)
                    te2["market_code"] = te2["market"].map({m: i for i, m in enumerate(mo)}).fillna(0)
                else:
                    f = feats
                    tr2, te2 = tr, te
                tr_p = prepare_cell_df(tr2, f)
                te_p = prepare_cell_df(te2, f)
                mdl = LadderModel(model, f, seed=next_seed()).fit(tr_p)
                p = mdl.predict(te_p)
                y = te_p["y"].to_numpy(float)
                pm = te_p["p_mkt"].to_numpy(float)
                ok = np.isfinite(p) & np.isfinite(pm) & np.isfinite(y)
                if ok.sum() < MIN_CELL_N:
                    continue
                pm2 = np.clip(p[ok], 1e-6, 1 - 1e-6)
                pb2 = np.clip(pm[ok], 1e-6, 1 - 1e-6)
                y2 = y[ok]
                br = float(np.mean((pm2 - y2) ** 2) - np.mean((pb2 - y2) ** 2))
                ll = float(np.mean(-(y2 * np.log(pm2) + (1 - y2) * np.log(1 - pm2))) -
                           np.mean(-(y2 * np.log(pb2) + (1 - y2) * np.log(1 - pb2))))
                folds_out.append(dict(fold=f"T{test_season}", model=model, n=int(ok.sum()),
                                      d_brier=br, d_ll=ll))
        return {
            "status": "diagnostic_only", "n_rows": int(len(ext)), "folds": folds_out,
            "note": ("No real NFL prop odds exist locally before 2023-09; pseudo-line = causal "
                     "prior expanding mean rounded to market tick + 0.5, baseline p0 = causal "
                     "normal survival from prior mean/sd. Outcome-only diagnostic, not gate-eligible."),
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


# ---------------------------------------------------------------------------
# Report + MASTER append
# ---------------------------------------------------------------------------
def top_score_rows(tests, kind, n=12):
    ts = [t for t in tests if t.get("kind") == kind and t.get("q_bh") is not None]
    ts = sorted(ts, key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9,
                                   t.get("p_value") if t.get("p_value") is not None else 9,
                                   (t.get("d_brier") if t.get("d_brier") is not None else 9)))
    return ts[:n]


def hist_summary_rows(res):
    rows = []
    tests = res["tests"]
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fold in ["F1", "F2"]:
            cand = [t for t in tests if t.get("kind") == "score" and t.get("sport") == sport
                    and t.get("fold") == fold and t.get("q_bh") is not None]
            if not cand:
                continue
            b = min(cand, key=lambda t: (t.get("d_brier") if t.get("d_brier") is not None else 9,
                                         t.get("p_value") if t.get("p_value") is not None else 9))
            rows.append([sport, fold, f"{b.get('market')}/{b.get('model')}", b.get("n"),
                         fmt(b.get("d_brier")), fmt(b.get("d_ll")), fmt(b.get("q_bh"))])
    return rows


def build_report(res):
    A = []
    g = res["gates"]
    cov = res["f3_coverage"]
    A.append(f"# {STUDY}: Monotonic Rational-Quadratic Spline CDF Network for Cross-Rung Kalshi Ladder Consistency")
    A.append("")
    A.append(f"- **Study:** {STUDY} — research only, zero live wiring, read-only inputs, no bets/APIs/secrets, no git commit/push.")
    A.append(f"- **Verdict:** **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
             f"B1-only proxy EDGE={g['proxy_EDGE_if_hist_Kalshi_mid_were_available']}, "
             f"proxy DEPLOYABLE={g['proxy_DEPLOYABLE_if_hist_Kalshi_mid_were_available']}).")
    A.append(f"- **Hypothesis:** a monotone rational-quadratic spline CDF anchored to market-implied "
             f"location/scale, conditioned on causal pre-tip ladder/PBP features, predicts all rungs of "
             f"a ladder jointly without quantile crossing and beats B1_market_close and Kalshi mid on F1/F2/F3.")
    A.append(f"- **Seed/Bootstrap:** seed={res['seed']}, B={res['B']} game- and ET-date-clustered bootstrap; "
             f"BH/Holm multiplicity across all formal cells.")
    A.append("")
    A.append("## 1. Data & Guardrails")
    A.append(f"- **F3 coverage audit (quote_time_log + results.jsonl, ET slate_date):** legs={cov.get('legs'):,}, "
             f"tickers={cov.get('tickers'):,}, games={cov.get('games'):,}, ET dates={cov.get('et_dates')}, "
             f"window {cov.get('dmin')}..{cov.get('dmax')}, gate={cov.get('coverage_gate')} (require >=15 dates and >=23k legs).")
    A.append(f"- **Featured F3 ladder panel:** yes-tickers={res['f3_panel_audit'].get('featured_tickers', 0):,}, "
             f"games={res['f3_panel_audit'].get('featured_games', 0):,}, ET dates={res['f3_panel_audit'].get('featured_et_dates', 0)}, "
             f"ladders={res['f3_panel_audit'].get('ladder_summary', {}).get('ladders', 0):,}, "
             f"median rungs={fmt(res['f3_panel_audit'].get('ladder_summary', {}).get('median_rungs', 0), 2)}.")
    A.append(f"- **Historical real-vig panels (zero translated_main_fair used):** " +
             "; ".join(f"{sp} rows={res['hist_audits'][sp].get('featured_rows', 0):,} "
                       f"ladders={res['hist_audits'][sp].get('ladders', 0):,} "
                       f"multi_rung={res['hist_audits'][sp].get('multi_rung_ladders', 0):,}"
                       for sp in ["NBA", "NHL", "NFL", "NCAAB"]))
    A.append(f"- **Nov 28-29 excluded:** yes; **ET slate_date joins:** yes (UTC -> America/New_York); "
             f"**real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP/scalar excluded):** yes.")
    A.append("")
    A.append("## 2. Ladder Shape & Cross-Rung Monotonicity Audit")
    A.append("- Market quotes contain non-monotone rungs (especially stale NFL alt-line book fair):")
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        au = res["hist_audits"][sp]
        A.append(f"  - {sp} hist: non-monotone rung rate={fmt(au.get('nonmono_rung_rate'), 4)}, "
                 f"outlier |resid|>=0.20 rate={fmt(au.get('outlier_rung_rate'), 4)}")
    A.append(f"  - F3: non-monotone rung rate={fmt(res['f3_panel_audit'].get('nonmono_rung_rate'), 4)}, "
             f"outlier rung rate={fmt(res['f3_panel_audit'].get('outlier_rung_rate'), 4)}")
    A.append(f"- **Model monotonicity guarantee:** every rung of a ladder shares the same monotone RQS map; "
             f"observed cross-rung model violation rate on F3 = {fmt(res['monotonicity_check'].get('f3_model_violation_rate'), 6)} "
             f"(n_ladders={res['monotonicity_check'].get('n_ladders_checked', 0):,}).")
    A.append("")
    A.append("## 3. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)")
    A.append("- Best cell per sport/fold (all_yes population, real-vig fair baseline):")
    A.append("")
    A.append("| Sport | Fold | Market/Model | n | dBrier | dLogLoss | BH q |")
    A.append("|---|---|---|---:|---:|---:|---:|")
    for r in res["hist_summary"]:
        A.append("| " + " | ".join(str(x) for x in r) + " |")
    A.append("")
    A.append(f"- F1 B1 pass={g['hist_pass_F1_B1']}, F2 B1 pass={g['hist_pass_F2_B1']}, "
             f"matched F1&F2 specs={len(g['matched_hist_specs'])}; historical Kalshi mid available="
             f"{g['historical_kalshi_mid_available']} (local inputs lack it) => strict both-baseline hist pass=False.")
    A.append(f"- Top formal historical score cells:")
    for t in top_score_rows(res["tests"], "score", 10):
        A.append(f"  - {t['id']}: n={t['n']} dBrier={fmt(t.get('d_brier'))} dLL={fmt(t.get('d_ll'))} "
                 f"CI_gid_br={fmt_ci(t.get('ci_gid_brier'))} CI_date_br={fmt_ci(t.get('ci_date_brier'))} q={fmt(t.get('q_bh'))}")
    A.append("")
    A.append("## 4. F3 Dec-2026 Real Kalshi Asks: Kalshi-Mid Score & Taker ROI")
    A.append(f"- F3 score pass vs Kalshi mid={g['f3_score_mid_pass']} ({g['n_f3_score_pass']} passing tests); "
             f"real-ask taker ROI pass={g['f3_roi_pass']} ({g['n_f3_roi_pass']} passing cells).")
    A.append("- Best F3 score cells vs Kalshi mid:")
    for t in top_score_rows(res["tests"], "score_f3", 10):
        A.append(f"  - {t['id']}: n={t['n']} dBrier={fmt(t.get('d_brier'))} dLL={fmt(t.get('d_ll'))} "
                 f"CI_gid_br={fmt_ci(t.get('ci_gid_brier'))} q={fmt(t.get('q_bh'))}")
    A.append("- Best F3 taker ROI cells:")
    roi_sorted = sorted([t for t in res["tests"] if t.get("kind") == "roi" and t.get("roi") is not None],
                        key=lambda t: (-(t.get("roi") if t.get("roi") is not None else -9)))[:10]
    for t in roi_sorted:
        A.append(f"  - {t['id']}: n={t['n']} roi={pct(t.get('roi'))} "
                 f"CI_gid={pct_ci(t.get('ci_gid'))} CI_date={pct_ci(t.get('ci_date'))} q={fmt(t.get('q_bh'))}")
    A.append("")
    A.append("## 5. Outlier-Rung / Monotonicity Diagnostics")
    oa = res.get("outlier_analysis", {})
    A.append(f"- Historical outlier-rung subset score (primary model vs B1, descriptive) keys: "
             f"{json.dumps(oa.get('hist_outlier_cells', []))[:1200]}")
    A.append(f"- F3 outlier-rung population score cells: {json.dumps(oa.get('f3_outlier_cells', []))[:1200]}")
    A.append("")
    A.append("## 6. Maker Fill-Conditional Simulation (diagnostic; shadow dates < 15)")
    mk = res.get("maker", {})
    A.append(f"- shadow_cache_rows={mk.get('shadow_cache_rows')}, shadow_dates={len(mk.get('shadow_dates', []) or [])}, "
             f"matched_arms={mk.get('n_maker_arms_matched')}; maker_as_pass={g['maker_as_pass']}.")
    for a in (mk.get("arms", []) or [])[:8]:
        A.append(f"  - {a.get('arm')}: matched={a.get('n_matched')}/{a.get('n_trades')} "
                 f"n_fill_bid={a.get('n_fill_bid')} adv_bid={fmt(a.get('adverse_vs_all_bid'))} "
                 f"roi_fill_bid={pct(a.get('roi_fill_bid'))} | n_fill_1c={a.get('n_fill_bid1c')} "
                 f"adv_1c={fmt(a.get('adverse_vs_all_bid1c'))} roi_fill_1c={pct(a.get('roi_fill_bid1c'))}")
    A.append("")
    A.append("## 7. Gates, Why It Missed, Next Hypothesis")
    A.append(f"- Formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_0_05']}, "
             f"Holm<=0.05={res['multiplicity']['n_holm_0_05']}.")
    A.append(f"- **Why it missed:** {res.get('why_it_missed')}")
    A.append(f"- **Next hypothesis:** {res.get('next_hypothesis')}")
    A.append("- **Limitations:**")
    for l in res.get("limitations", []):
        A.append(f"  - {l}")
    A.append("")
    A.append("## 8. Verification & Artifacts")
    fe = res.get("frozen_evaluator", {})
    A.append(f"- frozen_evaluator rows={fe.get('preds_rows')} metrics={json.dumps(fe.get('metrics', {}))}")
    A.append(f"- blind_recompute result={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}")
    A.append(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`; "
             f"temporary prediction CSVs deleted; no raw prediction dumps retained.")
    A.append(f"- Runtime: {res.get('runtime_sec', 0):.1f}s.")
    return "\n".join(A) + "\n"


def append_master_summary(res):
    L = []
    L.append(f"## FBQ-605 verified summary (2026-12-25)")
    L.append(f"1. **Verdict: {res['gates']['verdict']}** (EDGE={res['gates']['EDGE']}, "
             f"DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']}); monotone rational-quadratic spline CDF "
             f"network anchored to market-implied location/scale tested across full Kalshi/NFL/NHL/NBA ladders; "
             f"formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_0_05']}, "
             f"Holm<=0.05={res['multiplicity']['n_holm_0_05']}; B=2000 gid/ET-date clustered bootstrap.")
    L.append(f"2. **Data/coverage:** F3 quote_time_log+results Dec-2026 coverage gate={res['f3_coverage'].get('coverage_gate')} "
             f"(legs={res['f3_coverage'].get('legs'):,}, tickers={res['f3_coverage'].get('tickers'):,}, "
             f"ET dates={res['f3_coverage'].get('et_dates')}); F3 featured ladder panel yes-tickers="
             f"{res['f3_panel_audit'].get('featured_tickers', 0):,} over {res['f3_panel_audit'].get('featured_et_dates', 0)} "
             f"ET dates/ladders={res['f3_panel_audit'].get('ladder_summary', {}).get('ladders', 0):,}; hist rows "
             + ", ".join(f"{sp}={res['hist_audits'][sp].get('featured_rows', 0):,}" for sp in ['NBA','NHL','NFL','NCAAB'])
             + f" (zero translated_main_fair used; Nov28-29 excluded; ET slate_date joins).")
    L.append(f"3. **F1/F2 OOS vs B1_market_close:** matched F1&F2 specs={len(res['gates']['matched_hist_specs'])}, "
             f"F1 pass={res['gates']['hist_pass_F1_B1']}, F2 pass={res['gates']['hist_pass_F2_B1']}; historical "
             f"Kalshi mid available=False => strict both-baseline pass=False; best hist cells="
             f"{json.dumps(res.get('hist_summary', [])[:5])}; market non-monotone rung rate hist="
             f"{ {sp: round(res['hist_audits'][sp].get('nonmono_rung_rate', 0), 4) for sp in ['NBA','NHL','NFL','NCAAB']} }.")
    L.append(f"4. **F3 real Kalshi asks/outliers/maker:** Kalshi-mid score pass={res['gates']['f3_score_mid_pass']} "
             f"({res['gates']['n_f3_score_pass']} tests); real-ask taker ROI pass={res['gates']['f3_roi_pass']} "
             f"({res['gates']['n_f3_roi_pass']} cells); model cross-rung violation rate="
             f"{res['monotonicity_check'].get('f3_model_violation_rate')}; outlier |resid|>=0.20 rung rate F3="
             f"{round(res['f3_panel_audit'].get('outlier_rung_rate', 0), 4)}; maker shadow dates="
             f"{res['gates']['maker_shadow_dates']} (<15 diagnostic) matched arms={res.get('maker', {}).get('n_maker_arms_matched')}; "
             f"frozen_eval n={res.get('frozen_evaluator', {}).get('preds_rows')} "
             f"brier={res.get('frozen_evaluator', {}).get('metrics', {}).get('brier')} "
             f"blind={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}.")
    L.append(f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; "
             f"zero translated_main_fair/real-vig consensus_main NBA + book_contract NFL/NHL + book_game_contract NCAAB; "
             f"Dec-2026 F3 real Kalshi asks spread<=0.05 exact ceil fees DNP/scalar excluded; ET slate_date joins; "
             f"maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L); temp preds deleted; "
             f"no SQLite opened/written, no live wiring/API/secrets/bets/git push.")
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(L) + "\n")


# ---------------------------------------------------------------------------
# Monotonicity verification & outlier descriptions
# ---------------------------------------------------------------------------
def monotonicity_check(f3, f3_preds):
    if f3 is None or len(f3) == 0:
        return {"f3_model_violation_rate": None, "n_ladders_checked": 0}
    p_use = np.full(len(f3), np.nan, float)
    for sport in sorted(f3["sport"].unique()):
        sm = (f3["sport"] == sport).to_numpy()
        preds = f3_preds.get(sport, {})
        for market in F3_MARKETS.get(sport, []):
            arr = preds.get(("RQS_CDF_CREATIVE", market))
            if arr is not None:
                sel = sm & (f3["market"].astype(str).to_numpy() == market) & np.isfinite(arr)
                p_use[sel] = arr[sel]
        pool = preds.get(("RQS_CDF_CREATIVE", "POOLED"))
        if pool is not None:
            sel = sm & np.isfinite(pool) & ~np.isfinite(p_use)
            p_use[sel] = pool[sel]
    d = pd.DataFrame({"ladder_id": f3["ladder_id"].astype(str),
                      "line": f3["line"].to_numpy(float),
                      "p": p_use, "p_anchor": f3["p_anchor"].to_numpy(float)})
    d = d[np.isfinite(d["p"])].sort_values(["ladder_id", "line"])
    d["prev_p"] = d.groupby("ladder_id")["p"].shift(1)
    d["prev_line"] = d.groupby("ladder_id")["line"].shift(1)
    diff_l = (d["line"] - d["prev_line"]).to_numpy(float)
    diff_p = (d["p"] - d["prev_p"]).to_numpy(float)
    # market-style YES threshold: higher line => lower probability expected
    viol = np.isfinite(diff_l) & (np.abs(diff_l) > 1e-9) & (diff_l > 0) & (diff_p > 1e-7)
    n_pairs = int((np.isfinite(diff_l) & (np.abs(diff_l) > 1e-9)).sum())
    return {
        "f3_model_violation_rate": float(viol.sum() / max(n_pairs, 1)),
        "n_pairs": n_pairs,
        "n_violations": int(viol.sum()),
        "n_ladders_checked": int(d["ladder_id"].nunique()),
    }


def outlier_analysis(tests):
    hist_out = [t for t in tests if t.get("kind") == "score_f3" and t.get("population") == "outlier_rungs"]
    hist_out = sorted(hist_out, key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9))[:8]
    f3_out = [t for t in tests if t.get("kind") == "roi" and t.get("policy") == "fade_market_vs_anchor"]
    f3_out = sorted(f3_out, key=lambda t: (-(t.get("roi") if t.get("roi") is not None else -9)))[:8]
    id_rows = lambda arr: [{"id": t["id"], "n": t["n"], "d_brier": t.get("d_brier"),
                            "d_ll": t.get("d_ll"), "q_bh": t.get("q_bh"),
                            "roi": t.get("roi"), "ci_gid": t.get("ci_gid"),
                            "ci_date": t.get("ci_date")} for t in arr]
    return {"f3_outlier_score_cells": id_rows(hist_out), "f3_outlier_roi_cells": id_rows(f3_out)}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start; B={B_BOOT}, seed={SEED}, smoke={SMOKE}")
    res_map, res_counts = load_results_map()
    log(f"results map: binary={len(res_map):,}, counts={res_counts}")
    f3_cov = audit_f3_coverage(res_map)
    log(f"F3 coverage: legs={f3_cov['legs']:,} tickers={f3_cov['tickers']:,} "
        f"ET dates={f3_cov['et_dates']} gate={f3_cov['coverage_gate']}")

    panels = {}
    hist_audits = {}
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        panels[sp], hist_audits[sp] = load_hist_panel(sp)

    f3, f3_panel_audit = build_f3_panel(res_map)
    combined_dates = sorted(f3["date"].astype(str).unique().tolist()) if len(f3) else []
    f3_cov["featured_et_dates"] = len(combined_dates)
    f3_cov["featured_tickers"] = int(len(f3))
    f3_cov["featured_games"] = int(f3["gid"].nunique()) if len(f3) else 0
    f3_cov["coverage_gate"] = bool(f3_cov.get("et_dates", 0) >= 15 and
                                   f3_cov.get("legs", 0) >= 23000 and
                                   len(combined_dates) >= 15)
    log(f"F3 featured panel: tickers={len(f3):,} dates={len(combined_dates)} gate={f3_cov['coverage_gate']}")

    if SMOKE:
        log("SMOKE mode: train one NFL F1 cell and one F3 NBA cell ...")
        tr = panels["NFL"][(panels["NFL"]["season"] == "2023-24") & (panels["NFL"]["market"] == "player_reception_yds")]
        te = panels["NFL"][(panels["NFL"]["season"] == "2024-25") & (panels["NFL"]["market"] == "player_reception_yds")]
        feats = _sport_feats("NFL", creative=False)
        t0 = time.time()
        rec = add_hist_score_test(panels["NFL"], "NFL", "F1_test", "player_reception_yds",
                                  "RQS_CDF_FEAT", feats, ["2023-24"], "2024-25")
        log(f"SMOKE hist fit time={time.time()-t0:.1f}s rec={{k:rec.get(k) for k in ['n','d_brier','d_ll','p_value']}}")
        print(json.dumps(sanitize(rec), indent=1)[:1500])
        return

    # --- historical OOS tests ---
    run_hist_all(panels)

    # --- F3 final predictions ---
    f3_preds = {}
    for sport in ["NBA", "NHL", "NCAAB"]:
        f3s = f3[f3["sport"] == sport] if len(f3) else f3
        if f3s is None or len(f3s) == 0:
            f3_preds[sport] = {}
            continue
        f3s = f3s.copy()
        hist = panels[sport]
        n_total = len(f3)
        f3_preds[sport] = {}
        n_arr = 0
        for market in F3_MARKETS[sport] + ["POOLED"]:
            out = train_final_predict_f3(sport, hist, f3s, market)
            for (model, mk), (p_arr, idx) in out.items():
                arr_full = _fill_f3_pred_array(n_total, idx.astype(int), p_arr)
                f3_preds[sport][(model, mk)] = arr_full
                n_arr += 1
        log(f"  F3 preds {sport} done ({n_arr} model/market arrays)")

    # --- F3 tests ---
    f3_score, f3_roi, arm_store = run_f3_all(f3, f3_preds)

    # --- maker sim ---
    maker = run_maker_sim(arm_store)

    # --- multiplicity / gates ---
    mult = apply_multiplicity()
    gates = compute_gates(maker, f3_cov, len(combined_dates))

    # --- monotonicity check / outlier analysis ---
    mono = monotonicity_check(f3, f3_preds)
    outan = outlier_analysis(TESTS)
    log(f"monotonicity check: {mono}")

    # --- frozen eval ---
    frozen_eval, blind = run_frozen_eval(f3, f3_preds)

    # --- NFL extended diagnostic ---
    nfl_ext = run_nfl_extended_diagnostic() if not SMOKE else {"status": "skipped_smoke"}

    # --- historical outlier descriptive (primary model on outlier rungs) ---
    hist_outlier_cells = []
    for t in TESTS:
        if t.get("kind") == "score" and t.get("family") == "hist_score" and t.get("model") == "RQS_CDF_CREATIVE":
            hist_outlier_cells.append({"id": t["id"], "n": t["n"], "d_brier": t.get("d_brier"),
                                       "d_ll": t.get("d_ll"), "q_bh": t.get("q_bh")})
    outan["hist_outlier_cells"] = sorted(
        hist_outlier_cells,
        key=lambda x: (x["q_bh"] if x["q_bh"] is not None else 9))[:12]

    hist_summary = hist_summary_rows({"tests": TESTS})
    # why / next
    why = (
        f"Strict EDGE/DEPLOYABLE gate requires beating BOTH B1_market_close and Kalshi mid on F1 and F2; "
        f"local allowed inputs have no historical Kalshi mid (historical_kalshi_mid_available=False), so the "
        f"strict historical both-baseline requirement cannot be satisfied. B1-only matched F1&F2 specs={len(gates['matched_hist_specs'])}, "
        f"F3 Kalshi-mid score pass={gates['f3_score_mid_pass']} ({gates['n_f3_score_pass']} tests), "
        f"F3 real-ask taker ROI pass={gates['f3_roi_pass']} ({gates['n_f3_roi_pass']} cells). "
        f"Market ladders contain stale/non-monotone rungs (NFL hist non-monotone rate={hist_audits['NFL'].get('nonmono_rung_rate', 0):.3f}), "
        f"but smoothing/recalibration did not clear BH-controlled clustered profit gates on F3 real asks."
    )
    next_hyp = (
        "Build a matched historical Kalshi quote cache for 2023-25 (if legally available) so the strict both-baseline "
        "gate can be evaluated; in the meantime test the monotone RQS CDF as a pure outlier-rung veto on the "
        "stale NFL alt-line book panel and on F3 ladders with >=4 rungs, using player-level PBP context that "
        "transfers into Dec-2026 (serve-model disagreement, injury/projection features) trained on chronological "
        "Oct-Nov 2026 snapshots strictly before each Dec-2026 test date."
    )
    limitations = [
        "Historical Kalshi mid does not exist in local allowed inputs; F1/F2 calibration gates test vs real-vig B1_market_close (NBA consensus_main fair!=ask; NHL/NFL book_contract; NCAAB book_game_contract). F3 tests vs real Kalshi mid and real asks.",
        "NCAAB historical book_game_contract odds start in 2024-25, so NCAAB has F2 only (no F1); NBA/NCAAB historical ladders are single-line (over/under both sides) so multi-rung smoothing only applies to NFL/NHL historical and all F3 ladders.",
        "F3 models train only on historical seasons; F3-only quote features (served model_p, proj_minutes, injury_status, volume/OI) are not used by the formal model to avoid training/prediction mismatch; NCAAB maps served model prob to historical f_p_model.",
        "NFL F3 settled results are absent in local results.jsonl; NFL is evaluated on F1/F2 real-vig book_contract folds plus a 2020-2025 chronological pseudo-line outcome-only diagnostic (not gate-eligible).",
        "Maker shadow cache covers 10 ET dates (<15), so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.",
        "Outlier rungs use a fixed pre-specified |logit residual|>=0.20 threshold; no threshold tuning on F3 test outcomes.",
        "F3 feature context for NBA/NHL player props relies on ladder-shape/quote features because 2026-27 player feature parquets are not joined; NCAAB joins pregame fs_ncaab_features where game_id is present.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-605 monotone rational-quadratic spline CDF network anchored to market-implied location/scale across full ladders",
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        multiplicity=mult, f3_coverage=f3_cov, f3_panel_audit=f3_panel_audit,
        results_counts=res_counts, hist_audits=hist_audits,
        hist_summary=hist_summary, nfl_extended=nfl_ext,
        monotonicity_check=mono, outlier_analysis=outan,
        maker=maker, frozen_evaluator=frozen_eval, blind_recompute=blind,
        tests=TESTS, why_it_missed=why, next_hypothesis=next_hyp,
        limitations=limitations,
        artifacts={"script": f"{STEM}.py", "json": f"{STEM}.json", "report": f"{STEM}.md",
                   "master_findings_append": True},
        runtime_sec=float(time.time() - T0),
    )
    safe = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe, fh, indent=1)
    report = build_report(safe)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(report)
    append_master_summary(safe)
    # disk hygiene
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
    log(f"DONE verdict={safe['verdict']} EDGE={safe['gates']['EDGE']} "
        f"DEPLOYABLE_FIX={safe['gates']['DEPLOYABLE_FIX']} runtime={safe['runtime_sec']:.1f}s")
    print(json.dumps({
        "verdict": safe["verdict"], "gates": safe["gates"],
        "multiplicity": safe["multiplicity"],
        "f3_coverage_gate": safe["f3_coverage"].get("coverage_gate"),
        "hist_summary": safe["hist_summary"],
        "monotonicity_check": safe["monotonicity_check"],
        "frozen_eval": safe["frozen_evaluator"].get("metrics"),
        "blind": (safe.get("blind_recompute") or {}).get("result") if isinstance(safe.get("blind_recompute"), dict) else None,
    }, indent=1))


if __name__ == "__main__":
    main()
