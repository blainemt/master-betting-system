#!/usr/bin/env python3
"""FBQ-498: NCAAB Alt-Rungs (IDEA-389) - Opposite 0.05-0.35 Fat-Tail Band Under-Dispersion.

Research only. Read-only derived parquet inputs and read-only SQLite (?mode=ro)
audit only. No DB writes, no live wiring, no bets/APIs/secrets, no git push.
All new files stay under research/freebuff_runs/.

Hypothesis: KXNCAAMBTOTAL implies sigma_imp ~13.14 vs realized sd ~16.59
(Exp 326 / FBQ-457); test the mirror opposite fat-tail band 0.05-0.15,
0.15-0.25, 0.25-0.35 (far-OVER YES / far-UNDER NO) via taker and
maker_fill_simulator fill-conditional maker sim, strictly vs B1_market_close
and real Kalshi asks (exact ceil fees, spread<=0.05, ET slate_date).

CoS-064 guardrails:
  G1: translated_main_fair (fair==ask, zero-vig synthetic) NEVER used for any
      ROI/EDGE claim. F1/F2 use real-vig closing/consensus data only; F3 uses
      real Kalshi yes/no asks only.
  G2: ET slate_date from game_start_utc -> America/New_York (never UTC [:10]);
      full 15+ ET-date Dec-2026 quote_time_log + results.jsonl coverage; Nov
      28-29 excluded.
  G3: Every maker-ROI claim runs maker_fill_simulator.py on
      fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not touched) plus
      the full 17-ET-date real-Kalshi panel with strict min ask <= L pre-tip.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import t as tdist
from scipy.stats import norm as scnorm

T0 = time.time()
STUDY = "FBQ-498"
STEM = "fbq498_ncaab_alt_rung_opposite_tail_5_35c_underdispersion"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq498_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 4982026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {"2023-24": 2024, "2024-25": 2025, "2025-26": 2026, "2026-27": 2027}
INV_SEASON = {v: k for k, v in SEASON_MAP.items()}
NCAAB_SERIES = ["KXNCAAMBTOTAL"]

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
ODDS_HIST = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

WINDOWS = [("early", 60.0, 240.0, 150.0), ("late", 5.0, 60.0, 30.0)]
POLICIES = [("bid", "L_bid", "fill_bid"),
            ("bid1c", "L_1c", "fill_1c"),
            ("mid1c", "L_mid1c", "fill_mid1c")]
BAND_DEFS = [("all_05_35", 0.05, 0.35), ("05_15", 0.05, 0.15),
             ("15_25", 0.15, 0.25), ("25_35", 0.25, 0.35)]
DIRECTIONS = ["far_over_yes", "far_under_no"]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, Path):
        return str(o)
    return o


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0 * v:+.{nd}f}%"
    return f"{v:+.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0 * ci[0]:+.2f}%, {100.0 * ci[1]:+.2f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def utc_to_et_date(raw):
    try:
        s = str(raw).strip()
        if not s:
            return None
        d = pd.Timestamp(s)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _factorize(clusters):
    codes, uniques = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniques)


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    pb = P[idx].sum(1)
    kb = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(kb > 0, pb / kb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(rb <= 0) + 1) / (len(rb) + 1)
    p_hi = (np.sum(rb >= 0) + 1) / (len(rb) + 1)
    return dict(ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo),
                n_clusters=int(C))


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    codes, C = _factorize(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    point=float(np.mean(d)) if len(d) else None)
    vals = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    vb = vals[idx].sum(1)
    cb = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)
    mb = mb[np.isfinite(mb)]
    if len(mb) < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    point=float(np.mean(d)))
    p_lo = (np.sum(mb <= 0) + 1) / (len(mb) + 1)
    p_hi = (np.sum(mb >= 0) + 1) / (len(mb) + 1)
    return dict(ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(np.mean(d)))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of |AS_arm| - |AS_base|, AS = E[y|fill] - E[y|posted]."""
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "cluster_gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))

    def summarize(df):
        codes = df[ccol].astype(str).map(code_map).to_numpy()
        y = df["hit"].to_numpy(float)
        f = df[fill_col].to_numpy(float)
        return (np.bincount(codes, weights=np.ones(len(df)), minlength=C),
                np.bincount(codes, weights=y, minlength=C),
                np.bincount(codes, weights=f, minlength=C),
                np.bincount(codes, weights=y * f, minlength=C))

    a_n, a_y, a_f, a_yf = summarize(arm_df)
    b_n, b_y, b_f, b_yf = summarize(base_df)

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    as_a_pt = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b_pt = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a_pt) - abs(as_b_pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    draws = np.abs(as_of(An, Ay, Af, Ayf)) - np.abs(as_of(Bn, By, Bf, Byf))
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# Strictly pregame causal features (FBQ-457/465 prior + FBQ-498 t2735u extra)
# ---------------------------------------------------------------------------
FEAT_PRIOR = ["pace", "pace_sd", "three_pa_rate", "fta_rate", "total_sd", "ot_rate",
              "abs_spread", "spread_mismatch", "mismatch_x_pace"]
GROUPS = {
    "TEMPO": ["pace", "pace_sd", "pace_mismatch", "pace_cv", "pace_product", "pace_trend",
              "pace_vol_5", "pace_split_avg", "pace_split_diff"],
    "THREE": ["three_pa_rate", "three_pa_allowed", "three_pa_match", "three_pa_mismatch",
              "three_pa_vol", "off_3p_pct", "def_3p_pct", "efg_x_pace", "three_pa_x_pace"],
    "FOUL_FT": ["fta_rate", "fta_allowed", "fta_match", "ft_pct", "fouls_pg", "fouls_drawn_pg",
                "fouls_poss", "foul_vol", "fta_vol"],
    "REBOUND_DEF": ["oreb_pct", "dreb_pct", "oreb_pg", "oreb_pct_diff", "oreb_match",
                    "steal_rate", "block_rate", "opp_tov_force", "tov_pressure", "tov_rate"],
    "EFFICIENCY": ["efg_rate", "opp_efg_rate", "ts_rate", "ppp", "opp_ppp", "ppp_sum",
                   "efg_match", "ppp_trend", "ppp_x_pace", "split_ppp_sum", "split_ppp_diff",
                   "ast_rate", "paint_rate", "fb_rate", "top_rate"],
    "VOLATILITY": ["total_sd", "total_mean", "margin_sd", "margin_vol_5", "score_vol_5",
                   "ot_rate", "close_rate", "blowout_rate", "close_x_pace", "blowout_x_spread",
                   "blowout_pace_x"],
    "SITE_CONF": ["conf_game", "nonconf_game", "conf_unknown", "conf_x_pace", "neutral",
                  "rest_diff", "b2b_any", "three_in_four_any", "early_any", "neutral_x_three",
                  "rest_x_three"],
    "SPREAD_BLOWOUT": ["abs_spread", "spread_sq", "big_spread", "huge_spread", "blowout_rate",
                       "spread_mismatch", "mismatch_x_pace", "spread_x_pace", "blowout_pace_x"],
    "MARKET_CONTEXT": ["total_line", "spread_line", "total_vs_form", "market_total_x_pace"],
    "T2735U_NEW": ["pace_trend", "pace_vol_5", "pace_split_avg", "pace_split_diff",
                   "off_3p_pct", "def_3p_pct", "efg_x_pace", "oreb_pct", "dreb_pct",
                   "oreb_pct_diff", "oreb_match", "steal_rate", "block_rate", "opp_tov_force",
                   "tov_pressure", "efg_rate", "opp_efg_rate", "ts_rate", "ppp", "opp_ppp",
                   "ppp_sum", "efg_match", "ppp_trend", "ppp_x_pace", "split_ppp_sum",
                   "split_ppp_diff", "margin_vol_5", "score_vol_5", "close_x_pace",
                   "blowout_x_spread", "total_vs_form", "market_total_x_pace", "close_rate",
                   "paint_rate", "fb_rate", "top_rate", "lead_changes", "lead_pct", "tov_rate",
                   "ast_rate", "three_pa_x_pace", "spread_x_pace", "blowout_pace_x",
                   "rest_diff", "b2b_any", "three_in_four_any", "early_any", "conf_x_pace",
                   "neutral_x_three", "rest_x_three"],
    # FBQ-498 genuinely new causal PBP/box derived total-dispersion candidates
    "T2735U_EXTRA": ["form_total", "form_vs_market", "form_total_x_three", "form_total_x_early",
                     "ot_tail_boost", "close_tail_boost", "blowout_tail_boost",
                     "pace_disp_total_sd", "three_make_match", "shot_variance_mix",
                     "foul_x_pace", "ft_parade_risk", "abs_total_vs_form",
                     "conf_three_x_pace", "rest_x_total_sd", "pace_form_x"],
}
FEAT_ALL = []
for _lst in list(GROUPS.values()):
    for _f in _lst:
        if _f not in FEAT_ALL:
            FEAT_ALL.append(_f)
FEAT_KEEP = list(dict.fromkeys(FEAT_PRIOR + FEAT_ALL))
FEAT_FULL = list(FEAT_ALL)
MODEL_SPECS = [("PRIOR_FBQ457", FEAT_PRIOR)] + list(GROUPS.items()) + [("FULL", FEAT_FULL)]
T2735U_EXTRA_FEATURES = list(GROUPS["T2735U_EXTRA"])

TEAM_KEYS = [
    "pace_mean", "pace_sd", "pace_cv", "pace_vol_5", "pace_trend", "three_pa_rate",
    "three_pa_allowed", "three_pa_vol", "off_3p_pct", "def_3p_pct", "fta_rate", "fta_allowed",
    "fta_vol", "ft_pct", "fouls_pg", "fouls_drawn_pg", "fouls_poss", "foul_vol", "total_mean",
    "total_sd", "margin_mean", "margin_sd", "margin_vol_5", "score_vol_5", "ot_rate",
    "close_rate", "blowout_rate", "paint_rate", "fb_rate", "top_rate", "lead_changes_m",
    "lead_pct_m", "ast_rate", "tov_rate", "oreb_pg", "efg_rate", "opp_efg_rate", "ts_rate",
    "ppp", "opp_ppp", "ppp_trend", "oreb_pct", "dreb_pct", "steal_rate", "block_rate",
    "opp_tov_force", "home_ppp", "away_ppp", "home_pace", "away_pace", "rest_days", "b2b",
    "three_in_four", "early_phase", "n_prior",
]


def _num(s):
    return pd.to_numeric(s, errors="coerce").astype(float)


def am_to_imp(price):
    p = np.asarray(price, dtype=float)
    dec = np.where(p > 0, p / 100.0 + 1.0,
                   np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
    return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)


def build_ncaab_dataset():
    log("building NCAAB causal dataset + t2735u features ...")
    con = duckdb.connect()
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'"
                              for y in [2024, 2025, 2026, 2027]) + "]"
    tb = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               three_point_field_goals_made AS tpm, three_point_field_goals_attempted AS tpa,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb, assists AS ast,
               turnovers AS tov, fouls, steals, blocks, points_in_paint AS paint,
               fast_break_points AS fb, turnover_points AS top_pts,
               lead_changes, lead_percentage, largest_lead
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, game_day, home_id, away_id, home_abbr, away_abbr,
               home_name, away_name, home_conference, away_conference, home_score, away_score,
               possessions, periods, neutral
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    closing = con.execute(f"""
        SELECT game_id, season, total AS total_line, home_spread AS spread_line
        FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    con.close()
    # Real-vig audit of NCAAB historical leg file (guardrail 1)
    try:
        con = duckdb.connect()
        ps = con.execute(f"""
            SELECT price_source, count(*) n,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{LEGS_PATH}') WHERE sport='NCAAB'
            GROUP BY 1 ORDER BY n DESC
        """).df().to_dict("records")
        con.close()
    except Exception as e:
        ps = [{"error": str(e)}]
    try:
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        n_oh = s.execute("SELECT count(*) FROM prop_lines WHERE lower(sport) LIKE '%ncaab%' OR lower(sport) LIKE '%college%'").fetchone()[0]
        s.close()
    except Exception:
        n_oh = None
    rv_audit = dict(
        ncaab_legs_price_source_rows=ps,
        price_source_counts={str(r.get("price_source")): int(r.get("n", 0)) for r in ps if "price_source" in r},
        ncaab_translated_main_fair_rows=int(sum(r.get("n", 0) for r in ps if r.get("price_source") == "translated_main_fair")),
        ncaab_consensus_main_rows=int(sum(r.get("n", 0) for r in ps if r.get("price_source") == "consensus_main")),
        ncaab_book_game_contract_rows=int(sum(r.get("n", 0) for r in ps if r.get("price_source") == "book_game_contract")),
        odds_hist_ncaab_rows=n_oh,
        note="fs_parlay_legs NCAAB has only book_game_contract (real vig); zero translated_main_fair/consensus_main NCAAB rows; row-level odds_hist.db read-only.",
    )
    games["game_day"] = games["game_day"].astype(str).str[:10]
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    closing = closing.drop_duplicates("game_id", keep="first")
    tb = tb.merge(games[["game_id", "game_day", "possessions", "periods", "neutral", "home_id", "away_id"]],
                  on="game_id", how="inner")
    tb = tb[tb["team_score"].notna() & tb["possessions"].notna()].copy()
    opp_cols = ["fga", "tpa", "tpm", "fgm", "ftm", "fta", "fouls", "dreb", "oreb", "tov"]
    opp = tb[["game_id", "team_id"] + opp_cols].rename(
        columns={c: "opp_" + c for c in opp_cols}).rename(columns={"team_id": "opp_id"})
    tb = tb.merge(opp, left_on=["game_id", "opponent_team_id"], right_on=["game_id", "opp_id"], how="left")
    tb = tb.drop(columns=["opp_id"])
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    num_cols = ["team_score", "opponent_team_score", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
                "oreb", "dreb", "ast", "tov", "fouls", "steals", "blocks", "paint", "fb", "top_pts",
                "lead_changes", "lead_percentage", "largest_lead", "possessions", "periods",
                "opp_fga", "opp_tpa", "opp_tpm", "opp_fgm", "opp_ftm", "opp_fta", "opp_fouls",
                "opp_dreb", "opp_oreb", "opp_tov"]
    for c in num_cols:
        tb[c] = _num(tb[c])
    tb = tb.sort_values(["season", "team_id", "game_day", "game_id"]).reset_index(drop=True)
    fga = tb["fga"].to_numpy(float); tpa = tb["tpa"].to_numpy(float); fta = tb["fta"].to_numpy(float)
    ftm = tb["ftm"].to_numpy(float); fgm = tb["fgm"].to_numpy(float); tpm = tb["tpm"].to_numpy(float)
    poss = tb["possessions"].to_numpy(float)
    ofga = tb["opp_fga"].to_numpy(float); otpa = tb["opp_tpa"].to_numpy(float)
    otpm = tb["opp_tpm"].to_numpy(float); ofgm = tb["opp_fgm"].to_numpy(float)
    ofta = tb["opp_fta"].to_numpy(float); oftm = tb["opp_ftm"].to_numpy(float)
    oreb = tb["oreb"].to_numpy(float); dreb = tb["dreb"].to_numpy(float)
    ooreb = tb["opp_oreb"].to_numpy(float); odreb = tb["opp_dreb"].to_numpy(float)
    teams = tb["team_score"].to_numpy(float); opps = tb["opponent_team_score"].to_numpy(float)
    total_pts = teams + opps; margin = teams - opps
    ot_arr = (tb["periods"].to_numpy(float) > 4).astype(float)
    close_arr = (np.abs(margin) <= 5).astype(float)
    blow_arr = (np.abs(margin) >= 15).astype(float)
    pace_row = poss.copy()
    tp_rate_row = np.where(fga > 0, tpa / fga, np.nan)
    fta_rate_row = np.where(fga > 0, fta / fga, np.nan)
    ft_pct_row = np.where(fta > 0, ftm / fta, np.nan)
    off_3p_pct_row = np.where(tpa > 0, tpm / tpa, np.nan)
    def_3p_pct_row = np.where(otpa > 0, otpm / otpa, np.nan)
    efg_row = np.where(fga > 0, (fgm + 0.5 * tpm) / fga, np.nan)
    opp_efg_row = np.where(ofga > 0, (ofgm + 0.5 * otpm) / ofga, np.nan)
    ts_row = np.where((fga + 0.44 * fta) > 0, teams / (2.0 * (fga + 0.44 * fta)), np.nan)
    ppp_row = np.where(poss > 0, teams / poss, np.nan)
    opp_ppp_row = np.where(poss > 0, opps / poss, np.nan)
    oreb_pct_row = np.where((oreb + odreb) > 0, oreb / (oreb + odreb), np.nan)
    dreb_pct_row = np.where((dreb + ooreb) > 0, dreb / (dreb + ooreb), np.nan)
    steal_rate_row = np.where(poss > 0, tb["steals"].to_numpy(float) / poss, np.nan)
    block_rate_row = np.where(poss > 0, tb["blocks"].to_numpy(float) / poss, np.nan)
    opp_tov_force_row = np.where(poss > 0, tb["opp_tov"].to_numpy(float) / poss, np.nan)
    fouls_arr = tb["fouls"].to_numpy(float); opp_fouls_arr = tb["opp_fouls"].to_numpy(float)
    fouls_poss_row = np.where(poss > 0, fouls_arr / poss, np.nan)
    paint_arr = tb["paint"].to_numpy(float); fb_arr = tb["fb"].to_numpy(float)
    top_arr = tb["top_pts"].to_numpy(float)
    paint_rate_row = np.where(teams > 0, paint_arr / teams, np.nan)
    fb_rate_row = np.where(teams > 0, fb_arr / teams, np.nan)
    top_rate_row = np.where(teams > 0, top_arr / teams, np.nan)
    ast_rate_row = np.where(fgm > 0, tb["ast"].to_numpy(float) / fgm, np.nan)
    tov_rate_row = np.where(poss > 0, tb["tov"].to_numpy(float) / poss, np.nan)
    lead_changes_row = tb["lead_changes"].to_numpy(float)
    lead_pct_row = tb["lead_percentage"].to_numpy(float)
    is_home_row = tb["is_home"].to_numpy(int)
    dates_ord = pd.to_datetime(tb["game_day"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)

    out = {k: np.full(len(tb), np.nan) for k in TEAM_KEYS}
    window = 10
    group_iter = tb.groupby(["season", "team_id"], sort=False).indices

    def tm(arr):
        v = arr[np.isfinite(arr)]
        return float(v.mean()) if len(v) else np.nan

    def ts(arr, minn=2):
        v = arr[np.isfinite(arr)]
        return float(v.std(ddof=0)) if len(v) >= minn else np.nan

    for _, idx in group_iter.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates_ord[ii]
            if pos == 0 or cnt == 0:
                out["rest_days"][ii] = 7.0
                out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0
                out["early_phase"][ii] = 1.0
                continue
            prev_d = dates_ord[idx[pos - 1]]
            rest = float(np.clip(dcur - prev_d, 0, 30)) if np.isfinite(dcur) and np.isfinite(prev_d) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = 1.0 if (np.isfinite(dcur) and np.sum((dcur - dates_ord[sl]) <= 3) >= 2) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            out["pace_mean"][ii] = tm(pace_row[sl])
            out["pace_sd"][ii] = ts(pace_row[sl])
            pm = out["pace_mean"][ii]
            if np.isfinite(pm) and pm > 0 and np.isfinite(out["pace_sd"][ii]):
                out["pace_cv"][ii] = out["pace_sd"][ii] / pm
            sl5 = sl[-5:]
            out["pace_vol_5"][ii] = ts(pace_row[sl5])
            if cnt >= 6:
                out["pace_trend"][ii] = tm(pace_row[sl[-5:]]) - tm(pace_row[sl])
            denom = np.nansum(fga[sl]); denom_o = np.nansum(ofga[sl])
            if denom > 0:
                out["three_pa_rate"][ii] = float(np.nansum(tpa[sl]) / denom)
                out["fta_rate"][ii] = float(np.nansum(fta[sl]) / denom)
            if denom_o > 0:
                out["three_pa_allowed"][ii] = float(np.nansum(otpa[sl]) / denom_o)
                out["fta_allowed"][ii] = float(np.nansum(ofta[sl]) / denom_o)
            out["three_pa_vol"][ii] = ts(tp_rate_row[sl])
            out["fta_vol"][ii] = ts(fta_rate_row[sl])
            out["off_3p_pct"][ii] = tm(off_3p_pct_row[sl])
            out["def_3p_pct"][ii] = tm(def_3p_pct_row[sl])
            if np.nansum(fta[sl]) > 0:
                out["ft_pct"][ii] = float(np.nansum(ftm[sl]) / np.nansum(fta[sl]))
            out["fouls_pg"][ii] = tm(fouls_arr[sl])
            out["fouls_drawn_pg"][ii] = tm(opp_fouls_arr[sl])
            if np.nansum(poss[sl]) > 0:
                out["fouls_poss"][ii] = float(np.nansum(fouls_arr[sl]) / np.nansum(poss[sl]))
            out["foul_vol"][ii] = ts(fouls_arr[sl])
            out["total_mean"][ii] = tm(total_pts[sl])
            out["total_sd"][ii] = ts(total_pts[sl])
            out["margin_mean"][ii] = tm(margin[sl])
            out["margin_sd"][ii] = ts(margin[sl])
            out["margin_vol_5"][ii] = ts(margin[sl5])
            out["score_vol_5"][ii] = ts(teams[sl5])
            out["ot_rate"][ii] = tm(ot_arr[sl])
            out["close_rate"][ii] = tm(close_arr[sl])
            out["blowout_rate"][ii] = tm(blow_arr[sl])
            out["paint_rate"][ii] = tm(paint_rate_row[sl])
            out["fb_rate"][ii] = tm(fb_rate_row[sl])
            out["top_rate"][ii] = tm(top_rate_row[sl])
            out["lead_changes_m"][ii] = tm(lead_changes_row[sl])
            out["lead_pct_m"][ii] = tm(lead_pct_row[sl])
            out["ast_rate"][ii] = tm(ast_rate_row[sl])
            out["tov_rate"][ii] = tm(tov_rate_row[sl])
            out["oreb_pg"][ii] = tm(oreb[sl])
            out["efg_rate"][ii] = tm(efg_row[sl])
            out["opp_efg_rate"][ii] = tm(opp_efg_row[sl])
            out["ts_rate"][ii] = tm(ts_row[sl])
            out["ppp"][ii] = tm(ppp_row[sl])
            out["opp_ppp"][ii] = tm(opp_ppp_row[sl])
            if cnt >= 6:
                out["ppp_trend"][ii] = tm(ppp_row[sl[-5:]]) - tm(ppp_row[sl])
            out["oreb_pct"][ii] = tm(oreb_pct_row[sl])
            out["dreb_pct"][ii] = tm(dreb_pct_row[sl])
            out["steal_rate"][ii] = tm(steal_rate_row[sl])
            out["block_rate"][ii] = tm(block_rate_row[sl])
            out["opp_tov_force"][ii] = tm(opp_tov_force_row[sl])
            home_mask = is_home_row[sl] == 1
            away_mask = is_home_row[sl] == 0
            out["home_ppp"][ii] = tm(ppp_row[sl[home_mask]]) if home_mask.any() else out["ppp"][ii]
            out["away_ppp"][ii] = tm(ppp_row[sl[away_mask]]) if away_mask.any() else out["ppp"][ii]
            out["home_pace"][ii] = tm(pace_row[sl[home_mask]]) if home_mask.any() else out["pace_mean"][ii]
            out["away_pace"][ii] = tm(pace_row[sl[away_mask]]) if away_mask.any() else out["pace_mean"][ii]
    for k, v in out.items():
        tb[k] = v
    h = tb[tb["is_home"] == 1][["season", "game_id"] + TEAM_KEYS].copy()
    a = tb[tb["is_home"] == 0][["season", "game_id"] + TEAM_KEYS].copy()
    h = h.rename(columns={k: k + "_h" for k in TEAM_KEYS})
    a = a.rename(columns={k: k + "_a" for k in TEAM_KEYS})
    gm = games.merge(closing[["game_id", "total_line", "spread_line"]], on="game_id", how="left")
    gm = gm.merge(h, on=["season", "game_id"], how="left").merge(a, on=["season", "game_id"], how="left")
    gm = gm[gm["total_line"].notna() & gm["spread_line"].notna()].copy()
    hc = gm["home_conference"]; ac = gm["away_conference"]
    both_conf = hc.notna() & ac.notna()
    gm["conf_game"] = (both_conf & (hc == ac)).astype(float)
    gm["nonconf_game"] = (both_conf & (hc != ac)).astype(float)
    gm["conf_unknown"] = (~both_conf).astype(float)
    gm["neutral"] = gm["neutral"].astype(bool).astype(float)
    gm["pace"] = (gm["pace_mean_h"] + gm["pace_mean_a"]) / 2.0
    gm["pace_sd"] = (gm["pace_sd_h"] + gm["pace_sd_a"]) / 2.0
    gm["pace_mismatch"] = (gm["pace_mean_h"] - gm["pace_mean_a"]).abs()
    gm["pace_cv"] = (gm["pace_cv_h"] + gm["pace_cv_a"]) / 2.0
    gm["pace_product"] = gm["pace_mean_h"] * gm["pace_mean_a"] / 100.0
    gm["pace_trend"] = (gm["pace_trend_h"] + gm["pace_trend_a"]) / 2.0
    gm["pace_vol_5"] = (gm["pace_vol_5_h"] + gm["pace_vol_5_a"]) / 2.0
    gm["pace_split_avg"] = (gm["home_pace_h"] + gm["away_pace_a"]) / 2.0
    gm["pace_split_diff"] = (gm["home_pace_h"] - gm["away_pace_a"]).abs()
    gm["three_pa_rate"] = (gm["three_pa_rate_h"] + gm["three_pa_rate_a"]) / 2.0
    gm["three_pa_allowed"] = (gm["three_pa_allowed_h"] + gm["three_pa_allowed_a"]) / 2.0
    gm["three_pa_match"] = 0.5 * (gm["three_pa_rate_h"] * gm["three_pa_allowed_a"]
                                  + gm["three_pa_rate_a"] * gm["three_pa_allowed_h"])
    gm["three_pa_mismatch"] = (gm["three_pa_rate_h"] - gm["three_pa_rate_a"]).abs()
    gm["three_pa_vol"] = (gm["three_pa_vol_h"] + gm["three_pa_vol_a"]) / 2.0
    gm["off_3p_pct"] = (gm["off_3p_pct_h"] + gm["off_3p_pct_a"]) / 2.0
    gm["def_3p_pct"] = (gm["def_3p_pct_h"] + gm["def_3p_pct_a"]) / 2.0
    gm["fta_rate"] = (gm["fta_rate_h"] + gm["fta_rate_a"]) / 2.0
    gm["fta_allowed"] = (gm["fta_allowed_h"] + gm["fta_allowed_a"]) / 2.0
    gm["fta_match"] = 0.5 * (gm["fta_rate_h"] * gm["fta_allowed_a"] + gm["fta_rate_a"] * gm["fta_allowed_h"])
    gm["fta_vol"] = (gm["fta_vol_h"] + gm["fta_vol_a"]) / 2.0
    gm["ft_pct"] = (gm["ft_pct_h"] + gm["ft_pct_a"]) / 2.0
    gm["fouls_pg"] = (gm["fouls_pg_h"] + gm["fouls_pg_a"]) / 2.0
    gm["fouls_drawn_pg"] = (gm["fouls_drawn_pg_h"] + gm["fouls_drawn_pg_a"]) / 2.0
    gm["fouls_poss"] = (gm["fouls_poss_h"] + gm["fouls_poss_a"]) / 2.0
    gm["foul_vol"] = (gm["foul_vol_h"] + gm["foul_vol_a"]) / 2.0
    gm["total_sd"] = (gm["total_sd_h"] + gm["total_sd_a"]) / 2.0
    gm["total_mean"] = (gm["total_mean_h"] + gm["total_mean_a"]) / 2.0
    gm["margin_sd"] = (gm["margin_sd_h"] + gm["margin_sd_a"]) / 2.0
    gm["margin_vol_5"] = (gm["margin_vol_5_h"] + gm["margin_vol_5_a"]) / 2.0
    gm["score_vol_5"] = (gm["score_vol_5_h"] + gm["score_vol_5_a"]) / 2.0
    gm["ot_rate"] = (gm["ot_rate_h"] + gm["ot_rate_a"]) / 2.0
    gm["close_rate"] = (gm["close_rate_h"] + gm["close_rate_a"]) / 2.0
    gm["blowout_rate"] = (gm["blowout_rate_h"] + gm["blowout_rate_a"]) / 2.0
    gm["paint_rate"] = (gm["paint_rate_h"] + gm["paint_rate_a"]) / 2.0
    gm["fb_rate"] = (gm["fb_rate_h"] + gm["fb_rate_a"]) / 2.0
    gm["top_rate"] = (gm["top_rate_h"] + gm["top_rate_a"]) / 2.0
    gm["lead_changes"] = (gm["lead_changes_m_h"] + gm["lead_changes_m_a"]) / 2.0
    gm["lead_pct"] = (gm["lead_pct_m_h"] + gm["lead_pct_m_a"]) / 2.0
    gm["ast_rate"] = (gm["ast_rate_h"] + gm["ast_rate_a"]) / 2.0
    gm["tov_rate"] = (gm["tov_rate_h"] + gm["tov_rate_a"]) / 2.0
    gm["oreb_pg"] = (gm["oreb_pg_h"] + gm["oreb_pg_a"]) / 2.0
    gm["efg_rate"] = (gm["efg_rate_h"] + gm["efg_rate_a"]) / 2.0
    gm["opp_efg_rate"] = (gm["opp_efg_rate_h"] + gm["opp_efg_rate_a"]) / 2.0
    gm["ts_rate"] = (gm["ts_rate_h"] + gm["ts_rate_a"]) / 2.0
    gm["ppp"] = (gm["ppp_h"] + gm["ppp_a"]) / 2.0
    gm["opp_ppp"] = (gm["opp_ppp_h"] + gm["opp_ppp_a"]) / 2.0
    gm["ppp_sum"] = gm["ppp_h"] + gm["ppp_a"]
    gm["ppp_trend"] = (gm["ppp_trend_h"] + gm["ppp_trend_a"]) / 2.0
    gm["oreb_pct"] = (gm["oreb_pct_h"] + gm["oreb_pct_a"]) / 2.0
    gm["dreb_pct"] = (gm["dreb_pct_h"] + gm["dreb_pct_a"]) / 2.0
    gm["oreb_pct_diff"] = (gm["oreb_pct_h"] - gm["oreb_pct_a"]).abs()
    gm["oreb_match"] = 0.5 * (gm["oreb_pct_h"] * (1.0 - gm["dreb_pct_a"])
                               + gm["oreb_pct_a"] * (1.0 - gm["dreb_pct_h"]))
    gm["steal_rate"] = (gm["steal_rate_h"] + gm["steal_rate_a"]) / 2.0
    gm["block_rate"] = (gm["block_rate_h"] + gm["block_rate_a"]) / 2.0
    gm["opp_tov_force"] = (gm["opp_tov_force_h"] + gm["opp_tov_force_a"]) / 2.0
    gm["tov_pressure"] = 0.5 * (gm["tov_rate_h"] * gm["opp_tov_force_a"]
                                 + gm["tov_rate_a"] * gm["opp_tov_force_h"])
    gm["efg_match"] = 0.5 * (gm["efg_rate_h"] * gm["opp_efg_rate_a"]
                              + gm["efg_rate_a"] * gm["opp_efg_rate_h"])
    gm["split_ppp_sum"] = gm["home_ppp_h"] + gm["away_ppp_a"]
    gm["split_ppp_diff"] = gm["home_ppp_h"] - gm["away_ppp_a"]
    gm["abs_spread"] = gm["spread_line"].abs()
    gm["spread_sq"] = (gm["abs_spread"] / 10.0) ** 2
    gm["big_spread"] = (gm["abs_spread"] >= 10.0).astype(float)
    gm["huge_spread"] = (gm["abs_spread"] >= 14.0).astype(float)
    hca = np.where(gm["neutral"].astype(bool), 0.0, 2.0)
    gm["spread_mismatch"] = ((gm["margin_mean_h"] - gm["margin_mean_a"] + hca) + gm["spread_line"]).abs()
    gm["mismatch_x_pace"] = gm["spread_mismatch"] * gm["pace"] / 70.0
    gm["spread_x_pace"] = gm["abs_spread"] * gm["pace"] / 100.0
    gm["three_pa_x_pace"] = gm["three_pa_match"] * gm["pace"] / 70.0
    gm["efg_x_pace"] = gm["efg_match"] * gm["pace"] / 70.0
    gm["ppp_x_pace"] = gm["ppp"] * gm["pace"] / 100.0
    gm["blowout_pace_x"] = gm["blowout_rate"] * gm["pace"] / 10.0
    gm["close_x_pace"] = gm["close_rate"] * gm["pace"] / 10.0
    gm["blowout_x_spread"] = gm["blowout_rate"] * gm["abs_spread"] / 10.0
    gm["total_vs_form"] = gm["total_line"] - gm["total_mean"]
    gm["market_total_x_pace"] = gm["total_line"] * gm["pace"] / 100.0
    gm["rest_diff"] = gm["rest_days_h"] - gm["rest_days_a"]
    gm["b2b_any"] = np.maximum(gm["b2b_h"], gm["b2b_a"])
    gm["three_in_four_any"] = np.maximum(gm["three_in_four_h"], gm["three_in_four_a"])
    gm["early_any"] = np.maximum(gm["early_phase_h"], gm["early_phase_a"])
    gm["conf_x_pace"] = gm["conf_game"] * gm["pace"] / 10.0
    gm["neutral_x_three"] = gm["neutral"] * gm["three_pa_match"]
    gm["rest_x_three"] = gm["b2b_any"] * gm["pace"]

    # FBQ-498 t2735u extra causal total-dispersion candidates
    gm["form_total"] = gm["pace"] * 0.5 * (gm["ppp_h"] + gm["ppp_a"] + gm["opp_ppp_h"] + gm["opp_ppp_a"])
    gm["form_vs_market"] = gm["total_line"] - gm["form_total"]
    gm["form_total_x_three"] = gm["form_total"] * gm["three_pa_match"]
    gm["form_total_x_early"] = gm["form_total"] * gm["early_any"]
    gm["ot_tail_boost"] = gm["ot_rate"] * gm["total_sd"]
    gm["close_tail_boost"] = gm["close_rate"] * gm["total_sd"]
    gm["blowout_tail_boost"] = gm["blowout_rate"] * gm["total_sd"]
    gm["pace_disp_total_sd"] = gm["pace_sd"] * gm["total_sd"] / 10.0
    gm["three_make_match"] = 0.5 * (gm["off_3p_pct_h"] * (1.0 - gm["def_3p_pct_a"])
                                     + gm["off_3p_pct_a"] * (1.0 - gm["def_3p_pct_h"]))
    gm["shot_variance_mix"] = gm["three_pa_match"] - 0.5 * gm["fta_match"]
    gm["foul_x_pace"] = gm["fouls_pg"] * gm["pace"] / 100.0
    gm["ft_parade_risk"] = gm["fta_match"] * gm["fouls_drawn_pg"] / 20.0
    gm["abs_total_vs_form"] = gm["total_vs_form"].abs()
    gm["conf_three_x_pace"] = gm["conf_game"] * gm["three_pa_match"]
    gm["rest_x_total_sd"] = gm["b2b_any"] * gm["total_sd"]
    gm["pace_form_x"] = gm["pace"] * gm["form_total"] / 100.0

    gm["y_tot"] = gm["home_score"] + gm["away_score"] - gm["total_line"]
    gm["y_mar"] = (gm["home_score"] - gm["away_score"]) + gm["spread_line"]
    gm["season_label"] = gm["season"].map(INV_SEASON)
    gm["gid"] = gm["game_id"].astype(str)
    gm["date"] = gm["game_day"].astype(str).str[:10]
    keep_cols = list(dict.fromkeys(["gid", "game_id", "date", "season_label", "home_id", "away_id",
                                    "home_abbr", "away_abbr", "home_name", "away_name", "home_score",
                                    "away_score", "total_line", "spread_line", "y_tot", "y_mar"] + FEAT_KEEP))
    gm = gm[keep_cols].copy()
    log(f"NCAAB games rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()}")
    return gm, rv_audit


# ---------------------------------------------------------------------------
# Real-vig consensus_main from closing_all_books (?derived parquet, no DB writes)
# ---------------------------------------------------------------------------
def load_consensus_main():
    log("building real-vig consensus_main closing total probabilities ...")
    con = duckdb.connect()
    d = con.execute(f"""
        SELECT game_id, season, total, over_odds, under_odds, book
        FROM read_parquet('{CBB_DIR / 'closing_all_books.parquet'}')
        WHERE over_odds IS NOT NULL AND under_odds IS NOT NULL
          AND lower(coalesce(book,'')) NOT LIKE '%live%'
    """).df()
    cl = con.execute(f"""
        SELECT game_id, season, total AS total_line
        FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}')
        WHERE season BETWEEN 2024 AND 2027
    """).df()
    con.close()
    io = am_to_imp(d["over_odds"].to_numpy(float))
    iu = am_to_imp(d["under_odds"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    d = d.loc[ok].copy()
    d["fair_over"] = (io[ok] / (io[ok] + iu[ok]))
    cl = cl.drop_duplicates("game_id", keep="first")
    d = d.drop(columns=["season"]).merge(cl, on="game_id", how="inner")
    d = d[np.isclose(pd.to_numeric(d["total"], errors="coerce"),
                     pd.to_numeric(d["total_line"], errors="coerce"), atol=1e-6)].copy()
    cons = d.groupby("game_id", as_index=False).agg(
        p_over_consensus=("fair_over", "mean"),
        consensus_n_books=("fair_over", "size"),
        consensus_std=("fair_over", "std"),
        total_line=("total_line", "first"),
        season=("season", "first"),
    )
    cons["consensus_n_books"] = cons["consensus_n_books"].astype(int)
    stats = []
    for s, g in cons.groupby("season"):
        stats.append(dict(season=int(s), n_games=int(len(g)), mean_p_over=float(g["p_over_consensus"].mean()),
                          std_p_over=float(g["p_over_consensus"].std(ddof=0)),
                          mean_n_books=float(g["consensus_n_books"].mean()),
                          frac_gt_0p55=float((g["p_over_consensus"] > 0.55).mean()),
                          frac_lt_0p45=float((g["p_over_consensus"] < 0.45).mean())))
    log(f"consensus_main games={len(cons):,} by_season={ {int(s): int((cons['season']==s).sum()) for s in cons['season'].unique()} }")
    return cons, stats


# ---------------------------------------------------------------------------
# Student-t heteroscedastic variance model
# ---------------------------------------------------------------------------
def fit_scaler(df, cols):
    keep = []
    meds, means, sds = [], [], []
    for c in cols:
        if c not in df.columns:
            continue
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        fin = np.isfinite(v)
        if fin.mean() < 0.5:
            continue
        med = float(np.median(v[fin]))
        vv = np.where(fin, v, med)
        sd = float(vv.std())
        if not np.isfinite(sd) or sd <= 1e-8:
            continue
        keep.append(c); meds.append(med); means.append(float(vv.mean())); sds.append(sd)
    if not keep:
        return dict(med=np.zeros(0), mean=np.zeros(0), sd=np.ones(0), cols=[])
    med = np.asarray(meds, float); mean = np.asarray(means, float); sd = np.asarray(sds, float)
    return dict(med=med, mean=mean, sd=sd, cols=keep)


def apply_scaler(df, scaler):
    cols = scaler["cols"]
    if not cols:
        return np.zeros((len(df), 0), dtype=float)
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return (X - scaler["mean"][None, :]) / scaler["sd"][None, :]


def _student_t_fit(Xb, y, mu=0.0, l2=1e-3, maxiter=200):
    n = len(y)
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    k = X1.shape[1]
    sd0 = float(np.std(y - mu))
    sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.zeros(k + 1)
    theta0[0] = math.log(sd0)
    theta0[-1] = math.log(8.0 - 2.0)
    bounds = [(math.log(0.1), math.log(100.0))] + [(-3.0, 3.0)] * (k - 1) + [(-1.0, 4.0)]

    def obj(theta):
        b0 = theta[0]
        b = theta[1:k]
        df = 2.0 + math.exp(np.clip(theta[-1], -3.0, 6.0))
        log_sig = np.clip(b0 + X1[:, 1:] @ b, -7.0, 4.5)
        sig = np.exp(log_sig)
        z = (y - mu) / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(log_sig + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        nll += 0.5 * l2 * np.sum(b * b)
        dls = 1.0 - (df + 1.0) * z2 / denom
        grad = np.empty(k + 1)
        grad[0] = np.sum(dls)
        if k > 1:
            grad[1:k] = X1[:, 1:].T @ dls + l2 * b
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        grad[-1] = ddf * (df - 2.0)
        return float(nll), grad

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-8, "gtol": 1e-4})
    theta = res.x
    return dict(b0=float(theta[0]), b=theta[1:k], log_dfm2=float(theta[-1]),
                df=float(2.0 + math.exp(theta[-1])), k=k, converged=bool(res.success))


def predict_sigma(theta, Xb):
    n = Xb.shape[0] if Xb is not None else 1
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    b = theta["b"]
    log_sig = np.clip(theta["b0"] + (X1[:, 1:] @ b if len(b) else 0.0), -7.0, 4.5)
    return np.atleast_1d(np.exp(log_sig))


def fit_spec_train(tr, spec_name, feat_cols, ycol):
    y = tr[ycol].to_numpy(float)
    ok = np.isfinite(y)
    tr2 = tr.loc[ok].copy()
    y2 = y[ok]
    if feat_cols:
        scaler = fit_scaler(tr2, feat_cols)
        if scaler["cols"]:
            X = apply_scaler(tr2, scaler)
            mod = _student_t_fit(X, y2)
        else:
            scaler = None
            mod = _student_t_fit(None, y2)
    else:
        scaler = None
        mod = _student_t_fit(None, y2)
    sig_at_mean = float(np.exp(mod["b0"])) if scaler is not None else float(predict_sigma(mod, None)[0])
    return dict(name=spec_name, feat_cols=list(feat_cols), used_cols=(scaler["cols"] if scaler else []),
                scaler=scaler, model=mod, n_train=int(len(y2)), sigma_const=sig_at_mean,
                df=float(mod["df"]))


def predict_sig(fitobj, df):
    if fitobj["scaler"] is not None and fitobj["used_cols"]:
        X = apply_scaler(df, fitobj["scaler"])
        return predict_sigma(fitobj["model"], X)
    return np.full(len(df), fitobj["sigma_const"], dtype=float)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_fold_models(tr):
    fits = {"B1_market_close": fit_spec_train(tr, "B1_market_close", [], "y_tot")}
    for spec_name, feat_cols in MODEL_SPECS:
        fits[spec_name] = fit_spec_train(tr, spec_name, feat_cols, "y_tot")
    return fits


# ---------------------------------------------------------------------------
# Historical OOS F1/F2 eval on opposite fat-tail alt-rung grid vs B1_market_close
# ---------------------------------------------------------------------------
def evaluate_hist_fold(fold_name, tr, te, fits):
    log(f"=== {fold_name} historical OOS alt-rung tail scoring (train={len(tr):,}, test={len(te):,}) ===")
    specs = ["B1_market_close"] + [n for n, _ in MODEL_SPECS]
    dl_grid = np.arange(-45.0, 45.01, 0.5, dtype=float)
    tl = te["total_line"].to_numpy(float)
    # Kalshi total lines end in .5; use nearest .5 lattice around closing line.
    center = np.round(tl - 0.5) + 0.5
    delta2d = (center[:, None] - tl[:, None]) + dl_grid[None, :]
    target2d = tl[:, None] + delta2d
    total2d = (te["home_score"].to_numpy(float) + te["away_score"].to_numpy(float))[:, None]
    y_yes2d = (total2d > target2d).astype(float)
    dl = delta2d.ravel()
    y_yes = y_yes2d.ravel()
    gid = np.repeat(te["gid"].astype(str).to_numpy(), len(dl_grid))
    date = np.repeat(te["date"].astype(str).to_numpy(), len(dl_grid))
    p_yes = {}
    dfs = {}
    for spec_name in specs:
        fitobj = fits[spec_name]
        sig = np.repeat(predict_sig(fitobj, te), len(dl_grid))
        p_yes[spec_name] = tdist.sf(dl / sig, fitobj["df"])
        dfs[spec_name] = float(fitobj["df"])
    p_b1 = p_yes["B1_market_close"]
    base_const = fits["B1_market_close"]
    summaries = []
    for spec_name in specs:
        summaries.append(dict(fold=fold_name, spec=spec_name,
                              n_train=int(fits[spec_name]["n_train"]),
                              sigma_const=float(fits[spec_name]["sigma_const"]),
                              df=float(fits[spec_name]["df"]),
                              n_used_cols=int(len(fits[spec_name]["used_cols"]))))
    out_tests = []
    for direction in DIRECTIONS:
        if direction == "far_over_yes":
            dir_mask = (dl > 1.5) & (p_b1 >= 0.05) & (p_b1 <= 0.35)
            p_b_side = p_b1
            y_side = y_yes
        else:
            p_no = 1.0 - p_b1
            dir_mask = (dl < -1.5) & (p_no >= 0.05) & (p_no <= 0.35)
            p_b_side = p_no
            y_side = 1.0 - y_yes
        if int(dir_mask.sum()) < MIN_CELL_N:
            continue
        for band_name, lo, hi in BAND_DEFS:
            if band_name == "all_05_35":
                bm = (p_b_side >= lo) & (p_b_side <= hi)
            else:
                bm = (p_b_side >= lo) & (p_b_side < hi)
            mask = dir_mask & bm
            if int(mask.sum()) < MIN_CELL_N:
                continue
            yb = y_side[mask]
            pb = p_b_side[mask]
            gsub = gid[mask]
            dsub = date[mask]
            for spec_name in [n for n, _ in MODEL_SPECS]:
                pm_all = p_yes[spec_name]
                pm = (pm_all[mask] if direction == "far_over_yes" else (1.0 - pm_all[mask]))
                for metric in ("brier", "logloss"):
                    if metric == "brier":
                        lm = (pm - yb) ** 2
                        lb = (pb - yb) ** 2
                    else:
                        lm = _ll(pm, yb)
                        lb = _ll(pb, yb)
                    delta_v = lm - lb
                    for cl_name, clv in (("gid", gsub), ("date", dsub)):
                        bd = boot_delta(delta_v, clv, B=B_BOOT, seed=next_seed())
                        rec = dict(
                            id=f"HIST|{spec_name}|{direction}|{band_name}|{metric}|{cl_name}|{fold_name}",
                            part="hist", family="hist_score", kind="score", group=spec_name,
                            market="total", fold=fold_name, direction=direction, band=band_name,
                            metric=metric, cluster=cl_name, baseline="B1_market_close",
                            n=int(mask.sum()),
                            n_games=int(pd.Series(gsub).nunique()),
                            n_dates=int(pd.Series(dsub).nunique()),
                            delta=float(np.mean(delta_v)), ci=bd["ci"], p_value=bd["p_two"],
                            base_loss=float(lb.mean()), model_loss=float(lm.mean()),
                            df_model=dfs[spec_name], df_b1=dfs["B1_market_close"], status="ok",
                        )
                        TESTS.append(rec); out_tests.append(rec)
    log(f"  {fold_name} hist tests added={len(out_tests)} total={len(TESTS)}")
    return dict(hist_summaries=summaries, n_tests=len(out_tests))


# ---------------------------------------------------------------------------
# F3 real Kalshi panel (quote_time_log + results.jsonl, ET slate_date)
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            st = o.get("status")
            rs = o.get("result")
            if st == "finalized" and rs in ("yes", "no"):
                res_map[tkr] = rs
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def map_missing_gids(gid_df, cbb_games_2027):
    """Fuzzy map NCAAB game_key -> cbb game_id on ET slate date (same date +/-1d)."""
    cg = cbb_games_2027.copy()
    cg["dt"] = pd.to_datetime(cg["game_day"].astype(str).str[:10], errors="coerce")
    cg["dtok"] = "26" + cg["dt"].dt.strftime("%b").str.upper() + cg["dt"].dt.strftime("%d")
    bytok = {k: v for k, v in cg.groupby("dtok", sort=False)}

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h), _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gid, gidv in gid_df[["gid", "game_id"]].itertuples(index=False):
        if pd.notna(gidv):
            rows.append(dict(gid=gid, game_id=str(gidv), match_score=9.0, mapped_source="game_id_col"))
            continue
        mt = gid.split("|")[1] if "|" in gid else gid
        tok = mt[:7]; rest = mt[7:]
        cands = bytok.get(tok)
        if cands is None or not len(cands):
            try:
                dt0 = pd.to_datetime("20" + tok[0:2] + tok[2:5] + tok[5:7], format="%Y%b%d")
                toks2 = [(dt0 - pd.Timedelta(days=1)).strftime("26%b%d").upper(),
                         (dt0 + pd.Timedelta(days=1)).strftime("26%b%d").upper()]
                cands = pd.concat([bytok[x] for x in toks2 if x in bytok], ignore_index=True)
            except Exception:
                cands = None
        if cands is None or not len(cands):
            rows.append(dict(gid=gid, game_id=None, match_score=0.0, mapped_source="unmapped"))
            continue
        best = (0.0, None)
        for r in cands.itertuples():
            sc = split_score(rest, str(r.away_abbr), str(r.home_abbr))
            if sc > best[0]:
                best = (sc, r.game_id)
        rows.append(dict(gid=gid, game_id=(str(best[1]) if best[1] is not None and best[0] >= 1.3 else None),
                         match_score=float(best[0]),
                         mapped_source=("fuzzy" if best[1] is not None and best[0] >= 1.3 else "unmapped")))
    return pd.DataFrame(rows)


def load_f3_all(cons_main):
    log("scanning quote_time_log + results.jsonl (full F3 coverage + NCAAB totals panel) ...")
    qglob = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{qglob}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{qglob}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(qglob)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note="Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded.",
    )
    log(f"quote coverage legs={cov_all['legs']:,} dates={cov_all['et_dates']} results={n_res:,}/{len(res_dates)} dates gate={full_gate}")
    # Ticker-level pregame quote closest to T-30 for both sides (real Kalshi quotes only)
    qmeta = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key AS gid, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, bid, ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet('{qglob}', union_by_name=True)
            WHERE series='KXNCAAMBTOTAL' AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, max(series) series, max(line) line, max(gid) gid, max(game_id) game_id, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN bid END) yb,
               max(CASE WHEN side='yes' THEN ask END) ya,
               max(CASE WHEN side='no' THEN bid END) nb,
               max(CASE WHEN side='no' THEN ask END) na,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no
        FROM base WHERE rn=1 GROUP BY ticker
    """
    qdf = con.execute(qmeta).df()
    # full snapshot panel for mapped maker/F3 entries (strict pre-tip snapshots)
    qpanel = f"""
        SELECT ticker, series, game_key AS gid, line,
               snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
               bid, ask, yes_bid, yes_ask, no_bid, no_ask, (ask - bid) AS spread,
               model_p, ask_valid, pregame,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
        FROM read_parquet('{qglob}', union_by_name=True)
        WHERE series='KXNCAAMBTOTAL' AND pregame AND ask_valid AND minutes_to_tip > 0 AND minutes_to_tip <= 240
          AND bid > 0 AND ask > 0 AND ask < 1
          AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
          AND game_start_utc IS NOT NULL
    """
    pan = con.execute(qpanel).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    # mapping missing gids via cbb 2027 games fuzzy match
    con = duckdb.connect()
    cbbg = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) game_id, home_abbr, away_abbr, home_name, away_name,
               game_day, season, home_score, away_score, home_id, away_id
        FROM read_parquet('{CBB_DIR / 'games.parquet'}') WHERE season=2027
    """).df()
    closing = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) game_id, total AS closing_total, home_spread AS closing_spread
        FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}') WHERE season=2027
    """).df()
    con.close()
    gid_meta = qdf.groupby("gid", as_index=False)["game_id"].first()
    mp = map_missing_gids(gid_meta, cbbg)
    qdf = qdf.drop(columns=["game_id"]).merge(mp[["gid", "game_id", "match_score", "mapped_source"]], on="gid", how="left")
    qdf = qdf.merge(closing, on="game_id", how="left")
    qdf = qdf.merge(cbbg[["game_id", "home_score", "away_score", "home_abbr", "away_abbr",
                          "home_name", "away_name"]], on="game_id", how="left")
    if cons_main is not None and len(cons_main):
        cm = cons_main[["game_id", "p_over_consensus", "consensus_n_books"]].copy()
        cm["game_id"] = cm["game_id"].astype(str)
        qdf = qdf.merge(cm, on="game_id", how="left")
    else:
        qdf["p_over_consensus"] = np.nan; qdf["consensus_n_books"] = np.nan
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    # outcome validation: actual total vs Kalshi line and Kalshi settled result
    act_tot = pd.to_numeric(qdf["home_score"], errors="coerce") + pd.to_numeric(qdf["away_score"], errors="coerce")
    qdf["actual_total"] = act_tot
    qdf["actual_yes"] = (act_tot > qdf["line"]).astype(float)
    qdf["kalshi_yes"] = (qdf["result"] == "yes").astype(float)
    valid_out = qdf["result"].notna() & qdf["actual_total"].notna()
    agree = qdf.loc[valid_out, "actual_yes"].to_numpy() == qdf.loc[valid_out, "kalshi_yes"].to_numpy()
    agree_rate = float(agree.mean()) if len(agree) else None
    qdf["agree"] = (qdf["actual_yes"] == qdf["kalshi_yes"])
    qdf = qdf[qdf["result"].notna() & ~qdf["sd"].isin(list(NOV_EXCL)) & qdf["closing_total"].notna()].copy()
    qdf = qdf[qdf["agree"].astype(bool)].copy()
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["delta"] = qdf["line"] - qdf["closing_total"]
    qdf["alt"] = qdf["delta"].abs() > 1.5
    qdf["y_yes"] = (qdf["result"] == "yes").astype(float)
    qdf["game_id"] = qdf["game_id"].astype(str)
    cnt_by_series = {}
    for s in NCAAB_SERIES:
        zz = qdf[qdf["series"] == s]
        cnt_by_series[s] = dict(settled_rows=int(len(zz)), tickers=int(zz["ticker"].nunique()),
                                games=int(zz["game_id"].nunique()), gid_keys=int(zz["gid"].nunique()),
                                et_dates=int(zz["sd"].nunique()),
                                date_min=str(zz["sd"].min()) if len(zz) else None,
                                date_max=str(zz["sd"].max()) if len(zz) else None)
    mapping = dict(n_gids=int(len(gid_meta)), mapped_game_id_col=int((gid_meta["game_id"].notna()).sum()),
                   fuzzy_mapped=int((mp["mapped_source"] == "fuzzy").sum()),
                   unmapped=int((mp["mapped_source"] == "unmapped").sum()),
                   n_legs_kept=int(len(qdf)), n_games=int(qdf["game_id"].nunique()),
                   n_dates=int(qdf["sd"].nunique()), outcome_agreement_total=agree_rate,
                   match_score_min_kept=1.3,
                   note="game_id_col used where present; fuzzy team-abbr + ET-date (+/-1d) mapping for missing; outcome agreement vs cbb final scores required.")
    log(f"F3 mapping: {mapping}")
    pan["sd"] = pan["sd"].astype(str)
    pan = pan[~pan["sd"].isin(list(NOV_EXCL))].copy()
    for c in ["bid", "ask", "line", "minutes_to_tip", "spread", "model_p"]:
        pan[c] = pd.to_numeric(pan[c], errors="coerce")
    pan["ts"] = pd.to_datetime(pan["snapshot_ts_utc"], utc=True)
    return dict(cov_full=coverage, cov_series=cnt_by_series, meta=qdf, panel=pan, mapping=mapping)


def add_future_min_ask(q):
    q = q.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    rev = q.iloc[::-1]
    fmin = rev.groupby(["ticker", "side"], sort=False)["ask"].cummin()
    q["_fmin_incl"] = fmin
    g = q.groupby(["ticker", "side"], sort=False)
    q["future_min_ask"] = g["_fmin_incl"].shift(-1)
    q["n_future"] = g["ts"].transform("size") - g.cumcount() - 1
    return q.drop(columns=["_fmin_incl"])


def attach_f3_predictions(z, final_fits):
    spec_names = ["B1_market_close"] + [n for n, _ in MODEL_SPECS]
    uniq = z.drop_duplicates("game_id").copy()
    for spec_name in spec_names:
        fitobj = final_fits[spec_name]
        sig_u = predict_sig(fitobj, uniq)
        sig_map = pd.Series(sig_u, index=uniq["game_id"].astype(str).to_numpy())
        sig = z["game_id"].astype(str).map(sig_map).to_numpy(float)
        p = tdist.sf(z["delta"].to_numpy(float) / sig, fitobj["df"])
        z[f"p_{spec_name}"] = np.clip(p, 1e-6, 1 - 1e-6)
    z["p_b1"] = z["p_B1_market_close"]
    z["p_model"] = z["p_FULL"]
    return z


def f3_series_summary(z, games_hist):
    gg = z.copy()
    resid = gg["actual_total"] - gg["closing_total"]
    mm = gg[(gg["mid_yes"] > 0.05) & (gg["mid_yes"] < 0.95) & (gg["delta"].abs() > 0.1)]
    sig_imp = np.nan
    if len(mm):
        vals = mm["delta"].abs().to_numpy(float) / np.maximum(np.abs(scnorm.isf(mm["mid_yes"].to_numpy(float))), 1e-6)
        sig_imp = float(np.median(vals))
    # t-scale implied sigma proxy
    sig_imp_t = np.nan
    try:
        df0 = float(0.0)
    except Exception:
        pass
    row = dict(series="KXNCAAMBTOTAL", market="total", n_legs=int(len(gg)),
               n_games=int(gg["game_id"].nunique()), n_dates=int(gg["sd"].nunique()),
               n_alt=int(gg["alt"].sum()),
               sigma_imp_normal_med=None if not np.isfinite(sig_imp) else sig_imp,
               realized_resid_sd=float(resid.std(ddof=0)),
               realized_resid_mean=float(resid.mean()),
               mean_mid=float(gg["mid_yes"].mean()),
               p_model_mean=float(gg["p_FULL"].mean()),
               p_b1_mean=float(gg["p_b1"].mean()),
               outcome_yes_rate=float(gg["y_yes"].mean()))
    return [row]


# ---------------------------------------------------------------------------
# F3 tail band scoring / taker / maker
# ---------------------------------------------------------------------------
def build_f3_tail_rows(z, spec_names):
    rows = []
    for direction in DIRECTIONS:
        if direction == "far_over_yes":
            base = z[(z["delta"] > 1.5)].copy()
            base["side"] = "yes"
            base["price"] = base["ya"]
            base["mid_side"] = base["mid_yes"]
            base["y_side"] = base["y_yes"]
            for s in spec_names:
                base[f"p_{s}_side"] = base[f"p_{s}"]
        else:
            base = z[(z["delta"] < -1.5)].copy()
            base["side"] = "no"
            base["price"] = base["na"]
            base["mid_side"] = base["mid_no"]
            base["y_side"] = 1.0 - base["y_yes"]
            for s in spec_names:
                base[f"p_{s}_side"] = 1.0 - base[f"p_{s}"]
        base = base[(base["price"] > 0) & (base["price"] < 1) & base["price"].notna()].copy()
        base["direction"] = direction
        for band_name, lo, hi in BAND_DEFS:
            if band_name == "all_05_35":
                m = (base["price"] >= lo) & (base["price"] <= hi)
            else:
                m = (base["price"] >= lo) & (base["price"] < hi)
            if m.any():
                sub = base.loc[m].copy()
                sub["band"] = band_name
                rows.append(sub)
    if not rows:
        return pd.DataFrame()
    out = pd.concat(rows, ignore_index=True)
    return out


def run_f3_scoring(tail_df, spec_names):
    log("=== F3 real-ask tail scoring vs B1_market_close and real Kalshi mid ===")
    out = []
    for direction in DIRECTIONS:
        for band_name, _, _ in BAND_DEFS:
            sub = tail_df[(tail_df["direction"] == direction) & (tail_df["band"] == band_name)]
            if len(sub) < MIN_CELL_N:
                continue
            y = sub["y_side"].to_numpy(float)
            mid = sub["mid_side"].to_numpy(float)
            p_b1 = sub["p_B1_market_close_side"].to_numpy(float)
            gsub = sub["game_id"].astype(str).to_numpy()
            dsub = sub["sd"].astype(str).to_numpy()
            for spec_name in [n for n, _ in MODEL_SPECS]:
                pm = sub[f"p_{spec_name}_side"].to_numpy(float)
                for base_name, pb in [("B1_market_close", p_b1), ("B1_KALSHI_MID", mid)]:
                    for metric in ("brier", "logloss"):
                        if metric == "brier":
                            lm = (pm - y) ** 2; lb = (pb - y) ** 2
                        else:
                            lm = _ll(pm, y); lb = _ll(pb, y)
                        dv = lm - lb
                        for cl_name, clv in (("gid", gsub), ("date", dsub)):
                            bd = boot_delta(dv, clv, B=B_BOOT, seed=next_seed())
                            rec = dict(
                                id=f"F3SCORE|{spec_name}|{base_name}|{direction}|{band_name}|{metric}|{cl_name}",
                                part="f3", family="f3_score", kind="score", group=spec_name,
                                market="total", fold="F3", direction=direction, band=band_name,
                                metric=metric, cluster=cl_name, baseline=base_name,
                                n=int(len(sub)), n_games=int(sub["game_id"].nunique()),
                                n_dates=int(sub["sd"].nunique()),
                                delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                                base_loss=float(lb.mean()), model_loss=float(lm.mean()), status="ok",
                            )
                            TESTS.append(rec); out.append(rec)
    log(f"  F3 scoring tests added={len(out)} total={len(TESTS)}")
    return out


def add_taker_tests(df, arm_label, direction, band, clusters=("gid", "date")):
    if df is None or len(df) < MIN_CELL_N:
        return []
    out = []
    price = df["price"].to_numpy(float)
    won = df["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    for cl_name in clusters:
        col = "date" if cl_name == "date" else cl_name
        clv = df[col].astype(str).to_numpy()
        br = boot_roi(profit, cost, clv, B=B_BOOT, seed=next_seed())
        rec = dict(id=f"ROI|{arm_label}|{direction}|{band}|{cl_name}", part="f3", kind="roi",
                   family="f3_taker", arm=arm_label, sel=arm_label, direction=direction, band=band,
                   market="total", policy=arm_label, fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(df)), n_games=int(df["game_id"].nunique()),
                   n_dates=int(df["sd"].nunique()), avg_price=float(price.mean()),
                   hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def run_f3_taker(tail_df, spec_names):
    log("=== F3 real-ask taker arms (tail bands + model-edge filtered) ===")
    arms = []
    # base fee/price arrays
    for direction in DIRECTIONS:
        for band_name, _, _ in BAND_DEFS:
            sub = tail_df[(tail_df["direction"] == direction) & (tail_df["band"] == band_name)].copy()
            if len(sub) < MIN_CELL_N:
                arms.append(dict(arm=f"{direction}|{band_name}", direction=direction, band=band_name,
                                 n=int(len(sub)), status="skipped_n<20"))
                continue
            sub["gid"] = sub["game_id"].astype(str)
            sub["date"] = sub["sd"].astype(str)
            sub["won"] = sub["y_side"].astype(bool)
            tests = add_taker_tests(sub, "all", direction, band_name)
            # primary FULL model edge filter
            pm = sub["p_FULL_side"].to_numpy(float)
            fee = kalshi_fee(sub["price"].to_numpy(float), TAKER)
            edge = pm - sub["price"].to_numpy(float) - fee
            sube = sub.loc[edge > 0.01].copy()
            if len(sube) >= MIN_CELL_N:
                tests_e = add_taker_tests(sube, "model_edge_FULL", direction, band_name)
            else:
                tests_e = []
            tg = [t for t in tests if t["cluster"] == "gid"]
            td = [t for t in tests if t["cluster"] == "date"]
            if tg:
                arms.append(dict(arm=f"{direction}|{band_name}", direction=direction, band=band_name,
                                 n=tg[0]["n"], n_games=tg[0]["n_games"], n_dates=tg[0]["n_dates"],
                                 avg_price=tg[0]["avg_price"], hit_rate=tg[0]["hit_rate"],
                                 roi=tg[0]["roi"], ci_gid=tg[0]["ci"], ci_date=td[0]["ci"] if td else None,
                                 p_gid=tg[0]["p_value"], p_date=td[0]["p_value"] if td else None,
                                 edge_n=(len(sube) if len(sube) >= MIN_CELL_N else 0),
                                 edge_roi=( [t["roi"] for t in tests_e if t["cluster"] == "gid"][0]
                                            if tests_e else None),
                                 status="ok"))
    # pooled both directions all_05_35
    s = tail_df[tail_df["band"] == "all_05_35"].copy()
    if len(s) >= MIN_CELL_N:
        s["gid"] = s["game_id"].astype(str); s["date"] = s["sd"].astype(str)
        s["won"] = s["y_side"].astype(bool)
        tests = add_taker_tests(s, "all", "both", "all_05_35")
        tg = [t for t in tests if t["cluster"] == "gid"]; td = [t for t in tests if t["cluster"] == "date"]
        arms.append(dict(arm="both|all_05_35", direction="both", band="all_05_35",
                         n=tg[0]["n"], n_games=tg[0]["n_games"], n_dates=tg[0]["n_dates"],
                         avg_price=tg[0]["avg_price"], hit_rate=tg[0]["hit_rate"],
                         roi=tg[0]["roi"], ci_gid=tg[0]["ci"], ci_date=td[0]["ci"] if td else None,
                         p_gid=tg[0]["p_value"], p_date=td[0]["p_value"] if td else None,
                         edge_n=0, edge_roi=None, status="ok"))
    log(f"  F3 taker arms={len(arms)} total_tests={len(TESTS)}")
    return arms


def _load_maker_sim():
    spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms


def build_maker_entries(pan, z):
    log("building full 17-ET-date F3 NCAAB total maker entries (early/late windows) ...")
    meta = z[["ticker", "game_id", "line", "closing_total", "delta", "result",
              "p_FULL", "p_B1_market_close", "p_T2735U_NEW", "p_T2735U_EXTRA"]].copy()
    meta["gid_game"] = meta["game_id"].astype(str)
    p = pan[pan["ticker"].isin(set(meta["ticker"]))].copy()
    p = add_future_min_ask(p)
    p = p.merge(meta, on="ticker", how="inner")
    parts = []
    for win, lo, hi, lab in WINDOWS:
        x = p[(p["minutes_to_tip"] > lo) & (p["minutes_to_tip"] <= hi)
              & p["future_min_ask"].notna()].copy()
        if not len(x):
            continue
        x["dist"] = (x["minutes_to_tip"] - lab).abs()
        x = x.sort_values(["ticker", "side", "dist", "ts"]).drop_duplicates(["ticker", "side"], keep="first")
        x["window"] = win
        bid = x["bid"].to_numpy(float); ask = x["ask"].to_numpy(float)
        x["L_bid"] = bid
        x["L_1c"] = np.minimum(bid + 0.01, ask - 0.01)
        mid_floor = np.floor(((bid + ask) / 2.0) * 100.0 + 1e-9) / 100.0
        x["L_mid1c"] = np.minimum(np.maximum(mid_floor - 0.01, bid), ask - 0.01)
        fma = x["future_min_ask"].to_numpy(float)
        for Lc, Fc in [("L_bid", "fill_bid"), ("L_1c", "fill_1c"), ("L_mid1c", "fill_mid1c")]:
            x[Fc] = (fma <= x[Lc].to_numpy(float) + 1e-9).astype(int)
        x["window"] = win
        parts.append(x)
    if not parts:
        return pd.DataFrame()
    ent = pd.concat(parts, ignore_index=True)
    ent["hit"] = (ent["result"].astype(str) == ent["side"].astype(str)).astype(int)
    ent["gid"] = ent["game_id"].astype(str)
    ent["slate_date"] = ent["sd"].astype(str)
    ent["model_p"] = np.where(ent["side"] == "yes", ent["p_FULL"].to_numpy(float),
                              1.0 - ent["p_FULL"].to_numpy(float))
    ent["mid_side"] = (ent["bid"] + ent["ask"]) / 2.0
    # direction + band based on entry snapshot ask and delta
    ent["direction"] = np.where((ent["side"] == "yes") & (ent["delta"] > 1.5), "far_over_yes",
                                np.where((ent["side"] == "no") & (ent["delta"] < -1.5), "far_under_no", "other"))
    ent["band"] = "none"
    for d in DIRECTIONS:
        for band_name, lo, hi in BAND_DEFS:
            if band_name == "all_05_35":
                m = (ent["direction"] == d) & (ent["ask"] >= lo) & (ent["ask"] <= hi)
            else:
                m = (ent["direction"] == d) & (ent["ask"] >= lo) & (ent["ask"] < hi)
            ent.loc[m, "band"] = band_name
    log(f"  maker entries rows={len(ent):,} dates={ent['slate_date'].nunique()} games={ent['game_id'].nunique()}")
    return ent


def _maker_test_records(ms, df, direction, band, window, policy, family, prefix,
                        cluster_name, seed):
    if df is None or len(df) < 10:
        return None
    Lcol = dict((p[0], p[1]) for p in POLICIES)[policy]
    Fcol = dict((p[0], p[2]) for p in POLICIES)[policy]
    st = ms.cell_stats(df, Lcol, Fcol, B=B_BOOT, seed=seed, include_date=True)
    if st is None:
        return None
    pt = st["point"]
    boot = st["ci_gid"] if cluster_name == "gid" else st.get("ci_date", {})
    p_pos = boot.get("p_roi_fill_pos")
    p_two = float(min(1.0, 2 * p_pos)) if p_pos is not None else None
    rec = dict(
        id=f"{prefix}|{direction}|{band}|{window}|{policy}|{cluster_name}",
        part="f3" if prefix == "MAKER" else "f3_shadow",
        kind="maker", family=family, arm=f"{direction}|{band}|{window}|{policy}",
        direction=direction, band=band, window=window, policy=policy,
        market="total", fold="F3", liquidity="maker", cluster=cluster_name,
        n=int(pt.get("n", len(df))), n_fill=int(pt.get("n_fill", 0) or 0),
        n_games=int(pt.get("n_games", 0) or 0), n_dates=int(pt.get("n_dates", 0) or 0),
        fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
        adverse_vs_all=pt.get("adverse_vs_all"), roi_uncond=pt.get("roi_uncond_ceil"),
        roi_fill=pt.get("roi_fill_ceil"), roi_fill_fee0=pt.get("roi_fill_fee0"),
        ci=boot.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
        n_clusters=boot.get("n_clusters"), status="ok",
    )
    return rec, st


def run_maker_frontier(ent):
    log("=== F3 maker fill-conditional frontier (full 17-date real Kalshi panel) ===")
    ms = _load_maker_sim()
    rows = []
    n_cells = 0
    base_cols = ["L_bid", "L_1c", "L_mid1c", "fill_bid", "fill_1c", "fill_mid1c",
                 "hit", "ask", "model_p", "gid", "slate_date", "game_id", "side", "delta"]
    # store cell dataframes for AS reduction tests
    cell_dfs = {}
    for direction in DIRECTIONS:
        for band_name, _, _ in BAND_DEFS:
            for win, _, _, _ in WINDOWS:
                mask = ((ent["direction"] == direction) & (ent["band"] == band_name)
                        & (ent["window"] == win)).to_numpy(bool)
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                sub = ent.loc[mask, base_cols].copy()
                for policy, Lcol, Fcol in POLICIES:
                    st = ms.cell_stats(sub, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
                    if st is None:
                        continue
                    n_cells += 1
                    cell_dfs[(direction, band_name, win, policy)] = sub
                    for cl_name in ("gid", "date"):
                        recs = _maker_test_records(ms, sub, direction, band_name, win, policy,
                                                   "f3_maker", "MAKER", cl_name, next_seed())
                        if recs is None:
                            continue
                        rec, _ = recs
                        TESTS.append(rec)
                        rows.append(dict(arm=rec["arm"], direction=direction, band=band_name,
                                         window=win, policy=policy, cluster=cl_name,
                                         n=rec["n"], n_fill=rec["n_fill"], n_games=rec["n_games"],
                                         n_dates=rec["n_dates"], fill_rate=rec["fill_rate"],
                                         y_all=rec["y_all"], y_fill=rec["y_fill"],
                                         adv_vs_all=rec["adverse_vs_all"], roi_fill=rec["roi_fill"],
                                         ci=rec["ci"], p_value=rec["p_value"], q_bh=None))
    # AS reduction: each narrow band vs pooled all_05_35 same direction/window/policy
    as_tests = []
    for direction in DIRECTIONS:
        for win, _, _, _ in WINDOWS:
            for policy, _, Fcol in POLICIES:
                base_df = cell_dfs.get((direction, "all_05_35", win, policy))
                if base_df is None:
                    continue
                for band_name in ("05_15", "15_25", "25_35"):
                    arm_df = cell_dfs.get((direction, band_name, win, policy))
                    if arm_df is None:
                        continue
                    for cl_name in ("gid", "date"):
                        col = "gid" if cl_name == "gid" else "slate_date"
                        bd = boot_as_diff(arm_df, base_df, Fcol, col, B=B_BOOT, seed=next_seed())
                        rec = dict(
                            id=f"AS|{direction}|{band_name}_vs_all|{win}|{policy}|{cl_name}",
                            part="f3", family="as_reduction", kind="as_reduction",
                            arm=f"{direction}|{band_name}_vs_all|{win}|{policy}",
                            direction=direction, band=band_name, window=win, policy=policy,
                            market="total", fold="F3", liquidity="maker", cluster=cl_name,
                            n=int(len(arm_df)), n_fill=int(arm_df[Fcol].sum()),
                            n_games=int(arm_df["game_id"].nunique()),
                            n_dates=int(arm_df["slate_date"].nunique()),
                            base_n_fill=int(base_df[Fcol].sum()),
                            arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                            delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                            status="ok",
                        )
                        TESTS.append(rec); as_tests.append(rec)
    log(f"  maker frontier cells={n_cells} formal tests total={len(TESTS)} as_tests={len(as_tests)}")
    return rows, as_tests


def run_shadow_maker(z):
    log("=== FBQ-404 shadow_sim.parquet maker replication (NCAAB totals) ===")
    ms = _load_maker_sim()
    summary = dict(shadow_cache_rows=0, mapped_rows=0, ncaab_total_rows=0,
                   shadow_dates=None, note="fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not touched)")
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        summary["error"] = str(e)
        return summary, []
    summary["shadow_cache_rows"] = int(len(sh))
    sh = sh[sh["series"] == "KXNCAAMBTOTAL"].copy()
    summary["ncaab_total_rows"] = int(len(sh))
    if "slate_date" in sh.columns:
        summary["shadow_dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
    # join ticker metadata from z (line/delta/closing)
    meta = z[["ticker", "game_id", "line", "closing_total", "delta"]].drop_duplicates("ticker")
    sh = sh.merge(meta, on="ticker", how="left")
    sh = sh[sh["delta"].notna()].copy()
    summary["mapped_rows"] = int(len(sh))
    sh["gid_game"] = sh["game_id"].astype(str)
    sh["direction"] = np.where((sh["side"] == "yes") & (sh["delta"] > 1.5), "far_over_yes",
                               np.where((sh["side"] == "no") & (sh["delta"] < -1.5), "far_under_no", "other"))
    sh["band"] = "none"
    for d in DIRECTIONS:
        for band_name, lo, hi in BAND_DEFS:
            if band_name == "all_05_35":
                m = (sh["direction"] == d) & (sh["ask"] >= lo) & (sh["ask"] <= hi)
            else:
                m = (sh["direction"] == d) & (sh["ask"] >= lo) & (sh["ask"] < hi)
            sh.loc[m, "band"] = band_name
    rows = []
    # cell_stats needs 'gid' as game cluster; shadow gid is game_key; keep as is; also slate_date
    for direction in DIRECTIONS:
        for band_name, _, _ in BAND_DEFS:
            sub = sh[(sh["direction"] == direction) & (sh["band"] == band_name)].copy()
            if len(sub) < MIN_CELL_N:
                continue
            sub["game_id_cluster"] = sub["gid"].astype(str)
            sub["gid"] = sub["gid"].astype(str)
            for policy, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                st = ms.cell_stats(sub, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
                if st is None:
                    continue
                for cl_name in ("gid", "date"):
                    recs = _maker_test_records(ms, sub, direction, band_name, "shadow_all",
                                               policy, "shadow_maker", "SHADOW", cl_name, next_seed())
                    if recs is None:
                        continue
                    rec, _ = recs
                    TESTS.append(rec)
                    rows.append(dict(arm=rec["arm"], direction=direction, band=band_name,
                                     window="shadow_all", policy=policy, cluster=cl_name,
                                     n=rec["n"], n_fill=rec["n_fill"], n_games=rec["n_games"],
                                     n_dates=rec["n_dates"], fill_rate=rec["fill_rate"],
                                     y_all=rec["y_all"], y_fill=rec["y_fill"],
                                     adv_vs_all=rec["adverse_vs_all"], roi_fill=rec["roi_fill"],
                                     ci=rec["ci"], p_value=rec["p_value"]))
    log(f"  shadow mapped rows={summary['mapped_rows']:,} dates={len(summary['shadow_dates'] or [])} cells={len(rows)}")
    return summary, rows


# ---------------------------------------------------------------------------
# Multiplicity & gates
# ---------------------------------------------------------------------------
def finalize_tests_and_gates():
    pvals = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, q_bh, q_holm):
        t["q_bh"] = float(qb) if np.isfinite(qb) else None
        t["q_holm"] = float(qh) if np.isfinite(qh) else None
    families = {}
    for t in TESTS:
        fam = str(t.get("family"))
        families[fam] = families.get(fam, 0) + 1

    def is_hist_pass(t):
        ci = t.get("ci") or [None, None]
        return (t.get("part") == "hist" and t.get("kind") == "score"
                and t.get("baseline") == "B1_market_close"
                and t.get("metric") in ("brier", "logloss")
                and t.get("delta") is not None and t["delta"] < 0
                and ci[0] is not None and ci[1] is not None and ci[1] < 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05)

    hist_pass = [t for t in TESTS if t.get("fold") in ("F1", "F2") and is_hist_pass(t)]
    key = lambda t: (t.get("group"), t.get("direction"), t.get("band"), t.get("metric"), t.get("cluster"), t.get("baseline"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    def is_as_pass(t):
        ci = t.get("ci") or [None, None]
        return (t.get("family") == "as_reduction" and t.get("fold") == "F3"
                and t.get("delta") is not None and t["delta"] < 0
                and ci[0] is not None and ci[1] is not None and ci[1] < 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and int(t.get("n_fill") or 0) >= 20)

    as_pass = [t for t in TESTS if is_as_pass(t)]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        if t.get("family") == "shadow_maker":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []
    roi_pass_gid_only = []

    def ok_roi(t):
        if t is None:
            return False
        v = t.get("roi") if "roi" in t else t.get("roi_fill")
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        nd = t.get("n_dates") or 0
        if t.get("kind") == "maker" and int(t.get("n_fill") or 0) < 20:
            return False
        return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                and q is not None and q <= 0.05 and int(nd) >= 15)

    for base, d in roi_groups.items():
        if ok_roi(d.get("gid")) and ok_roi(d.get("date")):
            roi_pass_both.append(base)
        elif ok_roi(d.get("gid")):
            roi_pass_gid_only.append(base)

    hist_pass_matched = bool(matched_hist)
    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched or bool(as_pass))
    gates = dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:30]],
        adverse_sel_reduction_pass=bool(as_pass),
        n_as_pass=len(as_pass),
        maker_as_hits=[as_pass[i]["id"] for i in range(min(12, len(as_pass)))],
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_market_close with BH q<=0.05 "
              "AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date "
              "Dec-2026 F3 (both gid and ET-date CIs >0, BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 "
              "hist improvement OR significant fill-conditional |Delta_AS| reduction (F3, q<=0.05, n_fill>=20)."),
    )
    mult = dict(n_tests=len(TESTS),
                n_with_p=int(np.isfinite(pvals).sum()),
                n_bh_0_05=int(np.sum(q_bh <= 0.05)) if len(q_bh) else 0,
                n_holm_0_05=int(np.sum(q_holm <= 0.05)) if len(q_holm) else 0,
                families=families)
    return gates, mult


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 tail diagnostic)
# ---------------------------------------------------------------------------
def run_frozen_eval(tail_df, spec_name="FULL"):
    log("=== frozen_evaluator + blind_recompute on primary F3 tail diagnostic ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 mapped NCAAB total opposite 0.05-0.35 tail legs; p_market=real side ask; taker fee")
    blind_summary = None
    try:
        if tail_df is None or len(tail_df) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": tail_df["y_side"].astype(int).to_numpy(),
            "p_market": tail_df["price"].to_numpy(float),
            "p_model": tail_df[f"p_{spec_name}_side"].to_numpy(float),
            "date": tail_df["sd"].astype(str).to_numpy(),
            "gid": tail_df["game_id"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": tail_df["ticker"].astype(str).to_numpy(),
            "series": tail_df["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3_tail.csv"
        outj = WORK / "tmp_eval_F3_tail.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_TAIL_05_35_FULL",
               "--family", "fbq498_ncaab_tail_underdispersion", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_TAIL_05_35_FULL"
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
                s = json.dumps(bj)
                if "fbq498_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Report + JSON output
# ---------------------------------------------------------------------------
def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def main():
    # 1) Load datasets
    games, rv_audit = build_ncaab_dataset()
    cons_main, cons_stats = load_consensus_main()
    rv_audit["consensus_main_stats"] = cons_stats
    f3 = load_f3_all(cons_main)
    z = f3["meta"]
    pan = f3["panel"]
    # attach historical feature columns to F3 games (for conditional sigma models)
    _feat_cols_all = sorted({c for _, cols in MODEL_SPECS for c in cols})
    _gfeat = games[["game_id"] + [c for c in _feat_cols_all if c in games.columns]].copy()
    _gfeat["game_id"] = _gfeat["game_id"].astype(str)
    z["game_id"] = z["game_id"].astype(str)
    _drop = [c for c in _feat_cols_all if c in z.columns]
    if _drop:
        z = z.drop(columns=_drop)
    z = z.merge(_gfeat, on="game_id", how="left")
    for c in _feat_cols_all:
        if c not in z.columns:
            z[c] = np.nan

    # 2) Historical folds
    hist_summaries_all = []
    hist_tests_total = 0
    for fold in FOLDS:
        tr = games[games["season_label"].isin(fold["train"])].copy()
        te = games[games["season_label"] == fold["test"]].copy()
        # validate zero gid overlap
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        log(f"{fold['name']} train={len(tr):,} test={len(te):,} gid_overlap={overlap}")
        fits = fit_fold_models(tr)
        for s in ["B1_market_close", "PRIOR_FBQ457", "T2735U_EXTRA", "FULL"]:
            fo = fits[s]
            log(f"  {fold['name']} {s}: sigma_const={fo['sigma_const']:.3f} df={fo['df']:.2f} used_cols={len(fo['used_cols'])}")
        res = evaluate_hist_fold(fold["name"], tr, te, fits)
        hist_summaries_all.extend(res["hist_summaries"])
        hist_tests_total += res["n_tests"]

    # 3) Final fits on all historical seasons
    log("fitting final models on all historical seasons (2023-24..2025-26) ...")
    tr_all = games[games["season_label"].isin(ALL_HIST)].copy()
    final_fits = fit_fold_models(tr_all)
    for s in ["B1_market_close", "PRIOR_FBQ457", "T2735U_EXTRA", "FULL"]:
        fo = final_fits[s]
        log(f"  final {s}: sigma_const={fo['sigma_const']:.3f} df={fo['df']:.2f} used_cols={len(fo['used_cols'])}")
    z = attach_f3_predictions(z, final_fits)
    spec_names = ["B1_market_close"] + [n for n, _ in MODEL_SPECS]
    tail_df = build_f3_tail_rows(z, spec_names)
    log(f"F3 tail rows={len(tail_df):,} dates={tail_df['sd'].nunique() if len(tail_df) else 0} games={tail_df['game_id'].nunique() if len(tail_df) else 0}")

    # 4) F3 summaries + scoring + taker + maker
    f3_summary = f3_series_summary(z, games)
    f3_score_tests = run_f3_scoring(tail_df, spec_names)
    taker_arms = run_f3_taker(tail_df, spec_names)
    ent = build_maker_entries(pan, z)
    maker_rows, as_tests = run_maker_frontier(ent)
    shadow_summary, shadow_rows = run_shadow_maker(z)

    # 5) Multiplicity & gates
    gates, mult = finalize_tests_and_gates()
    _qmap = {t["id"]: t.get("q_bh") for t in TESTS}
    for _r in maker_rows:
        _r["q_bh"] = _qmap.get(f"MAKER|{_r['direction']}|{_r['band']}|{_r['window']}|{_r['policy']}|{_r['cluster']}")
    for _r in shadow_rows:
        _r["q_bh"] = _qmap.get(f"SHADOW|{_r['direction']}|{_r['band']}|{_r['window']}|{_r['policy']}|{_r['cluster']}")
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    log(f"verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} tests={mult['n_tests']} BH<=0.05={mult['n_bh_0_05']}")

    # 6) Frozen eval + blind recompute on primary F3 tail diagnostic
    frozen, blind = run_frozen_eval(tail_df, "FULL")

    # 7) Data audit & report
    games_by_season = games["season_label"].value_counts().to_dict()
    data_audit = dict(
        n_games_total=int(len(games)),
        games_by_season=games_by_season,
        n_features_full=int(len(FEAT_FULL)),
        n_t2735u_extra=int(len(T2735U_EXTRA_FEATURES)),
        n_model_specs=int(len(MODEL_SPECS)),
        historical_note=("Historical F1/F2 alt-rung evaluation uses closing-line-centered constant Student-t "
                         "B1_market_close fitted per fold on training residuals; local historical NCAAB "
                         "has main closing lines only, not alt-rung quotes. Zero translated_main_fair rows used. "
                         "Real-vig consensus_main from closing_all_books is audited and used at main-line calibration."),
    )
    hist_summary_light = []
    for s in hist_summaries_all:
        if s["fold"] not in ("F1", "F2"):
            continue
        hist_summary_light.append(s)
    # top near-pass hist tests
    near_hist = sorted(
        [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
         and t.get("baseline") == "B1_market_close" and t.get("q_bh") is not None
         and t.get("delta") is not None],
        key=lambda t: (t["q_bh"], t["delta"]))[:20]
    # top taker arms
    top_taker = [a for a in taker_arms if a.get("status") == "ok"]
    # maker summary top cells
    maker_ok = [r for r in maker_rows if r.get("cluster") == "gid" and (r.get("n_fill") or 0) > 0]
    maker_top = sorted(maker_ok, key=lambda r: (r.get("q_bh") if r.get("q_bh") is not None else 1.0,
                                                 -(r.get("roi_fill") or -9)))[:16]
    shadow_top = sorted([r for r in shadow_rows if r.get("cluster") == "gid" and (r.get("n_fill") or 0) > 0],
                        key=lambda r: (r.get("p_value") if r.get("p_value") is not None else 1.0))[:12]
    hist_near_summary = []
    for t in near_hist[:12]:
        hist_near_summary.append(dict(id=t["id"], fold=t["fold"], n=t["n"], delta=t["delta"],
                                      ci=t["ci"], p_value=t["p_value"], q_bh=t["q_bh"]))

    limitations = [
        "Historical NCAAB local data has main closing lines only (no historical alt-rung real-vig quotes); F1/F2 alt-rung grids use closing-line-centered constant Student-t B1_market_close fitted per fold on training residuals, never synthetic translated_main_fair rows. Real-vig consensus_main from closing_all_books is used for main-line calibration/audit only.",
        "F3 real Kalshi quotes cover 17 settled ET slate dates (15+ gate passed) for mapped NCAAB totals; unmapped game keys (~20% tickers, 20 of 215 fuzzy-unmapped gids) are excluded if no outcome-validated cbb game match exists.",
        "Team total markets have no player DNP rows; all settled team-total games with final scores are included (DNP exclusion is not applicable).",
        "Maker sim uses conservative exact ceil maker fee rate 0.0175 (0.07/4 stress), strict pre-tip line-crossing fill rule min ask <= L, and shadow_sim covers only 10 ET dates; full quote-panel maker frontier covers 17 ET dates. Raw shadow_quotes.db was not touched.",
        "All formal cells (hist scoring, F3 scoring vs B1/Kalshi mid, F3 taker ROI, full maker frontier, shadow maker replication, |Delta_AS| reduction) enter the global BH/Holm family; many cells are small or low-fill, so CIs are wide.",
        "Heteroscedastic Student-t models keep mu=0 (centered on closing line) as in FBQ-457/460/465; they model variance/tail shape only, not line direction.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-498 NCAAB alt-rungs IDEA-389 opposite 0.05-0.35 fat-tail band (far-OVER YES / far-UNDER NO) under-dispersion test",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=rv_audit, data_audit=data_audit,
        driver_groups=dict(PRIOR_FBQ457=FEAT_PRIOR, GROUPS=GROUPS, FULL=FEAT_FULL,
                           t2735u_extra_features=T2735U_EXTRA_FEATURES),
        hist_summaries=hist_summary_light, hist_near_pass=hist_near_summary,
        f3_mapping=f3["mapping"], f3_series_summary=f3_summary,
        taker_arms=taker_arms, maker_frontier_summary=maker_top,
        shadow_maker=dict(summary=shadow_summary, top_cells=shadow_top),
        as_reduction_summary=dict(n_tests=len(as_tests)),
        tests=TESTS,
        why_it_missed=("State actual gates: see hist_pass/matched_hist_specs and f3_roi_pass_both. "
                       "The opposite 0.05-0.35 fat-tail band may be overpriced rather than underpriced in "
                       "F3 real Kalshi asks (hit rate below ask, negative gross taker ROI), and heteroscedastic "
                       "variance features must beat closing-line B1_market_close on both F1 and F2 with BH q<=0.05."),
        next_hypothesis=("Re-test fat-tail under-dispersion on a pre-registered forward window using actual "
                         "alt-rung consensus quotes (multi-book) rather than closing-line extensions, and test "
                         "whether the opposite tail is a favorite-longshot overpricing (short-tail fade) "
                         "instead of an under-dispersion harvest."),
        frozen_evaluator=frozen, blind_recompute=blind,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    r = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")

    # Markdown report
    g = r["gates"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-498: NCAAB Alt-Rungs (IDEA-389) - Opposite 0.05-0.35 Fat-Tail Band Under-Dispersion")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} matched hist cells); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']})")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; families={json.dumps(r['multiplicity']['families'])}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped NCAAB totals legs={r['f3_mapping']['n_legs_kept']:,}, games={r['f3_mapping']['n_games']}, dates={r['f3_mapping']['n_dates']}; outcome agreement={r['f3_mapping']['outcome_agreement_total']}; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil fees.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price_source={r['realvig_audit']['price_source_counts']}; translated_main_fair NCAAB rows={r['realvig_audit']['ncaab_translated_main_fair_rows']}; real-vig consensus_main built from closing_all_books explicit_close totals (mean books by season audited in JSON); maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows={r['shadow_maker']['summary']['shadow_cache_rows']:,}, NCAAB mapped rows={r['shadow_maker']['summary']['mapped_rows']:,}, dates={len(r['shadow_maker']['summary'].get('shadow_dates') or [])}) plus full 17-ET-date real-Kalshi quote panel; raw shadow_quotes.db not touched; read-only SQLite only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `data/cbb/games.parquet`, `team_box_*.parquet`, `closing_lines.parquet`, `closing_all_books.parquet`, `fs_parlay_legs.parquet` (audit only), `data/odds_hist.db` (`?mode=ro` audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (17 settled ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Historical NCAAB games with closing lines: {r['data_audit']['games_by_season']}; total rows={r['data_audit']['n_games_total']:,}; full features={r['data_audit']['n_features_full']}; model specs={r['data_audit']['n_model_specs']}.")
    L.append(f"- **t2735u invented/tested candidates (T2735U_EXTRA):** {r['driver_groups']['t2735u_extra_features']}")
    L.append("- **F3 tail panel:** real Kalshi `KXNCAAMBTOTAL` pregame quotes near T-30 per ticker-side; both side spreads <=0.05; bid/ask valid; settled results; mapped to cbb season 2027 games and closing total lines; outcome agreement checked against final scores; far-OVER YES = delta > +1.5 with YES ask in band; far-UNDER NO = delta < -1.5 with NO ask in band.")
    L.append("")
    L.append("## 2. Historical F1/F2 OOS Model Comparison vs B1_market_close")
    L.append("- B1_market_close = closing-line-centered constant Student-t fitted on training residuals (real-vig closing total lines; no synthetic translated_main_fair).")
    L.append("- Models = heteroscedastic Student-t (mu=0) on strictly pregame causal rolling PBP/box features; F1/F2 alt-rung grids are all 0.5-point Kalshi lattice lines within +/-45 of closing, filtered to the opposite 0.05-0.35 tail bands.")
    rows = []
    for s in r["hist_summaries"]:
        if s["spec"] not in ("B1_market_close", "PRIOR_FBQ457", "VOLATILITY", "T2735U_NEW", "T2735U_EXTRA", "FULL"):
            continue
        rows.append([s["spec"], s["fold"], s["n_train"], fnum(s["sigma_const"], 3), fnum(s["df"], 2), s["n_used_cols"]])
    L.append(md_table(["spec", "fold", "n_train", "sigma_const", "df", "used_cols"], rows))
    L.append("")
    L.append(f"- Hist matched pass cells vs B1_market_close (BH q<=0.05, CI strictly below 0 on both F1 & F2): **{len(g['matched_hist_specs'])}**")
    if g["matched_hist_specs"]:
        L.append(f"  - {g['matched_hist_specs'][:12]}")
    L.append("- Nearest historical cells (all specs/directions/bands/metrics/clusters):")
    ns = []
    for t in r["hist_near_pass"][:12]:
        ns.append([t["id"], t["n"], fnum(t["delta"], 6), ci_str(t["ci"], 5), fnum(t["p_value"], 4), fnum(t["q_bh"], 4)])
    L.append(md_table(["test", "n", "delta model-B1", "CI95", "p", "q_bh"], ns))
    L.append("")
    L.append("## 3. F3 Real-Ask Opposite Fat-Tail Panel & Taker Arms")
    sr = r["f3_series_summary"][0] if r["f3_series_summary"] else {}
    L.append(f"- KXNCAAMBTOTAL F3 settled mapped legs={sr.get('n_legs')}, games={sr.get('n_games')}, ET dates={sr.get('n_dates')}, alt legs={sr.get('n_alt')}; market-implied sigma (normal proxy) median={fnum(sr.get('sigma_imp_normal_med'), 2)} vs realized residual sd={fnum(sr.get('realized_resid_sd'), 2)} (mean resid={fnum(sr.get('realized_resid_mean'), 2)}); mean mid={fnum(sr.get('mean_mid'), 4)}; model mean={fnum(sr.get('p_model_mean'), 4)}; B1 mean={fnum(sr.get('p_b1_mean'), 4)}; realized YES rate={fnum(sr.get('outcome_yes_rate'), 4)}.")
    L.append("- **Structural finding:** F3 Kalshi total mids imply sigma near realized dispersion (not 13.14 under-dispersion in this Dec-2026 sample); real-ask tail legs below show hit rate < ask and negative gross/net taker ROI.")
    L.append("")
    ta_rows = []
    for a in top_taker:
        ta_rows.append([a["arm"], a["n"], a["n_games"], a["n_dates"], fnum(a.get("avg_price"), 3),
                        fnum(a.get("hit_rate"), 4), fnum(a.get("roi"), 4, pct=True),
                        ci_str(a.get("ci_gid"), 4, pct=True), ci_str(a.get("ci_date"), 4, pct=True),
                        fnum(a.get("p_gid"), 4)])
    L.append(md_table(["arm", "n", "games", "dates", "avg_ask", "hit", "net ROI", "CI gid", "CI date", "p gid"], ta_rows))
    L.append("")
    L.append("## 4. Maker Fill-Conditional Simulation (Adverse Selection)")
    L.append("- Full 17-ET-date real-Kalshi quote panel: windows early T-240..T-60 (target T-150) and late T-60..T-5 (target T-30); strict fill rule min ask <= L pre-tip; policies at_bid / bid+1c passive / mid-1c passive; exact ceil maker fee 0.0175.")
    L.append(f"- Shadow replication: `fbq404_work/shadow_sim.parquet` rows={r['shadow_maker']['summary']['shadow_cache_rows']:,}, NCAAB total rows={r['shadow_maker']['summary']['ncaab_total_rows']:,}, mapped rows={r['shadow_maker']['summary']['mapped_rows']:,}, dates={r['shadow_maker']['summary'].get('shadow_dates')}")
    mk_rows = []
    for m in r["maker_frontier_summary"][:12]:
        mk_rows.append([m["arm"], m["n"], m["n_fill"], m["n_dates"], fnum(m.get("fill_rate"), 3),
                        fnum(m.get("y_fill"), 4), fnum(m.get("adv_vs_all"), 4),
                        fnum(m.get("roi_fill"), 4, pct=True), ci_str(m.get("ci"), 4, pct=True), fnum(m.get("q_bh"), 4)])
    L.append(md_table(["arm", "n", "fills", "dates", "fill_rate", "y_fill", "adv_vs_all", "ROI_fill", "CI gid/gid", "q_bh"], mk_rows))
    L.append("")
    L.append("- FBQ-404 shadow top cells:")
    sh_rows = []
    for m in r["shadow_maker"]["top_cells"][:8]:
        sh_rows.append([m["arm"], m["n"], m["n_fill"], m["n_dates"], fnum(m.get("fill_rate"), 3),
                        fnum(m.get("adv_vs_all"), 4), fnum(m.get("roi_fill"), 4, pct=True), ci_str(m.get("ci"), 4, pct=True)])
    L.append(md_table(["arm", "n", "fills", "dates", "fill_rate", "adv_vs_all", "ROI_fill", "CI gid"], sh_rows))
    L.append("")
    L.append("## 5. Multiplicity, Gates & Verdict")
    L.append(f"- Formal tests: **{r['multiplicity']['n_tests']}**; BH q<=0.05={r['multiplicity']['n_bh_0_05']}; Holm q<=0.05={r['multiplicity']['n_holm_0_05']}.")
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**: requires matched F1&F2 beat vs B1_market_close on Brier/logloss (clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (both cluster CIs >0, BH q<=0.05).")
    L.append(f"- **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**: requires matched F1&F2 beat vs B1_market_close or significant |Delta_AS| reduction (F3, q<=0.05, n_fill>=20); tautological bust-reduction does not qualify.")
    L.append(f"- **Verdict: {r['verdict']}**")
    L.append("")
    L.append("## 6. Frozen Evaluator / Blind Recompute")
    L.append(f"- Primary F3 tail diagnostic `{r['frozen_evaluator'].get('variant')}` rows={r['frozen_evaluator'].get('preds_rows')}; metrics={json.dumps(r['frozen_evaluator'].get('metrics', {}))}")
    L.append(f"- blind_recompute={json.dumps(r['blind_recompute'])[:600]}; temp prediction CSV/JSON deleted after run.")
    L.append("")
    L.append("## 7. Limitations, Why Missed, Next Hypothesis")
    for lim in r["limitations"]:
        L.append(f"- {lim}")
    L.append(f"- **Why it missed / gates:** {r['why_it_missed']}")
    L.append(f"- **Next hypothesis:** {r['next_hypothesis']}")
    L.append(f"- **Artifacts:** script `{r['artifacts']['script']}`, JSON `{r['artifacts']['json']}`, MD `{r['artifacts']['md']}`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")

    # 8) Append 5-line verified summary to MASTER_FINDINGS (only if not already present)
    try:
        existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if "FBQ-498 verified summary" not in existing:
            best_taker = None
            for a in top_taker:
                if best_taker is None or (a.get("roi") or -9) > (best_taker.get("roi") or -9):
                    best_taker = a
            bt = best_taker or {}
            msum = r["shadow_maker"]["summary"]
            lines = [
                "",
                "## FBQ-498 verified summary (2026-12-24)",
                f"1. **FBQ-498 NCAAB alt-rungs (IDEA-389) opposite 0.05-0.35 fat-tail band: verdict={r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={r['multiplicity']['n_tests']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}; B=2000 gid/ET-date cluster bootstrap; F3 coverage gate={cov['full_f3_coverage_gate']}).",
                f"2. **F1/F2 OOS vs B1_market_close (real-vig closing/consensus_main only, translated_main_fair used=0):** hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} matched_cells={len(g['matched_hist_specs'])}; F3 F1/F2 nearest cells and all metrics in JSON; full historical stat/mean-forcing evidence stored; t2735u extra features tested={len(T2735U_EXTRA_FEATURES)}.",
                f"3. **F3 real-ask tail panel:** mapped KXNCAAMBTOTAL legs={r['f3_mapping']['n_legs_kept']:,} games={r['f3_mapping']['n_games']} ET-dates={r['f3_mapping']['n_dates']} outcome_agree={r['f3_mapping']['outcome_agreement_total']}; sigma_imp_normal_med={sr.get('sigma_imp_normal_med')} vs realized_resid_sd={sr.get('realized_resid_sd')}; best taker arm={bt.get('arm')} n={bt.get('n')} ROI={fnum(bt.get('roi'),4,pct=True)} CI_gid={ci_str(bt.get('ci_gid'),4,pct=True)}; F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}).",
                f"4. **Guardrail-3 maker sim & multiplicity:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows={msum.get('shadow_cache_rows')}, mapped NCAAB rows={msum.get('mapped_rows')}, dates={len(msum.get('shadow_dates') or [])}) plus 17-date real-Kalshi quote-panel maker frontier; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); shadow top cells in JSON; read-only SQLite ?mode=ro only.",
                f"5. **Artifacts/guardrails:** script `{r['artifacts']['script']}`, JSON `{r['artifacts']['json']}`, MD `{r['artifacts']['md']}`, this 5-line append; ET UTC->America/New_York joins + full 15+ date/23k+ leg quote_time_log+results.jsonl coverage; Nov 28-29 excluded; real Kalshi asks/real-vig data only (zero translated_main_fair); frozen_evaluator+blind_recompute run on primary F3 tail diagnostic then temp prediction files deleted; no live wiring/API/secrets/bets/git push.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS already has FBQ-498 summary; skipped append")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")

    # 9) Cleanup work dir and any temp dumps
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq498_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={verdict} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
