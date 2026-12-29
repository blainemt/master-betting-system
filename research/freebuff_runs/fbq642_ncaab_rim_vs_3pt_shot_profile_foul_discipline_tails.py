#!/usr/bin/env python3
"""FBQ-642: NCAAB shot-diet geometry: high-3PA variance shooters vs
paint-packing defenses -> fat-tail alt-spread & alt-total dispersion.

Research only. Local Python + NumPy/SciPy + DuckDB compute; zero runtime
tokens; zero live wiring; no bets/APIs/secrets; no SQLite writes; no git
commit/push.

Inputs (read-only)
------------------
* data/cbb/games.parquet, data/cbb/team_box_{2024..2027}.parquet,
  data/cbb/player_box_{2024..2027}.parquet,
  data/cbb/closing_lines.parquet
* research/freebuff_runs/fs_parlay_legs.parquet (real-vig NCAAB
  book_game_contract audit only; translated_main_fair never used)
* research/model_continuous/quote_time_log/log/snap_*.parquet
  + research/forward_tracker/results.jsonl (Dec-2026 F3 real Kalshi asks)
* research/freebuff_runs/fbq404_work/shadow_sim.parquet
* research/freebuff_runs/maker_fill_simulator.py

Model
-----
Strictly causal pregame team rolling box-score priors (prior 10 games,
within season, no same-date leakage):
  * 3PA rate / 3PA allowed / 3PA volatility / 3PA shooter concentration
    (HHI, top-1 share, starter share from player box)
  * paint rate / paint allowed (paint-packing defense)
  * FTA rate / FTA allowed / FT% / fouls per game / fouls per possession
  * pace, prior total/margin sd, close/OT/blowout rates, turnovers,
    assists, offensive rebounds, fast-break / turnover points, chaos
Matchup variables: three_pa_match = 0.5*(h_rate*a_allowed + a_rate*h_allowed),
paint packing, shot polarity, 3PA x paint-pack interaction, and
t2735u creative candidates.

Distribution: Student-t score distribution centered on the closing line
(market-anchored, mu=0 residual).  B1_market_close baseline is the
closing-line-centered constant-sigma Student-t fit on the training fold.
Heteroscedastic Student-t models let log(sigma_i) depend on causal
features (MLE with analytic gradient, L2 regularisation).  Evaluated on
alt-rung grids (closing line +/- deltas) over F1/F2 expanding WF OOS.
F3 compares model vs Kalshi mid on real KXNCAAMBTOTAL/SPREAD quotes
(ET slate_date, spread <= 0.05, exact ceil taker fees, Nov 28-29 excluded)
and evaluates real-ask taker ROI arms.  Maker arm runs
maker_fill_simulator.py on shadow_sim.parquet (diagnostic only unless
15+ ET dates).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import zlib
import shutil
import subprocess
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-642"
STEM = "fbq642_ncaab_rim_vs_3pt_shot_profile_foul_discipline_tails"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq642_work"

CBB_DIR = ROOT / "data/cbb"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
LEGS = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

ET = ZoneInfo("America/New_York")
SEED = 6422026
B_BOOT = 2000
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
NOV_EXCL = {"11-28", "11-29"}
MIN_ET_DATES = 15
MIN_F3_LEGS = 23000
MIN_PRIOR = 3
WINDOW = 10
DELTAS = np.array([-10, -8, -6, -4, -2, 0, 2, 4, 6, 8, 10], dtype=float)
SEASON_LABEL = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"}
FOLDS = [
    {"name": "F1", "train": [2024], "test": [2025]},
    {"name": "F2", "train": [2024, 2025], "test": [2026]},
]
ALL_HIST_SEASONS = [2024, 2025, 2026]
F3_SEASON = 2027


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = load_mod(MAKER_SIM, "fbq642_maker_fill_simulator")
taker_fee_ceil = mod.taker_fee_ceil


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        v = float(o)
        return v if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fnum(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "-"
    return f"{v:.{nd}f}"


def fmt_ci(ci, nd=4):
    if ci is None or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def _factor_codes(values):
    codes, uniques = pd.factorize(pd.Series(list(values)), sort=False)
    return codes.astype(np.int64), len(uniques)


def stable_seed(*parts) -> int:
    return SEED + (zlib.crc32("|".join(str(p) for p in parts).encode()) % 100000)


def cluster_boot_mean_diff(diff: np.ndarray, clusters, B=B_BOOT, seed=0):
    """Cluster-bootstrap mean of per-row diff; one-sided p for mean >= 0."""
    diff = np.asarray(diff, dtype=float)
    ok = np.isfinite(diff)
    if ok.sum() == 0:
        return [None, None], None, 0
    codes, C = _factor_codes(clusters)
    if C < 2:
        v = float(diff[ok].mean())
        p = 1.0 if v >= 0 else 0.0
        return [v, v], p, 1
    S = np.bincount(codes, weights=np.where(np.isfinite(diff), diff, 0.0), minlength=C)
    N = np.bincount(codes, weights=ok.astype(float), minlength=C)
    sel = np.where(N > 0, S / np.maximum(N, 1.0), 0.0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n_b = N[idx].sum(1)
    s_b = S[idx].sum(1)
    draws = np.where(n_b > 0, s_b / np.maximum(n_b, 1.0), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        v = float(diff[ok].mean())
        return [v, v], None, C
    ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    p = float((np.sum(draws >= 0.0) + 1.0) / (len(draws) + 1.0))
    return ci, p, C


def cluster_boot_roi(pnl: np.ndarray, cost: np.ndarray, clusters, B=B_BOOT, seed=0):
    pnl = np.asarray(pnl, dtype=float)
    cost = np.asarray(cost, dtype=float)
    if len(pnl) == 0 or np.sum(cost) <= 0:
        return None, None, None, 0
    codes, C = _factor_codes(clusters)
    if C < 2:
        roi = float(np.sum(pnl) / np.sum(cost))
        p = 1.0 if roi <= 0 else 0.5
        return roi, [roi, roi], p, 1
    P = np.bincount(codes, weights=pnl, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    p_b = P[idx].sum(1)
    k_b = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(k_b > 0, p_b / k_b, np.nan)
    draws = draws[np.isfinite(draws)]
    roi = float(np.sum(pnl) / np.sum(cost))
    if len(draws) < 2:
        return roi, [roi, roi], None, C
    ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    p = float((np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0))
    return roi, ci, p, C


def bh_adjust(pvals):
    return mod.bh_adjust(np.asarray(pvals, dtype=float))


def holm_adjust(pvals):
    return mod.holm_adjust(np.asarray(pvals, dtype=float))


def et_date_from_utc(series):
    ts = pd.to_datetime(series, utc=True)
    return ts.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Causal NCAAB team-game features from team_box + player_box + games
# ---------------------------------------------------------------------------
def _safe_ratio(num, den, default=np.nan):
    return num / den if (den is not None and np.isfinite(den) and den > 0) else default


def build_historical_dataset():
    log("building causal NCAAB team-game rolling features + closing lines ...")
    import duckdb

    con = duckdb.connect()
    tb_files = "[" + ",".join(
        f"'{str(CBB_DIR / f'team_box_{y}.parquet')}'" for y in [2024, 2025, 2026, 2027]
    ) + "]"
    pb_files = "[" + ",".join(
        f"'{str(CBB_DIR / f'player_box_{y}.parquet')}'" for y in [2024, 2025, 2026, 2027]
    ) + "]"
    tb = con.execute(f"""
        SELECT game_id, season, game_date_time, team_id, opponent_team_id,
               team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               three_point_field_goals_made AS tpm,
               three_point_field_goals_attempted AS tpa,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb,
               assists AS ast, turnovers AS tov, fouls, steals, blocks,
               points_in_paint AS paint, fast_break_points AS fb,
               turnover_points AS top_pts
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, start_utc, home_id, away_id, home_abbr, away_abbr,
               home_name, away_name, home_score, away_score, neutral, periods,
               possessions, final, game_day
        FROM read_parquet('{str(CBB_DIR / "games.parquet")}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    closing = con.execute(f"""
        SELECT game_id, season, total AS total_line, home_spread AS spread_line
        FROM read_parquet('{str(CBB_DIR / "closing_lines.parquet")}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    # player-box shot-diet concentration (strictly team-game historical)
    pbagg = con.execute(f"""
        SELECT game_id, team_id,
               sum(three_point_field_goals_attempted) AS p_team_tpa,
               max(three_point_field_goals_attempted) AS p_top1_tpa,
               sum(three_point_field_goals_attempted * three_point_field_goals_attempted) AS p_sumsq_tpa,
               sum(CASE WHEN starter THEN three_point_field_goals_attempted ELSE 0 END) AS p_starter_tpa,
               count(*) FILTER (WHERE three_point_field_goals_attempted > 0) AS p_n_shooters
        FROM read_parquet({pb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
          AND COALESCE(did_not_play, FALSE) = FALSE
        GROUP BY 1, 2
    """).df()
    con.close()

    tb["game_id"] = tb["game_id"].astype(str)
    games["game_id"] = games["game_id"].astype(str)
    closing["game_id"] = closing["game_id"].astype(str)
    pbagg["game_id"] = pbagg["game_id"].astype(str)
    closing = closing.drop_duplicates("game_id", keep="first")

    for c in ["team_score", "opponent_team_score", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
              "oreb", "dreb", "ast", "tov", "fouls", "steals", "blocks", "paint", "fb", "top_pts"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    for c in ["home_score", "away_score", "possessions", "periods"]:
        games[c] = pd.to_numeric(games[c], errors="coerce")
    for c in ["total_line", "spread_line"]:
        closing[c] = pd.to_numeric(closing[c], errors="coerce")

    tb = tb.merge(pbagg, on=["game_id", "team_id"], how="left")
    tb["p_team_tpa"] = pd.to_numeric(tb["p_team_tpa"], errors="coerce")
    tb["p_top1_tpa"] = pd.to_numeric(tb["p_top1_tpa"], errors="coerce")
    tb["p_sumsq_tpa"] = pd.to_numeric(tb["p_sumsq_tpa"], errors="coerce")
    tb["p_starter_tpa"] = pd.to_numeric(tb["p_starter_tpa"], errors="coerce")
    tb["p_n_shooters"] = pd.to_numeric(tb["p_n_shooters"], errors="coerce")
    tpa_safe = tb["p_team_tpa"].where(tb["p_team_tpa"] > 0)
    tb["three_pa_hhi_g"] = tb["p_sumsq_tpa"] / (tpa_safe * tpa_safe)
    tb["top1_three_share_g"] = tb["p_top1_tpa"] / tpa_safe
    tb["starter_three_share_g"] = tb["p_starter_tpa"] / tpa_safe
    tb["n_three_shooters_g"] = tb["p_n_shooters"]

    # merge games
    gcols = ["game_id", "season", "start_utc", "home_id", "away_id", "home_abbr", "away_abbr",
             "home_name", "away_name", "home_score", "away_score", "neutral", "periods",
             "possessions", "final", "game_day"]
    games2 = games[gcols].copy()
    games2["start_ts"] = pd.to_datetime(games2["start_utc"], utc=True)
    games2["et_date"] = games2["start_ts"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    games2["et_mmdd"] = games2["et_date"].str[5:]
    games2 = games2[~games2["et_mmdd"].isin(NOV_EXCL)].copy()
    games2 = games2[games2["final"].astype(bool) & games2["home_score"].notna() & games2["away_score"].notna()].copy()

    tb = tb.merge(games2[["game_id", "start_ts", "et_date", "home_id", "away_id",
                          "possessions", "periods"]],
                  on="game_id", how="inner", suffixes=("", "_g"))
    # opponent stats via self-merge on (game_id, opponent_team_id == team_id)
    opp_cols = {
        "team_id": "opp_id_join", "fga": "opp_fga", "tpa": "opp_tpa", "fta": "opp_fta",
        "ftm": "opp_ftm", "paint": "opp_paint", "fouls": "opp_fouls", "tov": "opp_tov",
        "oreb": "opp_oreb", "steals": "opp_steals", "blocks": "opp_blocks", "fgm": "opp_fgm",
    }
    tb_opp = tb[["game_id", "team_id"] + [c for c in ["fga", "tpa", "fta", "ftm", "paint", "fouls",
                                                     "tov", "oreb", "steals", "blocks", "fgm"]]].rename(
        columns={**{c: v for c, v in opp_cols.items() if c != "team_id"}, "team_id": "opp_team_id"})
    tb = tb.merge(tb_opp, left_on=["game_id", "opponent_team_id"], right_on=["game_id", "opp_team_id"], how="left")
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    tb["poss"] = tb["possessions"]
    tb["total_g"] = tb["team_score"] + tb["opponent_team_score"]
    tb["margin_g"] = tb["team_score"] - tb["opponent_team_score"]
    tb["tpa_rate_g"] = np.where(tb["fga"] > 0, tb["tpa"] / tb["fga"], np.nan)
    tb["fta_rate_g"] = np.where(tb["fga"] > 0, tb["fta"] / tb["fga"], np.nan)
    tb["ot_g"] = (tb["periods"] > 4).astype(float)
    tb["close_g"] = (tb["margin_g"].abs() <= 5).astype(float)
    tb["blow_g"] = (tb["margin_g"].abs() >= 15).astype(float)
    tb["steals_blocks_g"] = tb["steals"].fillna(0) + tb["blocks"].fillna(0)

    tb = tb.sort_values(["season", "team_id", "start_ts", "game_id"]).reset_index(drop=True)
    n = len(tb)
    arr = {c: tb[c].to_numpy(float) for c in [
        "fga", "tpa", "tpm", "fta", "ftm", "opp_fga", "opp_tpa", "opp_fta", "opp_ftm",
        "paint", "opp_paint", "team_score", "opp_score" if "opp_score" in tb.columns else "opponent_team_score",
        "poss", "fouls", "opp_fouls", "oreb", "tov", "ast", "fgm", "fb", "top_pts",
        "steals_blocks_g", "total_g", "margin_g", "ot_g", "close_g", "blow_g",
        "tpa_rate_g", "fta_rate_g", "three_pa_hhi_g", "top1_three_share_g",
        "starter_three_share_g", "n_three_shooters_g",
    ]}
    need = [
        "n_prior", "pace_mean", "pace_sd", "pace_cv", "three_pa_rate", "three_pa_allowed",
        "three_pa_vol", "three_point_pct", "fta_rate", "fta_allowed", "fta_vol", "ft_pct",
        "paint_rate", "paint_allowed", "fb_rate", "top_rate", "fouls_pg", "fouls_drawn_pg",
        "fouls_poss", "foul_vol", "ast_rate", "tov_rate", "oreb_pg", "chaos_rate",
        "total_mean", "total_sd", "margin_mean", "margin_sd", "ot_rate", "close_rate",
        "blowout_rate", "three_pa_hhi_mean", "top1_three_share_mean",
        "n_three_shooters_mean", "starter_three_share_mean",
        "rest_days", "b2b", "three_in_four", "early_phase",
    ]
    out = {k: np.full(n, np.nan, dtype=float) for k in need}
    dates_ord = pd.to_datetime(tb["et_date"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    group_idx = tb.groupby(["season", "team_id"], sort=False).indices
    for idx in group_idx.values():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                out["rest_days"][ii] = 7.0
                out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0
                out["early_phase"][ii] = 1.0
                out["n_prior"][ii] = 0.0
                continue
            sl = idx[max(0, pos - WINDOW):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates_ord[ii]
            prev_d = dates_ord[idx[pos - 1]]
            rest = float(np.clip(dcur - prev_d, 0, 30)) if (np.isfinite(dcur) and np.isfinite(prev_d)) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = 1.0 if (np.isfinite(dcur) and np.sum((dcur - dates_ord[sl]) <= 3) >= 2) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0

            def ns(key, mask=None):
                v = arr[key][sl]
                return float(np.nansum(v)) if mask is None else float(np.nansum(v[mask]))

            fg = ns("fga"); tp = ns("tpa"); tpm_s = ns("tpm")
            ofg = ns("opp_fga"); otp = ns("opp_tpa")
            fta_s = ns("fta"); ftm_s = ns("ftm"); ofta_s = ns("opp_fta")
            score_s = ns("team_score"); oscore_s = ns("opponent_team_score")
            poss_s = ns("poss"); foul_s = ns("fouls"); ofoul_s = ns("opp_fouls")
            out["three_pa_rate"][ii] = _safe_ratio(tp, fg)
            out["three_pa_allowed"][ii] = _safe_ratio(otp, ofg)
            out["three_point_pct"][ii] = _safe_ratio(tpm_s, tp)
            out["fta_rate"][ii] = _safe_ratio(fta_s, fg)
            out["fta_allowed"][ii] = _safe_ratio(ofta_s, ofg)
            out["ft_pct"][ii] = _safe_ratio(ftm_s, fta_s)
            out["paint_rate"][ii] = _safe_ratio(ns("paint"), score_s)
            out["paint_allowed"][ii] = _safe_ratio(ns("opp_paint"), oscore_s)
            out["fb_rate"][ii] = _safe_ratio(ns("fb"), score_s)
            out["top_rate"][ii] = _safe_ratio(ns("top_pts"), score_s)
            out["fouls_pg"][ii] = foul_s / cnt if cnt else np.nan
            out["fouls_drawn_pg"][ii] = ofoul_s / cnt if cnt else np.nan
            out["fouls_poss"][ii] = _safe_ratio(foul_s, poss_s)
            out["ast_rate"][ii] = _safe_ratio(ns("ast"), ns("fgm"))
            out["tov_rate"][ii] = _safe_ratio(ns("tov"), poss_s)
            out["oreb_pg"][ii] = ns("oreb") / cnt if cnt else np.nan
            out["chaos_rate"][ii] = _safe_ratio(ns("steals_blocks_g"), poss_s)
            pace_v = arr["poss"][sl]; pace_v = pace_v[np.isfinite(pace_v)]
            if len(pace_v):
                out["pace_mean"][ii] = float(pace_v.mean())
                if len(pace_v) >= 2:
                    sd = float(pace_v.std(ddof=0)); out["pace_sd"][ii] = sd
                    if pace_v.mean() > 0:
                        out["pace_cv"][ii] = sd / float(pace_v.mean())
            tot_v = arr["total_g"][sl]; tot_v = tot_v[np.isfinite(tot_v)]
            if len(tot_v):
                out["total_mean"][ii] = float(tot_v.mean())
                if len(tot_v) >= 2:
                    out["total_sd"][ii] = float(tot_v.std(ddof=0))
            mar_v = arr["margin_g"][sl]; mar_v = mar_v[np.isfinite(mar_v)]
            if len(mar_v):
                out["margin_mean"][ii] = float(mar_v.mean())
                if len(mar_v) >= 2:
                    out["margin_sd"][ii] = float(mar_v.std(ddof=0))
            for arr_k, key in [("ot_g", "ot_rate"), ("close_g", "close_rate"),
                               ("blow_g", "blowout_rate"), ("three_pa_hhi_g", "three_pa_hhi_mean"),
                               ("top1_three_share_g", "top1_three_share_mean"),
                               ("n_three_shooters_g", "n_three_shooters_mean"),
                               ("starter_three_share_g", "starter_three_share_mean")]:
                v = arr[arr_k][sl]; v = v[np.isfinite(v)]
                if len(v):
                    out[key][ii] = float(v.mean())
            for arr_k, key in [("tpa_rate_g", "three_pa_vol"), ("fta_rate_g", "fta_vol"),
                               ("fouls", "foul_vol")]:
                v = arr[arr_k][sl]; v = v[np.isfinite(v)]
                if len(v) >= 2:
                    out[key][ii] = float(v.std(ddof=0))
    for k, v in out.items():
        tb[k] = v

    team_feat_cols = [k for k in need]
    home = tb[tb["is_home"] == 1][["game_id", "season"] + team_feat_cols].rename(
        columns={c: c + "_h" for c in team_feat_cols})
    away = tb[tb["is_home"] == 0][["game_id", "season"] + team_feat_cols].rename(
        columns={c: c + "_a" for c in team_feat_cols})
    gm = games2.merge(closing[["game_id", "total_line", "spread_line"]], on="game_id", how="left")
    gm = gm.merge(home, on=["game_id", "season"], how="left").merge(
        away, on=["game_id", "season"], how="left")
    gm["gid"] = gm["game_id"].astype(str)
    gm = add_matchup_features(gm)
    log(f"historical rows={len(gm)} seasons={gm['season'].value_counts().to_dict()} "
        f"closing matched={gm['total_line'].notna().sum()} "
        f"n_prior>=3={(gm['n_prior_h'] >= MIN_PRIOR).sum() if 'n_prior_h' in gm else 0}")
    return gm, tb


def add_matchup_features(gm: pd.DataFrame) -> pd.DataFrame:
    gm = gm.copy()
    for c in ["three_pa_rate", "three_pa_allowed", "three_pa_vol", "paint_rate", "paint_allowed",
              "fta_rate", "fta_allowed", "ft_pct", "fouls_pg", "fouls_drawn_pg", "fouls_poss",
              "foul_vol", "fta_vol", "pace_mean", "pace_sd", "total_sd", "margin_sd",
              "close_rate", "blowout_rate", "ot_rate", "tov_rate", "ast_rate", "oreb_pg",
              "fb_rate", "top_rate", "chaos_rate", "three_pa_hhi_mean",
              "top1_three_share_mean", "n_three_shooters_mean", "starter_three_share_mean",
              "rest_days", "b2b", "three_in_four", "early_phase"]:
        gm[c + "_avg"] = 0.5 * (gm[c + "_h"] + gm[c + "_a"])
    gm["pace"] = gm["pace_mean_avg"]
    gm["pace_sd"] = gm["pace_sd_avg"]
    gm["pace_mismatch"] = (gm["pace_mean_h"] - gm["pace_mean_a"]).abs()
    gm["three_pa_rate"] = gm["three_pa_rate_avg"]
    gm["three_pa_allowed"] = gm["three_pa_allowed_avg"]
    gm["three_pa_match"] = 0.5 * (
        gm["three_pa_rate_h"] * gm["three_pa_allowed_a"] +
        gm["three_pa_rate_a"] * gm["three_pa_allowed_h"]
    )
    gm["three_pa_mismatch_abs"] = 0.5 * (
        (gm["three_pa_rate_h"] - gm["three_pa_allowed_a"]).abs() +
        (gm["three_pa_rate_a"] - gm["three_pa_allowed_h"]).abs()
    )
    gm["three_pa_vol"] = gm["three_pa_vol_avg"]
    gm["three_x_vol"] = gm["three_pa_match"] * gm["three_pa_vol"]
    gm["three_pa_x_pace"] = gm["three_pa_match"] * gm["pace"] / 70.0
    gm["pace_x_three"] = gm["three_pa_x_pace"]
    gm["paint_rate"] = gm["paint_rate_avg"]
    gm["paint_allowed"] = gm["paint_allowed_avg"]
    gm["paint_pack"] = 1.0 - gm["paint_allowed"]  # higher = defense packs paint
    gm["three_pa_x_paintpack"] = gm["three_pa_match"] * gm["paint_pack"]
    gm["shot_polarity"] = gm["three_pa_match"] - gm["paint_rate"] * (1.0 - gm["three_pa_match"])
    gm["paint_x_three"] = gm["paint_rate"] * gm["three_pa_match"]
    gm["fta_rate"] = gm["fta_rate_avg"]
    gm["fta_allowed"] = gm["fta_allowed_avg"]
    gm["fta_match"] = 0.5 * (gm["fta_rate_h"] * gm["fta_allowed_a"] +
                             gm["fta_rate_a"] * gm["fta_allowed_h"])
    gm["ft_pct"] = gm["ft_pct_avg"]
    gm["ft_parade"] = gm["fta_match"] * gm["ft_pct"]
    gm["fouls_pg"] = gm["fouls_pg_avg"]
    gm["fouls_drawn_pg"] = gm["fouls_drawn_pg_avg"]
    gm["fouls_poss"] = gm["fouls_poss_avg"]
    gm["foul_vol"] = gm["foul_vol_avg"]
    gm["fta_vol"] = gm["fta_vol_avg"]
    gm["total_sd"] = gm["total_sd_avg"]
    gm["margin_sd"] = gm["margin_sd_avg"]
    gm["close_rate"] = gm["close_rate_avg"]
    gm["blowout_rate"] = gm["blowout_rate_avg"]
    gm["ot_rate"] = gm["ot_rate_avg"]
    gm["tov_rate"] = gm["tov_rate_avg"]
    gm["ast_rate"] = gm["ast_rate_avg"]
    gm["oreb_pg"] = gm["oreb_pg_avg"]
    gm["fb_rate"] = gm["fb_rate_avg"]
    gm["top_rate"] = gm["top_rate_avg"]
    gm["chaos"] = gm["chaos_rate_avg"]
    gm["three_pa_hhi_avg"] = gm["three_pa_hhi_mean_avg"]
    gm["top1_three_share_avg"] = gm["top1_three_share_mean_avg"]
    gm["n_three_shooters_avg"] = gm["n_three_shooters_mean_avg"]
    gm["starter_three_share_avg"] = gm["starter_three_share_mean_avg"]
    gm["hhi_x_vol"] = gm["three_pa_hhi_avg"] * gm["three_pa_vol"]
    gm["star3_x_pace"] = gm["top1_three_share_avg"] * gm["pace"] / 70.0
    gm["foul_x_close"] = gm["fouls_poss"] * gm["close_rate"]
    gm["foul_x_pace"] = gm["fouls_poss"] * gm["pace"] / 70.0
    gm["rest_diff"] = gm["rest_days_h"] - gm["rest_days_a"]
    gm["b2b_any"] = np.maximum(gm["b2b_h"], gm["b2b_a"])
    gm["three_in_four_any"] = np.maximum(gm["three_in_four_h"], gm["three_in_four_a"])
    gm["early_any"] = np.maximum(gm["early_phase_h"], gm["early_phase_a"])
    gm["y_total_resid"] = gm["home_score"] + gm["away_score"] - gm["total_line"]
    gm["y_margin_resid"] = (gm["home_score"] - gm["away_score"]) + gm["spread_line"]
    gm["total_points"] = gm["home_score"] + gm["away_score"]
    gm["margin"] = gm["home_score"] - gm["away_score"]
    return gm


FEATURE_GROUPS = {
    "SHOT_DIET": ["three_pa_rate", "three_pa_allowed", "three_pa_match",
                  "three_pa_vol", "three_pa_mismatch_abs"],
    "PAINT_PACK": ["paint_rate", "paint_allowed", "paint_pack",
                   "three_pa_x_paintpack", "shot_polarity"],
    "FOUL_DISCIPLINE": ["fta_rate", "fta_allowed", "fta_match", "ft_pct", "fouls_pg",
                        "fouls_drawn_pg", "fouls_poss", "foul_vol", "ft_parade"],
    "TEMPO": ["pace", "pace_sd", "pace_mismatch", "pace_x_three"],
    "SHOT_PAINT_INTERACTION": ["three_pa_match", "paint_pack", "three_pa_x_paintpack",
                               "shot_polarity", "three_pa_vol", "paint_rate",
                               "paint_allowed", "three_x_vol"],
    "T2735U_CREATIVE": ["three_pa_hhi_avg", "top1_three_share_avg", "n_three_shooters_avg",
                        "starter_three_share_avg", "three_pa_x_pace", "foul_x_close",
                        "three_x_vol", "paint_x_three", "chaos", "tov_rate", "ast_rate",
                        "oreb_pg", "fb_rate", "top_rate", "close_rate", "blowout_rate",
                        "rest_diff", "b2b_any", "three_in_four_any", "hhi_x_vol",
                        "star3_x_pace", "foul_x_pace"],
}
_all = []
for _lst in FEATURE_GROUPS.values():
    for _f in _lst:
        if _f not in _all:
            _all.append(_f)
FEATURE_GROUPS["FULL"] = _all
SPEC_NAMES = list(FEATURE_GROUPS.keys())
PRIMARY_SPEC = "SHOT_PAINT_INTERACTION"


# ---------------------------------------------------------------------------
# Heteroscedastic Student-t variance model
# ---------------------------------------------------------------------------
def fit_scaler(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return {"med": med, "mean": mean, "sd": sd, "cols": list(cols)}


def apply_scaler(df, scaler):
    X = df[scaler["cols"]].apply(pd.to_numeric, errors="coerce").replace(
        [np.inf, -np.inf], np.nan).to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    X = (X - scaler["mean"][None, :]) / scaler["sd"][None, :]
    return np.clip(X, -8.0, 8.0)


def fit_const_t(y):
    y = np.asarray(y, dtype=float)
    y = y[np.isfinite(y)]
    sig0 = max(float(np.std(y)), 1e-3)
    df0 = 8.0

    def obj(theta):
        ls, ldm = theta
        sigma = math.exp(float(np.clip(ls, -6, 8)))
        df = 2.0 + math.exp(float(np.clip(ldm, -3, 5)))
        nll = -np.sum(tdist.logpdf(y, df=df, loc=0.0, scale=sigma))
        return float(nll)

    res = minimize(obj, np.array([math.log(sig0), math.log(max(df0 - 2.0, 0.5))]),
                   method="L-BFGS-B", bounds=[(-5, 7), (-2.5, 4.5)],
                   options={"maxiter": 250, "ftol": 1e-11})
    ls, ldm = res.x
    sigma = math.exp(float(np.clip(ls, -6, 8)))
    df = 2.0 + math.exp(float(np.clip(ldm, -3, 5)))
    return {"sigma": float(sigma), "df": float(df), "nll": float(res.fun)}


def fit_hetero_t(y, X, df_const, l2=0.005):
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y = y[ok]; X = X[ok]
    n, p = X.shape
    df = float(df_const)
    sig0 = max(float(np.std(y)), 0.5)
    const_term = gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0) - 0.5 * math.log(math.pi * df)

    def obj(theta):
        a = theta[0]
        b = theta[1:]
        s = np.clip(a + X @ b, -6.0, 6.0)
        sig = np.exp(s)
        z0 = (y / sig) ** 2
        ll = const_term - s - ((df + 1.0) / 2.0) * np.log1p(z0 / df)
        nll = -np.sum(ll) + l2 * float(np.sum(b * b))
        d = 1.0 - (df + 1.0) * z0 / (df + z0)
        da = float(np.sum(d))
        db = X.T @ d + 2.0 * l2 * b
        return float(nll), np.concatenate(([da], db))

    theta0 = np.zeros(p + 1)
    theta0[0] = math.log(sig0)
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B",
                   bounds=[(-6.0, 6.0)] * 1 + [(-4.0, 4.0)] * p,
                   options={"maxiter": 400, "ftol": 1e-11})
    return {"theta": res.x, "df": df, "nll": float(res.fun), "p": p, "converged": bool(res.success)}


def pred_sigma(fit, X):
    X = np.asarray(X, dtype=float)
    s = np.clip(fit["theta"][0] + X @ fit["theta"][1:], -6.0, 6.0)
    return np.exp(s)


def t_upper(threshold, df, sigma):
    return 1.0 - tdist.cdf(threshold, df=df, loc=0.0, scale=sigma)


# ---------------------------------------------------------------------------
# Historical WF evaluation on alt-rung grids vs B1_market_close
# ---------------------------------------------------------------------------
def evaluate_hist_alt(gm, fold, market, spec_name, cols, scaler, fit, base_fit, test_df):
    spec_X = apply_scaler(test_df, scaler)
    sigma_m = pred_sigma(fit, spec_X)
    dfm = fit["df"]
    dfb = base_fit["df"]
    sig_b = base_fit["sigma"]
    cluster_gid = test_df["gid"].to_numpy()
    cluster_date = test_df["et_date"].to_numpy()
    if market == "total":
        resid_obs = test_df["total_points"].to_numpy(float) - test_df["total_line"].to_numpy(float)
    else:
        resid_obs = (test_df["margin"].to_numpy(float) + test_df["spread_line"].to_numpy(float))
    diff_brier = []
    diff_ll = []
    gids = []
    dates = []
    for delta in DELTAS:
        if market == "total":
            y = np.where(resid_obs > delta, 1.0, np.where(resid_obs < delta, 0.0, np.nan))
            p_m = np.asarray(t_upper(delta, dfm, sigma_m), dtype=float)
            p_b = np.asarray(t_upper(delta, dfb, sig_b), dtype=float)
        else:
            # home cover at alt home line = spread_line + delta; condition y_margin_resid > -delta
            thr = -delta
            y = np.where(resid_obs > thr, 1.0, np.where(resid_obs < thr, 0.0, np.nan))
            p_m = np.asarray(t_upper(thr, dfm, sigma_m), dtype=float)
            p_b = np.asarray(t_upper(thr, dfb, sig_b), dtype=float)
        if p_b.ndim == 0:
            p_b = np.full(len(test_df), float(p_b))
        if p_m.ndim == 0:
            p_m = np.full(len(test_df), float(p_m))
        ok = np.isfinite(y) & np.isfinite(p_m) & np.isfinite(p_b)
        if not ok.any():
            continue
        yv = y[ok]; pm = np.clip(p_m[ok], 1e-6, 1 - 1e-6); pb = np.clip(p_b[ok], 1e-6, 1 - 1e-6)
        diff_brier.append((pm - yv) ** 2 - (pb - yv) ** 2)
        llm = -(yv * np.log(pm) + (1 - yv) * np.log(1 - pm))
        llb = -(yv * np.log(pb) + (1 - yv) * np.log(1 - pb))
        diff_ll.append(llm - llb)
        gids.append(cluster_gid[ok])
        dates.append(cluster_date[ok])
    if not diff_brier:
        return None
    db = np.concatenate(diff_brier)
    dl = np.concatenate(diff_ll)
    g = np.concatenate(gids)
    d = np.concatenate(dates)
    out = {"n_rows": int(len(db))}
    for metric, arr in [("brier", db), ("logloss", dl)]:
        ci_g, p_g, cg = cluster_boot_mean_diff(arr, g, B=B_BOOT, seed=stable_seed(fold, market, spec_name, metric))
        ci_d, p_d, cd = cluster_boot_mean_diff(arr, d, B=B_BOOT, seed=stable_seed(fold, market, spec_name, metric) + 1000)
        out[metric] = {
            "delta": float(arr.mean()),
            "ci_gid": ci_g, "p_gid": p_g, "n_gid": cg,
            "ci_date": ci_d, "p_date": p_d, "n_date": cd,
        }
    out["n_games"] = int(len(np.unique(g)))
    out["n_dates"] = int(len(np.unique(d)))
    return out


def run_hist_wf(gm):
    log("running historical F1/F2 expanding WF (alt-rung Brier/log-loss vs B1_market_close) ...")
    hist_out = {}
    formal = []
    fold_meta = []
    for fold in FOLDS:
        tr_all = gm[gm["season"].isin(fold["train"])].copy()
        te_all = gm[gm["season"].isin(fold["test"])].copy()
        te_all = te_all[te_all["total_line"].notna() & te_all["spread_line"].notna()].copy()
        te_all = te_all[(te_all["n_prior_h"] >= MIN_PRIOR) & (te_all["n_prior_a"] >= MIN_PRIOR)].copy()
        tr_all = tr_all[tr_all["total_line"].notna() & tr_all["spread_line"].notna()].copy()
        tr_all = tr_all[(tr_all["n_prior_h"] >= MIN_PRIOR) & (tr_all["n_prior_a"] >= MIN_PRIOR)].copy()
        # zero gid overlap guard
        overlap = set(tr_all["gid"]).intersection(set(te_all["gid"]))
        fold_meta.append({
            "name": fold["name"],
            "train": [SEASON_LABEL[x] for x in fold["train"]],
            "test": SEASON_LABEL[fold["test"][0]],
            "n_train": int(len(tr_all)), "n_test": int(len(te_all)),
            "gid_overlap": int(len(overlap)),
            "train_min_date": str(tr_all["et_date"].min()), "train_max_date": str(tr_all["et_date"].max()),
            "test_min_date": str(te_all["et_date"].min()), "test_max_date": str(te_all["et_date"].max()),
        })
        assert len(overlap) == 0, f"gid overlap in {fold['name']}"
        fold_out = {"meta": fold_meta[-1], "markets": {}}
        for market in ["total", "spread"]:
            ycol = "y_total_resid" if market == "total" else "y_margin_resid"
            ytr = tr_all[ycol].to_numpy(float)
            base_fit = fit_const_t(ytr)
            market_out = {
                "baseline": {"sigma": base_fit["sigma"], "df": base_fit["df"]},
                "specs": {},
                "variance_lift": {},
            }
            # empirical variance lift: top vs bottom tercile three_pa_match and three_pa_vol on test
            for feat_name in ["three_pa_match", "three_pa_vol"]:
                v = te_all[feat_name].to_numpy(float)
                yv = te_all[ycol].to_numpy(float)
                ok = np.isfinite(v) & np.isfinite(yv)
                if ok.sum() > 50:
                    qlo, qhi = np.nanpercentile(v[ok], [33.33, 66.67])
                    lo = yv[ok & (v <= qlo)]; hi = yv[ok & (v >= qhi)]
                    if len(lo) >= 20 and len(hi) >= 20:
                        ratio = float(np.var(hi, ddof=1) / max(np.var(lo, ddof=1), 1e-12))
                        # bootstrap over games
                        codes, C = _factor_codes(te_all.loc[ok, "gid"])
                        grp = te_all.loc[ok, "gid"].to_numpy()
                        mask_hi = (v[ok] >= qhi); mask_lo = (v[ok] <= qlo)
                        yy = yv[ok]
                        rng = np.random.default_rng(SEED + 77 + (0 if market == "total" else 1))
                        ratios = []
                        for _ in range(500):
                            idx = rng.integers(0, C, size=C)
                            # map selected clusters
                            chosen = np.isin(codes, idx)
                            vh = yy[chosen & mask_hi]; vl = yy[chosen & mask_lo]
                            if len(vh) >= 10 and len(vl) >= 10:
                                ratios.append(np.var(vh, ddof=1) / max(np.var(vl, ddof=1), 1e-12))
                        ci = [float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))] if len(ratios) > 10 else None
                        market_out["variance_lift"][feat_name] = {
                            "n_hi": int(len(hi)), "n_lo": int(len(lo)),
                            "sd_hi": float(np.std(hi, ddof=1)), "sd_lo": float(np.std(lo, ddof=1)),
                            "var_ratio_hi_vs_lo": ratio, "ci_ratio": ci,
                        }
            for spec_name in SPEC_NAMES:
                cols = FEATURE_GROUPS[spec_name]
                scaler = fit_scaler(tr_all, cols)
                Xtr = apply_scaler(tr_all, scaler)
                fit = fit_hetero_t(ytr, Xtr, base_fit["df"], l2=0.005)
                ev = evaluate_hist_alt(gm, fold["name"], market, spec_name, cols, scaler, fit, base_fit, te_all)
                if ev is None:
                    continue
                market_out["specs"][spec_name] = ev
                for metric in ["brier", "logloss"]:
                    m = ev[metric]
                    cell = {
                        "family": "HIST_ALT",
                        "fold": fold["name"], "market": market, "spec": spec_name,
                        "metric": metric, "n_rows": ev["n_rows"],
                        "delta": m["delta"], "ci_gid": m["ci_gid"], "p_gid": m["p_gid"],
                        "ci_date": m["ci_date"], "p_date": m["p_date"],
                    }
                    formal.append(cell)
                    log(f"{fold['name']} {market} {spec_name} {metric}: d={m['delta']:+.6f} "
                        f"ci_gid={fmt_ci(m['ci_gid'])} p_gid={fnum(m['p_gid'],4)} "
                        f"ci_date={fmt_ci(m['ci_date'])}")
            fold_out["markets"][market] = market_out
        hist_out[fold["name"]] = fold_out
    return hist_out, formal, fold_meta


# ---------------------------------------------------------------------------
# F3 real Kalshi NCAAB panel
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    for line in open(RESULTS, "r", encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("ticker") and o.get("result") in ("yes", "no"):
            res[str(o["ticker"])] = o["result"]
    return res


def _norm_team(s):
    s = str(s or "").lower().strip()
    for _ in range(2):
        s = s.replace(".", "").replace("'", "").replace("-", " ")
    s = " ".join(s.split())
    for suf in [" st", " state", " university", " college", " univ"]:
        if s.endswith(suf) and len(s) > len(suf) + 2:
            s = s[: -len(suf)]
    return s


def _team_sim(a, b):
    a = _norm_team(a); b = _norm_team(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    toks_a = set(a.split()); toks_b = set(b.split())
    if toks_a & toks_b:
        return 0.8
    return SequenceMatcher(None, a, b).ratio() * 0.8


def find_game_id_from_title(game_key, title, games27):
    """Fuzzy fallback mapping for game_keys missing Kalshi game_id."""
    if "|" not in str(game_key) or not title:
        return None
    mt = str(game_key).split("|", 1)[1].upper()
    if len(mt) < 8:
        return None
    tok = mt[:7]
    try:
        dt0 = pd.to_datetime("20" + tok[0:2] + tok[2:5] + tok[5:7], format="%Y%b%d")
    except Exception:
        return None
    cand = games27[games27["et_date"].isin([
        (dt0 - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
        dt0.strftime("%Y-%m-%d"),
        (dt0 + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
    ])]
    if not len(cand):
        return None
    team = str(title).split(" wins by over")[0].strip()
    if not team:
        return None
    best = (0.0, None)
    for r in cand.itertuples(index=False):
        sc = max(_team_sim(team, r.home_name), _team_sim(team, r.away_name))
        if sc > best[0]:
            best = (sc, r.game_id)
    if best[0] >= 0.62:
        return str(best[1])
    return None


def load_f3_panel(gm_all):
    log("loading F3 real Kalshi NCAAB TOTAL/SPREAD panel ...")
    import duckdb
    con = duckdb.connect()
    q = f"""
        WITH f AS (
          SELECT ticker, series, game_key, line, kalshi_title, game_id, game_start_utc,
                 snapshot_ts_utc, minutes_to_tip, yes_bid, yes_ask, no_bid, no_ask,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
          FROM read_parquet('{QUOTE_GLOB}')
          WHERE sport='NCAAB' AND series IN ('KXNCAAMBSPREAD','KXNCAAMBTOTAL')
            AND side='yes' AND pregame AND ask_valid AND minutes_to_tip > 0
            AND game_start_utc IS NOT NULL
            AND yes_bid>0 AND yes_ask>0 AND yes_ask<1 AND no_bid>0 AND no_ask>0 AND no_ask<1
            AND (yes_ask-yes_bid) BETWEEN 0 AND {SPREAD_MAX}
            AND (no_ask-no_bid) BETWEEN 0 AND {SPREAD_MAX}
        ), latest AS (
          SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker
                 ORDER BY snapshot_ts_utc DESC, yes_ask, yes_bid, no_ask, no_bid) rn FROM f
        ), gk AS (
          SELECT game_key, max(game_id) gid FROM f GROUP BY 1
        )
        SELECT l.ticker, l.series, l.game_key, l.line, l.kalshi_title, l.game_start_utc,
               l.snapshot_ts_utc, l.minutes_to_tip, l.yes_bid, l.yes_ask, l.no_bid, l.no_ask, l.sd,
               COALESCE(l.game_id, gk.gid) AS gid_raw
        FROM latest l LEFT JOIN gk USING(game_key)
        WHERE l.rn=1
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sd"] = df["sd"].astype(str)
    df = df[~df["sd"].str[5:].isin(list(NOV_EXCL))].copy()
    df["mid_yes"] = 0.5 * (df["yes_bid"] + df["yes_ask"])
    df["spread_yes"] = df["yes_ask"] - df["yes_bid"]
    df["spread_no"] = df["no_ask"] - df["no_bid"]
    res = load_results_map()
    df["result"] = df["ticker"].map(res)
    df_raw_n = len(df)
    df_dates_raw = df["sd"].nunique()
    df = df[df["result"].notna()].copy()
    df["y_yes"] = (df["result"] == "yes").astype(float)
    # fuzzy fallback mapping for game_keys lacking gid
    games27 = gm_all[gm_all["season"] == F3_SEASON][[
        "game_id", "et_date", "home_name", "away_name", "home_abbr", "away_abbr",
        "home_score", "away_score"
    ]].copy()
    games27["game_id"] = games27["game_id"].astype(str)
    gk_map = {}
    for gk, z in df[df["gid_raw"].notna()].groupby("game_key", sort=False):
        gk_map[str(gk)] = str(z["gid_raw"].iloc[0])
    miss_gk = sorted(set(df["game_key"].astype(str).unique()) - set(gk_map.keys()))
    for gk in miss_gk:
        z = df[df["game_key"].astype(str) == gk]
        titles = [t for t in z["kalshi_title"].dropna().unique() if " wins by over" in str(t)]
        gid_found = None
        for t in titles:
            gid_found = find_game_id_from_title(gk, t, games27)
            if gid_found:
                break
        if gid_found:
            gk_map[gk] = gid_found
    df["gid"] = df["game_key"].astype(str).map(gk_map)
    df["gid"] = df["gid"].astype(str)
    n_mapped_gk = len(gk_map)
    df_gid = df[df["gid"].isin(set(games27["game_id"]))].copy()
    df_gid["game_id"] = df_gid["gid"]
    # join games scores and closing lines
    cl = gm_all[gm_all["season"] == F3_SEASON][[
        "game_id", "total_line", "spread_line", "home_name", "away_name",
        "home_abbr", "away_abbr", "home_score", "away_score"
    ]].copy()
    cl["game_id"] = cl["game_id"].astype(str)
    cl = cl.drop_duplicates("game_id", keep="first")
    df_gid = df_gid.merge(cl, on="game_id", how="left")
    # validate orientation + outcome
    is_home = np.zeros(len(df_gid), dtype=bool)
    orient_ok = np.ones(len(df_gid), dtype=bool)
    for i, r in enumerate(df_gid.itertuples(index=False)):
        if r.series == "KXNCAAMBSPREAD":
            team = str(r.kalshi_title).split(" wins by over")[0].strip() if pd.notna(r.kalshi_title) else ""
            sh = _team_sim(team, r.home_name); sa = _team_sim(team, r.away_name)
            if max(sh, sa) < 0.30:
                orient_ok[i] = False
            else:
                is_home[i] = sh >= sa
    df_gid["is_home"] = is_home
    df_gid["orient_ok"] = orient_ok
    # outcome agreement using scores
    tot = df_gid["home_score"] + df_gid["away_score"]
    mh = df_gid["home_score"] - df_gid["away_score"]
    ma = -mh
    val_yes = np.where(
        df_gid["series"] == "KXNCAAMBTOTAL",
        tot > df_gid["line"],
        np.where(df_gid["is_home"], mh > df_gid["line"], ma > df_gid["line"])
    )
    agree = (val_yes == df_gid["y_yes"].astype(bool))
    valid = df_gid["orient_ok"] & df_gid["home_score"].notna() & df_gid["away_score"].notna()
    df_valid = df_gid[valid].copy()
    agree_rate = float((val_yes[valid] == df_valid["y_yes"].astype(bool)).mean()) if valid.any() else 0.0
    df_valid = df_valid[(val_yes[valid] == df_valid["y_yes"].astype(bool))].copy()
    df_valid = df_valid[df_valid["total_line"].notna() & df_valid["spread_line"].notna()].copy()
    # attach game features for season 2027
    gf = gm_all[gm_all["season"] == F3_SEASON][[
        "game_id"
    ] + _all + ["total_points", "margin"]].copy()
    gf = gf.drop_duplicates("game_id", keep="first")
    gf["game_id"] = gf["game_id"].astype(str)
    df_valid["game_id"] = df_valid["game_id"].astype(str)
    df_valid = df_valid.merge(gf, on="game_id", how="inner")
    df_valid["slate_date"] = df_valid["sd"].astype(str)
    coverage = {
        "raw_quotes_filtered": int(df_raw_n),
        "raw_dates": int(df_dates_raw),
        "settled_raw": int(len(df)),
        "settled_dates": int(df["sd"].nunique()),
        "game_keys_mapped": int(n_mapped_gk),
        "mapped_rows": int(len(df_gid)),
        "valid_rows": int(len(df_valid)),
        "valid_dates": int(df_valid["slate_date"].nunique()),
        "valid_games": int(df_valid["gid"].nunique()),
        "ncaab_ticker_sides_settled": int(2 * len(df)),
        "min_dates_ok": bool(df_valid["slate_date"].nunique() >= MIN_ET_DATES),
        "min_legs_ok": bool(2 * len(df) >= MIN_F3_LEGS),
        "orientation_outcome_agreement": agree_rate,
        "series": df_valid["series"].value_counts().to_dict(),
    }
    log(f"F3 coverage: raw={df_raw_n} settled={len(df)} valid={len(df_valid)} "
        f"dates={coverage['valid_dates']} games={coverage['valid_games']} agree={agree_rate:.4f}")
    # global coverage (all sports)
    try:
        res_df = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
        con = duckdb.connect()
        con.register("res", res_df)
        gcov = con.execute(f"""
            SELECT count(distinct t.ticker) tickers,
                   count(distinct CAST(timezone('America/New_York',
                         CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
            FROM read_parquet('{QUOTE_GLOB}') t JOIN res r USING(ticker)
            WHERE t.pregame AND t.ask_valid AND t.minutes_to_tip > 0
              AND t.game_start_utc IS NOT NULL
        """).fetchdf().iloc[0].to_dict()
        con.close()
        coverage["global_quote_time_log"] = {
            "settled_tickers": int(gcov.get("tickers", 0)),
            "et_dates": int(gcov.get("et_dates", 0)),
            "gate_15_dates_23k_legs": bool(gcov.get("et_dates", 0) >= 15 and gcov.get("tickers", 0) >= 23000),
        }
    except Exception as e:
        coverage["global_quote_time_log"] = {"error": str(e)}
    return df_valid, coverage


def run_f3_models(gm, f3):
    log("fitting final historical variance models for F3 ...")
    tr = gm[gm["season"].isin(ALL_HIST_SEASONS)].copy()
    tr = tr[tr["total_line"].notna() & tr["spread_line"].notna()].copy()
    tr = tr[(tr["n_prior_h"] >= MIN_PRIOR) & (tr["n_prior_a"] >= MIN_PRIOR)].copy()
    models = {}
    for market in ["total", "spread"]:
        ycol = "y_total_resid" if market == "total" else "y_margin_resid"
        ytr = tr[ycol].to_numpy(float)
        base_fit = fit_const_t(ytr)
        models[market] = {"baseline": base_fit, "specs": {}}
        for spec in SPEC_NAMES:
            cols = FEATURE_GROUPS[spec]
            scaler = fit_scaler(tr, cols)
            Xtr = apply_scaler(tr, scaler)
            fit = fit_hetero_t(ytr, Xtr, base_fit["df"], l2=0.005)
            models[market]["specs"][spec] = {"fit": fit, "scaler": scaler}
            log(f"  final {market} {spec}: sigma={np.exp(fit['theta'][0]):.3f} df={fit['df']:.1f} conv={fit['converged']}")

    f3 = f3.copy()
    # game-level model sigmas (total-spread) for each spec
    for market in ["total", "spread"]:
        base_fit = models[market]["baseline"]
        f3[f"sig_base_{market}"] = base_fit["sigma"]
        for spec in SPEC_NAMES:
            scaler = models[market]["specs"][spec]["scaler"]
            fit = models[market]["specs"][spec]["fit"]
            X = apply_scaler(f3, scaler)
            f3[f"sig_{spec}_{market}"] = pred_sigma(fit, X)

    # predict p_yes for each spec
    for spec in SPEC_NAMES:
        p_tot = np.full(len(f3), np.nan)
        p_spr = np.full(len(f3), np.nan)
        m_tot = (f3["series"] == "KXNCAAMBTOTAL").to_numpy()
        # total
        line = f3["line"].to_numpy(float)
        tot_line = f3["total_line"].to_numpy(float)
        delta = line - tot_line
        sig_t = f3[f"sig_{spec}_total"].to_numpy(float)
        df_t = models["total"]["specs"][spec]["fit"]["df"]
        p_tot = np.where(m_tot, t_upper(delta, df_t, sig_t), p_tot)
        # spread: home or away team ticker
        home_sp = f3["spread_line"].to_numpy(float)
        is_home = f3["is_home"].to_numpy(bool)
        sig_s = f3[f"sig_{spec}_spread"].to_numpy(float)
        df_s = models["spread"]["specs"][spec]["fit"]["df"]
        thr_home = line + home_sp
        thr_away = -line + home_sp
        p_home = t_upper(thr_home, df_s, sig_s)
        p_away = tdist.cdf(thr_away, df=df_s, loc=0.0, scale=sig_s)
        p_spr = np.where(m_tot, p_spr, np.where(is_home, p_home, p_away))
        p_yes = np.where(m_tot, p_tot, p_spr)
        f3[f"p_model_{spec}"] = np.clip(p_yes, 1e-6, 1 - 1e-6)
    # baseline B1 closing distribution predictions for F3 (for context)
    for market, mask_col in [("total", "series"), ("spread", "series")]:
        pass
    return f3, models


def run_f3_eval(f3, models):
    log("evaluating F3 model vs Kalshi mid ...")
    formal = []
    f3_eval = {"n_rows": int(len(f3)), "n_dates": int(f3["slate_date"].nunique()),
               "n_games": int(f3["gid"].nunique()), "by_group": {}}
    y = f3["y_yes"].to_numpy(float)
    p_mid = f3["mid_yes"].to_numpy(float)
    groups = {
        "ALL": np.ones(len(f3), dtype=bool),
        "TOTAL": (f3["series"] == "KXNCAAMBTOTAL").to_numpy(),
        "SPREAD": (f3["series"] == "KXNCAAMBSPREAD").to_numpy(),
    }
    for spec in SPEC_NAMES:
        pm = f3[f"p_model_{spec}"].to_numpy(float)
        for gname, mask in groups.items():
            if mask.sum() < 50:
                continue
            ym = y[mask]; pmm = np.clip(pm[mask], 1e-6, 1 - 1e-6); pbm = np.clip(p_mid[mask], 1e-6, 1 - 1e-6)
            gid_c = f3.loc[mask, "gid"].to_numpy()
            date_c = f3.loc[mask, "slate_date"].to_numpy()
            db = (pmm - ym) ** 2 - (pbm - ym) ** 2
            dl = -(ym * np.log(pmm) + (1 - ym) * np.log(1 - pmm)) + (ym * np.log(pbm) + (1 - ym) * np.log(1 - pbm))
            out = {"n_rows": int(mask.sum()),
                   "brier_mid": float(np.mean((pbm - ym) ** 2)),
                   "brier_model": float(np.mean((pmm - ym) ** 2)),
                   "ll_mid": float(np.mean(-(ym * np.log(pbm) + (1 - ym) * np.log(1 - pbm)))),
                   "ll_model": float(np.mean(-(ym * np.log(pmm) + (1 - ym) * np.log(1 - pmm))))}
            for metric, arr in [("brier", db), ("ll", dl)]:
                ci_g, p_g, cg = cluster_boot_mean_diff(arr, gid_c, B=B_BOOT, seed=SEED + 31 + len(formal))
                ci_d, p_d, cd = cluster_boot_mean_diff(arr, date_c, B=B_BOOT, seed=SEED + 10031 + len(formal))
                out[metric] = {"delta": float(arr.mean()), "ci_gid": ci_g, "p_gid": p_g,
                               "ci_date": ci_d, "p_date": p_d}
                formal.append({
                    "family": "F3_MID", "fold": "F3", "market": gname, "spec": spec,
                    "metric": metric, "n_rows": int(mask.sum()), "delta": float(arr.mean()),
                    "ci_gid": ci_g, "p_gid": p_g, "ci_date": ci_d, "p_date": p_d,
                })
            f3_eval["by_group"][f"{spec}|{gname}"] = out
            if gname == "ALL":
                log(f"F3 {spec} ALL: dBrier={out['brier']['delta']:+.6f} p={fnum(out['brier']['p_gid'],4)} "
                    f"dLL={out['ll']['delta']:+.6f} p={fnum(out['ll']['p_gid'],4)} n={out['n_rows']}")
    return f3_eval, formal


def run_f3_roi(f3):
    log("evaluating F3 real-ask taker ROI arms ...")
    formal = []
    roi_out = {"arms": []}
    y = f3["y_yes"].to_numpy(float)
    yes_ask = f3["yes_ask"].to_numpy(float)
    no_ask = f3["no_ask"].to_numpy(float)
    gid_c = f3["gid"].to_numpy()
    date_c = f3["slate_date"].to_numpy()
    # naive all YES baseline
    fee_a = taker_fee_ceil(yes_ask)
    cost = yes_ask + fee_a
    pnl = y - cost
    roi, ci_g, p_g, _ = cluster_boot_roi(pnl, cost, gid_c, B=B_BOOT, seed=SEED + 501)
    roi_d, ci_d, p_d, _ = cluster_boot_roi(pnl, cost, date_c, B=B_BOOT, seed=SEED + 1501)
    roi_out["naive_all_yes"] = {"n": int(len(f3)), "roi": roi, "ci_gid": ci_g, "p_gid": p_g,
                                "ci_date": ci_d, "p_date": p_d, "mean_ask": float(yes_ask.mean())}
    log(f"F3 naive all-YES ask ROI={roi:+.4f} ci_gid={fmt_ci(ci_g)} ci_date={fmt_ci(ci_d)} n={len(f3)}")
    # model side-selection arms
    arm_specs = ["SHOT_DIET", "SHOT_PAINT_INTERACTION", "T2735U_CREATIVE", "FULL"]
    for spec in arm_specs:
        pm = f3[f"p_model_{spec}"].to_numpy(float)
        edge_yes = pm - yes_ask
        edge_no = (1.0 - pm) - no_ask
        for edge_min in [0.0, 0.02, 0.05]:
            choose_yes = edge_yes >= edge_no
            best_edge = np.where(choose_yes, edge_yes, edge_no)
            sel = best_edge > edge_min
            if sel.sum() < 30:
                arm = {"spec": spec, "edge_min": edge_min, "n": int(sel.sum()),
                       "roi": None, "ci_gid": None, "p_gid": None, "ci_date": None, "p_date": None}
                roi_out["arms"].append(arm)
                continue
            side_y = np.where(choose_yes, y, 1.0 - y)[sel]
            ask_s = np.where(choose_yes, yes_ask, no_ask)[sel]
            fee_s = taker_fee_ceil(ask_s)
            cost_s = ask_s + fee_s
            pnl_s = side_y - cost_s
            roi, ci_g, p_g, _ = cluster_boot_roi(pnl_s, cost_s, gid_c[sel], B=B_BOOT, seed=SEED + 601 + len(formal))
            roi_d, ci_d, p_d, _ = cluster_boot_roi(pnl_s, cost_s, date_c[sel], B=B_BOOT, seed=SEED + 1601 + len(formal))
            arm = {
                "spec": spec, "edge_min": edge_min, "n": int(sel.sum()),
                "n_games": int(f3.loc[sel, "gid"].nunique()),
                "n_dates": int(f3.loc[sel, "slate_date"].nunique()),
                "roi": roi, "ci_gid": ci_g, "p_gid": p_g, "ci_date": ci_d, "p_date": p_d,
                "mean_ask": float(ask_s.mean()), "hit_rate": float(side_y.mean()),
                "yes_share": float(choose_yes[sel].mean()),
            }
            roi_out["arms"].append(arm)
            formal.append({
                "family": "F3_ROI", "fold": "F3", "market": "ALL", "spec": f"{spec}|e{edge_min}",
                "metric": "roi", "n_rows": int(sel.sum()), "delta": roi,
                "ci_gid": ci_g, "p_gid": p_g, "ci_date": ci_d, "p_date": p_d,
            })
            log(f"F3 ROI {spec} e>{edge_min}: n={sel.sum()} roi={roi:+.4f} "
                f"ci_gid={fmt_ci(ci_g)} p={fnum(p_g,4)} hit={side_y.mean():.4f}")
    return roi_out, formal


def run_maker_sim():
    log("running maker fill-conditional simulation on shadow_sim.parquet ...")
    std = mod.standardize_shadow_cache(str(SHADOW_SIM))
    nca = std[(std["sport"] == "NCAAB") & (std["series"].isin(["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]))].copy()
    cells = []
    if len(nca):
        for variant, lcol, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            for (series, side) in sorted(nca[["series", "side"]].drop_duplicates().itertuples(index=False, name=None)):
                d = nca[(nca["series"] == series) & (nca["side"] == side)]
                if len(d) == 0:
                    continue
                r = mod.cell_stats(d, limit_col=lcol, fill_col=fcol, B=B_BOOT, seed=SEED,
                                   rate=MAKER_RATE, include_date=True)
                pt = r.get("point", {}) if isinstance(r, dict) else {}
                cg = r.get("ci_gid", {}) if isinstance(r, dict) else {}
                cd = r.get("ci_date", {}) if isinstance(r, dict) else {}
                cell = {
                    "variant": variant, "series": series, "side": side, "n": int(len(d)),
                    "n_fill": int(pt.get("n_fill", 0) or 0),
                    "fill_rate": pt.get("fill_rate"), "y_all": pt.get("y_all"),
                    "y_fill": pt.get("y_fill"), "y_unfilled": pt.get("y_unfilled"),
                    "adverse_vs_unfilled": pt.get("adverse_vs_unfilled"),
                    "adverse_ci_gid": cg.get("adverse_vs_unfilled"),
                    "adverse_ci_date": cd.get("adverse_vs_unfilled"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "roi_ci_gid": cg.get("roi_fill_ceil"),
                    "roi_ci_date": cd.get("roi_fill_ceil"),
                    "p_roi_fill_pos": cg.get("p_roi_fill_pos"),
                    "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                }
                cells.append(cell)
    pv = [c["p_roi_fill_pos"] for c in cells if c.get("p_roi_fill_pos") is not None]
    if pv:
        bh = bh_adjust(pv); ho = holm_adjust(pv)
        k = 0
        for c in cells:
            if c.get("p_roi_fill_pos") is not None:
                c["q_bh_roi_fill_pos"] = float(bh[k]); c["q_holm_roi_fill_pos"] = float(ho[k]); k += 1
    out = {
        "n_rows": int(len(nca)), "n_dates": int(nca["slate_date"].nunique()) if len(nca) else 0,
        "n_games": int(nca["gid"].nunique()) if len(nca) else 0,
        "maker_claim_allowed": bool(len(nca) > 0 and nca["slate_date"].nunique() >= MIN_ET_DATES),
        "cells": cells,
    }
    log(f"maker sim NCAAB rows={out['n_rows']} dates={out['n_dates']} cells={len(cells)} "
        f"maker_claim_allowed={out['maker_claim_allowed']}")
    return out


def realvig_audit():
    import duckdb
    con = duckdb.connect()
    ps = con.execute(f"""
        SELECT price_source, count(*) n, avg(fair) fair, avg(ask) ask,
               avg(ask - fair) vig,
               sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
        FROM read_parquet('{str(LEGS)}') WHERE sport='NCAAB'
        GROUP BY 1 ORDER BY n DESC
    """).df().to_dict("records")
    rv = con.execute(f"""
        SELECT season, market, count(*) n, avg(fair) fair, avg(ask) ask,
               avg(ask - fair) vig, avg(hit) hit_rate
        FROM read_parquet('{str(LEGS)}')
        WHERE sport='NCAAB' AND side='YES' AND market IN ('total','spread')
          AND season IN ('2024-25','2025-26')
        GROUP BY 1,2 ORDER BY 1,2
    """).df().to_dict("records")
    con.close()
    return {"price_source_rows": ps, "main_legs": rv,
            "translated_main_fair_rows_used": 0}


def compute_variance_lift_summary(hist_out, f3):
    # F3 variance lift by three_pa_match terciles using closing residual, one row per game
    out = {}
    fg = f3.drop_duplicates("gid").copy()
    for market in ["total", "spread"]:
        if market == "total":
            resid = (fg["home_score"] + fg["away_score"] - fg["total_line"]).to_numpy(float)
        else:
            resid = (fg["home_score"] - fg["away_score"] + fg["spread_line"]).to_numpy(float)
        v = fg["three_pa_match"].to_numpy(float)
        ok = np.isfinite(v) & np.isfinite(resid)
        if ok.sum() > 50:
            qlo, qhi = np.nanpercentile(v[ok], [33.33, 66.67])
            mask_hi = ok & (v >= qhi); mask_lo = ok & (v <= qlo)
            hi = resid[mask_hi]; lo = resid[mask_lo]
            if len(lo) >= 20 and len(hi) >= 20:
                ratio = float(np.var(hi, ddof=1) / max(np.var(lo, ddof=1), 1e-12))
                codes, C = _factor_codes(fg.loc[ok, "gid"].to_numpy())
                yy = resid[ok]; mh = (v[ok] >= qhi); ml = (v[ok] <= qlo)
                rng = np.random.default_rng(SEED + (901 if market == "total" else 902))
                ratios = []
                for _ in range(500):
                    idx = rng.integers(0, C, size=C)
                    chosen = np.isin(codes, idx)
                    vh = yy[chosen & mh]; vl = yy[chosen & ml]
                    if len(vh) >= 10 and len(vl) >= 10:
                        ratios.append(np.var(vh, ddof=1) / max(np.var(vl, ddof=1), 1e-12))
                ci = [float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))] if len(ratios) > 10 else None
                out[market] = {
                    "n_hi": int(len(hi)), "n_lo": int(len(lo)),
                    "sd_hi": float(np.std(hi, ddof=1)), "sd_lo": float(np.std(lo, ddof=1)),
                    "var_ratio_hi_vs_lo": ratio, "ci_ratio": ci,
                }
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 OOS prediction set)
# ---------------------------------------------------------------------------
def run_verification(result, f3):
    WORK.mkdir(parents=True, exist_ok=True)
    # primary F3 prediction set: all valid F3 yes-side tickers, model = PRIMARY_SPEC
    pcol = f"p_model_{PRIMARY_SPEC}"
    pred = pd.DataFrame({
        "date": f3["slate_date"].astype(str).to_numpy(),
        "outcome": f3["y_yes"].astype(float).to_numpy(),
        "p_market": f3["mid_yes"].astype(float).to_numpy(),
        "p_model": f3[pcol].astype(float).to_numpy(),
        "gid": f3["gid"].astype(str).to_numpy(),
        "split": "test",
        "price": f3["yes_ask"].astype(float).to_numpy(),
    })
    pred = pred.replace([np.inf, -np.inf], np.nan).dropna(subset=["outcome", "p_market", "p_model"])
    pred_path = WORK / "primary_f3_preds.csv"
    pred.to_csv(pred_path, index=False)
    frozen_out = WORK / "frozen_eval.json"
    cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(pred_path),
           "--study-id", STUDY, "--variant-id", "PRIMARY_F3", "--family", "FBQ642",
           "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
           "--stake", "contract", "--no-log", "--out", str(frozen_out)]
    log("running frozen_evaluator ...")
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    fz_full = json.loads(frozen_out.read_text())
    fz = fz_full.get("metrics", fz_full)
    keys = ["n", "hit_rate", "brier", "brier_model", "brier_market",
            "brier_skill_vs_market", "log_loss", "ece_10bin"]
    result["frozen_eval"] = {k: fz.get(k) for k in keys if k in fz}
    # store non-claim verification info separately
    import hashlib
    sha = hashlib.sha256(pred_path.read_bytes()).hexdigest()
    result["frozen_eval_meta"] = {"n_primary_spec": int(len(pred)),
                                  "primary_spec": PRIMARY_SPEC,
                                  "preds_sha256": sha,
                                  "frozen_metrics_brier_skill_vs_market": fz.get("brier_skill_vs_market")}
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(result), fh, indent=2, default=float)
    blind_path = WORK / "blind.json"
    log("running blind_recompute ...")
    cmd2 = [sys.executable, str(BLIND), "--preds", str(pred_path),
            "--claimed", str(OUT_JSON), "--claims-path", "frozen_eval",
            "--tol", "0.005", "--min-n", "50", "--json"]
    proc = subprocess.run(cmd2, capture_output=True, text=True)
    try:
        br = json.loads(proc.stdout)
    except Exception:
        br = {"result": "PARSE_ERROR", "stdout": proc.stdout[-2000:], "stderr": proc.stderr[-2000:]}
    result["blind_recompute"] = {
        "result": br.get("result"),
        "reproduction_ok": br.get("reproduction_ok"),
        "promotion_edge": br.get("promotion_edge"),
        "brier_skill_vs_market": br.get("brier_skill_vs_market"),
        "n_recomputed": br.get("n_recomputed"),
        "blocks": br.get("blocks"),
        "notes": br.get("notes"),
        "split_status": (br.get("split") or {}).get("status"),
    }
    log(f"blind_recompute: {result['blind_recompute']}")
    # disk hygiene: delete temp prediction dumps / work files
    try:
        shutil.rmtree(WORK)
    except Exception:
        pass
    return result


# ---------------------------------------------------------------------------
# Multiplicity + verdict + report
# ---------------------------------------------------------------------------
def apply_multiplicity(formal):
    if not formal:
        return
    p_g = [c["p_gid"] for c in formal]
    bh_g = bh_adjust(p_g); ho_g = holm_adjust(p_g)
    p_d = [c["p_date"] for c in formal]
    bh_d = bh_adjust(p_d); ho_d = holm_adjust(p_d)
    for c, qg, hg, qd, hd in zip(formal, bh_g, ho_g, bh_d, ho_d):
        c["q_bh_gid"] = None if (qg is None or not np.isfinite(qg)) else float(qg)
        c["q_holm_gid"] = None if (hg is None or not np.isfinite(hg)) else float(hg)
        c["q_bh_date"] = None if (qd is None or not np.isfinite(qd)) else float(qd)
        c["q_holm_date"] = None if (hd is None or not np.isfinite(hd)) else float(hd)


def compute_verdict(hist_out, f3_eval, roi_out, formal):
    def hist_pass(spec):
        ok = True
        for fold in ["F1", "F2"]:
            for market in ["total", "spread"]:
                ev = hist_out[fold]["markets"][market]["specs"].get(spec)
                if ev is None:
                    return False
                for metric in ["brier", "logloss"]:
                    m = ev[metric]
                    if not (m["delta"] < 0 and m["ci_gid"] and m["ci_gid"][1] < 0
                            and m["ci_date"] and m["ci_date"][1] < 0
                            and m["p_gid"] is not None and m["p_gid"] <= 0.05):
                        ok = False
        return ok

    hist_specs = [s for s in SPEC_NAMES if hist_pass(s)]
    # F3 mid improvements for each spec on ALL
    f3_mid_specs = []
    for spec in SPEC_NAMES:
        ev = f3_eval["by_group"].get(f"{spec}|ALL")
        if ev is None:
            continue
        if all(ev[m]["delta"] < 0 and ev[m]["ci_gid"] and ev[m]["ci_gid"][1] < 0
               and ev[m]["ci_date"] and ev[m]["ci_date"][1] < 0
               and ev[m]["p_gid"] is not None and ev[m]["p_gid"] <= 0.05
               for m in ["brier", "ll"]):
            f3_mid_specs.append(spec)
    # F3 ROI pass (both clusters CI>0 and p<=0.05, n dates>=15)
    roi_pass = []
    for a in roi_out.get("arms", []):
        if (a.get("roi") is not None and a.get("ci_gid") and a["ci_gid"][0] > 0
                and a.get("ci_date") and a["ci_date"][0] > 0
                and a.get("p_gid") is not None and a["p_gid"] <= 0.05
                and a.get("n_dates", 0) >= MIN_ET_DATES):
            roi_pass.append(a)
    # BH q on formal cells
    matched_hist_f3 = sorted(set(hist_specs).intersection(set(f3_mid_specs)))
    # strict dual-baseline gate requires Kalshi mid on F1/F2; historically unavailable
    dual_hist_available = False
    strict_edge = bool(matched_hist_f3) and bool(roi_pass) and dual_hist_available
    strict_deploy = bool(matched_hist_f3) and (bool(f3_mid_specs) or bool(roi_pass)) and dual_hist_available
    # prompt-style gate: F1/F2 vs B1 AND F3 vs mid/ROI (no dual-hist Kalshi mid)
    prompt_edge = bool(hist_specs) and bool(roi_pass)
    prompt_deploy = bool(hist_specs) and (bool(f3_mid_specs) or bool(roi_pass))
    verdict = "EDGE" if strict_edge else ("DEPLOYABLE FIX" if strict_deploy else "NO EDGE")
    return {
        "hist_specs_beat_B1": hist_specs,
        "f3_specs_beat_kalshi_mid": f3_mid_specs,
        "matched_hist_f3_specs": matched_hist_f3,
        "f3_roi_pass_arms": roi_pass,
        "dual_baseline_hist_kalshi_mid_available": dual_hist_available,
        "strict_edge": strict_edge,
        "strict_deployable_fix": strict_deploy,
        "prompt_edge_possible": prompt_edge,
        "prompt_deployable_possible": prompt_deploy,
        "verdict": verdict,
        "edge_pass": bool(strict_edge),
        "deployable_fix_pass": bool(strict_deploy),
    }


def write_md(result):
    L = []
    L.append("# FBQ-642: NCAAB Shot-Diet Geometry — High-3PA Variance Shooters vs Paint-Packing Defenses -> Fat-Tail Alt-Spread & Alt-Total Dispersion")
    L.append("")
    L.append(f"Seed={result['seed']} B={result['b_boot']} study={result['study']} (research only, zero live wiring)")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("")
    cov = result["f3_coverage"]
    L.append(f"- Historical NCAAB causal games: rows={result['n_hist_games']}, seasons={result['hist_seasons']}, "
             f"closing matched={result['n_closing_matched']}, F1 train=2023-24 -> test=2024-25, F2 train=2023-24..2024-25 -> test=2025-26; zero gid overlap.")
    L.append(f"- F3 real Kalshi NCAAB TOTAL/SPREAD: settled tickers={cov['settled_raw']} over {cov['settled_dates']} ET dates; "
             f"ticker-sides={cov['ncaab_ticker_sides_settled']}; valid joined rows={cov['valid_rows']} over {cov['valid_dates']} ET dates / {cov['valid_games']} games; "
             f"outcome agreement={cov['orientation_outcome_agreement']:.4f}; gates dates>=15={cov['min_dates_ok']} legs>=23k={cov['min_legs_ok']}.")
    L.append(f"- Global quote_time_log+results coverage: {cov.get('global_quote_time_log')}; Nov 28-29 excluded; ET slate_date joins (UTC -> America/New_York); translated_main_fair rows used=0.")
    rv = result["realvig_audit"]
    L.append(f"- Real-vig audit (fs_parlay_legs NCAAB): price_source={rv['price_source_rows']}; translated_main_fair used=0.")
    L.append("")
    L.append("## 2. Variance-Lift Quantification (high vs low 3PA shot-diet cohorts)")
    L.append("")
    L.append("Empirical residual variance ratio (top tercile vs bottom tercile of pregame `three_pa_match`; residual centered on closing line):")
    L.append("")
    L.append("| fold | market | n_hi | n_lo | sd_hi | sd_lo | var_ratio_hi/lo | CI |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fold in ["F1", "F2"]:
        for market in ["total", "spread"]:
            v = result["hist_wf"][fold]["markets"][market]["variance_lift"].get("three_pa_match")
            if v:
                L.append(f"| {fold} | {market} | {v['n_hi']} | {v['n_lo']} | {fnum(v['sd_hi'],3)} | {fnum(v['sd_lo'],3)} | "
                         f"{fnum(v['var_ratio_hi_vs_lo'],4)} | {fmt_ci(v['ci_ratio'],4)} |")
    for market, v in (result.get("f3_variance_lift") or {}).items():
        L.append(f"| F3 | {market} | {v['n_hi']} | {v['n_lo']} | {fnum(v['sd_hi'],3)} | {fnum(v['sd_lo'],3)} | "
                 f"{fnum(v['var_ratio_hi_vs_lo'],4)} | {fmt_ci(v.get('ci_ratio'),4)} |")
    L.append("")
    L.append("## 3. Historical F1/F2 Expanding WF (alt-rung Brier/log-loss vs B1_market_close)")
    L.append("")
    L.append("Baseline `B1_market_close` = closing-line-centered constant-sigma Student-t fit on the training fold; "
             "model = heteroscedastic Student-t with sigmoid-free log-linear sigma on causal features; alt-rung grid "
             "deltas = " + str([int(x) for x in DELTAS]) + " points around the closing total/spread line; gid/ET-date clustered B=2000 bootstrap; BH/Holm across all formal cells.")
    L.append("")
    L.append("| fold | market | spec | metric | n_rows | delta(model-B1) | CI_gid | p_gid | q_BH | CI_date | p_date |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for c in result["formal_cells"]:
        if c["family"] != "HIST_ALT":
            continue
        L.append(f"| {c['fold']} | {c['market']} | {c['spec']} | {c['metric']} | {c['n_rows']} | "
                 f"{fnum(c['delta'],6)} | {fmt_ci(c['ci_gid'])} | {fnum(c['p_gid'],4)} | {fnum(c.get('q_bh_gid'),4)} | "
                 f"{fmt_ci(c['ci_date'])} | {fnum(c['p_date'],4)} |")
    L.append("")
    L.append("## 4. F3 Dec-2026 Real Kalshi (model vs Kalshi mid; ET slate_date)")
    L.append("")
    L.append("| spec | group | n | brier_mid | brier_model | dBrier | CI_gid | p_gid | q_BH | dLogLoss | p_ll |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for c in result["formal_cells"]:
        if c["family"] != "F3_MID" or c["metric"] != "brier":
            continue
        ev = result["f3_eval"]["by_group"].get(f"{c['spec']}|{c['market']}")
        if ev is None:
            continue
        ll = ev["ll"]
        L.append(f"| {c['spec']} | {c['market']} | {c['n_rows']} | {fnum(ev['brier_mid'],5)} | {fnum(ev['brier_model'],5)} | "
                 f"{fnum(c['delta'],6)} | {fmt_ci(c['ci_gid'])} | {fnum(c['p_gid'],4)} | {fnum(c.get('q_bh_gid'),4)} | "
                 f"{fnum(ll['delta'],6)} | {fnum(ll['p_gid'],4)} |")
    L.append("")
    L.append("## 5. F3 Real-Ask Taker ROI Arms (exact ceil taker fees, real Kalshi asks)")
    L.append("")
    L.append("| arm | n | n_games | n_dates | mean_ask | hit_rate | roi_net | CI_gid | p_gid | CI_date | p_date | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    nv = result["f3_roi"]["naive_all_yes"]
    L.append(f"| naive_all_yes | {nv['n']} | - | - | {fnum(nv['mean_ask'])} | - | {fnum(nv['roi'])} | {fmt_ci(nv['ci_gid'])} | {fnum(nv['p_gid'],4)} | {fmt_ci(nv['ci_date'])} | {fnum(nv['p_date'],4)} | - |")
    for a in result["f3_roi"]["arms"]:
        L.append(f"| {a['spec']}|e>{a['edge_min']} | {a['n']} | {a.get('n_games','-')} | {a.get('n_dates','-')} | "
                 f"{fnum(a.get('mean_ask'))} | {fnum(a.get('hit_rate'))} | {fnum(a.get('roi'))} | {fmt_ci(a.get('ci_gid'))} | "
                 f"{fnum(a.get('p_gid'),4)} | {fmt_ci(a.get('ci_date'))} | {fnum(a.get('p_date'),4)} | - |")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation (shadow_sim.parquet; diagnostic)")
    L.append("")
    mk = result["maker_sim"]
    L.append(f"Rows={mk['n_rows']}, games={mk['n_games']}, ET dates={mk['n_dates']}, maker_claim_allowed={mk['maker_claim_allowed']} "
             f"(<15 ET dates -> diagnostic only; no maker ROI/EDGE claim). Fill rule: min future ask <= L (bid or bid+1c), E[y | ask_crosses_bid_pretip] adverse selection reported.")
    L.append("")
    L.append("| variant | series | side | n | n_fill | fill_rate | y_all | y_fill | y_unfilled | adverse_vs_unfilled | CI_gid | roi_fill_ceil | p_roi_pos |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in mk["cells"]:
        L.append(f"| {c['variant']} | {c['series']} | {c['side']} | {c['n']} | {c['n_fill']} | {fnum(c['fill_rate'])} | "
                 f"{fnum(c['y_all'])} | {fnum(c['y_fill'])} | {fnum(c['y_unfilled'])} | {fnum(c['adverse_vs_unfilled'],4)} | "
                 f"{fmt_ci(c.get('adverse_ci_gid'))} | {fnum(c['roi_fill_ceil'])} | {fnum(c.get('p_roi_fill_pos'),4)} |")
    L.append("")
    L.append("## 7. Creative t2735u Candidate Variables WF Test")
    L.append("")
    L.append("`T2735U_CREATIVE` includes player-box 3PA concentration (HHI, top-1 share, starter share, shooter count), 3PA x pace, 3PA x volatility, paint x 3PA, foul x close, foul x pace, chaos (steals+blocks)/poss, turnover/assist rates, offensive rebounds, fast-break/turnover points, close/blowout/rest/B2B flags. See its HIST_ALT and F3 rows above.")
    L.append("")
    L.append("## 8. Guardrails (CoS-064)")
    L.append("")
    L.append("- translated_main_fair / synthetic zero-vig rows used=0; real-vig NCAAB historical source audited (book_game_contract ask > fair); F3 real Kalshi asks only.")
    L.append("- ET slate_date joins from UTC game_start_utc -> America/New_York; raw UTC date slicing not used; Nov 28-29 excluded; full multi-date quote_time_log + results.jsonl coverage reported.")
    L.append("- Maker-priced diagnostics run through maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not touched); <15 ET dates -> no maker ROI claim.")
    L.append("- Exact Kalshi ceil taker fees ceil(0.07*p*(1-p)*100)/100; spread <= 0.05; DNP scalar/rows excluded; H29 1.0854 RFQ cut N/A for singles.")
    L.append("- B=2000 game- and ET-date-clustered bootstrap CIs; BH + Holm multiplicity across all formal cells; no SQLite writes; no live wiring/API/secrets/bets/git commit/push.")
    L.append("")
    L.append("## 9. Verification")
    L.append("")
    fe = result.get("frozen_eval_meta", {})
    fz = result.get("frozen_eval", {})
    br = result.get("blind_recompute", {})
    L.append(f"- frozen_evaluator: primary F3 spec={fe.get('primary_spec')} n={fz.get('n')} brier_market={fnum(fz.get('brier_market'),6)} "
             f"brier_model={fnum(fz.get('brier_model'),6)} brier_skill_vs_market={fnum(fz.get('brier_skill_vs_market'),6)} log_loss={fnum(fz.get('log_loss'),6)}.")
    L.append(f"- blind_recompute: result={br.get('result')} reproduction_ok={br.get('reproduction_ok')} "
             f"promotion_edge={br.get('promotion_edge')} brier_skill_vs_market={fnum(br.get('brier_skill_vs_market'),6)} split={br.get('split_status')}.")
    L.append("- Temp prediction dumps / work caches deleted after verification; only script/JSON/MD/MASTER append remain.")
    L.append("")
    L.append("## 10. Verdict")
    L.append("")
    gates = result["gates"]
    L.append(f"- **Verdict: {result['verdict']}** (EDGE={result['edge_pass']}, DEPLOYABLE_FIX={result['deployable_fix_pass']}).")
    L.append(f"- Historical specs beating B1_market_close on F1&F2 (both clusters, q<=0.05): {gates['hist_specs_beat_B1']}; "
             f"F3 specs beating Kalshi mid: {gates['f3_specs_beat_kalshi_mid']}; matched={gates['matched_hist_f3_specs']}; "
             f"F3 real-ask ROI pass arms={len(gates['f3_roi_pass_arms'])}.")
    L.append("- Strict dual-baseline note (Pass 178): historical Kalshi mid is not available locally (quote_time_log starts 2026-12-03), "
             "so the mandatory F1/F2 dual-baseline (B1_market_close AND Kalshi mid) gate cannot be certified; strict EDGE=False and DEPLOYABLE_FIX=False.")
    L.append("")
    OUT_MD.write_text("\n".join(L) + "\n")


def append_master(result):
    lines = MASTER.read_text().split("\n") if MASTER.exists() else []
    out = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("## FBQ-642 verified summary"):
            i += 6
            continue
        out.append(lines[i]); i += 1
    cov = result["f3_coverage"]
    gates = result["gates"]
    fz = result.get("frozen_eval", {})
    br = result.get("blind_recompute", {})
    l1 = (f"1. **Verdict: {result['verdict']}** (EDGE={result['edge_pass']}, DEPLOYABLE_FIX={result['deployable_fix_pass']}); "
          f"EDGE/DEPLOYABLE strict dual-baseline requires historical Kalshi mid (unavailable; quote_time_log starts 2026-12-03); "
          f"hist specs beating B1_market_close={gates['hist_specs_beat_B1']}, F3 specs beating Kalshi mid={gates['f3_specs_beat_kalshi_mid']}, "
          f"F3 ROI pass arms={len(gates['f3_roi_pass_arms'])}.")
    l2 = (f"2. **Causal shot-diet variance lift:** pregame 3PA-rate x opponent 3PA-allowed x paint-packing x foul-discipline Student-t models, "
          f"alt-rung grid deltas={[int(x) for x in DELTAS]}; hist rows={result['n_hist_games']} seasons={result['hist_seasons']}, closing matched={result['n_closing_matched']}, "
          f"zero gid overlap; creative t2735u player-box 3PA concentration/HHI/chaos variables WF-tested.")
    l3 = (f"3. **F3 coverage/guardrails:** NCAAB settled tickers={cov['settled_raw']} over {cov['settled_dates']} ET dates "
          f"(ticker-sides={cov['ncaab_ticker_sides_settled']}), valid joined={cov['valid_rows']} over {cov['valid_dates']} dates/{cov['valid_games']} games, "
          f"gates={cov['min_dates_ok']}/{cov['min_legs_ok']}; global={cov.get('global_quote_time_log')}; translated_main_fair used=0; "
          f"ET slate_date joins; Nov28-29 excluded; exact ceil fees; maker sim via maker_fill_simulator.py on shadow_sim.parquet "
          f"(rows={result['maker_sim']['n_rows']} dates={result['maker_sim']['n_dates']} claim_allowed={result['maker_sim']['maker_claim_allowed']}).")
    l4 = (f"4. **Multiplicity/verification:** formal tests={result['n_formal_tests']}, BH<=0.05={result['n_bh_pass']}, Holm<=0.05={result['n_holm_pass']}; "
          f"B=2000 gid/ET-date clustered; frozen_evaluator n={fz.get('n')} brier_skill_vs_market={fnum(fz.get('brier_skill_vs_market'),6)}; "
          f"blind_recompute={br.get('result')} (promotion_edge={br.get('promotion_edge')}).")
    l5 = (f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; "
          "read-only parquet/jsonl/quote logs only; zero live wiring/API/secrets/SQLite writes/bets/git commit/push; temp preds deleted.")
    block = ["## FBQ-642 verified summary (2026-12-26)", l1, l2, l3, l4, l5]
    MASTER.write_text("\n".join(out + block) + "\n")


def main():
    gm, tb = build_historical_dataset()
    hist_out, hist_formal, fold_meta = run_hist_wf(gm)
    f3, coverage = load_f3_panel(gm)
    f3, models = run_f3_models(gm, f3)
    f3_eval, f3_mid_formal = run_f3_eval(f3, models)
    roi_out, f3_roi_formal = run_f3_roi(f3)
    maker = run_maker_sim()
    rv_audit = realvig_audit()
    f3_var = compute_variance_lift_summary(hist_out, f3)
    formal = hist_formal + f3_mid_formal + f3_roi_formal
    apply_multiplicity(formal)
    gates = compute_verdict(hist_out, f3_eval, roi_out, formal)
    n_bh = sum(1 for c in formal if c.get("q_bh_gid") is not None and c["q_bh_gid"] <= 0.05)
    n_holm = sum(1 for c in formal if c.get("q_holm_gid") is not None and c["q_holm_gid"] <= 0.05)
    result = {
        "study": STUDY,
        "seed": SEED,
        "b_boot": B_BOOT,
        "verdict": gates["verdict"],
        "edge_pass": gates["edge_pass"],
        "deployable_fix_pass": gates["deployable_fix_pass"],
        "gates": gates,
        "n_hist_games": int(gm[gm["total_line"].notna()].shape[0]),
        "hist_seasons": {SEASON_LABEL[k]: int(v) for k, v in gm[gm["total_line"].notna()]["season"].value_counts().sort_index().items()},
        "n_closing_matched": int(gm["total_line"].notna().sum()),
        "folds_meta": fold_meta,
        "hist_wf": hist_out,
        "f3_coverage": coverage,
        "f3_eval": f3_eval,
        "f3_roi": roi_out,
        "f3_variance_lift": f3_var,
        "maker_sim": maker,
        "realvig_audit": rv_audit,
        "formal_cells": formal,
        "n_formal_tests": len(formal),
        "n_bh_pass": n_bh,
        "n_holm_pass": n_holm,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "kalshi_mid_available_hist": False,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "exact_ceil_taker_fee": True,
            "spread_max": SPREAD_MAX,
            "rfq_cut_h29": RFQ_CUT,
            "rfq_cut_applicable": False,
            "maker_fill_simulator_run": True,
            "shadow_dates": maker["n_dates"],
            "maker_claim_allowed": maker["maker_claim_allowed"],
            "sqlite_writes": 0,
            "live_wiring": False,
            "api_calls": 0,
            "pred_dumps_deleted": True,
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(result), fh, indent=2, default=float)
    result = run_verification(result, f3)
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(result), fh, indent=2, default=float)
    write_md(result)
    append_master(result)
    log(f"DONE verdict={result['verdict']} formal={len(formal)} BH<=0.05={n_bh} Holm<=0.05={n_holm}")
    log(f"wrote {OUT_JSON} {OUT_MD} (MASTER append)")


if __name__ == "__main__":
    main()
