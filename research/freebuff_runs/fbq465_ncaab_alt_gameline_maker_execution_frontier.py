#!/usr/bin/env python3
"""FBQ-465: NCAAB Alt Game-Line Passive Maker Execution Frontier.

Research only. No live wiring, no bets/APIs/secrets, no git push.
Read-only derived parquet inputs, read-only shadow_sim cache, and read-only
SQLite (?mode=ro) audit only. All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  G1: translated_main_fair (fair == ask, zero-vig synthetic) NEVER used for
      ROI/EDGE claims. F3 ROI uses real Kalshi yes/no asks only.
  G2: ET slate_date from game_start_utc -> America/New_York; full 15+ ET-date
      Dec-2026 quote_time_log + results.jsonl coverage; Nov 28-29 excluded.
  G3: Every maker-ROI claim runs maker_fill_simulator.py fill-conditional
      simulation on fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not
      touched) plus the full 17-ET-date real-Kalshi quote panel with the same
      strict min ask <= L crossing rule.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import pickle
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

T0 = time.time()
STUDY = "FBQ-465"
STEM = "fbq465_ncaab_alt_gameline_maker_execution_frontier"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq465_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F3_CACHE = WORK / "f3_cache.pkl"

SEED = 4652026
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
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
ODDS_HIST = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

# Windows and frontier policies
WINDOWS = [("early", 60.0, 240.0, 150.0), ("late", 5.0, 60.0, 30.0)]
POLICIES = [("bid", "L_bid", "fill_bid"),
            ("bid1c", "L_1c", "fill_1c"),
            ("mid1c", "L_mid1c", "fill_mid1c")]
SPREAD_BUCKETS = [("all", 0.0, 0.0501), ("1c", 0.0, 0.011),
                  ("2c", 0.011, 0.021), ("3-5c", 0.021, 0.0501)]
SELECTIONS = ["all", "alt", "alt_yes_35_65", "alt_no_70_92", "alt_model_edge"]
MARKETS = ["ALL", "TOTAL", "SPREAD"]


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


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
        v *= 100.0
    return f"{v:+.{nd}f}{'%' if pct else ''}" if pct else f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0 * ci[0]:+.2f}%, {100.0 * ci[1]:+.2f}%]"
    return f"[{ci[0]:.+{nd}f}, {ci[1]:.+{nd}f}]"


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
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(np.mean(d)) if len(d) else None)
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
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(np.mean(d)))
    p_lo = (np.sum(mb <= 0) + 1) / (len(mb) + 1)
    p_hi = (np.sum(mb >= 0) + 1) / (len(mb) + 1)
    return dict(ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(np.mean(d)))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(ybin, float)
    sm = np.asarray(sel_m, bool)
    sb = np.asarray(sel_b, bool)
    codes, C = _factorize(clusters)
    point = float((1.0 - y[sm].mean()) - (1.0 - y[sb].mean())) if sm.any() and sb.any() else 0.0
    if C < 2 or sm.sum() < 5 or sb.sum() < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=point,
                    n_m=int(sm.sum()), n_b=int(sb.sum()))
    MY = np.bincount(codes, weights=np.where(sm, y, 0.0), minlength=C)
    MN = np.bincount(codes, weights=sm.astype(float), minlength=C)
    BY = np.bincount(codes, weights=np.where(sb, y, 0.0), minlength=C)
    BN = np.bincount(codes, weights=sb.astype(float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    my = MY[idx].sum(1); mn = MN[idx].sum(1); by = BY[idx].sum(1); bn = BN[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        bust_m = 1.0 - np.where(mn > 0, my / mn, np.nan)
        bust_b = 1.0 - np.where(bn > 0, by / bn, np.nan)
    draws = bust_m - bust_b
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=point,
                    n_m=int(sm.sum()), n_b=int(sb.sum()))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C), point=point,
                n_m=int(sm.sum()), n_b=int(sb.sum()))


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
    as_a = as_of(An, Ay, Af, Ayf)
    as_b = as_of(Bn, By, Bf, Byf)
    draws = np.abs(as_a) - np.abs(as_b)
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
# Feature groups (strictly pregame causal)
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
}
FEAT_ALL = []
for _lst in list(GROUPS.values()):
    for _f in _lst:
        if _f not in FEAT_ALL:
            FEAT_ALL.append(_f)
FEAT_KEEP = list(dict.fromkeys(FEAT_PRIOR + FEAT_ALL))
FEAT_FULL = list(FEAT_ALL)
MODEL_SPECS = [("PRIOR_FBQ457", FEAT_PRIOR)] + list(GROUPS.items()) + [("FULL", FEAT_FULL)]
T2735U_FEATURES = list(GROUPS["T2735U_NEW"])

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


def build_ncaab_dataset():
    log("building NCAAB causal dataset (team-box rolling priors + closing lines + t2735u features) ...")
    con = duckdb.connect()
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'" for y in [2024, 2025, 2026, 2027]) + "]"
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
        note="NCAAB historical legs are book_game_contract (ask > fair, real vig); zero translated_main_fair/consensus_main NCAAB rows; F3 ROI uses real Kalshi asks only.",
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
# Student-t heteroscedastic variance model
# ---------------------------------------------------------------------------
def fit_scaler(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd, cols=list(cols))


def apply_scaler(df, scaler):
    cols = scaler["cols"]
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
        X = apply_scaler(tr2, scaler)
        mod = _student_t_fit(X, y2)
    else:
        scaler = None
        mod = _student_t_fit(None, y2)
    sig_at_mean = float(np.exp(mod["b0"])) if feat_cols else float(predict_sigma(mod, None)[0])
    return dict(name=spec_name, feat_cols=list(feat_cols), scaler=scaler, model=mod,
                n_train=int(len(y2)), sigma_const=sig_at_mean, df=float(mod["df"]))


def predict_sig(fitobj, df):
    if fitobj["feat_cols"]:
        X = apply_scaler(df, fitobj["scaler"])
        return predict_sigma(fitobj["model"], X)
    return np.full(len(df), fitobj["sigma_const"], dtype=float)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def expand_grid(te, ycol, deltas, sig_model, sig_b1, df_model, df_b1):
    n_te = len(te)
    da = np.asarray(deltas, float)
    dl = np.tile(da, n_te)
    yrep = np.repeat(te[ycol].to_numpy(float), len(da))
    sm = np.repeat(sig_model, len(da))
    sb = np.repeat(sig_b1, len(da))
    gid = np.repeat(te["gid"].astype(str).to_numpy(), len(da))
    date = np.repeat(te["date"].astype(str).to_numpy(), len(da))
    ybin = (yrep > dl).astype(float)
    p_m = tdist.sf(dl / sm, df_model)
    p_b = tdist.sf(dl / sb, df_b1)
    return dict(dl=dl, ybin=ybin, p_m=p_m, p_b=p_b, gid=gid, date=date, yrep=yrep)


def add_score_tests(prefix, part, family, spec, market, fold, grid, metrics=("brier", "logloss"),
                    baseline="B1_CLOSING_CONST_T", n_games=None, date_only_all=True):
    out = []
    p_m = grid["p_m"]; p_b = grid["p_b"]; y = grid["ybin"]
    for metric in metrics:
        if metric == "brier":
            lm = (p_m - y) ** 2; lb = (p_b - y) ** 2
        else:
            lm = _ll(p_m, y); lb = _ll(p_b, y)
        masks = [
            ("all", np.ones(len(y), dtype=bool)),
            ("band35_65", (p_b >= 0.35) & (p_b <= 0.65)),
            ("band70_92", (p_b >= 0.70) & (p_b <= 0.92)),
        ]
        for band, mask in masks:
            mask = np.asarray(mask, bool)
            if mask.sum() < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            clusters = [("gid", grid["gid"])]
            if not date_only_all or band == "all":
                clusters.append(("date", grid["date"]))
            for cl_name, clv in clusters:
                bd = boot_delta(delta_v, clv[mask], seed=next_seed())
                rec = dict(id=f"{prefix}|{spec}|{market}|{fold}|{metric}|{band}|{cl_name}",
                           part=part, family=f"{family}_{metric}", kind="score",
                           group=spec, market=market, fold=fold, metric=metric, band=band,
                           cluster=cl_name, baseline=baseline,
                           n=int(mask.sum()),
                           n_games=int(n_games) if n_games is not None else int(pd.Series(grid["gid"][mask]).nunique()),
                           delta=float(np.mean(delta_v)), ci=bd["ci"], p_value=bd["p_two"],
                           base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                           status="ok")
                TESTS.append(rec); out.append(rec)
    return out


def run_hist_decomp(games):
    log("=== Historical OOS decomposition (F1/F2, vs closing-line B1 const Student-t) ===")
    specs = MODEL_SPECS
    hist_summaries = []
    hist_tail = []
    for market, ycol, deltas in [("total", "y_tot", np.arange(-20, 20.01, 2.0)),
                                 ("spread", "y_mar", np.arange(-16, 16.01, 2.0))]:
        for fold in FOLDS:
            fname = fold["name"]
            tr = games[games["season_label"].isin(fold["train"])].copy()
            te = games[games["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip {market} {fname}: train={len(tr)} test={len(te)}")
                continue
            b1 = fit_spec_train(tr, "B1_CONST", [], ycol)
            sig_b1 = predict_sig(b1, te)
            df_b1 = b1["df"]
            for spec_name, feat_cols in specs:
                fitobj = fit_spec_train(tr, spec_name, feat_cols, ycol)
                sig_m = predict_sig(fitobj, te)
                grid = expand_grid(te, ycol, deltas, sig_m, sig_b1, fitobj["df"], df_b1)
                add_score_tests("HIST", "hist", "hist", spec_name, market, fname, grid,
                                metrics=("brier", "logloss"), baseline="B1_CLOSING_CONST_T",
                                n_games=int(te["gid"].nunique()), date_only_all=True)
                summ = dict(spec=spec_name, market=market, fold=fname, n_train=int(fitobj["n_train"]),
                            n_test=int(len(te)), train_seasons=fold["train"], test_season=fold["test"],
                            sigma_const=float(fitobj["sigma_const"]), df_b1=float(b1["df"]),
                            df_model=float(fitobj["df"]),
                            sigma_model_mean=float(np.mean(sig_m)),
                            sigma_ratio_med=float(np.median(sig_m) / fitobj["sigma_const"]),
                            realized_sd=float(np.std(te[ycol].to_numpy(float))))
                hist_summaries.append(summ)
                sel_m = grid["p_m"] >= 0.80
                sel_b = grid["p_b"] >= 0.80
                if sel_m.sum() >= MIN_CELL_N or sel_b.sum() >= MIN_CELL_N:
                    bd = boot_bust_diff(grid["ybin"], sel_m, sel_b, grid["gid"], seed=next_seed())
                    rec = dict(id=f"TAIL|{spec_name}|{market}|{fname}|bust|p>=0.80|gid",
                               part="hist", family="tail_bust", kind="tail_bust", group=spec_name,
                               market=market, fold=fname, metric="tail_bust", band="p>=0.80",
                               cluster="gid", baseline="B1_CLOSING_CONST_T",
                               n=int(sel_m.sum() + sel_b.sum()), n_sel_model=int(sel_m.sum()),
                               n_sel_b1=int(sel_b.sum()), delta=bd.get("point"), ci=bd.get("ci"),
                               p_value=bd.get("p_two"), status="ok")
                    TESTS.append(rec); hist_tail.append(rec)
            log(f"  hist {market} {fname}: n_train={len(tr)} n_test={len(te)} tests={len(TESTS)}")
    return dict(hist_summaries=hist_summaries, hist_tail=hist_tail)


# ---------------------------------------------------------------------------
# F3 real Kalshi NCAAB data (quote_time_log + results.jsonl, ET slate_date)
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
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(d for d in res_dates if d)


def load_f3_all(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ465_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pickle.load(fh)
            log(f"loaded F3 cache: meta={len(d['meta']):,} panel={len(d['panel']):,}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (coverage + NCAAB meta + full quote panel) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, player, team,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(sd) sd, max(snapshot_ts_utc) snapshot_ts,
               max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    q2 = f"""
        SELECT ticker, series, kalshi_title, line, game_key gid,
               snapshot_ts_utc, game_start_utc, minutes_to_tip, side, bid, ask,
               yes_bid, yes_ask, no_bid, no_ask, (ask-bid) spread, model_p, model_status,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
        FROM read_parquet({farr}, union_by_name=True)
        WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD') AND pregame AND ask_valid AND minutes_to_tip>0
          AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0 AND (ask-bid)<=0.05
          AND game_start_utc IS NOT NULL
    """
    pan = con.execute(q2).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna() & ~qdf["sd"].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["N"] = np.where(qdf["line"].notna(), np.round(qdf["line"] + 0.5), np.nan)
    qdf["team_code"] = qdf["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    cov_by_series = {}
    for s in NCAAB_SERIES:
        zz = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(zz)), tickers=int(zz["ticker"].nunique()),
                                games=int(zz["gid"].nunique()), et_dates=int(zz["sd"].nunique()),
                                date_min=str(zz["sd"].min()) if len(zz) else None,
                                date_max=str(zz["sd"].max()) if len(zz) else None)
    pan["sd"] = pan["sd"].astype(str)
    pan = pan[~pan["sd"].isin(list(NOV_EXCL))].copy()
    for c in ["bid", "ask", "line", "minutes_to_tip", "spread", "model_p"]:
        pan[c] = pd.to_numeric(pan[c], errors="coerce")
    pan["ts"] = pd.to_datetime(pan["snapshot_ts_utc"], utc=True)
    out = dict(cov_full=coverage, cov_series=cov_by_series, meta=qdf, panel=pan)
    with open(F3_CACHE, "wb") as fh:
        pickle.dump(out, fh)
    log(f"F3 loaded: meta={len(qdf):,} panel={len(pan):,} legs={cov_all['legs']:,} dates={cov_all['et_dates']} gate={full_gate}")
    return out


def add_future_min_ask(q):
    q = q.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    rev = q.iloc[::-1]
    fmin = rev.groupby(["ticker", "side"], sort=False)["ask"].cummin()
    q["_fmin_incl"] = fmin
    g = q.groupby(["ticker", "side"], sort=False)
    q["future_min_ask"] = g["_fmin_incl"].shift(-1)
    q["n_future"] = g["ts"].transform("size") - g.cumcount() - 1
    return q.drop(columns=["_fmin_incl"])


def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def _norm_team(s):
    s = str(s).lower().replace(" st.", " state").replace(" st ", " state")
    return re.sub(r"[^a-z0-9]", "", s)


def _team_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.8


def build_f3_mapped(nc_raw, games_all):
    log("mapping F3 Kalshi NCAAB game keys to cbb games (ET slate date + fuzzy pair + title) ...")
    cg = games_all[games_all["season_label"] == "2026-27"].copy()
    cg["game_id"] = cg["game_id"].astype(str)
    cg["date"] = cg["date"].astype(str).str[:10]
    cg["dt"] = pd.to_datetime(cg["date"], errors="coerce")
    cg["dtok"] = "26" + cg["dt"].dt.strftime("%b").str.upper() + cg["dt"].dt.strftime("%d")
    cg["h_n"] = cg["home_name"].map(_norm_team)
    cg["a_n"] = cg["away_name"].map(_norm_team)
    bytok = {k: v for k, v in cg.groupby("dtok", sort=False)}

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h), _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gid, zz in nc_raw.groupby("gid", sort=False):
        mt = gid.split("|")[1] if "|" in gid else gid
        tok = mt[:7]; rest = mt[7:]
        titles = [str(t).split(" wins by over")[0] for t in zz["title"].dropna().unique()
                  if " wins by over" in str(t)]
        t_toks = [_norm_team(t) for t in titles]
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
            rows.append(dict(gid=gid, game_id=None, match_score=0.0)); continue
        best = (0.0, None)
        for r in cands.itertuples():
            sc = split_score(rest, str(r.away_abbr), str(r.home_abbr))
            for tt in t_toks:
                sc += 1.2 * max(_team_sim(tt, str(r.h_n)), _team_sim(tt, str(r.a_n)))
            if sc > best[0]:
                best = (sc, r)
        rows.append(dict(gid=gid, game_id=best[1].game_id if best[1] is not None else None,
                         match_score=float(best[0])))
    mp = pd.DataFrame(rows)
    z = nc_raw.merge(mp, on="gid", how="left")
    z = z[z["game_id"].notna() & (z["match_score"] >= 1.3)].copy()
    gcols = list(dict.fromkeys(["game_id", "home_abbr", "away_abbr", "home_name", "away_name",
                                "home_score", "away_score", "total_line", "spread_line",
                                "home_id", "away_id"] + FEAT_KEEP))
    z = z.merge(cg[gcols], on="game_id", how="left", suffixes=("", "_cbb"))
    z = z[z["home_score"].notna() & z["total_line"].notna()].copy()
    z["h_n"] = z["home_name"].map(_norm_team); z["a_n"] = z["away_name"].map(_norm_team)
    z["t_n"] = z["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    z["sh"] = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["h_n"])])
    z["sa"] = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["a_n"])])
    z["is_home"] = np.where(z["series"] == "KXNCAAMBSPREAD", np.where(z["sh"] >= z["sa"], True, False), False)
    tie = (z["series"] == "KXNCAAMBSPREAD") & (z["sh"] == z["sa"])
    if tie.any():
        tc = z.loc[tie, "team_code"].astype(str)
        hb = z.loc[tie, "home_abbr"].astype(str); ab = z.loc[tie, "away_abbr"].astype(str)
        z.loc[tie, "is_home"] = [(_seq_sim(t, h) >= _seq_sim(t, a)) for t, h, a in zip(tc, hb, ab)]
    z["is_total"] = z["series"] == "KXNCAAMBTOTAL"
    z["market"] = np.where(z["is_total"], "total", "spread")
    z["delta"] = np.where(z["is_total"], z["line"] - z["total_line"],
                          np.where(z["is_home"], z["line"] + z["spread_line"],
                                   z["line"] - z["spread_line"]))
    z["alt"] = z["delta"].abs() > 1.5
    val_yes = np.where(z["is_total"],
                       (z["home_score"] + z["away_score"]) > z["line"],
                       np.where(z["is_home"],
                                (z["home_score"] - z["away_score"]) > z["line"],
                                (z["away_score"] - z["home_score"]) > z["line"]))
    agree = (val_yes == (z["result"] == "yes"))
    agree_all = float(agree.mean()) if len(z) else None
    agree_tot = float(agree[z["is_total"]].mean()) if z["is_total"].any() else None
    agree_spr = float(agree[~z["is_total"]].mean()) if (~z["is_total"]).any() else None
    z = z[agree].copy()
    z["y_yes"] = (z["result"] == "yes").astype(float)
    mapping = dict(n_gids=int(mp["gid"].nunique()), n_mapped=int(mp["game_id"].notna().sum()),
                   match_score_min_kept=1.3, outcome_agreement_all=agree_all,
                   outcome_agreement_total=agree_tot, outcome_agreement_spread=agree_spr,
                   n_legs_kept=int(len(z)), n_dates=int(z["sd"].nunique()),
                   n_games=int(z["game_id"].nunique()))
    log(f"F3 mapping: {mapping}")
    return z, mapping


def fit_final_specs(games):
    log("fitting final NCAAB models on all historical seasons (2023-24..2025-26) ...")
    tr = games[games["season_label"].isin(ALL_HIST)].copy()
    fits = {}
    for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
        b1 = fit_spec_train(tr, "B1_CONST", [], ycol)
        d = {"B1_CONST": b1}
        for spec_name, feat_cols in MODEL_SPECS:
            d[spec_name] = fit_spec_train(tr, spec_name, feat_cols, ycol)
        fits[market] = d
        log(f"  final {market}: B1 sigma={b1['sigma_const']:.3f} df={b1['df']:.2f}; "
            f"FULL df={d['FULL']['df']:.2f}")
    return fits


def attach_f3_predictions(z, fits):
    spec_names = ["B1_CONST"] + [n for n, _ in MODEL_SPECS]
    p_specs = {name: np.full(len(z), np.nan) for name in spec_names}
    for market in ["total", "spread"]:
        mask = (z["market"] == market).to_numpy()
        if not mask.any():
            continue
        zm = z.loc[mask].copy()
        uniq = zm.drop_duplicates("game_id").copy()
        for spec_name in spec_names:
            fitobj = fits[market][spec_name]
            sig_u = predict_sig(fitobj, uniq)
            sig_map = pd.Series(sig_u, index=uniq["game_id"].astype(str).to_numpy())
            sig = zm["game_id"].astype(str).map(sig_map).to_numpy(float)
            p = tdist.sf(zm["delta"].to_numpy(float) / sig, fitobj["df"])
            p_specs[spec_name][mask] = np.clip(p, 1e-6, 1 - 1e-6)
    for k, v in p_specs.items():
        z[f"p_{k}"] = v
    z["p_b1"] = p_specs["B1_CONST"]
    z["p_model"] = p_specs["FULL"]
    return z


def f3_series_summary(z):
    rows = []
    for market, flag in [("total", True), ("spread", False)]:
        gg = z[z["is_total"] == flag].copy()
        if not len(gg):
            continue
        gg2 = gg.drop_duplicates("game_id")
        resid = ((gg2["home_score"] + gg2["away_score"] - gg2["total_line"]) if flag else
                 ((gg2["home_score"] - gg2["away_score"]) + gg2["spread_line"]))
        mm = gg[(gg["mid_yes"] > 0.05) & (gg["mid_yes"] < 0.95) & (gg["delta"].abs() > 0.1)]
        sig_imp = np.nan
        if len(mm):
            from scipy.stats import norm as scnorm
            vals = mm["delta"].abs().to_numpy(float) / np.maximum(np.abs(scnorm.isf(mm["mid_yes"].to_numpy(float))), 1e-6)
            sig_imp = float(np.median(vals))
        rows.append(dict(market=market, series=str(gg["series"].iloc[0]),
                         n_legs=int(len(gg)), n_games=int(gg["game_id"].nunique()),
                         n_dates=int(gg["sd"].nunique()), n_alt=int(gg["alt"].sum()),
                         sigma_imp_med=None if not np.isfinite(sig_imp) else sig_imp,
                         realized_resid_sd=float(resid.std(ddof=0)),
                         mean_mid=float(gg["mid_yes"].mean()),
                         p_model_mean=float(gg["p_FULL"].mean()),
                         p_b1_mean=float(gg["p_b1"].mean()),
                         outcome_yes_rate=float(gg["y_yes"].mean())))
    return rows


def run_f3_scoring(z):
    log("=== F3 real-ask scoring vs B1 const and real Kalshi mid ===")
    y = z["y_yes"].to_numpy(float)
    mid = z["mid_yes"].to_numpy(float)
    p_b1 = z["p_b1"].to_numpy(float)
    spec_tests = ["PRIOR_FBQ457", "T2735U_NEW", "MARKET_CONTEXT", "FULL"]
    for spec_name in spec_tests:
        p = z[f"p_{spec_name}"].to_numpy(float)
        for base_name, pb in [("B1_CLOSING_CONST_T", p_b1), ("B1_MARKET_MID", mid)]:
            if base_name == "B1_MARKET_MID" and spec_name not in ("T2735U_NEW", "FULL"):
                continue
            for metric in ["brier", "logloss"]:
                lm = (p - y) ** 2 if metric == "brier" else _ll(p, y)
                lb = (pb - y) ** 2 if metric == "brier" else _ll(pb, y)
                bands = [("all", np.ones(len(z), dtype=bool)),
                         ("band35_65", (mid >= 0.35) & (mid <= 0.65)),
                         ("band70_92", (mid >= 0.70) & (mid <= 0.92)),
                         ("alt", z["alt"].to_numpy(bool))]
                for band, mask in bands:
                    mask = np.asarray(mask, bool)
                    if mask.sum() < MIN_CELL_N:
                        continue
                    dv = (lm - lb)[mask]
                    clusters = [("gid", z["gid"].to_numpy())]
                    if band == "all":
                        clusters.append(("date", z["sd"].to_numpy()))
                    for cl_name, clv in clusters:
                        bd = boot_delta(dv, clv[mask], seed=next_seed())
                        rec = dict(id=f"F3SCORE|{spec_name}|{base_name}|{metric}|{band}|{cl_name}",
                                   part="f3", family="f3_score", kind="score", group=spec_name,
                                   market="ALL", fold="F3", metric=metric, band=band,
                                   cluster=cl_name, baseline=base_name, n=int(mask.sum()),
                                   n_games=int(z.loc[mask, "gid"].nunique()),
                                   delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                                   base_loss=float(lb[mask].mean()),
                                   model_loss=float(lm[mask].mean()), status="ok")
                        TESTS.append(rec)
    log(f"  F3 scoring tests added; total tests={len(TESTS)}")


# ---------------------------------------------------------------------------
# F3 real-ask taker baseline arms + full 17-ET-date maker frontier entries
# ---------------------------------------------------------------------------
def add_taker_tests(trades, arm_label, sel, market, clusters=("gid", "date")):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    out = []
    price = trades["price"].to_numpy(float)
    won = trades["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    for cl_name in clusters:
        col = "date" if cl_name == "date" else cl_name
        clv = trades[col].astype(str).to_numpy()
        br = boot_roi(profit, cost, clv, seed=next_seed())
        rec = dict(id=f"ROI|{arm_label}|{sel}|{market}|{cl_name}", part="f3", kind="roi",
                   family="f3_taker", arm=arm_label, sel=sel, market=market, policy=arm_label,
                   fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(trades)), n_games=int(trades["gid"].nunique()),
                   n_dates=int(trades["date"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def run_f3_taker(z):
    log("=== F3 real-ask taker baseline arms ===")
    fee_y = kalshi_fee(z["ya"].to_numpy(float), TAKER)
    fee_n = kalshi_fee(z["na"].to_numpy(float), TAKER)
    p_model = z["p_model"].to_numpy(float)
    ey = p_model - z["ya"].to_numpy(float) - fee_y
    en = (1.0 - p_model) - z["na"].to_numpy(float) - fee_n
    z["edge_selected_side"] = np.where(ey >= en, "yes", "no")
    z["edge_best"] = np.maximum(ey, en)
    arms_rows = []
    arm_specs = ["all_alt_yes", "all_alt_no", "alt_yes_35_65", "alt_no_70_92", "alt_model_edge"]
    for sel in arm_specs:
        for market in MARKETS:
            mkt_mask = (np.ones(len(z), dtype=bool) if market == "ALL"
                        else (z["market"] == market.lower()).to_numpy(bool))
            base = z.loc[mkt_mask].copy()
            if sel == "all_alt_yes":
                base = base[base["alt"].astype(bool)].copy()
                base["price"] = base["ya"]; base["won"] = base["result"] == "yes"
                base["model_p"] = base["p_model"]
            elif sel == "all_alt_no":
                base = base[base["alt"].astype(bool)].copy()
                base["price"] = base["na"]; base["won"] = base["result"] == "no"
                base["model_p"] = 1.0 - base["p_model"]
            elif sel == "alt_yes_35_65":
                base = base[base["alt"].astype(bool) & base["mid_yes"].between(0.35, 0.65)].copy()
                base["price"] = base["ya"]; base["won"] = base["result"] == "yes"
                base["model_p"] = base["p_model"]
            elif sel == "alt_no_70_92":
                base = base[base["alt"].astype(bool) & base["mid_yes"].between(0.70, 0.92)].copy()
                base["price"] = base["na"]; base["won"] = base["result"] == "no"
                base["model_p"] = 1.0 - base["p_model"]
            else:
                base = base[base["alt"].astype(bool) & (base["edge_best"] > 0.01)].copy()
                sy = (base["edge_selected_side"] == "yes").to_numpy()
                base["price"] = np.where(sy, base["ya"].to_numpy(float), base["na"].to_numpy(float))
                base["won"] = np.where(sy, (base["result"] == "yes").to_numpy(bool),
                                       (base["result"] == "no").to_numpy(bool))
                base["model_p"] = np.where(sy, base["p_model"].to_numpy(float), 1.0 - base["p_model"].to_numpy(float))
            base = base[(base["price"] > 0) & (base["price"] < 1) & base["price"].notna()].copy()
            base["date"] = base["sd"].astype(str)
            if len(base) < MIN_CELL_N:
                arms_rows.append(dict(arm=sel, sel=sel, market=market, n=int(len(base)), status="skipped_n<20"))
                continue
            tests = add_taker_tests(base, sel, sel, market)
            g = [t for t in tests if t["cluster"] == "gid"]
            d = [t for t in tests if t["cluster"] == "date"]
            if g:
                arms_rows.append(dict(arm=sel, sel=sel, market=market, n=g[0]["n"],
                                      n_games=g[0]["n_games"], n_dates=g[0]["n_dates"],
                                      avg_price=g[0]["avg_price"], hit_rate=g[0]["hit_rate"],
                                      roi=g[0]["roi"], ci_gid=g[0]["ci"],
                                      ci_date=d[0]["ci"] if d else None,
                                      p_gid=g[0]["p_value"], p_date=d[0]["p_value"] if d else None,
                                      status="ok"))
    log(f"  F3 taker arms={len(arms_rows)} formal tests={len(TESTS)}")
    return arms_rows


def build_full_maker_entries(z, pan):
    log("building full 17-ET-date F3 maker frontier entries (early T-240..60 / late T-60..5) ...")
    meta_cols = ["ticker", "game_id", "series", "market", "alt", "delta", "p_model",
                 "edge_selected_side", "edge_best", "result"]
    meta = z[meta_cols].drop_duplicates("ticker").copy()
    meta["game_id"] = meta["game_id"].astype(str)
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
        x["L_mid"] = np.minimum(np.maximum(mid_floor, bid), ask - 0.01)
        x["L_mid1c"] = np.minimum(np.maximum(mid_floor - 0.01, bid), ask - 0.01)
        fma = x["future_min_ask"].to_numpy(float)
        for Lc, Fc in [("L_bid", "fill_bid"), ("L_1c", "fill_1c"),
                       ("L_mid1c", "fill_mid1c"), ("L_mid", "fill_mid")]:
            x[Fc] = (fma <= x[Lc].to_numpy(float) + 1e-9).astype(int)
        parts.append(x)
    ent = pd.concat(parts, ignore_index=True)
    ent["hit"] = (ent["result"].astype(str) == ent["side"].astype(str)).astype(int)
    ent["gid"] = ent["game_id"].astype(str)
    ent["slate_date"] = ent["sd"].astype(str)
    ent["model_p"] = np.where(ent["side"] == "yes", ent["p_model"].to_numpy(float),
                              1.0 - ent["p_model"].to_numpy(float))
    ent["mid_side"] = (ent["bid"] + ent["ask"]) / 2.0
    ent["mid_yes_equiv"] = np.where(ent["side"] == "yes", ent["mid_side"], 1.0 - ent["mid_side"])
    alt = ent["alt"].astype(bool)
    ent["sel_all"] = True
    ent["sel_alt"] = alt
    ent["sel_alt_yes_35_65"] = alt & (ent["side"] == "yes") & ent["mid_yes_equiv"].between(0.35, 0.65)
    ent["sel_alt_no_70_92"] = alt & (ent["side"] == "no") & ent["mid_yes_equiv"].between(0.70, 0.92)
    ent["sel_alt_model_edge"] = (alt & (ent["edge_best"].to_numpy(float) > 0.01)
                                  & (ent["side"].astype(str) == ent["edge_selected_side"].astype(str)))
    log(f"  full maker entries rows={len(ent):,} dates={ent['slate_date'].nunique()} games={ent['game_id'].nunique()} "
        f"windows={ent['window'].value_counts().to_dict()}")
    return ent


# ---------------------------------------------------------------------------
# Maker fill-conditional sim: full 17-date frontier + FBQ-404 shadow replication
# ---------------------------------------------------------------------------
def _load_maker_sim():
    spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms


def _maker_records(ms, df, sel, market, policy, win, bucket, family, prefix, clusters=("gid", "date")):
    Lcol = dict((p[0], p[1]) for p in POLICIES)[policy]
    Fcol = dict((p[0], p[2]) for p in POLICIES)[policy]
    st = ms.cell_stats(df, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
    if st is None:
        return None, []
    pt = st["point"]
    if int(pt.get("n_fill", 0) or 0) < 1:
        return None, []
    recs = []
    for cl_name in clusters:
        bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
        p_pos = bg.get("p_roi_fill_pos")
        p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else 1.0
        rec = dict(id=f"{prefix}|{sel}|{market}|{policy}|{win}|{bucket}|{cl_name}",
                   part="f3", kind="maker", family=family,
                   arm=f"{sel}|{market}|{policy}|{win}|{bucket}", sel=sel, market=market,
                   policy=policy, window=win, bucket=bucket, variant=policy,
                   fold="F3", liquidity="maker", cluster=cl_name,
                   n=int(pt.get("n", len(df))), n_fill=int(pt.get("n_fill", 0)),
                   n_games=int(pt.get("n_games", 0) or 0),
                   n_dates=int(pt.get("n_dates", 0) or 0),
                   fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                   y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                   roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                   ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                   n_clusters=bg.get("n_clusters"), status="ok")
        TESTS.append(rec); recs.append(rec)
    return st, recs


def run_maker_frontier(ent):
    log("=== F3 maker frontier on full 17 ET-date real-Kalshi quote panel ===")
    ms = _load_maker_sim()
    base_cols = ["L_bid", "L_1c", "L_mid1c", "fill_bid", "fill_1c", "fill_mid1c",
                 "hit", "ask", "model_p", "gid", "slate_date"]
    arm_rows = []
    n_cells = 0
    for sel in SELECTIONS:
        sel_mask = ent[f"sel_{sel}"].to_numpy(bool)
        for market in MARKETS:
            mkt_mask = sel_mask & ((np.ones(len(ent), dtype=bool) if market == "ALL"
                                    else (ent["market"] == market.lower()).to_numpy(bool)))
            for win, lo, hi, lab in WINDOWS:
                wmask = mkt_mask & (ent["window"] == win).to_numpy()
                for bname, blo, bhi in SPREAD_BUCKETS:
                    if bname == "all":
                        mask = wmask
                    elif bname == "1c":
                        mask = wmask & (ent["spread"] <= 0.011)
                    else:
                        mask = wmask & (ent["spread"] > blo) & (ent["spread"] <= bhi)
                    if int(mask.sum()) < MIN_CELL_N:
                        continue
                    sub = ent.loc[mask, base_cols].copy()
                    for policy, Lcol, Fcol in POLICIES:
                        st, recs = _maker_records(ms, sub, sel, market, policy, win, bname,
                                                  "f3_maker", "MAKER")
                        if st is None:
                            continue
                        n_cells += 1
                        g = recs[0] if recs else None
                        d = recs[1] if len(recs) > 1 else None
                        arm_rows.append(dict(arm=g["arm"], sel=sel, market=market, policy=policy,
                                             window=win, bucket=bname, n=g["n"], n_fill=g["n_fill"],
                                             n_games=g["n_games"], n_dates=g["n_dates"],
                                             fill_rate=g["fill_rate"], y_all=g["y_all"],
                                             y_fill=g["y_fill"], adv_vs_all=g["adverse_vs_all"],
                                             roi_fill=g["roi_fill"], ci_gid=g["ci"],
                                             ci_date=d["ci"] if d else None,
                                             p_gid=g["p_value"], p_date=d["p_value"] if d else None,
                                             status="ok"))
    log(f"  full maker cells={n_cells} formal tests={len(TESTS)}")
    return dict(arms=arm_rows, n_cells=n_cells)


def run_maker_shadow(z):
    log("=== maker fill-conditional replication on fbq404_work/shadow_sim.parquet ===")
    ms = _load_maker_sim()
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shn = sh[(sh["sport"] == "NCAAB") & (sh["series"].isin(NCAAB_SERIES))].copy()
    meta = z[["ticker", "game_id", "market", "alt", "p_model", "edge_selected_side",
              "edge_best", "result"]].drop_duplicates("ticker").copy()
    meta["game_id"] = meta["game_id"].astype(str)
    shn = shn.merge(meta, on="ticker", how="left", suffixes=("", "_meta"))
    shn["mapped"] = shn["game_id"].notna()
    shn["alt"] = shn["alt"].fillna(False).astype(bool)
    shn["market"] = shn["market"].fillna(
        shn["series"].map({"KXNCAAMBTOTAL": "total", "KXNCAAMBSPREAD": "spread"}))
    shn["gid"] = np.where(shn["mapped"], shn["game_id"].astype(str), shn["gid"].astype(str))
    shn["slate_date"] = shn["slate_date"].astype(str)
    bid = shn["bid"].to_numpy(float); ask = shn["ask"].to_numpy(float)
    mid_floor = np.floor(((bid + ask) / 2.0) * 100.0 + 1e-9) / 100.0
    shn["L_mid1c"] = np.minimum(np.maximum(mid_floor - 0.01, bid), ask - 0.01)
    fma = shn["future_min_ask"].to_numpy(float)
    shn["fill_mid1c"] = (fma <= shn["L_mid1c"].to_numpy(float) + 1e-9).astype(int)
    shn["mid_side"] = (shn["bid"] + shn["ask"]) / 2.0
    shn["mid_yes_equiv"] = np.where(shn["side"] == "yes", shn["mid_side"], 1.0 - shn["mid_side"])
    alt = shn["alt"].astype(bool)
    shn["sel_all"] = True
    shn["sel_alt"] = alt
    shn["sel_alt_yes_35_65"] = alt & (shn["side"] == "yes") & shn["mid_yes_equiv"].between(0.35, 0.65)
    shn["sel_alt_no_70_92"] = alt & (shn["side"] == "no") & shn["mid_yes_equiv"].between(0.70, 0.92)
    shn["sel_alt_model_edge"] = (alt & (shn["edge_best"].to_numpy(float) > 0.01)
                                  & (shn["side"].astype(str) == shn["edge_selected_side"].astype(str)))
    # FBQ-457 reproduction diagnostic (alt convx yes, 35-65 mid, at bid)
    repro_mask = (shn["sel_alt_yes_35_65"] & shn["mapped"]).to_numpy(bool)
    repro = dict(n_rows=int(repro_mask.sum()))
    if repro_mask.sum() >= MIN_CELL_N:
        sub = shn.loc[repro_mask].copy()
        st = ms.cell_stats(sub, "L_bid", "fill_bid", B=B_BOOT, seed=next_seed(), include_date=True)
        pt = st["point"] if st else {}
        repro.update(dict(n_fill=int(pt.get("n_fill", 0) or 0),
                          fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                          y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                          roi_fill=pt.get("roi_fill_ceil"),
                          ci_gid=st.get("ci_gid", {}).get("roi_fill_ceil") if st else None,
                          ci_date=st.get("ci_date", {}).get("roi_fill_ceil") if st else None,
                          n_dates=int(pt.get("n_dates", 0) or 0)))
        # include the repro cell as a formal shadow test (both clusters)
        _maker_records(ms, sub, "alt_yes_35_65", "ALL", "bid", "shadow_all", "all",
                       "shadow_maker", "SHADOW")
    sh_base = ["L_bid", "L_1c", "L_mid1c", "fill_bid", "fill_1c", "fill_mid1c",
               "hit", "ask", "model_p", "gid", "slate_date"]
    arm_rows = []
    n_cells = 0
    for sel in SELECTIONS:
        sel_mask = shn[f"sel_{sel}"].to_numpy(bool)
        for market in MARKETS:
            mkt_mask = sel_mask & ((np.ones(len(shn), dtype=bool) if market == "ALL"
                                    else (shn["market"] == market.lower()).to_numpy(bool)))
            if int(mkt_mask.sum()) < MIN_CELL_N:
                continue
            sub = shn.loc[mkt_mask, sh_base].copy()
            for policy, Lcol, Fcol in POLICIES:
                st, recs = _maker_records(ms, sub, sel, market, policy, "shadow_all", "all",
                                          "shadow_maker", "SHADOW")
                if st is None:
                    continue
                n_cells += 1
                g = recs[0]; d = recs[1] if len(recs) > 1 else None
                arm_rows.append(dict(arm=g["arm"], sel=sel, market=market, policy=policy,
                                     window="shadow_all", bucket="all", n=g["n"], n_fill=g["n_fill"],
                                     n_games=g["n_games"], n_dates=g["n_dates"],
                                     fill_rate=g["fill_rate"], y_all=g["y_all"],
                                     y_fill=g["y_fill"], adv_vs_all=g["adverse_vs_all"],
                                     roi_fill=g["roi_fill"], ci_gid=g["ci"],
                                     ci_date=d["ci"] if d else None,
                                     p_gid=g["p_value"], p_date=d["p_value"] if d else None,
                                     status="ok"))
    log(f"  shadow NCAAB rows={len(shn):,} mapped={int(shn['mapped'].sum()):,} "
        f"cells={n_cells} dates={shn['slate_date'].nunique()}")
    return dict(arms=arm_rows, n_cells=n_cells, shadow_rows_ncaab=int(len(shn)),
                mapped_rows=int(shn["mapped"].sum()),
                shadow_cache_rows=int(len(sh)),
                shadow_dates=sorted(shn["slate_date"].unique().tolist()),
                minutes_to_tip_quantiles={str(q): float(shn["minutes_to_tip"].quantile(q))
                                           for q in [0.1, 0.5, 0.9]},
                fbq457_reproduction=repro,
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L crossing; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


def run_as_reduction(ent):
    log("=== adverse-selection reduction tests (|Delta_AS|, full 17-date panel) ===")
    comps = [
        ("bid_vs_bid1c_late", ("bid", "late", "all"), ("bid1c", "late", "all")),
        ("mid1c_vs_bid1c_late", ("mid1c", "late", "all"), ("bid1c", "late", "all")),
        ("early_vs_late_bid", ("bid", "early", "all"), ("bid", "late", "all")),
        ("early_vs_late_bid1c", ("bid1c", "early", "all"), ("bid1c", "late", "all")),
        ("early_vs_late_mid1c", ("mid1c", "early", "all"), ("mid1c", "late", "all")),
        ("spread1c_vs_all_bid1c_late", ("bid1c", "late", "1c"), ("bid1c", "late", "all")),
    ]
    fill_of = dict((p[0], p[2]) for p in POLICIES)
    as_rows = []
    n_tests = 0
    for sel in SELECTIONS:
        sel_mask = ent[f"sel_{sel}"].to_numpy(bool)
        for market in MARKETS:
            mkt_mask = sel_mask & ((np.ones(len(ent), dtype=bool) if market == "ALL"
                                    else (ent["market"] == market.lower()).to_numpy(bool)))
            for cname, arm_key, base_key in comps:
                ap, aw, ab = arm_key; bp, bw, bb = base_key
                am = mkt_mask & (ent["window"] == aw).to_numpy()
                bm = mkt_mask & (ent["window"] == bw).to_numpy()
                if ab == "1c":
                    am = am & (ent["spread"] <= 0.011).to_numpy()
                if bb == "1c":
                    bm = bm & (ent["spread"] <= 0.011).to_numpy()
                if int(am.sum()) < MIN_CELL_N or int(bm.sum()) < MIN_CELL_N:
                    continue
                adf = ent.loc[am, ["hit", fill_of[ap], "gid", "slate_date"]].copy()
                adf = adf.rename(columns={fill_of[ap]: "_fill_arm"})
                bdf = ent.loc[bm, ["hit", fill_of[bp], "gid", "slate_date"]].copy()
                bdf = bdf.rename(columns={fill_of[bp]: "_fill_arm"})
                for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                    bd = boot_as_diff(adf, bdf, "_fill_arm", ccol, seed=next_seed())
                    rec = dict(id=f"AS|{sel}|{market}|{cname}|{cl_name}", part="f3", kind="as",
                               family="as_reduction", arm=sel, sel=sel, market=market,
                               policy=ap, window=aw, bucket=ab, comparison=cname,
                               fold="F3", cluster=cl_name, variant=ap,
                               n=int(am.sum()), n_base=int(bm.sum()),
                               delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                               arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                               n_clusters=bd.get("n_clusters"), status="ok")
                    TESTS.append(rec); as_rows.append(rec); n_tests += 1
    log(f"  AS reduction tests={n_tests}")
    return dict(tests=as_rows, n_tests=n_tests)


# ---------------------------------------------------------------------------
# Multiplicity, gates, frozen evaluator
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)), n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates():
    def is_sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_CLOSING_CONST_T" and is_sig_improve(t)]
    key = lambda t: (t.get("group"), t.get("market"), t.get("metric"), t.get("band"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    tail_pass = [t for t in TESTS if t.get("family") == "tail_bust"
                 and t.get("fold") in ("F1", "F2") and is_sig_improve(t)]
    tkey = lambda t: (t.get("group"), t.get("market"))
    tf1 = {tkey(t) for t in tail_pass if t.get("fold") == "F1"}
    tf2 = {tkey(t) for t in tail_pass if t.get("fold") == "F2"}
    matched_tail = sorted(tf1 & tf2)

    as_pass = [t for t in TESTS if t.get("family") == "as_reduction" and t.get("fold") == "F3"
               and is_sig_improve(t)]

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

    def ok(t):
        if t is None:
            return False
        val_key = "roi" if "roi" in t else "roi_fill"
        v = t.get(val_key)
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        nd = t.get("n_dates") or 0
        return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                and q is not None and q <= 0.05 and int(nd) >= 15)

    for base, d in roi_groups.items():
        if ok(d.get("gid")) and ok(d.get("date")):
            roi_pass_both.append(base)
        elif ok(d.get("gid")):
            roi_pass_gid_only.append(base)

    hist_pass_matched = bool(matched_hist)
    tail_pass_matched = bool(matched_tail)
    as_pass_any = bool(as_pass)
    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched or tail_pass_matched or as_pass_any)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass), matched_hist_specs=[list(x) for x in matched_hist[:20]],
        tail_bust_pass=tail_pass_matched, matched_tail_specs=[list(x) for x in matched_tail[:20]],
        adverse_sel_reduction_pass=as_pass_any, n_as_pass=len(as_pass),
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both), n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs closing-line B1 const Student-t "
              "with BH q<=0.05 AND positive real-ask taker or fill-conditional maker ROI on 15+ ET-date "
              "Dec-2026 F3 (both gid and ET-date cluster CIs >0, BH q<=0.05). DEPLOYABLE_FIX = matched "
              "F1&F2 hist improvement OR matched F1&F2 tail-bust reduction OR |Delta_AS| reduction (F3, q<=0.05)."))


def run_frozen_eval(z):
    log("=== frozen_evaluator + blind_recompute on primary F3 FULL model diagnostic ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 all mapped real Kalshi NCAAB total/spread legs; p_market=real yes ask; taker fee")
    blind_summary = None
    try:
        if z is None or len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": z["ya"].to_numpy(float),
            "p_model": z["p_FULL"].to_numpy(float),
            "date": z["sd"].astype(str).to_numpy(),
            "gid": z["game_id"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_FULL_YES_all",
               "--family", "fbq465_ncaab_maker_frontier", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_FULL_YES_all"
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
                if "fbq465_work" in s or "tmp_" in s:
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


def save_outputs(result):
    r = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    g = r["gates"]
    cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-465: NCAAB Alt Game-Line Passive Maker Execution Frontier (Tick Offset, Posting Window, Spread Conditioning)")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); tail bust matched={g['tail_bust_pass']} ({len(g['matched_tail_specs'])} specs); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']})")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped NCAAB legs={r['f3_mapping']['n_legs_kept']:,}, games={r['f3_mapping']['n_games']}, dates={r['f3_mapping']['n_dates']}; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil fees.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price_source={r['realvig_audit']['price_source_counts']}; translated_main_fair NCAAB rows={r['realvig_audit']['ncaab_translated_main_fair_rows']}; maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (cache rows={r['shadow_maker']['shadow_cache_rows']:,}, NCAAB mapped rows={r['shadow_maker']['mapped_rows']:,}, dates={r['shadow_maker']['shadow_dates']}) and full 17-ET-date real-Kalshi quote panel; raw shadow_quotes.db not touched; read-only SQLite only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: data/cbb/games.parquet, team_box_*.parquet, closing_lines.parquet, fs_parlay_legs.parquet (audit only), data/odds_hist.db (?mode=ro audit only), Dec-2026 quote_time_log + results.jsonl, fbq404_work/shadow_sim.parquet, maker_fill_simulator.py.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Historical NCAAB games with closing lines: {r['data_audit']['games_by_season']}; total rows={r['data_audit']['n_games_total']:,}.")
    L.append(f"- Real-vig audit: odds_hist.db NCAAB rows={r['realvig_audit'].get('odds_hist_ncaab_rows')}; NCAAB legs are real-vig book_game_contract where present; zero translated_main_fair/consensus_main NCAAB rows; row-level odds_hist.db never written.")
    L.append(f"- Full F3 maker entry panel: windows early T-240..T-60 (target T-150) and late T-60..T-5 (target T-30); strict fill rule min ask <= L pre-tip; policies at_bid / bid+1c passive / mid-1c passive; spread buckets 1c/2c/3-5c/all; markets ALL/TOTAL/SPREAD.")
    L.append("")
    L.append("## 2. Historical F1/F2 OOS Model Comparison & t2735u Creative Candidates")
    L.append(f"- Prior FBQ-457 features: {r['driver_groups']['PRIOR_FBQ457']}")
    for k, v in r['driver_groups']['GROUPS'].items():
        L.append(f"- `{k}`: {v}")
    L.append(f"- **t2735u invented/tested candidates:** {r['driver_groups']['t2735u_features']}")
    rows = []
    for s in r["hist_summaries"]:
        if s["fold"] not in ("F1", "F2"):
            continue
        tb = [t for t in r["tests"] if t.get("id") == f"HIST|{s['spec']}|{s['market']}|{s['fold']}|brier|all|gid"]
        tl = [t for t in r["tests"] if t.get("id") == f"HIST|{s['spec']}|{s['market']}|{s['fold']}|logloss|all|gid"]
        tb = tb[0] if tb else {}
        tl = tl[0] if tl else {}
        rows.append([s["spec"], s["market"], s["fold"], s["n_train"], s["n_test"],
                     fnum(s["df_model"], 2), fnum(tb.get("delta"), 5), fnum(tb.get("q_bh"), 4),
                     fnum(tl.get("delta"), 5), fnum(tl.get("q_bh"), 4)])
    L.append(md_table(["spec", "mkt", "fold", "n_train", "n_test", "df", "dBrier_all", "q_BH", "dLogLoss_all", "q_BH"], rows))
    sig = [t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
           and t.get("fold") in ("F1", "F2") and t.get("baseline") == "B1_CLOSING_CONST_T"
           and t.get("delta") is not None and t.get("delta") < 0 and t.get("ci") and t["ci"][1] is not None
           and t["ci"][1] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- Significant improving hist tests (any cell, BH q<=0.05, CI upper<0): {len(sig)}")
    for t in sig[:15]:
        L.append(f"  - {t['id']}: delta={fnum(t['delta'],5)} CI={ci_str(t['ci'],5)} q_BH={fnum(t['q_bh'],4)}")
    famsig = [t for t in r["tests"] if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05]
    L.append(f"- Family-level BH q<=0.05 tests: {len(famsig)} (examples): " + "; ".join(t["id"] for t in famsig[:8]))
    L.append("")
    L.append("## 3. F3 Real-Ask Scoring & Rung Diagnostics (17 ET dates)")
    L.append(f"- Mapping: {json.dumps(r['f3_mapping'])}")
    srows = []
    for s in r["f3_series_summary"]:
        srows.append([s["series"], s["n_legs"], s["n_games"], s["n_dates"], s["n_alt"],
                      fnum(s.get("sigma_imp_med"), 2), fnum(s["realized_resid_sd"], 2),
                      fnum(s["mean_mid"], 3), fnum(s["p_model_mean"], 3), fnum(s["outcome_yes_rate"], 3)])
    L.append(md_table(["series", "legs", "games", "dates", "alt", "sig_mkt", "real_sd", "mean_mid", "p_FULL", "yes_rate"], srows))
    fsig = [t for t in r["tests"] if t.get("family") == "f3_score" and t.get("metric") in ("brier", "logloss")
            and t.get("delta") is not None and t.get("delta") < 0 and t.get("ci") and t["ci"][1] is not None
            and t["ci"][1] < 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- F3 significant improving scoring tests (vs B1 const or real Kalshi mid): {len(fsig)} (see JSON tests).")
    for t in fsig[:12]:
        L.append(f"  - {t['id']}: delta={fnum(t['delta'],5)} CI={ci_str(t['ci'],5)} q_BH={fnum(t['q_bh'],4)}")
    L.append("")
    L.append("## 4. F3 Real-Ask Taker Baseline Arms (exact 0.07 ceil fee, spread<=0.05)")
    trows = []
    qlook = {(t.get("sel"), t.get("market"), t.get("cluster")): t.get("q_bh")
             for t in r["tests"] if t.get("family") == "f3_taker"}
    for a in r["taker_arms"]:
        if a.get("status") != "ok":
            continue
        trows.append([a["sel"], a["market"], a["n"], a["n_games"], a["n_dates"],
                      fnum(a["avg_price"], 3), fnum(a["hit_rate"], 3),
                      fnum(a["roi"], 4, pct=True), ci_str(a.get("ci_gid"), 2, pct=True),
                      ci_str(a.get("ci_date"), 2, pct=True), fnum(a.get("p_gid"), 4),
                      fnum(qlook.get((a["sel"], a["market"], "gid")), 4)])
    L.append(md_table(["sel", "market", "n", "games", "dates", "avg_ask", "hit", "ROI", "CI_gid", "CI_date", "p_gid", "q_BH"], trows))
    L.append("")
    L.append("## 5. F3 Maker Execution Frontier (17 ET dates, real Kalshi quotes, fill-conditional)")
    mrows = []
    ok = [a for a in r["frontier"]["arms"]]
    ok.sort(key=lambda a: -(a.get("roi_fill") if a.get("roi_fill") is not None else -9))
    sel_top = []
    seen = set()
    for a in ok:
        if a.get("n_fill", 0) >= 10:
            sel_top.append(a)
            seen.add((a["sel"], a["market"], a["policy"], a["window"], a["bucket"]))
        if len(sel_top) >= 25:
            break
    for key5 in [("alt_yes_35_65", "ALL", "bid", "late", "all"),
                 ("alt_yes_35_65", "ALL", "bid1c", "late", "all"),
                 ("alt_yes_35_65", "ALL", "bid", "early", "all"),
                 ("alt_yes_35_65", "ALL", "mid1c", "late", "all"),
                 ("all", "ALL", "bid", "late", "all"),
                 ("alt", "ALL", "bid", "late", "all")]:
        for a in ok:
            k = (a["sel"], a["market"], a["policy"], a["window"], a["bucket"])
            if k == key5 and k not in seen:
                sel_top.append(a); seen.add(k)
    qmap = {}
    for t in r["tests"]:
        if t.get("family") == "f3_maker" and t.get("cluster") == "gid":
            qmap[(t.get("sel"), t.get("market"), t.get("policy"), t.get("window"), t.get("bucket"))] = t.get("q_bh")
    for a in sel_top:
        qq = qmap.get((a["sel"], a["market"], a["policy"], a["window"], a["bucket"]))
        mrows.append([a["sel"], a["market"], a["policy"], a["window"], a["bucket"], a["n"],
                      a["n_fill"], fnum(a["fill_rate"], 3), fnum(a["y_all"], 3),
                      fnum(a["y_fill"], 3), fnum(a["adv_vs_all"], 4),
                      fnum(a["roi_fill"], 4, pct=True), ci_str(a.get("ci_gid"), 2, pct=True),
                      ci_str(a.get("ci_date"), 2, pct=True), fnum(a.get("p_gid"), 4), fnum(qq, 4)])
    L.append("Top maker cells by fill-conditional ROI (n_fill>=10) plus key FBQ-457 / frontier cells:")
    L.append(md_table(["sel", "market", "policy", "window", "spread", "n", "fills", "fill_rate", "y_all", "y_fill", "adv_vs_all", "ROI_fill", "CI_gid", "CI_date", "p_gid", "q_BH"], mrows))
    # compact frontier policy x window x market for alt / all selections
    L.append("Frontier summary (spread branch all, selection alt, y_fill / fill_rate / ROI_fill):")
    frows = []
    for sel in ["all", "alt", "alt_yes_35_65"]:
        for market in MARKETS:
            for win in ["early", "late"]:
                vals = []
                for pol in ["bid", "mid1c", "bid1c"]:
                    aa = [x for x in ok if x["sel"] == sel and x["market"] == market
                          and x["window"] == win and x["bucket"] == "all" and x["policy"] == pol]
                    if aa:
                        a = aa[0]
                        vals.append(f"{fnum(a['fill_rate'],3)}/{fnum(a['roi_fill'],2,pct=True)}")
                    else:
                        vals.append("-")
                frows.append([sel, market, win] + vals)
    L.append(md_table(["sel", "market", "window", "bid (fill/ROI)", "mid-1c (fill/ROI)", "bid+1c (fill/ROI)"], frows))
    L.append("")
    L.append("## 6. FBQ-404 shadow_sim Replication (required guardrail; 10 ET dates)")
    sm = r["shadow_maker"]
    L.append(f"- {sm['note']} shadow dates={sm['shadow_dates']}; NCAAB rows={sm['shadow_rows_ncaab']:,}; mapped={sm['mapped_rows']:,}; minute_to_tip quantiles={sm['minutes_to_tip_quantiles']}.")
    L.append(f"- FBQ-457 alt convex YES reproduction (alt, mid 35-65, at bid): {json.dumps(sm.get('fbq457_reproduction'))}")
    srows2 = []
    sok = sorted([a for a in sm["arms"]], key=lambda a: -(a.get("roi_fill") if a.get("roi_fill") is not None else -9))
    for a in sok[:20]:
        srows2.append([a["sel"], a["market"], a["policy"], a["n"], a["n_fill"], fnum(a["fill_rate"], 3),
                       fnum(a["y_all"], 3), fnum(a["y_fill"], 3), fnum(a["adv_vs_all"], 4),
                       fnum(a["roi_fill"], 4, pct=True), ci_str(a.get("ci_gid"), 2, pct=True),
                       ci_str(a.get("ci_date"), 2, pct=True), fnum(a.get("p_gid"), 4)])
    L.append(md_table(["sel", "market", "policy", "n", "fills", "fill_rate", "y_all", "y_fill", "adv_vs_all", "ROI_fill", "CI_gid", "CI_date", "p_gid"], srows2))
    L.append("")
    L.append("## 7. Adverse-Selection Reduction Tests (|Delta_AS|, full 17-date panel)")
    asrows = []
    for t in r["tests"]:
        if t.get("family") == "as_reduction" and (t.get("q_bh") or 1) <= 0.2:
            asrows.append([t["id"], t.get("n"), fnum(t.get("arm_as"), 4), fnum(t.get("base_as"), 4),
                           fnum(t.get("delta"), 4), ci_str(t.get("ci"), 4), fnum(t.get("p_value"), 4),
                           fnum(t.get("q_bh"), 4)])
    if asrows:
        L.append(md_table(["id", "n", "AS_arm", "AS_base", "|AS|_diff", "CI", "p", "q_BH"], asrows))
    else:
        L.append("- No |Delta_AS| reduction test reached q_BH<=0.20.")
    L.append("")
    L.append("## 8. Frozen Evaluator / Blind Recompute & Limitations")
    L.append(f"- Frozen evaluator variant: {r['frozen_evaluator'].get('variant')}; metrics={json.dumps(r['frozen_evaluator'].get('metrics'))}")
    L.append(f"- blind_recompute={json.dumps(r.get('blind_recompute'))[:600]}")
    L.append(f"- **Why it missed:** {r.get('why_it_missed', '')}")
    L.append(f"- **Next hypothesis:** {r.get('next_hypothesis', '')}")
    for lim in r["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    L.append("## 9. Artifacts")
    L.append(f"- Script: `{Path(__file__).name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; 5-line summary appended to `MASTER_FINDINGS.md` after verify; temp prediction dumps and work caches deleted; no SQLite writes/live/API/secrets/git push.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    mlines = [
        f"1. **FBQ-465 NCAAB alt game-line passive maker execution frontier (tick offset/window/spread): verdict={r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 full coverage gate={cov['full_f3_coverage_gate']}; tests={r['multiplicity']['n_tests']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 (vs closing-line B1 const Student-t):** hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); tail-bust matched={g['tail_bust_pass']}; t2735u creative groups TEMPO/THREE/FOUL_FT/REBOUND_DEF/EFFICIENCY/VOLATILITY/SITE_CONF/SPREAD_BLOWOUT/MARKET_CONTEXT/T2735U_NEW plus FULL evaluated; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
        f"3. **F3 real Kalshi asks (17 ET dates, real asks, spread<=0.05):** mapped legs={r['f3_mapping']['n_legs_kept']:,} (games={r['f3_mapping']['n_games']}, dates={r['f3_mapping']['n_dates']}); full maker panel entries={r['data_audit']['maker_entries']:,}; maker cells={r['frontier']['n_cells']}, shadow cells={r['shadow_maker']['n_cells']}; taker/maker ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); FBQ-457 shadow reproduction={json.dumps(r['shadow_maker'].get('fbq457_reproduction'))}.",
        f"4. **Guardrails:** NCAAB fs_parlay_legs has zero translated_main_fair/consensus_main rows (book_game_contract only); maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet ({r['shadow_maker']['mapped_rows']:,} mapped NCAAB rows, dates={r['shadow_maker']['shadow_dates']}) plus full 17-date real-Kalshi quote panel; ET slate_date joins + full 15+ date/23k+ leg quote_time_log + results.jsonl coverage; read-only odds_hist.db; no live wiring/API/secrets/git push.",
        f"5. **Artifacts:** script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`; frozen_evaluator+blind_recompute run on primary F3 FULL diagnostic then temp preds/caches deleted; 5-line verified summary appended to `MASTER_FINDINGS.md`.",
    ]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(mlines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


def main():
    log("FBQ-465 start")
    f3 = load_f3_all()
    nc_raw = f3["meta"]
    games, rv_audit = build_ncaab_dataset()
    games_by_season = {str(k): int(v) for k, v in games["season_label"].value_counts().sort_index().items()}
    hist_out = run_hist_decomp(games)
    z, mapping = build_f3_mapped(nc_raw, games)
    fits = fit_final_specs(games)
    z = attach_f3_predictions(z, fits)
    f3_summary = f3_series_summary(z)
    run_f3_scoring(z)
    taker_rows = run_f3_taker(z)
    ent = build_full_maker_entries(z, f3["panel"])
    frontier = run_maker_frontier(ent)
    shadow = run_maker_shadow(z)
    asout = run_as_reduction(ent)
    mult = apply_multiplicity()
    gates = compute_gates()
    frozen, blind = run_frozen_eval(z)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    data_audit = dict(
        games_by_season=games_by_season,
        n_games_total=int(len(games)),
        feature_groups={k: v for k, v in GROUPS.items()},
        prior_fbq457_features=FEAT_PRIOR,
        full_feature_count=len(FEAT_FULL),
        full_features=FEAT_FULL,
        t2735u_features=T2735U_FEATURES,
        maker_entries=int(len(ent)),
        maker_entry_dates=int(ent["slate_date"].nunique()),
        maker_entry_games=int(ent["gid"].nunique()),
        maker_windows={str(k): int(v) for k, v in ent["window"].value_counts().items()},
        maker_fill_rates={pol: float(ent[fc].mean()) for pol, lc, fc in POLICIES},
    )
    limitations = [
        "F3 maker cells use the full 17 ET-date Dec-2026 real-Kalshi quote panel (KXNCAAMBTOTAL/KXNCAAMBSPREAD) with strict min ask <= L pre-tip fill rule; the FBQ-404 shadow_sim cache covers only 10 ET dates (late-window entries) and is reported separately as the required guardrail replication.",
        "Historical F1/F2 gate compares heteroscedastic Student-t models vs closing-line-centered constant Student-t B1 on alt-rung grids because NCAAB local historical data has closing main lines only, not alt-rung quotes; no synthetic translated_main_fair rows are used.",
        "NCAAB fs_parlay_legs rows are book_game_contract (ask > fair, real vig); there are zero NCAAB consensus_main / translated_main_fair rows and odds_hist.db has zero NCAAB prop rows.",
        "F3 team/game mapping uses fuzzy pair/title matching on ET slate date (+/-1 day fallback); kept legs validated by cbb score outcome agreement; inconsistent rows dropped.",
        "Late window T-60..T-5 selects the snapshot nearest T-30; quote_time_log sampling is clustered roughly every 30 minutes, so actual representative late snapshots cluster near T-20..T-55 and early snapshots near T-140..T-145.",
        "mid-1c passive limit is floor-cent midpoint minus 1c clamped to [bid, ask-1c]; for 1c-3c spreads it equals the bid, so its frontier differs from at_bid mainly at wider spreads.",
        "All formal cells (hist scoring, tail bust, F3 scoring, taker ROI, full maker frontier, shadow maker replication, |Delta_AS| reduction) enter the global BH/Holm multiplicity family; many cells have small n or low fill counts, so CIs are wide.",
        "Heteroscedastic Student-t models keep mu=0 (centered on closing line) as in FBQ-457/460; they model variance/tail shape only, not line direction.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-465 NCAAB alt game-line passive maker execution frontier: tick offset, posting window, spread conditioning, total vs spread",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=rv_audit, data_audit=data_audit,
        driver_groups=dict(PRIOR_FBQ457=FEAT_PRIOR, GROUPS=GROUPS, FULL=FEAT_FULL,
                           t2735u_features=T2735U_FEATURES),
        hist_summaries=hist_out["hist_summaries"],
        f3_mapping=mapping, f3_series_summary=f3_summary,
        taker_arms=taker_rows, frontier=frontier, shadow_maker=shadow,
        as_reduction_summary=dict(n_tests=len(asout["tests"])),
        tests=TESTS,
        why_it_missed=("See tests: historical NCAAB variance drivers change OOS Brier/logloss only marginally and must clear global BH q<=0.05 on both F1 and F2; "
                      "F3 maker frontier positive cells need both game- and ET-date-clustered positive ROI CIs at BH q<=0.05 over 15+ dates; "
                      "fill-conditional adverse selection and low fills in narrow cells limit positive-maker significance."),
        next_hypothesis=("Test a pre-registered forward shadow-fill maker posting policy (late-window at-bid vs bid+1c) on the next 20+ ET dates with a model-selected alt-rung edge threshold, "
                         "and evaluate whether spread-width conditioning (>=3c) genuinely reduces fill adverse selection before any deployment."),
        frozen_evaluator=frozen, blind_recompute=blind,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq465_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
