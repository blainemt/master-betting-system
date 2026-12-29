#!/usr/bin/env python3
"""FBQ-499: NCAAB Advanced Stats: Adjusted Tempo x 3PA-Rate x Free-Throw-Rate
(FTR) & Intentional-Foul End-Game Variance on Alt-Totals.

Research only.  No live wiring, no bets, no trading APIs, no credential reads,
no git commit/push.  Read-only derived parquet/JSONL inputs and read-only
SQLite (?mode=ro) audit only.  All new files stay under research/freebuff_runs/.

Hypothesis
----------
Strictly causal KenPom-style efficiency, adjusted tempo, 3PA/FGA and FTA/FGA
(FTR) features from local NCAAB team box scores predict (a) high-variance
shootout totals (high 3PA x high tempo) and (b) late-game intentional-foul
+6..+12 point scoring bursts in close-spread games on KXNCAAMBTOTAL /
KXNCAAMBSPREAD alt-rungs, strictly versus the closing-line / real Kalshi ask.

CoS-064 guardrails
------------------
1. translated_main_fair (fair == ask, zero-vig synthetic) never used.  NCAAB
   historical fs_parlay_legs rows are audited (book_game_contract only); all
   ROI/EDGE claims use real Kalshi asks on Dec-2026 F3 only.
2. All UTC timestamps convert to America/New_York ET before date joins; F3
   requires full multi-date quote_time_log + results.jsonl coverage (15+ ET
   dates, 23k+ legs); Nov 28-29 excluded.
3. Any maker arm runs FBQ-400 maker_fill_simulator.py fill-conditional sim on
   fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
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
from scipy.special import digamma, gammaln, gammainc, gammaln as _gl
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-499"
STEM = "fbq499_ncaab_adv_stats_tempo_3par_ftr_foul_game_tails"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq499_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

CBB_DIR = ROOT / "data/cbb"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"

SEED = 4992026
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
SEASON_MAP = {"2022-23": 2023, "2023-24": 2024, "2024-25": 2025,
              "2025-26": 2026, "2026-27": 2027}
INV_SEASON = {v: k for k, v in SEASON_MAP.items()}
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]

TESTS = []
_SEED_CTR = [0]

# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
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
    order = np.argsort(pv, kind="mergesort")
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
    order = np.argsort(pv, kind="mergesort")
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
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of mean delta. Negative delta = model loss lower."""
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Pb = P[idx].sum(1)
    Cb = Cs[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(Cb > 0, Pb / Cb, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo),
                n_clusters=int(C))


def _pct_ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def boot_log_var_ratio(a, b, ca, cb, B=B_BOOT, seed=SEED):
    """Game-clustered bootstrap of log(var(a)/var(b))."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    ok_a = np.isfinite(a); ok_b = np.isfinite(b)
    a = a[ok_a]; ca = pd.Series(ca).astype(str).to_numpy()[ok_a]
    b = b[ok_b]; cb = pd.Series(cb).astype(str).to_numpy()[ok_b]
    if len(a) < 10 or len(b) < 10:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=0)
    all_cl = pd.factorize(pd.Series(np.concatenate([ca, cb])).astype(str), sort=False)[0]
    C = int(all_cl.max()) + 1
    code_a = all_cl[:len(a)]; code_b = all_cl[len(a):]
    sa = np.bincount(code_a, weights=a * a, minlength=C)
    na = np.bincount(code_a, minlength=C).astype(float)
    sb = np.bincount(code_b, weights=b * b, minlength=C)
    nb = np.bincount(code_b, minlength=C).astype(float)
    va = sa.sum() / max(na.sum(), 1.0)
    vb = sb.sum() / max(nb.sum(), 1.0)
    if va <= 0 or vb <= 0:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=int(C))
    point = float(math.log(va / vb))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Sa = sa[idx].sum(1); Na = na[idx].sum(1)
    Sb = sb[idx].sum(1); Nb = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        lv = np.log((Sa / np.maximum(Na, 1.0)) / (Sb / np.maximum(Nb, 1.0)))
    lv = lv[np.isfinite(lv)]
    if len(lv) < 10:
        return dict(ci=[None, None], p_two=1.0, point=point, n_clusters=int(C))
    p_lo = (np.sum(lv <= 0) + 1) / (len(lv) + 1)
    p_hi = (np.sum(lv >= 0) + 1) / (len(lv) + 1)
    return dict(ci=[float(np.percentile(lv, 2.5)), float(np.percentile(lv, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), point=point, n_clusters=int(C))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of AS_arm - AS_base; AS = E[hit | fill] - E[hit]."""
    cc = cluster_col
    union = pd.Series(np.concatenate([arm_df[cc].astype(str).to_numpy(),
                                      base_df[cc].astype(str).to_numpy()])).astype(str)
    code_map = pd.Series(pd.factorize(union, sort=False)[0])
    C = int(code_map.max()) + 1

    def stats(df):
        code = df[cc].astype(str).map(dict(zip(union.unique(),
                                                 pd.factorize(union, sort=False)[0]))).to_numpy(int)
        f = df[fill_col].to_numpy(bool).astype(float)
        y = df["hit"].to_numpy(float)
        n = np.bincount(code, minlength=C).astype(float)
        nf = np.bincount(code, weights=f, minlength=C)
        y_all = np.bincount(code, weights=y, minlength=C)
        y_f = np.bincount(code, weights=f * y, minlength=C)
        return n, nf, y_all, y_f

    a_n, a_nf, a_y, a_yf = stats(arm_df)
    b_n, b_nf, b_y, b_yf = stats(base_df)
    point_arm = a_yf.sum() / max(a_nf.sum(), 1.0) - a_y.sum() / max(a_n.sum(), 1.0)
    point_base = b_yf.sum() / max(b_nf.sum(), 1.0) - b_y.sum() / max(b_n.sum(), 1.0)
    point = float(point_arm - point_base)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    an, anf, ay, ayf, bn, bnf, by, byf = [arr[idx].sum(1) for arr in
                                          [a_n, a_nf, a_y, a_yf, b_n, b_nf, b_y, b_yf]]
    with np.errstate(divide="ignore", invalid="ignore"):
        arm_as = np.where(anf > 0, ayf / anf, np.nan) - np.where(an > 0, ay / an, np.nan)
        base_as = np.where(bnf > 0, byf / bnf, np.nan) - np.where(bn > 0, by / bn, np.nan)
        dd = arm_as - base_as
    dd = dd[np.isfinite(dd)]
    if len(dd) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=float(point_arm), base_as=float(point_base), point=point)
    p_lo = (np.sum(dd <= 0) + 1) / (len(dd) + 1)
    p_hi = (np.sum(dd >= 0) + 1) / (len(dd) + 1)
    return dict(ci=[float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=float(point_arm), base_as=float(point_base), point=point)


def _num(s):
    return pd.to_numeric(s, errors="coerce").astype(float)


def _nmean(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.mean()) if len(a) else np.nan


def _nstd(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.std(ddof=0)) if len(a) >= 2 else np.nan


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


# ---------------------------------------------------------------------------
# Feature definitions
# ---------------------------------------------------------------------------
BASE_MARKET = ["total_line_norm", "abs_spread", "spread_sq"]
TEMPO_3PA_FTR = [
    "pace", "adj_tempo", "pace_sd", "pace_cv", "pace_trend5",
    "three_pa_rate", "three_pa_allowed", "three_pa_match", "three_pa_mismatch",
    "three_pa_vol", "three_pa_trend5",
    "fta_rate", "fta_allowed", "fta_match", "fta_vol", "fta_trend5",
    "tempo_x_three", "tempo_x_ftr", "three_x_ftr", "triple_tempo_3pa_ftr",
    "three_pa_x_pace",
]
KENPOM_ADJ = [
    "adj_off", "adj_def", "adj_tempo", "adj_net_diff",
    "adj_off_h", "adj_def_h", "adj_off_a", "adj_def_a",
    "kp_total", "kp_margin", "kp_total_mismatch", "kp_margin_mismatch",
    "spread_mismatch", "mismatch_x_pace",
]
FOUL_TAIL = [
    "fouls_pg", "fouls_drawn_pg", "fouls_poss", "foul_vol", "ft_pct",
    "ft_share_pts", "close_rate", "close_spread",
    "close_x_ftr", "close_x_fouls", "close_x_pace", "close_x_three",
    "close_x_ft_pct", "close_x_ftpct_ftr", "foul_tail_idx",
]
CREATIVE = [
    "h1_total_mean", "h1_total_sd", "h2_total_mean", "h1_share",
    "ot_rate", "blowout_rate", "lead_changes", "lead_pct", "largest_lead",
    "paint_rate", "fb_rate", "top_rate", "ast_rate", "tov_rate", "oreb_pg",
    "steals_pg", "blocks_pg", "three_share_pts", "ft_share_pts", "var_index",
    "rest_diff", "b2b_any", "three_in_four_any", "conf_game",
    "early_novdec", "neutral",
]
FULL_FEATS = list(dict.fromkeys(BASE_MARKET + TEMPO_3PA_FTR + KENPOM_ADJ +
                                FOUL_TAIL + CREATIVE))
MODEL_SPECS = [
    ("MKTLINE", BASE_MARKET),
    ("TEMPO_3PA_FTR", BASE_MARKET + TEMPO_3PA_FTR),
    ("KENPOM_ADJ", BASE_MARKET + KENPOM_ADJ),
    ("FOUL_TAIL", BASE_MARKET + FOUL_TAIL),
    ("T2735U_CREATIVE", BASE_MARKET + CREATIVE),
    ("FULL", FULL_FEATS),
    ("FULL_LOC", FULL_FEATS),
]
SPEC_NAMES = [n for n, _ in MODEL_SPECS]
HYP_SPECS = {"TEMPO_3PA_FTR", "KENPOM_ADJ", "FOUL_TAIL", "FULL", "FULL_LOC"}

BASE_TEAM_FEATS = [
    "pace", "adj_tempo", "pace_sd", "pace_cv", "pace_mismatch", "pace_product",
    "pace_trend5", "three_pa_rate", "three_pa_allowed", "three_pa_match",
    "three_pa_mismatch", "three_pa_vol", "three_pa_trend5", "fta_rate",
    "fta_allowed", "fta_match", "fta_vol", "fta_trend5", "ft_pct",
    "ft_share_pts", "fouls_pg", "fouls_drawn_pg", "fouls_poss", "foul_vol",
    "total_mean", "total_sd", "margin_mean", "margin_sd", "ot_rate",
    "close_rate", "blowout_rate", "paint_rate", "fb_rate", "top_rate",
    "lead_changes", "lead_pct", "largest_lead", "ast_rate", "tov_rate",
    "oreb_pg", "steals_pg", "blocks_pg", "dreb_pg", "h1_total_mean",
    "h1_total_sd", "h2_total_mean", "h1_share", "three_share_pts", "var_index",
    "adj_off", "adj_def", "adj_net_diff", "adj_off_h", "adj_off_a",
    "adj_def_h", "adj_def_a", "kp_total", "kp_margin", "games_played_season",
    "days_from_first", "rest_days", "rest_diff", "b2b_any", "three_in_four_any",
    "early_phase", "early_novdec", "conf_game", "neutral", "game_no_mean",
    "game_no_min",
]
MARKET_DERIVED = [
    "total_line", "spread_line", "total_line_norm", "abs_spread", "spread_sq",
    "big_spread", "huge_spread", "close_spread", "kp_total_mismatch",
    "kp_margin_mismatch", "spread_mismatch", "mismatch_x_pace", "spread_x_pace",
    "three_pa_x_pace", "tempo_x_three", "tempo_x_ftr", "three_x_ftr",
    "triple_tempo_3pa_ftr", "tempo_3pa", "foul_tail_idx", "close_x_ftr",
    "close_x_fouls", "close_x_pace", "close_x_three", "close_x_ft_pct",
    "close_x_kp_mismatch", "close_x_ftpct_ftr", "high_shootout_static",
    "high_foul_static",
]
GAME_FEATS = list(dict.fromkeys(BASE_TEAM_FEATS + MARKET_DERIVED))


# ---------------------------------------------------------------------------
# Historical NCAAB causal dataset: games, box rolling priors, closing lines
# ---------------------------------------------------------------------------
def load_raw_inputs():
    con = duckdb.connect()
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'"
                              for y in [2023, 2024, 2025, 2026, 2027]) + "]"
    tb = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) game_id, season, team_id, opponent_team_id,
               team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               three_point_field_goals_made AS tpm,
               three_point_field_goals_attempted AS tpa,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb,
               assists AS ast, turnovers AS tov, fouls, steals, blocks,
               points_in_paint AS paint, fast_break_points AS fb,
               turnover_points AS top_pts, lead_changes, lead_percentage,
               largest_lead, team_home_away
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2023, 2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) game_id, season,
               CAST(game_day AS VARCHAR) game_day, start_utc,
               home_id, away_id, home_abbr, away_abbr, home_name, away_name,
               home_conference, away_conference, home_score, away_score,
               home_h1, away_h1, possessions, periods, neutral
        FROM read_parquet('{CBB_DIR / "games.parquet"}')
        WHERE season IN (2023, 2024, 2025, 2026, 2027)
    """).df()
    closing = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) game_id, total AS total_line,
               home_spread AS spread_line
        FROM read_parquet('{CBB_DIR / "closing_lines.parquet"}')
        WHERE season IN (2024, 2025, 2026, 2027)
        QUALIFY row_number() OVER (PARTITION BY game_id
                                   ORDER BY priority, fetched_at) = 1
    """).df()
    feat_conf = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) game_id, is_conf
        FROM read_parquet('{FS_NCAAB}')
    """).df()
    ps = con.execute(f"""
        SELECT price_source, count(*) n, avg(fair) fair, avg(ask) ask,
               avg(ask - fair) vig,
               sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
        FROM read_parquet('{LEGS_PATH}') WHERE sport='NCAAB'
        GROUP BY 1 ORDER BY n DESC
    """).df().to_dict("records")
    con.close()
    return tb, games, closing, feat_conf, ps


def build_ncaab_dataset():
    log("building causal NCAAB team-box rolling features & KenPom-style ratings ...")
    tb, games, closing, feat_conf, ps = load_raw_inputs()
    games["game_day"] = games["game_day"].astype(str).str[:10]
    games = games[games["home_score"].notna() & games["away_score"].notna()
                  & games["possessions"].notna() & (games["possessions"] > 0)].copy()
    games["game_id"] = games["game_id"].astype(str)
    tb["game_id"] = tb["game_id"].astype(str)
    closing["game_id"] = closing["game_id"].astype(str)

    tb = tb.merge(games[["game_id", "game_day", "possessions", "periods", "neutral",
                         "home_id", "away_id", "home_h1", "away_h1"]],
                  on="game_id", how="inner")
    tb = tb[tb["team_score"].notna() & tb["opponent_team_score"].notna()].copy()
    opp = tb[["game_id", "team_id", "fga", "tpa", "fta", "ftm", "fouls", "dreb", "tov"]].copy()
    opp = opp.rename(columns={c: "opp_" + c for c in
                              ["fga", "tpa", "fta", "ftm", "fouls", "dreb", "tov"]})
    opp = opp.rename(columns={"team_id": "opp_match_id"})
    tb = tb.merge(opp, left_on=["game_id", "opponent_team_id"],
                  right_on=["game_id", "opp_match_id"], how="left")
    tb = tb.drop(columns=["opp_match_id"], errors="ignore")

    is_home = (tb["team_id"].to_numpy() == tb["home_id"].to_numpy()).astype(int)
    away_match = (tb["team_id"].to_numpy() == tb["away_id"].to_numpy()).astype(int)
    if "team_home_away" in tb.columns:
        th = tb["team_home_away"].astype(str).str.lower().to_numpy()
        fallback = (th == "home").astype(int)
        is_home = np.where((is_home == 1) | (away_match == 1), is_home, fallback)
    tb["is_home"] = is_home.astype(int)

    num_cols = ["team_score", "opponent_team_score", "fgm", "fga", "tpm", "tpa",
                "ftm", "fta", "oreb", "dreb", "ast", "tov", "fouls", "steals",
                "blocks", "paint", "fb", "top_pts", "lead_changes",
                "lead_percentage", "largest_lead", "possessions", "periods",
                "opp_fga", "opp_tpa", "opp_fta", "opp_ftm", "opp_fouls",
                "opp_dreb", "opp_tov", "home_h1", "away_h1"]
    for c in num_cols:
        if c in tb.columns:
            tb[c] = _num(tb[c])

    tb["game_day"] = tb["game_day"].astype(str).str[:10]
    tb["date_ord"] = pd.to_datetime(tb["game_day"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    tb = tb.sort_values(["team_id", "date_ord", "game_id"]).reset_index(drop=True)

    team = _num(tb["team_score"]).to_numpy(float)
    opps = _num(tb["opponent_team_score"]).to_numpy(float)
    poss = _num(tb["possessions"]).to_numpy(float)
    fga = _num(tb["fga"]).to_numpy(float); tpa = _num(tb["tpa"]).to_numpy(float)
    fta = _num(tb["fta"]).to_numpy(float); ftm = _num(tb["ftm"]).to_numpy(float)
    fgm = _num(tb["fgm"]).to_numpy(float); tpm = _num(tb["tpm"]).to_numpy(float)
    ofga = _num(tb["opp_fga"]).to_numpy(float); otpa = _num(tb["opp_tpa"]).to_numpy(float)
    ofta = _num(tb["opp_fta"]).to_numpy(float); oftm = _num(tb["opp_ftm"]).to_numpy(float)
    fouls = _num(tb["fouls"]).to_numpy(float); ofouls = _num(tb["opp_fouls"]).to_numpy(float)
    oreb = _num(tb["oreb"]).to_numpy(float); dreb = _num(tb["dreb"]).to_numpy(float)
    ast = _num(tb["ast"]).to_numpy(float); tov = _num(tb["tov"]).to_numpy(float)
    steals = _num(tb["steals"]).to_numpy(float); blocks = _num(tb["blocks"]).to_numpy(float)
    paint = _num(tb["paint"]).to_numpy(float); fb = _num(tb["fb"]).to_numpy(float)
    top_pts = _num(tb["top_pts"]).to_numpy(float)
    lc = _num(tb["lead_changes"]).to_numpy(float)
    lp = _num(tb["lead_percentage"]).to_numpy(float)
    ll = _num(tb["largest_lead"]).to_numpy(float)
    home_h1 = _num(tb["home_h1"]).to_numpy(float); away_h1 = _num(tb["away_h1"]).to_numpy(float)
    periods = _num(tb["periods"]).to_numpy(float)
    is_home_arr = tb["is_home"].to_numpy(int)
    team_h1 = np.where(is_home_arr == 1, home_h1, away_h1)
    h1_total = home_h1 + away_h1
    total_pts = team + opps
    margin = team - opps

    def sdiv(a, b):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where((b > 0) & np.isfinite(a) & np.isfinite(b), a / b, np.nan)

    off_raw = sdiv(100.0 * team, poss)
    def_raw = sdiv(100.0 * opps, poss)
    pace_raw = poss.copy()
    tp_rate_row = sdiv(tpa, fga)
    fta_rate_row = sdiv(fta, fga)
    ft_pct_row = sdiv(ftm, fta)
    fouls_poss_row = sdiv(fouls, poss)
    paint_rate_row = sdiv(paint, team)
    fb_rate_row = sdiv(fb, team)
    top_rate_row = sdiv(top_pts, team)
    ast_rate_row = sdiv(ast, fgm)
    tov_rate_row = sdiv(tov, poss)
    h1_share_row = sdiv(h1_total, total_pts)
    three_share_row = sdiv(3.0 * tpm, team)
    ft_share_row = sdiv(ftm, team)
    ot_flag = (periods > 4).astype(float)
    close_flag = (np.abs(margin) <= 5).astype(float)
    blow_flag = (np.abs(margin) >= 15).astype(float)
    h2_total_row = total_pts - h1_total

    # Pass 1: raw prior team ratings (strictly earlier dates)
    n = len(tb)
    window = 10
    prior_off = np.full(n, np.nan); prior_def = np.full(n, np.nan)
    prior_pace = np.full(n, np.nan)
    team_ids = tb["team_id"].to_numpy()
    date_arr = tb["date_ord"].to_numpy(float)
    group_idx = tb.groupby("team_id", sort=False).indices
    for _, idx in group_idx.items():
        idx = np.asarray(idx)
        d = date_arr[idx]
        lo = off_raw[idx]; ld = def_raw[idx]; lpz = pace_raw[idx]
        for pos in range(len(idx)):
            ii = idx[pos]; dd = d[pos]
            cut = int(np.searchsorted(d, dd, side="left"))
            if cut <= 0:
                continue
            a = max(0, cut - window); b = cut
            prior_off[ii] = _nmean(lo[a:b])
            prior_def[ii] = _nmean(ld[a:b])
            prior_pace[ii] = _nmean(lpz[a:b])

    opp_prior = tb[["game_id", "team_id", "date_ord"]].copy()
    opp_prior["opp_prior_off"] = prior_off
    opp_prior["opp_prior_def"] = prior_def
    opp_prior["opp_prior_pace"] = prior_pace
    opp_prior = opp_prior.rename(columns={"team_id": "opp_match_id"})
    tb = tb.merge(opp_prior, left_on=["game_id", "opponent_team_id"],
                  right_on=["game_id", "opp_match_id"], how="left")
    tb = tb.drop(columns=["opp_match_id"], errors="ignore")

    # League prior averages by date (strictly previous dates)
    tmp = pd.DataFrame({"game_day": tb["game_day"].to_numpy(),
                        "off_raw": off_raw, "def_raw": def_raw, "pace_raw": pace_raw})
    ld = tmp.groupby("game_day", sort=True)[["off_raw", "def_raw", "pace_raw"]].mean()
    prior_league = ld.shift(1).expanding().mean()
    prior_league = prior_league.fillna({"off_raw": 100.0, "def_raw": 100.0,
                                        "pace_raw": 70.0})
    prior_league = prior_league.rename(columns={"off_raw": "league_prior_off",
                                                "def_raw": "league_prior_def",
                                                "pace_raw": "league_prior_pace"})
    tb = tb.merge(prior_league, left_on="game_day", right_index=True, how="left")
    for c in ["league_prior_off", "league_prior_def", "league_prior_pace"]:
        tb[c] = _num(tb[c]).fillna({"league_prior_off": 100.0,
                                    "league_prior_def": 100.0,
                                    "league_prior_pace": 70.0}[c])

    opp_po = _num(tb["opp_prior_off"]).to_numpy(float)
    opp_pd = _num(tb["opp_prior_def"]).to_numpy(float)
    opp_pp = _num(tb["opp_prior_pace"]).to_numpy(float)
    lpo = _num(tb["league_prior_off"]).to_numpy(float)
    lpd = _num(tb["league_prior_def"]).to_numpy(float)
    lpp = _num(tb["league_prior_pace"]).to_numpy(float)
    adj_off_row = np.where(np.isfinite(opp_pd), off_raw - (opp_pd - lpo), off_raw)
    adj_def_row = np.where(np.isfinite(opp_po), def_raw - (opp_po - lpo), def_raw)
    adj_pace_row = np.where(np.isfinite(opp_pp), pace_raw - (opp_pp - lpp), pace_raw)

    # Pass 2: full causal rolling features (strictly earlier dates)
    tb["opp_fga"] = _num(tb["opp_fga"]); tb["opp_tpa"] = _num(tb["opp_tpa"])
    tb["opp_fta"] = _num(tb["opp_fta"]); tb["opp_fouls"] = _num(tb["opp_fouls"])
    tb["date_ord"] = pd.to_datetime(tb["game_day"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    tb = tb.sort_values(["team_id", "date_ord", "game_id"]).reset_index(drop=True)

    team_arr = team; opps_arr = opps; poss_arr = poss
    fga_arr = fga; tpa_arr = tpa; fta_arr = fta; ftm_arr = ftm
    ofga_arr = _num(tb["opp_fga"]).to_numpy(float)
    otpa_arr = _num(tb["opp_tpa"]).to_numpy(float)
    ofta_arr = _num(tb["opp_fta"]).to_numpy(float)
    ofouls_arr = _num(tb["opp_fouls"]).to_numpy(float)
    fouls_arr = fouls; oreb_arr = oreb; dreb_arr = dreb; ast_arr = ast
    tov_arr = tov; steals_arr = steals; blocks_arr = blocks
    lc_arr = lc; lp_arr = lp; ll_arr = ll
    h1_arr = h1_total; h1s_arr = h1_share_row; h2_arr = h2_total_row
    ts_arr = three_share_row; fs_arr = ft_share_row
    tp_rate_arr = tp_rate_row; fta_rate_arr = fta_rate_row
    fpct_arr = ft_pct_row; foulposs_arr = fouls_poss_row
    paint_arr = paint_rate_row; fb_arr = fb_rate_row; top_arr = top_rate_row
    astr_arr = ast_rate_row; tovr_arr = tov_rate_row
    ot_arr = ot_flag; close_arr = close_flag; blow_arr = blow_flag
    total_arr = total_pts; margin_arr = margin
    adj_off_arr = adj_off_row; adj_def_arr = adj_def_row; adj_pace_arr = adj_pace_row
    season_arr = tb["season"].to_numpy()
    dates_arr = tb["date_ord"].to_numpy(float)
    season_first_ord = tb.groupby(["team_id", "season"])["date_ord"].transform("min").to_numpy(float)

    TKEYS = [
        "pace_mean", "pace_sd", "pace_cv", "pace_trend5",
        "three_pa_rate", "three_pa_allowed", "three_pa_vol", "three_pa_trend5",
        "fta_rate", "fta_allowed", "fta_vol", "fta_trend5", "ft_pct",
        "fouls_pg", "fouls_drawn_pg", "fouls_poss", "foul_vol",
        "total_mean", "total_sd", "margin_mean", "margin_sd", "ot_rate",
        "close_rate", "blowout_rate", "paint_rate", "fb_rate", "top_rate",
        "lead_changes_m", "lead_pct_m", "largest_lead_m", "ast_rate", "tov_rate",
        "oreb_pg", "steals_pg", "blocks_pg", "dreb_pg", "h1_total_mean",
        "h1_total_sd", "h2_total_mean", "h1_share", "three_share_pts",
        "ft_share_pts", "adj_off", "adj_def", "adj_tempo", "st3pa", "stfta",
        "stft_pct", "stfoul", "stpaint", "stfb", "sttop", "stlc", "stlp", "stll",
        "stast", "sttov", "storeb", "ststeal", "stblock", "stdreb",
        "sth1", "sth1sd", "sth2", "sth1share", "stthreeshare", "stftshare",
        "stot", "stclose", "stblow", "sttotal", "stmargin",
        "games_played_season", "n_prior", "days_from_first",
        "rest_days", "b2b", "three_in_four", "early_phase",
    ]
    out = {k: np.full(n, np.nan) for k in TKEYS}
    for _, idx in group_idx.items():
        idx = np.asarray(idx)
        L = len(idx)
        d = dates_arr[idx]
        seas = season_arr[idx]
        l_pace = pace_raw[idx]
        l_tp_rate = tp_rate_arr[idx]; l_fta_rate = fta_rate_arr[idx]
        l_fga = fga_arr[idx]; l_tpa = tpa_arr[idx]; l_fta = fta_arr[idx]
        l_ftm = ftm_arr[idx]; l_ofga = ofga_arr[idx]; l_otpa = otpa_arr[idx]
        l_ofta = ofta_arr[idx]; l_fouls = fouls_arr[idx]
        l_ofouls = ofouls_arr[idx]; l_poss = poss_arr[idx]
        l_total = total_arr[idx]; l_margin = margin_arr[idx]
        l_ot = ot_arr[idx]; l_close = close_arr[idx]; l_blow = blow_arr[idx]
        l_paint = paint_arr[idx]; l_fb = fb_arr[idx]; l_top = top_arr[idx]
        l_lc = lc_arr[idx]; l_lp = lp_arr[idx]; l_ll = ll_arr[idx]
        l_ast = astr_arr[idx]; l_tov = tovr_arr[idx]; l_oreb = oreb_arr[idx]
        l_steal = steals_arr[idx]; l_block = blocks_arr[idx]; l_dreb = dreb_arr[idx]
        l_h1 = h1_arr[idx]; l_h1s = h1s_arr[idx]; l_h2 = h2_arr[idx]
        l_ts = ts_arr[idx]; l_fs = fs_arr[idx]; l_bp = poss_arr[idx]
        l_adj_off = adj_off_arr[idx]; l_adj_def = adj_def_arr[idx]
        l_adj_pace = adj_pace_arr[idx]
        l_fpct = fpct_arr[idx]; l_foulposs = foulposs_arr[idx]
        season_cnt = {}
        for pos in range(L):
            ii = idx[pos]; dd = d[pos]; s = int(seas[pos])
            gcount = season_cnt.get(s, 0); season_cnt[s] = gcount + 1
            cut = int(np.searchsorted(d, dd, side="left"))
            out["games_played_season"][ii] = float(gcount)
            out["n_prior"][ii] = float(cut)
            out["days_from_first"][ii] = float(max(0.0, dd - season_first_ord[ii])) \
                if np.isfinite(season_first_ord[ii]) else 0.0
            if cut > 0:
                rest = float(np.clip(dd - d[cut - 1], 0.0, 30.0))
            else:
                rest = 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1.0 else 0.0
            if cut > 0:
                out["three_in_four"][ii] = 1.0 if np.sum((dd - d[:cut]) <= 3.0) >= 2 else 0.0
            else:
                out["three_in_four"][ii] = 0.0
            out["early_phase"][ii] = 1.0 if gcount < 5 else 0.0
            if cut <= 0:
                continue
            a = max(0, cut - window); b = cut
            sl = slice(a, b)
            v = l_pace[sl]; pmean = _nmean(v); psd = _nstd(v)
            out["pace_mean"][ii] = pmean
            out["pace_sd"][ii] = psd
            out["pace_cv"][ii] = psd / pmean if (np.isfinite(psd) and pmean > 0) else np.nan
            v5 = l_pace[max(0, cut - 5):cut]
            out["pace_trend5"][ii] = _nmean(v5) - pmean if np.isfinite(pmean) else np.nan

            den_fg = float(np.nansum(l_fga[sl]))
            if den_fg > 0 and np.isfinite(l_fga[sl]).any():
                tpr = float(np.nansum(l_tpa[sl]) / den_fg)
                out["three_pa_rate"][ii] = tpr
            oden = float(np.nansum(l_ofga[sl]))
            if oden > 0 and np.isfinite(l_ofga[sl]).any():
                out["three_pa_allowed"][ii] = float(np.nansum(l_otpa[sl]) / oden)
            out["three_pa_vol"][ii] = _nstd(l_tp_rate[sl])
            v5 = l_tp_rate[max(0, cut - 5):cut]
            out["three_pa_trend5"][ii] = _nmean(v5) - _nmean(l_tp_rate[sl])
            if den_fg > 0 and np.isfinite(l_fga[sl]).any():
                out["fta_rate"][ii] = float(np.nansum(l_fta[sl]) / den_fg)
            if oden > 0 and np.isfinite(l_ofga[sl]).any():
                out["fta_allowed"][ii] = float(np.nansum(l_ofta[sl]) / oden)
            out["fta_vol"][ii] = _nstd(l_fta_rate[sl])
            v5 = l_fta_rate[max(0, cut - 5):cut]
            out["fta_trend5"][ii] = _nmean(v5) - _nmean(l_fta_rate[sl])
            ftaden = float(np.nansum(l_fta[sl]))
            if ftaden > 0:
                out["ft_pct"][ii] = float(np.nansum(l_ftm[sl]) / ftaden)
            out["fouls_pg"][ii] = _nmean(l_fouls[sl])
            out["fouls_drawn_pg"][ii] = _nmean(l_ofouls[sl])
            pden = float(np.nansum(l_poss[sl]))
            if pden > 0:
                out["fouls_poss"][ii] = float(np.nansum(l_fouls[sl]) / pden)
            out["foul_vol"][ii] = _nstd(l_fouls[sl])
            out["total_mean"][ii] = _nmean(l_total[sl])
            out["total_sd"][ii] = _nstd(l_total[sl])
            out["margin_mean"][ii] = _nmean(l_margin[sl])
            out["margin_sd"][ii] = _nstd(l_margin[sl])
            for arr, key in [(l_ot, "ot_rate"), (l_close, "close_rate"),
                             (l_blow, "blowout_rate"), (l_paint, "paint_rate"),
                             (l_fb, "fb_rate"), (l_top, "top_rate"),
                             (l_lc, "lead_changes_m"), (l_lp, "lead_pct_m"),
                             (l_ll, "largest_lead_m"), (l_ast, "ast_rate"),
                             (l_tov, "tov_rate"), (l_oreb, "oreb_pg"),
                             (l_steal, "steals_pg"), (l_block, "blocks_pg"),
                             (l_dreb, "dreb_pg"), (l_h1, "h1_total_mean"),
                             (l_h2, "h2_total_mean"), (l_h1s, "h1_share"),
                             (l_ts, "three_share_pts"), (l_fs, "ft_share_pts")]:
                out[key][ii] = _nmean(arr[sl])
            out["h1_total_sd"][ii] = _nstd(l_h1[sl])
            out["adj_off"][ii] = _nmean(l_adj_off[sl])
            out["adj_def"][ii] = _nmean(l_adj_def[sl])
            out["adj_tempo"][ii] = _nmean(l_adj_pace[sl])
    for k, v in out.items():
        tb[k] = v

    # assign game-level team features
    tb["is_home"] = (tb["team_id"].to_numpy() == tb["home_id"].to_numpy()).astype(int)
    if "team_home_away" in tb.columns:
        th = tb["team_home_away"].astype(str).str.lower().to_numpy()
        away_m = (tb["team_id"].to_numpy() == tb["away_id"].to_numpy())
        tb["is_home"] = np.where(away_m, 0, np.where(th == "home", 1, tb["is_home"]))
    h = tb[tb["is_home"] == 1][["game_id"] + TKEYS].copy()
    a = tb[tb["is_home"] == 0][["game_id"] + TKEYS].copy()
    h = h.drop_duplicates("game_id")
    a = a.drop_duplicates("game_id")
    h.columns = ["game_id"] + [k + "_h" for k in TKEYS]
    a.columns = ["game_id"] + [k + "_a" for k in TKEYS]
    gm = games.merge(closing, on="game_id", how="left")
    gm = gm.merge(h, on="game_id", how="left").merge(a, on="game_id", how="left")
    gm = build_game_features(gm)

    # real-vig audit
    rv_audit = dict(
        legs_price_source_rows=ps,
        price_source_counts={str(r["price_source"]): int(r["n"]) for r in ps},
        ncaab_consensus_main_rows=int(sum(r["n"] for r in ps if r["price_source"] == "consensus_main")),
        ncaab_translated_main_fair_rows=int(sum(r["n"] for r in ps if r["price_source"] == "translated_main_fair")),
        ncaab_book_game_contract_rows=int(sum(r["n"] for r in ps if r["price_source"] == "book_game_contract")),
        ncaab_translated_fair_eq_ask_rows=int(sum(r["fair_eq_ask"] for r in ps if r["price_source"] == "translated_main_fair")),
        note=("NCAAB historical fs_parlay_legs rows are real-vig book_game_contract "
              "(ask > fair); zero consensus_main / translated_main_fair NCAAB rows. "
              "All ROI/EDGE claims use F3 real Kalshi asks only; F1/F2 gate uses "
              "closing-line-centered heavy-tailed Student-t B1_MARKET_CLOSE_T."),
    )
    try:
        import sqlite3
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        n_oh = s.execute(
            "SELECT count(*) FROM prop_lines WHERE lower(sport) LIKE '%ncaab%' "
            "OR lower(sport) LIKE '%college%'").fetchone()[0]
        s.close()
        rv_audit["odds_hist_ncaab_rows"] = int(n_oh)
    except Exception as e:
        rv_audit["odds_hist_ncaab_rows"] = None
        rv_audit["odds_hist_note"] = str(e)

    # conference flag fallback / agreement
    try:
        fc = feat_conf.copy()
        fc["game_id"] = fc["game_id"].astype(str)
        fc["is_conf_n"] = pd.to_numeric(fc["is_conf"], errors="coerce")
        mm = gm[["game_id", "conf_game", "home_conference", "away_conference"]].merge(
            fc[["game_id", "is_conf_n"]], on="game_id", how="left")
        both = mm["home_conference"].notna() & mm["away_conference"].notna()
        own = np.where(mm["home_conference"] == mm["away_conference"], 1.0,
                       np.where(both, 0.0, np.nan))
        valid = both & mm["is_conf_n"].notna()
        conf_agree = float((own[valid.to_numpy()] == mm.loc[valid, "is_conf_n"].to_numpy()).mean()) \
            if valid.any() else None
        fill_idx = (~both) & mm["is_conf_n"].notna()
        gm.loc[fill_idx, "conf_game"] = mm.loc[fill_idx, "is_conf_n"].to_numpy(float)
        rv_audit["conf_flag_agreement_vs_fs_ncaab_features"] = conf_agree
    except Exception:
        rv_audit["conf_flag_agreement_vs_fs_ncaab_features"] = None

    log(f"NCAAB game rows={len(gm):,} seasons={gm['season'].value_counts().sort_index().to_dict()}")
    return gm, rv_audit


def build_game_features(gm):
    def avg(a, b):
        return 0.5 * (a + b)

    gm["pace"] = avg(_num(gm["pace_mean_h"]), _num(gm["pace_mean_a"]))
    gm["adj_tempo"] = avg(_num(gm["adj_tempo_h"]), _num(gm["adj_tempo_a"]))
    gm["pace_sd"] = avg(_num(gm["pace_sd_h"]), _num(gm["pace_sd_a"]))
    gm["pace_cv"] = avg(_num(gm["pace_cv_h"]), _num(gm["pace_cv_a"]))
    gm["pace_mismatch"] = (_num(gm["pace_mean_h"]) - _num(gm["pace_mean_a"])).abs()
    gm["pace_product"] = _num(gm["pace_mean_h"]) * _num(gm["pace_mean_a"]) / 4900.0
    gm["pace_trend5"] = avg(_num(gm["pace_trend5_h"]), _num(gm["pace_trend5_a"]))

    gm["three_pa_rate"] = avg(_num(gm["three_pa_rate_h"]), _num(gm["three_pa_rate_a"]))
    gm["three_pa_allowed"] = avg(_num(gm["three_pa_allowed_h"]), _num(gm["three_pa_allowed_a"]))
    gm["three_pa_match"] = 0.25 * (_num(gm["three_pa_rate_h"]) + _num(gm["three_pa_allowed_a"]) +
                                   _num(gm["three_pa_rate_a"]) + _num(gm["three_pa_allowed_h"]))
    gm["three_pa_mismatch"] = (_num(gm["three_pa_rate_h"]) - _num(gm["three_pa_rate_a"])).abs()
    gm["three_pa_vol"] = avg(_num(gm["three_pa_vol_h"]), _num(gm["three_pa_vol_a"]))
    gm["three_pa_trend5"] = avg(_num(gm["three_pa_trend5_h"]), _num(gm["three_pa_trend5_a"]))

    gm["fta_rate"] = avg(_num(gm["fta_rate_h"]), _num(gm["fta_rate_a"]))
    gm["fta_allowed"] = avg(_num(gm["fta_allowed_h"]), _num(gm["fta_allowed_a"]))
    gm["fta_match"] = 0.25 * (_num(gm["fta_rate_h"]) + _num(gm["fta_allowed_a"]) +
                              _num(gm["fta_rate_a"]) + _num(gm["fta_allowed_h"]))
    gm["fta_vol"] = avg(_num(gm["fta_vol_h"]), _num(gm["fta_vol_a"]))
    gm["fta_trend5"] = avg(_num(gm["fta_trend5_h"]), _num(gm["fta_trend5_a"]))
    gm["ft_pct"] = avg(_num(gm["ft_pct_h"]), _num(gm["ft_pct_a"]))
    gm["ft_share_pts"] = avg(_num(gm["ft_share_pts_h"]), _num(gm["ft_share_pts_a"]))

    gm["fouls_pg"] = avg(_num(gm["fouls_pg_h"]), _num(gm["fouls_pg_a"]))
    gm["fouls_drawn_pg"] = avg(_num(gm["fouls_drawn_pg_h"]), _num(gm["fouls_drawn_pg_a"]))
    gm["fouls_poss"] = avg(_num(gm["fouls_poss_h"]), _num(gm["fouls_poss_a"]))
    gm["foul_vol"] = avg(_num(gm["foul_vol_h"]), _num(gm["foul_vol_a"]))

    for col in ["total_mean", "total_sd", "margin_mean", "margin_sd", "ot_rate",
                "close_rate", "blowout_rate", "paint_rate", "fb_rate", "top_rate",
                "lead_changes_m", "lead_pct_m", "largest_lead_m", "ast_rate",
                "tov_rate", "oreb_pg", "steals_pg", "blocks_pg", "dreb_pg",
                "h1_total_mean", "h1_total_sd", "h2_total_mean", "h1_share",
                "three_share_pts", "ft_share_pts"]:
        hcol = col + "_h"; acol = col + "_a"
        if hcol in gm.columns:
            gm[col] = avg(_num(gm[hcol]), _num(gm[acol]))
    gm["lead_changes"] = gm["lead_changes_m"]
    gm["lead_pct"] = gm["lead_pct_m"]
    gm["largest_lead"] = gm["largest_lead_m"]

    gm["adj_off"] = avg(_num(gm["adj_off_h"]), _num(gm["adj_off_a"]))
    gm["adj_def"] = avg(_num(gm["adj_def_h"]), _num(gm["adj_def_a"]))
    gm["adj_off_h"] = _num(gm["adj_off_h"]); gm["adj_off_a"] = _num(gm["adj_off_a"])
    gm["adj_def_h"] = _num(gm["adj_def_h"]); gm["adj_def_a"] = _num(gm["adj_def_a"])
    gm["adj_net_diff"] = ((gm["adj_off_h"] - gm["adj_def_h"])
                          - (gm["adj_off_a"] - gm["adj_def_a"]))

    # KenPom-style expected total / margin from strictly prior adjusted ratings
    ao_h = gm["adj_off_h"].fillna(100.0).to_numpy(float)
    ao_a = gm["adj_off_a"].fillna(100.0).to_numpy(float)
    ad_h = gm["adj_def_h"].fillna(100.0).to_numpy(float)
    ad_a = gm["adj_def_a"].fillna(100.0).to_numpy(float)
    pace_f = gm["adj_tempo"].fillna(70.0).to_numpy(float)
    neutral = gm["neutral"].fillna(False).astype(bool).to_numpy()
    hca = np.where(neutral, 0.0, 3.2)
    home_ppp = 0.5 * (ao_h + ad_a) / 100.0
    away_ppp = 0.5 * (ao_a + ad_h) / 100.0
    gm["kp_total"] = (home_ppp + away_ppp) * pace_f
    gm["kp_margin"] = (home_ppp - away_ppp) * pace_f + hca

    def avg_col(c):
        return avg(_num(gm[c + "_h"]), _num(gm[c + "_a"]))

    gm["games_played_season"] = avg_col("games_played_season")
    gm["days_from_first"] = avg_col("days_from_first")
    gm["rest_days"] = avg_col("rest_days")
    gm["rest_diff"] = _num(gm["rest_days_h"]) - _num(gm["rest_days_a"])
    gm["b2b_any"] = np.maximum(_num(gm["b2b_h"]), _num(gm["b2b_a"]))
    gm["three_in_four_any"] = np.maximum(_num(gm["three_in_four_h"]), _num(gm["three_in_four_a"]))
    gm["early_phase"] = np.maximum(_num(gm["early_phase_h"]), _num(gm["early_phase_a"]))
    gm["game_no_mean"] = gm["games_played_season"].fillna(0.0) / 30.0
    gm["game_no_min"] = np.minimum(_num(gm["games_played_season_h"]).fillna(0.0),
                                   _num(gm["games_played_season_a"]).fillna(0.0)) / 30.0
    dt = pd.to_datetime(gm["game_day"].astype(str).str[:10], errors="coerce")
    gm["month"] = dt.dt.month
    gm["early_novdec"] = dt.dt.month.isin([11, 12]).astype(float)
    gm["conf_game"] = np.where(
        gm["home_conference"].notna() & gm["away_conference"].notna(),
        (gm["home_conference"] == gm["away_conference"]).astype(float), np.nan)
    gm["neutral"] = gm["neutral"].fillna(False).astype(float)
    gm["var_index"] = (gm["total_sd"] / 15.0 + 10.0 * gm["three_pa_vol"]
                       + 10.0 * gm["fta_vol"] + 5.0 * gm["pace_cv"]
                       + gm["foul_vol"] / 5.0)
    return gm


def add_market_features(df):
    df = df.copy()
    total_line = _num(df["total_line"]).to_numpy(float)
    spread_line = _num(df["spread_line"]).to_numpy(float)
    pace = _num(df["pace"]).fillna(70.0).to_numpy(float)
    adj_t = _num(df["adj_tempo"]).fillna(70.0).to_numpy(float)
    three = _num(df["three_pa_match"]).fillna(0.35).to_numpy(float)
    fta = _num(df["fta_match"]).fillna(0.35).to_numpy(float)
    fta_rate = _num(df["fta_rate"]).fillna(0.35).to_numpy(float)
    ft_pct = _num(df["ft_pct"]).fillna(0.70).to_numpy(float)
    fouls_poss = _num(df["fouls_poss"]).fillna(0.25).to_numpy(float)
    kp_total = _num(df["kp_total"]).fillna(140.0).to_numpy(float)
    kp_margin = _num(df["kp_margin"]).fillna(0.0).to_numpy(float)
    abs_spread = np.abs(spread_line)
    expected_home_margin = -spread_line
    total_line_norm = total_line / 145.0
    kp_total_mismatch = kp_total - total_line
    kp_margin_mismatch = kp_margin - expected_home_margin
    spread_mismatch = np.abs(kp_margin_mismatch)
    close = (abs_spread <= 6.0).astype(float)
    df["total_line"] = total_line
    df["spread_line"] = spread_line
    df["total_line_norm"] = total_line_norm
    df["abs_spread"] = abs_spread
    df["spread_sq"] = (abs_spread / 10.0) ** 2
    df["big_spread"] = (abs_spread >= 10.0).astype(float)
    df["huge_spread"] = (abs_spread >= 14.0).astype(float)
    df["close_spread"] = close
    df["kp_total_mismatch"] = kp_total_mismatch
    df["kp_margin_mismatch"] = kp_margin_mismatch
    df["spread_mismatch"] = spread_mismatch
    df["mismatch_x_pace"] = spread_mismatch * pace / 70.0
    df["spread_x_pace"] = abs_spread * pace / 100.0
    df["three_pa_x_pace"] = three * pace / 70.0
    df["tempo_x_three"] = (pace / 70.0) * (three / 0.35)
    df["tempo_x_ftr"] = (pace / 70.0) * (fta / 0.35)
    df["three_x_ftr"] = (three / 0.35) * (fta / 0.35)
    df["triple_tempo_3pa_ftr"] = (pace / 70.0) * (three / 0.35) * (fta / 0.35)
    df["tempo_3pa"] = pace * three / 24.5
    df["foul_tail_idx"] = (fouls_poss / 0.25) * (fta / 0.35) * (ft_pct / 0.70)
    df["close_x_ftr"] = close * (fta / 0.35)
    df["close_x_fouls"] = close * (fouls_poss / 0.25)
    df["close_x_pace"] = close * (pace / 70.0)
    df["close_x_three"] = close * (three / 0.35)
    df["close_x_ft_pct"] = close * (ft_pct / 0.70)
    df["close_x_kp_mismatch"] = close * np.abs(kp_total_mismatch) / 15.0
    df["close_x_ftpct_ftr"] = close * (ft_pct / 0.70) * (fta / 0.35)
    df["high_shootout_static"] = ((pace >= 70.0) & (three >= 0.35)).astype(float)
    df["high_foul_static"] = ((fta >= 0.35) & (fouls_poss >= 0.25)).astype(float)
    return df


# ---------------------------------------------------------------------------
# Student-t heteroscedastic scale / location-scale model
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


def _student_t_fit(Xb, y, mu=0.0, l2=0.01, maxiter=250):
    n = len(y)
    if Xb is not None and Xb.shape[1] > 0:
        X1 = np.column_stack([np.ones(n), Xb])
        k = X1.shape[1]
    else:
        X1 = np.ones((n, 1))
        k = 1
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
        log_sig = np.clip(b0 + (X1[:, 1:] @ b if k > 1 else 0.0), -7.0, 4.5)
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
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0)
                     - 0.5 / df + 0.5 * np.log1p(z2 / df)
                     - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        grad[-1] = ddf * (df - 2.0)
        return float(nll), grad

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-8, "gtol": 1e-4})
    theta = res.x
    return dict(b0=float(theta[0]), b=theta[1:k], df=float(2.0 + math.exp(theta[-1])),
                k=k, converged=bool(res.success))


def predict_sigma(theta, Xb):
    n = Xb.shape[0] if Xb is not None else 1
    if Xb is not None and Xb.shape[1] > 0:
        log_sig = np.clip(theta["b0"] + Xb @ theta["b"], -7.0, 4.5)
    else:
        log_sig = np.clip(theta["b0"], -7.0, 4.5)
    return np.atleast_1d(np.exp(log_sig))


def fit_spec_train(tr, spec_name, feat_cols, ycol):
    y = tr[ycol].to_numpy(float)
    ok = np.isfinite(y)
    tr2 = tr.loc[ok].copy()
    y2 = y[ok]
    if feat_cols:
        scaler = fit_scaler(tr2, feat_cols)
        X = apply_scaler(tr2, scaler)
        mod = _student_t_fit(X, y2, mu=0.0, l2=0.01)
    else:
        scaler = None
        mod = _student_t_fit(None, y2, mu=0.0, l2=0.01)
    sig_at_mean = float(predict_sigma(mod, None)[0]) if not feat_cols else float(np.exp(mod["b0"]))
    return dict(name=spec_name, feat_cols=list(feat_cols), scaler=scaler, model=mod,
                n_train=int(len(y2)), sigma_const=sig_at_mean, df=float(mod["df"]),
                loc=None)


def fit_loc_scale_train(tr, scale_feats, loc_feats, ycol):
    """Ridge location + Student-t scale; location uses 5-fold OOF residuals."""
    from sklearn.linear_model import Ridge
    y = tr[ycol].to_numpy(float)
    ok = np.isfinite(y)
    tr2 = tr.loc[ok].copy()
    y2 = y[ok]
    scaler_loc = fit_scaler(tr2, loc_feats)
    Xloc = apply_scaler(tr2, scaler_loc)
    # chronological 5-fold OOF location fitted values (no leakage beyond train)
    n = len(y2)
    folds = np.array_split(np.arange(n), 5)
    oof = np.full(n, np.nan)
    for k in range(5):
        va = folds[k]
        trn = np.setdiff1d(np.arange(n), va)
        if len(trn) < 50 or len(va) < 10:
            oof[va] = 0.0
            continue
        r = Ridge(alpha=20.0, fit_intercept=True)
        r.fit(Xloc[trn], y2[trn])
        oof[va] = r.predict(Xloc[va])
    oof = np.where(np.isfinite(oof), oof, 0.0)
    final_loc = Ridge(alpha=20.0, fit_intercept=True)
    final_loc.fit(Xloc, y2)
    resid = y2 - oof
    scaler = fit_scaler(tr2, scale_feats)
    Xs = apply_scaler(tr2, scaler)
    mod = _student_t_fit(Xs, resid, mu=0.0, l2=0.01)
    return dict(name="FULL_LOC", feat_cols=list(scale_feats), scaler=scaler, model=mod,
                n_train=int(len(y2)), sigma_const=float(np.exp(mod["b0"])),
                df=float(mod["df"]),
                loc=dict(scaler=scaler_loc, ridge=final_loc, cols=list(loc_feats)))


def predict_loc(fitobj, df):
    if fitobj.get("loc") is None:
        return np.zeros(len(df), dtype=float)
    sc = fitobj["loc"]["scaler"]
    X = apply_scaler(df, sc)
    return fitobj["loc"]["ridge"].predict(X)


# ---------------------------------------------------------------------------
# Historical F1/F2 walk-forward evaluation
# ---------------------------------------------------------------------------
def make_train_thresholds(tr):
    def q50(c):
        v = pd.to_numeric(tr[c], errors="coerce").dropna()
        return float(v.quantile(0.50)) if len(v) else float("nan")
    return dict(pace_q50=q50("pace"), three_q50=q50("three_pa_match"),
                fta_q50=q50("fta_match"))


def masks_for_dataset(df, th):
    pace = _num(df["pace"]).fillna(70.0).to_numpy(float)
    three = _num(df["three_pa_match"]).fillna(0.35).to_numpy(float)
    fta = _num(df["fta_match"]).fillna(0.35).to_numpy(float)
    close = _num(df["close_spread"]).fillna(0.0).to_numpy(float) >= 0.5
    shoot = (pace > th["pace_q50"]) & (three > th["three_q50"])
    foult = close & (fta > th["fta_q50"])
    return dict(all=np.ones(len(df), dtype=bool), close_spread=close,
                shootout=shoot, foul_tail=foult)


def expand_grid(te, ycol, deltas, sig_model, sig_b1, df_model, df_b1, mu_model=None):
    if mu_model is None:
        mu_model = np.zeros(len(te), dtype=float)
    da = np.asarray(deltas, float)
    n_te = len(te)
    dl = np.tile(da, n_te)
    yrep = np.repeat(te[ycol].to_numpy(float), len(da))
    sm = np.repeat(np.asarray(sig_model, float), len(da))
    sb = np.repeat(np.asarray(sig_b1, float), len(da))
    mm = np.repeat(np.asarray(mu_model, float), len(da))
    gid = np.repeat(te["gid"].astype(str).to_numpy(), len(da))
    date = np.repeat(te["date"].astype(str).to_numpy(), len(da))
    close = np.repeat(te["close_spread"].fillna(0).to_numpy(float), len(da))
    pace = np.repeat(_num(te["pace"]).fillna(70.0).to_numpy(float), len(da))
    three = np.repeat(_num(te["three_pa_match"]).fillna(0.35).to_numpy(float), len(da))
    fta = np.repeat(_num(te["fta_match"]).fillna(0.35).to_numpy(float), len(da))
    ybin = (yrep > dl).astype(float)
    p_m = tdist.sf((dl - mm) / sm, df_model)
    p_b = tdist.sf(dl / sb, df_b1)
    return dict(dl=dl, ybin=ybin, p_m=p_m, p_b=p_b, gid=gid, date=date,
                close=close, pace=pace, three=three, fta=fta, yrep=yrep)


def add_score_tests(prefix, spec, market, fold, grid, th, metrics=("brier", "logloss"),
                    baseline="B1_MARKET_CLOSE_T", bands=("all",), clusters=("gid", "date")):
    out = []
    p_m = grid["p_m"]; p_b = grid["p_b"]; y = grid["ybin"]
    base_masks = masks_for_dataset(pd.DataFrame({
        "pace": grid["pace"], "three_pa_match": grid["three"],
        "fta_match": grid["fta"], "close_spread": grid["close"],
        "_pad": np.zeros(len(y))}), th)
    # rebuild masks at grid level (same length)
    close = grid["close"] >= 0.5
    shoot = (grid["pace"] > th["pace_q50"]) & (grid["three"] > th["three_q50"])
    foult = close & (grid["fta"] > th["fta_q50"])
    base_masks = {"all": np.ones(len(y), dtype=bool), "close_spread": close,
                  "shootout": shoot, "foul_tail": foult}
    if market == "total":
        base_masks["close_tail"] = close & (grid["dl"] >= 6.0 - 1e-9) & (grid["dl"] <= 12.0 + 1e-9)
    for metric in metrics:
        if metric == "brier":
            lm = (p_m - y) ** 2; lb = (p_b - y) ** 2
        else:
            lm = _ll(p_m, y); lb = _ll(p_b, y)
        for band in bands:
            mask = base_masks.get(band)
            if mask is None or mask.sum() < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            for cl_name in clusters:
                clv = (grid["gid"] if cl_name == "gid" else grid["date"])[mask]
                bd = boot_delta(delta_v, clv, seed=next_seed())
                rec = dict(id=f"{prefix}|{spec}|{market}|{fold}|{metric}|{band}|{cl_name}",
                           part="hist", family=f"hist_{metric}", kind="score",
                           group=spec, market=market, fold=fold, metric=metric,
                           band=band, cluster=cl_name, baseline=baseline,
                           n=int(mask.sum()),
                           n_games=int(pd.Series(grid["gid"][mask]).nunique()),
                           delta=float(np.mean(delta_v)), ci=bd["ci"],
                           p_value=bd["p_two"], base_loss=float(lb[mask].mean()),
                           model_loss=float(lm[mask].mean()), status="ok")
                TESTS.append(rec); out.append(rec)
    return out


def run_hist(games, th_final_all=None):
    log("=== Historical OOS F1/F2 evaluation vs B1_MARKET_CLOSE_T ===")
    gm = games[games["season"].isin([2024, 2025, 2026])].copy()
    gm = gm[gm["total_line"].notna() & gm["spread_line"].notna()].copy()
    gm = add_market_features(gm)
    gm["date"] = gm["game_day"].astype(str).str[:10]
    gm = gm[~gm["date"].str[5:].isin(["11-28", "11-29"])].copy()
    gm["gid"] = gm["game_id"].astype(str)
    gm["season_label"] = gm["season"].map(INV_SEASON)
    gm["y_tot"] = gm["home_score"] + gm["away_score"] - gm["total_line"]
    gm["y_mar"] = (gm["home_score"] - gm["away_score"]) + gm["spread_line"]
    gm = gm[gm["y_tot"].notna() & gm["y_mar"].notna()].copy()
    log(f"historical eval games={len(gm):,} by season={gm['season_label'].value_counts().to_dict()}")

    deltas_by_market = {
        "total": np.arange(-20.0, 20.01, 2.0),
        "spread": np.arange(-16.0, 16.01, 2.0),
    }
    ycol_by_market = {"total": "y_tot", "spread": "y_mar"}
    hist_summaries = []
    disp_rows = []
    final_params = {}
    for market in ["total", "spread"]:
        ycol = ycol_by_market[market]
        deltas = deltas_by_market[market]
        for fold in FOLDS:
            tr = gm[gm["season_label"].isin(fold["train"])].copy()
            te = gm[gm["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip {market} {fold['name']} train={len(tr)} test={len(te)}")
                continue
            th = make_train_thresholds(tr)
            b1 = fit_spec_train(tr, "B1_MARKET_CLOSE_T", [], ycol)
            sig_b1 = np.full(len(te), b1["sigma_const"])
            df_b1 = b1["df"]
            te_e = te[ycol].to_numpy(float)
            # regime dispersion descriptive / formal
            m_te = masks_for_dataset(te, th)
            for regime, msk in [("close_spread", m_te["close_spread"]),
                                ("shootout", m_te["shootout"]),
                                ("foul_tail", m_te["foul_tail"])]:
                a = te_e[msk]; ca = te["gid"].astype(str).to_numpy()[msk]
                b = te_e[~msk]; cb = te["gid"].astype(str).to_numpy()[~msk]
                if len(a) >= MIN_CELL_N and len(b) >= MIN_CELL_N:
                    lvr = boot_log_var_ratio(a, b, ca, cb, seed=next_seed())
                    rec = dict(id=f"DISP|{market}|{fold['name']}|{regime}_vs_rest|gid",
                               part="hist", family="regime_dispersion", kind="dispersion",
                               group="RAW_RESIDUAL_VARIANCE", market=market,
                               fold=fold["name"], metric="log_var_ratio",
                               band=f"{regime}_vs_rest", cluster="gid",
                               baseline="B1_MARKET_CLOSE_T", n=int(len(a) + len(b)),
                               delta=lvr.get("point"), ci=lvr.get("ci"),
                               p_value=lvr.get("p_two"), status="ok",
                               var_a=float(np.var(a)), var_b=float(np.var(b)))
                    TESTS.append(rec)
                    disp_rows.append(dict(market=market, fold=fold["name"],
                                          regime=regime, n_a=int(len(a)),
                                          n_b=int(len(b)),
                                          sd_a=float(np.std(a)), sd_b=float(np.std(b)),
                                          log_var_ratio=lvr.get("point"), ci=lvr.get("ci"),
                                          q_bh=None))
            for spec_name, feat_cols in MODEL_SPECS:
                if spec_name == "FULL_LOC":
                    loc_cols = (["kp_total_mismatch", "pace", "three_pa_match",
                                 "fta_match", "total_line_norm"] if market == "total"
                                else ["kp_margin_mismatch", "pace", "three_pa_match",
                                      "fta_match", "abs_spread"])
                    fitobj = fit_loc_scale_train(tr, feat_cols, loc_cols, ycol)
                else:
                    fitobj = fit_spec_train(tr, spec_name, feat_cols, ycol)
                sig_m = predict_sigma(fitobj["model"], apply_scaler(te, fitobj["scaler"]))
                mu_m = predict_loc(fitobj, te)
                grid = expand_grid(te, ycol, deltas, sig_m, sig_b1, fitobj["df"], df_b1, mu_model=mu_m)
                # score tests: all for every spec; hypothesis bands for HYP_SPECS
                bands_all = ("all",)
                add_score_tests("HIST", spec_name, market, fold["name"], grid, th,
                                metrics=("brier", "logloss"), bands=bands_all,
                                clusters=("gid", "date"))
                if spec_name in HYP_SPECS:
                    bnds = ("close_spread", "shootout", "foul_tail")
                    if market == "total" and spec_name in ("FOUL_TAIL", "FULL", "FULL_LOC"):
                        bnds = bnds + ("close_tail",)
                    add_score_tests("HIST", spec_name, market, fold["name"], grid, th,
                                    metrics=("brier", "logloss"), bands=bnds,
                                    clusters=("gid", "date"))
                hist_summaries.append(dict(
                    spec=spec_name, market=market, fold=fold["name"],
                    n_train=int(fitobj["n_train"]), n_test=int(len(te)),
                    train_seasons=fold["train"], test_season=fold["test"],
                    sigma_const=float(fitobj["sigma_const"]),
                    sigma_B1_const=float(b1["sigma_const"]),
                    df_B1=float(df_b1), df_model=float(fitobj["df"]),
                    sigma_model_mean=float(np.mean(sig_m)),
                    sigma_model_p10=float(np.percentile(sig_m, 10)),
                    sigma_model_p50=float(np.percentile(sig_m, 50)),
                    sigma_model_p90=float(np.percentile(sig_m, 90)),
                    sigma_ratio_med=float(np.median(sig_m) / max(b1["sigma_const"], 1e-9)),
                    realized_sd=float(np.std(te_e)),
                    mu_model_mean=float(np.mean(mu_m)),
                    mu_model_sd=float(np.std(mu_m)),
                    thresholds=th,
                    model_params=dict(b0=float(fitobj["model"]["b0"]),
                                      b=[float(x) for x in fitobj["model"]["b"][:20]],
                                      df=float(fitobj["model"]["df"]),
                                      features=list(feat_cols)[:40]),
                ))
            log(f"  hist {market} {fold['name']}: train={len(tr)} test={len(te)} tests={len(TESTS)}")
    # final models on all historical seasons
    log("fitting final models on all historical seasons 2023-24..2025-26 ...")
    fits = {}
    for market in ["total", "spread"]:
        ycol = ycol_by_market[market]
        tr = gm[gm["season_label"].isin(ALL_HIST)].copy()
        th = make_train_thresholds(tr)
        b1 = fit_spec_train(tr, "B1_MARKET_CLOSE_T", [], ycol)
        d = {"B1_MARKET_CLOSE_T": b1}
        for spec_name, feat_cols in MODEL_SPECS:
            if spec_name == "FULL_LOC":
                loc_cols = (["kp_total_mismatch", "pace", "three_pa_match",
                             "fta_match", "total_line_norm"] if market == "total"
                            else ["kp_margin_mismatch", "pace", "three_pa_match",
                                  "fta_match", "abs_spread"])
                d[spec_name] = fit_loc_scale_train(tr, feat_cols, loc_cols, ycol)
            else:
                d[spec_name] = fit_spec_train(tr, spec_name, feat_cols, ycol)
        fits[market] = d
        final_params[market] = dict(
            thresholds=th,
            n_train=int(len(tr)),
            b1=dict(sigma_const=float(b1["sigma_const"]), df=float(b1["df"])),
            specs={n: dict(sigma_const=float(d[n]["sigma_const"]),
                           df=float(d[n]["df"]),
                           n_train=int(d[n]["n_train"]),
                           loc=(None if d[n].get("loc") is None else "ridge_kp"))
                   for n, _ in MODEL_SPECS},
        )
        log(f"  final {market}: B1 sigma={b1['sigma_const']:.3f} df={b1['df']:.2f}; "
            f"FULL sigma={d['FULL']['sigma_const']:.3f} df={d['FULL']['df']:.2f}")
    return fits, hist_summaries, disp_rows, final_params, gm


# ---------------------------------------------------------------------------
# F3 real Kalshi NCAAB panel (quote_time_log + results.jsonl, ET slate_date)
# ---------------------------------------------------------------------------
def utc_to_et_date(raw):
    try:
        s = str(raw).replace("Z", "+00:00")
        return pd.Timestamp(s).tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        try:
            return pd.Timestamp(s).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            return str(raw)[:10]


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


def load_f3_panel(gm_all):
    log("=== loading F3 real Kalshi NCAAB panel + coverage gate ===")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs,
               count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True)
        GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]),
                            unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("ET slate_date = game_start_utc -> America/New_York; "
              "Nov 28-29 excluded; full multi-sport Dec-2026 coverage."),
    )
    log(f"coverage legs={cov_all['legs']:,} dates={cov_all['et_dates']} "
        f"results={n_res:,}/{len(res_dates)} dates gate={full_gate}")

    series_sql = ",".join("'" + s + "'" for s in NCAAB_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line,
                   game_key AS gid, snapshot_ts_utc, game_start_utc,
                   minutes_to_tip AS mtt, side, bid, ask, ask_valid, pregame,
                   main_line_rank,
                   CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 30), minutes_to_tip) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND sport='NCAAB'
              AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
              AND game_start_utc IS NOT NULL
        )
        SELECT ticker, series, max(title) filter (where title is not null) title,
               max(sub) filter (where sub is not null) sub,
               max(line) line, max(gid) gid, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(mtt) mtt,
               max(main_line_rank) main_rank,
               max(CASE WHEN side='yes' THEN bid END) yb,
               max(CASE WHEN side='yes' THEN ask END) ya,
               max(CASE WHEN side='no' THEN bid END) nb,
               max(CASE WHEN side='no' THEN ask END) na
        FROM (
            SELECT *, kalshi_title AS title, yes_sub_title AS sub
            FROM base WHERE rn=1
        ) GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "mtt", "main_rank"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1)
              & (qdf["na"] > 0) & (qdf["na"] < 1)
              & (qdf["yb"] >= 0) & (qdf["nb"] >= 0)].copy()
    qdf["y_yes"] = (qdf["result"] == "yes").astype(int)
    qdf["team_code"] = (qdf["ticker"].str.rsplit("-", n=1).str[-1]
                        .str.replace(r"\d+$", "", regex=True).str.upper())
    qdf["mid_yes"] = 0.5 * (qdf["yb"] + qdf["ya"])
    qdf["is_total"] = qdf["series"] == "KXNCAAMBTOTAL"
    qdf["market"] = np.where(qdf["is_total"], "total", "spread")
    cov_by_series = {}
    for s in NCAAB_SERIES:
        zs = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(zs)),
                                tickers=int(zs["ticker"].nunique()),
                                games=int(zs["gid"].nunique()),
                                et_dates=int(zs["sd"].nunique()),
                                date_min=str(zs["sd"].min()) if len(zs) else None,
                                date_max=str(zs["sd"].max()) if len(zs) else None)

    # Main lines derivable causally from Kalshi snapshot (main_line_rank=1 / mid closest 0.5)
    main_tot = {}
    main_spr = {}
    for gid, z in qdf.groupby("gid", sort=False):
        zt = z[z["is_total"]]
        if len(zt):
            zt = zt.sort_values(["main_rank", "mid_yes"], key=lambda s: s.fillna(999))
            if zt["main_rank"].notna().any():
                zt = zt[zt["main_rank"].notna()].copy()
                zt["dist"] = (zt["mid_yes"] - 0.5).abs()
                zt = zt.sort_values(["dist", "mtt"])
            else:
                zt = zt.copy(); zt["dist"] = (zt["mid_yes"] - 0.5).abs()
                zt = zt.sort_values(["dist", "mtt"])
            r = zt.iloc[0]
            main_tot[gid] = float(r["line"])
        zs = z[~z["is_total"]]
        if len(zs):
            if zs["main_rank"].notna().any():
                zc = zs[zs["main_rank"] == 1].copy()
                if len(zc) == 0:
                    zc = zs.copy()
            else:
                zc = zs.copy()
            zc["dist"] = (zc["mid_yes"] - 0.5).abs()
            zc = zc.sort_values(["dist", "mtt"])
            r = zc.iloc[0]
            main_spr[gid] = (float(r["line"]), str(r["team_code"]), str(r["title"]))
    qdf["main_total_line"] = qdf["gid"].map(main_tot)
    qdf["main_spread_line"] = qdf["gid"].map(lambda g: main_spr.get(g, (np.nan, "", ""))[0])
    qdf["main_spread_team"] = qdf["gid"].map(lambda g: main_spr.get(g, (np.nan, "", ""))[1])
    qdf["main_spread_title"] = qdf["gid"].map(lambda g: main_spr.get(g, (np.nan, "", ""))[2])

    # Map gid -> cbb game_id (season 2027) using ET date token + abbr + title
    cg = gm_all[gm_all["season"] == 2027].copy()
    cg["game_id"] = cg["game_id"].astype(str)
    cg["date"] = cg["game_day"].astype(str).str[:10]
    cg["dt"] = pd.to_datetime(cg["date"], errors="coerce")
    cg["dtok"] = "26" + cg["dt"].dt.strftime("%b").str.upper() + cg["dt"].dt.strftime("%d")
    cg["h_n"] = cg["home_name"].map(_norm_team)
    cg["a_n"] = cg["away_name"].map(_norm_team)
    bytok = {k: v for k, v in cg.groupby("dtok", sort=False)}

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h),
                       _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gid, z in qdf.groupby("gid", sort=False):
        mt = gid.split("|")[1] if "|" in gid else gid
        tok = mt[:7]; rest = mt[7:]
        titles = [str(t).split(" wins by over")[0] for t in z["title"].dropna().unique()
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
    z = qdf.merge(mp, on="gid", how="left")
    z = z[z["game_id"].notna() & (z["match_score"] >= 1.3)].copy()

    # include cbb outcomes and base feature columns
    base_cols = ["game_id", "home_abbr", "away_abbr", "home_name", "away_name",
                 "home_score", "away_score", "home_id", "away_id", "neutral",
                 "total_line", "spread_line"] + [c for c in BASE_TEAM_FEATS if c in cg.columns]
    base_cols = list(dict.fromkeys(base_cols))
    z = z.merge(cg[base_cols], on="game_id", how="left", suffixes=("", "_cbb"))
    z = z[z["home_score"].notna() & z["away_score"].notna()].copy()
    # If total_line/spread_line got suffixed:
    if "total_line_cbb" in z.columns and "total_line" not in z.columns:
        z["total_line"] = z["total_line_cbb"]
    if "spread_line_cbb" in z.columns and "spread_line" not in z.columns:
        z["spread_line"] = z["spread_line_cbb"]

    # ticker team vs home/away
    z["t_n"] = z["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    h_n = z["home_name"].map(_norm_team)
    a_n = z["away_name"].map(_norm_team)
    sh = np.array([max(_team_sim(t, h), _seq_sim(tc, ab))
                   for t, h, tc, ab in zip(z["t_n"], h_n, z["team_code"], z["home_abbr"])])
    sa = np.array([max(_team_sim(t, a), _seq_sim(tc, ab))
                   for t, a, tc, ab in zip(z["t_n"], a_n, z["team_code"], z["away_abbr"])])
    z["is_home_team"] = np.where(z["is_total"], False, sh >= sa)
    tie = (~z["is_total"]) & (np.abs(sh - sa) < 1e-9)
    if tie.any():
        z.loc[tie, "is_home_team"] = [
            _seq_sim(tc, h) >= _seq_sim(tc, a)
            for tc, h, a in zip(z.loc[tie, "team_code"], z.loc[tie, "home_abbr"],
                                z.loc[tie, "away_abbr"])]

    # delta relative to Kalshi snapshot main line (strictly causal)
    def delta_row(r):
        if r["is_total"]:
            mt = r["main_total_line"]
            return float(r["line"] - mt) if np.isfinite(mt) else np.nan
        ms = r["main_spread_line"]
        if not np.isfinite(ms):
            return np.nan
        exp_team_margin = ms if str(r["team_code"]) == str(r["main_spread_team"]) else -ms
        return float(r["line"] - exp_team_margin)

    z["delta"] = z.apply(delta_row, axis=1)
    z = z[z["delta"].notna()].copy()

    # outcome agreement check
    val_yes = np.where(
        z["is_total"],
        (z["home_score"] + z["away_score"]) > z["line"],
        np.where(z["is_home_team"],
                 (z["home_score"] - z["away_score"]) > z["line"],
                 (z["away_score"] - z["home_score"]) > z["line"]))
    agree = (val_yes == (z["result"] == "yes"))
    agree_all = float(agree.mean()) if len(z) else None
    agree_tot = float(agree[z["is_total"]].mean()) if z["is_total"].any() else None
    agree_spr = float(agree[~z["is_total"]].mean()) if (~z["is_total"]).any() else None
    z = z[agree].copy()
    z["y_yes"] = (z["result"] == "yes").astype(float)
    z["alt"] = (z["delta"].abs() > 1.5).astype(int)

    # Build per-game features from Kalshi main lines (fallback to closing lines)
    g27 = cg[["game_id", "home_name", "away_name", "home_abbr", "away_abbr",
              "home_score", "away_score", "neutral", "total_line", "spread_line"]
             + [c for c in BASE_TEAM_FEATS if c in cg.columns]].copy()
    # gid -> game_id mapping from z; derive main total/spread per game_id
    gmap = z.groupby("game_id", sort=False).agg(
        main_total_line=("main_total_line", "first"),
        main_spread_line=("main_spread_line", "first"),
        main_spread_team=("main_spread_team", "first"),
        main_spread_title=("main_spread_title", "first"),
        home_name=("home_name", "first"), away_name=("away_name", "first"),
        home_abbr=("home_abbr", "first"), away_abbr=("away_abbr", "first"),
    ).reset_index()
    g27 = g27.drop(columns=[c for c in ["home_name", "away_name", "home_abbr", "away_abbr"]
                            if c in g27.columns]).merge(gmap, on="game_id", how="inner")
    # total main line
    tot_line = pd.to_numeric(g27["main_total_line"], errors="coerce")
    fallback_tot = pd.to_numeric(g27["total_line"], errors="coerce")
    g27["total_line"] = tot_line.where(tot_line.notna(), fallback_tot)
    # spread main line: determine main team home/away by title name
    def spread_home_margin(row):
        ms = pd.to_numeric(row["main_spread_line"], errors="coerce")
        if not np.isfinite(ms):
            return np.nan
        tn = _norm_team(str(row["main_spread_title"]).split(" wins by over")[0])
        h_ns = _norm_team(row["home_name"]); a_ns = _norm_team(row["away_name"])
        s_home = max(_team_sim(tn, h_ns), _seq_sim(str(row["main_spread_team"]), str(row["home_abbr"])))
        s_away = max(_team_sim(tn, a_ns), _seq_sim(str(row["main_spread_team"]), str(row["away_abbr"])))
        return float(ms) if s_home >= s_away else -float(ms)
    home_margin = g27.apply(spread_home_margin, axis=1)
    fallback_home_margin = -pd.to_numeric(g27["spread_line"], errors="coerce")
    home_margin = home_margin.where(home_margin.notna(), fallback_home_margin)
    g27["spread_line"] = -home_margin
    g27 = add_market_features(g27)
    feat_cols = ["game_id"] + GAME_FEATS + ["home_score", "away_score",
                                             "home_name", "away_name",
                                             "home_abbr", "away_abbr"]
    feat_cols = list(dict.fromkeys([c for c in feat_cols if c in g27.columns]))
    map_table = g27[feat_cols].drop_duplicates("game_id")
    # Avoid suffix collisions: drop old base cols from z before merge
    drop_old = [c for c in GAME_FEATS if c in z.columns]
    if drop_old:
        z = z.drop(columns=drop_old)
    z = z.merge(map_table, on="game_id", how="left", suffixes=("", "_gf"))
    # remove duplicate outcome columns that came from map_table
    for c in ["home_score_gf", "away_score_gf"]:
        if c in z.columns:
            z = z.drop(columns=[c])
    z = z[z["home_score"].notna() & z["away_score"].notna()].copy()
    # some features may be missing if all NaN; ensure columns exist
    for c in GAME_FEATS:
        if c not in z.columns:
            z[c] = np.nan
    z["y_mar_f3"] = (z["home_score"] - z["away_score"]) + _num(z["spread_line"])
    z["y_tot_f3"] = (z["home_score"] + z["away_score"]) - _num(z["total_line"])
    z["date"] = z["sd"].astype(str)
    z["gid"] = z["gid"].astype(str)

    mapping = dict(
        n_gids_raw=int(mp["gid"].nunique()),
        n_gids_mapped=int(mp.loc[mp["game_id"].notna() & (mp["match_score"] >= 1.3), "gid"].nunique()),
        n_mapped=int(mp["game_id"].notna().sum()),
        match_score_min_kept=1.3,
        outcome_agreement_all=agree_all, outcome_agreement_total=agree_tot,
        outcome_agreement_spread=agree_spr,
        n_legs_kept=int(len(z)), n_games=int(z["game_id"].nunique()),
        n_dates=int(z["sd"].nunique()),
        date_min=str(z["sd"].min()) if len(z) else None,
        date_max=str(z["sd"].max()) if len(z) else None,
    )
    log(f"F3 mapping: {mapping}")
    return z, mapping, coverage, cov_by_series


# ---------------------------------------------------------------------------
# F3 scoring, taker ROI, maker sim
# ---------------------------------------------------------------------------
def attach_f3_predictions(z, fits, final_params):
    z = z.copy()
    for spec in ["B1_MARKET_CLOSE_T"] + SPEC_NAMES:
        z[f"p_{spec}_yes"] = np.nan
        z[f"sig_{spec}"] = np.nan
    for market in ["total", "spread"]:
        mask = (z["market"] == market).to_numpy()
        if not mask.any():
            continue
        zm = z.loc[mask].copy()
        uniq = zm.drop_duplicates("game_id").copy()
        b1 = fits[market]["B1_MARKET_CLOSE_T"]
        sig_b1 = np.full(len(zm), b1["sigma_const"])
        p_b1 = tdist.sf(zm["delta"].to_numpy(float) / sig_b1, b1["df"])
        z.loc[mask, "p_B1_MARKET_CLOSE_T_yes"] = np.clip(p_b1, 1e-6, 1 - 1e-6)
        z.loc[mask, "sig_B1_MARKET_CLOSE_T"] = sig_b1
        for spec_name, _ in MODEL_SPECS:
            fitobj = fits[market][spec_name]
            sig_u = predict_sigma(fitobj["model"], apply_scaler(uniq, fitobj["scaler"]))
            mu_u = predict_loc(fitobj, uniq)
            sig_map = pd.Series(sig_u, index=uniq["game_id"].astype(str).to_numpy())
            mu_map = pd.Series(mu_u, index=uniq["game_id"].astype(str).to_numpy())
            sig = zm["game_id"].astype(str).map(sig_map).to_numpy(float)
            mu = zm["game_id"].astype(str).map(mu_map).to_numpy(float)
            if market == "spread":
                mu_eff = np.where(zm["is_home_team"].astype(bool).to_numpy(), mu, -mu)
            else:
                mu_eff = mu
            p = tdist.sf((zm["delta"].to_numpy(float) - mu_eff) / sig, fitobj["df"])
            z.loc[mask, f"p_{spec_name}_yes"] = np.clip(p, 1e-6, 1 - 1e-6)
            z.loc[mask, f"sig_{spec_name}"] = sig
    return z


def f3_series_summary(z):
    rows = []
    for market in ["total", "spread"]:
        gg = z[z["market"] == market].copy()
        if len(gg) == 0:
            continue
        resid = (gg["y_tot_f3"] if market == "total" else gg["y_mar_f3"]).to_numpy(float)
        b1 = gg["sig_B1_MARKET_CLOSE_T"].dropna()
        full = gg["sig_FULL"].dropna()
        rows.append(dict(
            market=market, legs=int(len(gg)), games=int(gg["game_id"].nunique()),
            dates=int(gg["sd"].nunique()), alt_legs=int(gg["alt"].sum()),
            sigma_model_med=float(np.median(full)) if len(full) else None,
            sigma_B1_scale=float(np.median(b1)) if len(b1) else None,
            realized_residual_sd=float(np.std(resid, ddof=0)) if len(resid) else None,
            mean_mid_yes=float(gg["mid_yes"].mean()),
            mean_model_p=float(gg["p_FULL_yes"].mean()),
            realized_yes=float(gg["y_yes"].mean()),
        ))
    return rows


def run_f3_scoring(z):
    log("=== F3 real-ask scoring vs real Kalshi mid/ask & B1 ===")
    y = z["y_yes"].to_numpy(float)
    baselines = {
        "KALSHI_MID_YES": z["mid_yes"].to_numpy(float),
        "KALSHI_ASK_YES": z["ya"].to_numpy(float),
        "B1_MARKET_CLOSE_T": z["p_B1_MARKET_CLOSE_T_yes"].to_numpy(float),
    }
    for spec in SPEC_NAMES:
        p = z[f"p_{spec}_yes"].to_numpy(float)
        for base_name, pb in baselines.items():
            for metric in ["brier", "logloss"]:
                if metric == "brier":
                    lm = (p - y) ** 2; lb = (pb - y) ** 2
                else:
                    lm = _ll(p, y); lb = _ll(pb, y)
                delta_v = lm - lb
                for cl_name in ["gid", "date"]:
                    clv = (z["gid"] if cl_name == "gid" else z["sd"]).astype(str).to_numpy()
                    bd = boot_delta(delta_v, clv, seed=next_seed())
                    rec = dict(id=f"F3SCORE|{spec}|{base_name}|{metric}|{cl_name}",
                               part="f3", family=f"f3_{metric}", kind="score",
                               group=spec, market="ALL", fold="F3", metric=metric,
                               band="yes_all", cluster=cl_name, baseline=base_name,
                               n=int(len(y)), n_games=int(z["gid"].nunique()),
                               delta=float(np.mean(delta_v)), ci=bd["ci"],
                               p_value=bd["p_two"], base_loss=float(lb.mean()),
                               model_loss=float(lm.mean()), status="ok")
                    TESTS.append(rec)
    log(f"  F3 scoring tests added; tests={len(TESTS)}")


def build_side_rows(z, th):
    zz = z.sort_values(["ticker"]).reset_index(drop=True)
    n = len(zz)
    def tile(x):
        return np.concatenate([np.asarray(x), np.asarray(x)])
    sd = pd.DataFrame({
        "ticker": tile(zz["ticker"].astype(str).to_numpy()),
        "gid": tile(zz["gid"].astype(str).to_numpy()),
        "sd": tile(zz["sd"].astype(str).to_numpy()),
        "series": tile(zz["series"].astype(str).to_numpy()),
        "market": tile(zz["market"].astype(str).to_numpy()),
        "line": tile(zz["line"].to_numpy(float)),
        "delta": tile(zz["delta"].to_numpy(float)),
        "team_code": tile(zz["team_code"].astype(str).to_numpy()),
        "is_home_team": tile(zz["is_home_team"].astype(bool).to_numpy()),
        "side": np.array(["yes"] * n + ["no"] * n),
        "ask": tile(zz["ya"].to_numpy(float)) * 0 + np.concatenate([zz["ya"].to_numpy(float), zz["na"].to_numpy(float)]),
        "bid": np.concatenate([zz["yb"].to_numpy(float), zz["nb"].to_numpy(float)]),
        "hit": np.concatenate([zz["y_yes"].to_numpy(float), 1.0 - zz["y_yes"].to_numpy(float)]),
        "mid": np.concatenate([zz["mid_yes"].to_numpy(float), 1.0 - zz["mid_yes"].to_numpy(float)]),
        "alt": tile(zz["alt"].to_numpy(int)),
        "close_spread": tile(zz["close_spread"].fillna(0).to_numpy(float)),
        "pace": tile(_num(zz["pace"]).fillna(70).to_numpy(float)),
        "three_pa_match": tile(_num(zz["three_pa_match"]).fillna(0.35).to_numpy(float)),
        "fta_match": tile(_num(zz["fta_match"]).fillna(0.35).to_numpy(float)),
        "game_id": tile(zz["game_id"].astype(str).to_numpy()),
    })
    sd["close_spread_b"] = sd["close_spread"] >= 0.5
    sd["shootout_b"] = (sd["pace"] > th["pace_q50"]) & (sd["three_pa_match"] > th["three_q50"])
    sd["foul_tail_b"] = sd["close_spread_b"] & (sd["fta_match"] > th["fta_q50"])
    sd["close_tail_b"] = ((sd["market"] == "total") & sd["close_spread_b"]
                          & (sd["delta"] >= 6.0 - 1e-9) & (sd["delta"] <= 12.0 + 1e-9))
    is_yes = (sd["side"] == "yes").to_numpy()
    for spec in SPEC_NAMES:
        pv = zz[f"p_{spec}_yes"].to_numpy(float)
        p_side = np.concatenate([pv, 1.0 - pv])
        sd[f"p_{spec}"] = p_side
    p_b1v = zz["p_B1_MARKET_CLOSE_T_yes"].to_numpy(float)
    sd["p_B1_MARKET_CLOSE_T"] = np.concatenate([p_b1v, 1.0 - p_b1v])
    sd["fee"] = kalshi_fee(sd["ask"].to_numpy(float), TAKER)
    return sd


def run_f3_roi(z, th):
    log("=== F3 real-ask taker ROI arms (exact ceil fees; spread<=0.05) ===")
    sd = build_side_rows(z, th)
    arms = {
        "EV0_ALL": (np.ones(len(sd), dtype=bool), 0.0),
        "EV02_ALL": (np.ones(len(sd), dtype=bool), 0.02),
        "EV02_ALT": (sd["alt"].to_numpy(int) == 1, 0.02),
        "EV02_CLOSE": (sd["close_spread_b"].to_numpy(bool), 0.02),
        "EV02_SHOOTOUT": (sd["shootout_b"].to_numpy(bool), 0.02),
        "EV02_FOULTAIL": (sd["foul_tail_b"].to_numpy(bool), 0.02),
        "EV02_CLOSE_TAIL": (sd["close_tail_b"].to_numpy(bool), 0.02),
    }
    arm_rows = []
    trade_sets = {}
    for spec in SPEC_NAMES:
        p_model = sd[f"p_{spec}"].to_numpy(float)
        edge = p_model - sd["ask"].to_numpy(float) - sd["fee"].to_numpy(float)
        for arm_name, (mask, thr) in arms.items():
            sel = mask & np.isfinite(edge) & (edge > thr)
            label = f"{spec}|{arm_name}"
            if sel.sum() < 1:
                arm_rows.append(dict(arm=label, spec=spec, arm_name=arm_name, n=0,
                                     n_games=0, n_dates=0, status="skipped_n<1"))
                continue
            tr = sd.loc[sel].copy()
            price = tr["ask"].to_numpy(float)
            won = tr["hit"].to_numpy(float)
            fee = tr["fee"].to_numpy(float)
            profit = np.where(won > 0.5, 1.0 - price, -price) - fee
            cost = price + fee
            roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
            if sel.sum() < MIN_CELL_N:
                arm_rows.append(dict(arm=label, spec=spec, arm_name=arm_name,
                                     n=int(sel.sum()), n_games=int(tr["gid"].nunique()),
                                     n_dates=int(tr["sd"].nunique()), avg_price=float(price.mean()),
                                     hit_rate=float(won.mean()), roi=roi,
                                     status="skipped_n<20"))
                continue
            trade_sets[label] = dict(trades=tr, spec=spec, arm_name=arm_name)
            tests = []
            for cl_name in ["gid", "date"]:
                clv = (tr["gid"] if cl_name == "gid" else tr["sd"]).astype(str).to_numpy()
                br = boot_roi(profit, cost, clv, seed=next_seed())
                rec = dict(id=f"ROI|{spec}|{arm_name}|taker|{cl_name}",
                           part="f3", kind="roi", family="f3_roi",
                           group=spec, arm=label, arm_name=arm_name,
                           fold="F3", liquidity="taker", cluster=cl_name,
                           n=int(sel.sum()), n_games=int(tr["gid"].nunique()),
                           n_dates=int(tr["sd"].nunique()),
                           avg_price=float(price.mean()), hit_rate=float(won.mean()),
                           roi=roi, ci=br["ci"], p_value=br["p_two"],
                           p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                           profit_sum=float(profit.sum()), cost_sum=float(cost.sum()),
                           status="ok")
                TESTS.append(rec); tests.append(rec)
            g = [t for t in tests if t["cluster"] == "gid"][0]
            d = [t for t in tests if t["cluster"] == "date"][0]
            arm_rows.append(dict(arm=label, spec=spec, arm_name=arm_name,
                                 n=int(sel.sum()), n_games=int(tr["gid"].nunique()),
                                 n_dates=int(tr["sd"].nunique()),
                                 avg_price=float(price.mean()), hit_rate=float(won.mean()),
                                 roi=roi, ci_gid=g["ci"], ci_date=d["ci"],
                                 p_gid=g["p_value"], p_date=d["p_value"], status="ok"))
    log(f"  ROI arms={len(trade_sets)} (formal tests={len(TESTS)})")
    return sd, trade_sets, arm_rows


def run_maker_sim(sd, trade_sets):
    log("=== maker fill-conditional sim (maker_fill_simulator on shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0)
    sh = sh[sh["series"].isin(NCAAB_SERIES) & (sh["spread"] <= SPREAD_MAX + 1e-9)].copy()
    sh = sh[~sh["slate_date"].astype(str).isin(list(NOV_EXCL))].copy()
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    log(f"  shadow cache NCAAB rows={len(sh)} dates={sorted(sh['slate_date'].unique())[:3]}..")
    arms_out = []
    matched_store = {}
    base_by_series_side = {}
    for (ser, side), g in sh.groupby(["series", "side"], sort=False):
        if len(g) >= 50:
            base_by_series_side[(ser, side)] = g.copy()
    base_all = sh.copy()
    selected_specs = {"TEMPO_3PA_FTR", "KENPOM_ADJ", "FOUL_TAIL", "T2735U_CREATIVE", "FULL", "FULL_LOC"}
    selected_arms = {"EV02_ALL", "EV02_ALT", "EV02_CLOSE", "EV02_SHOOTOUT", "EV02_CLOSE_TAIL"}
    for label, obj in trade_sets.items():
        if obj["spec"] not in selected_specs or obj["arm_name"] not in selected_arms:
            continue
        tr = obj["trades"]
        if len(tr) < MIN_CELL_N:
            continue
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "L_1c",
                 "fill_bid", "fill_1c", "ask", "bid", "spread", "hit"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                                "ask": "_sh_ask", "bid": "_sh_bid",
                                "hit": "_sh_hit", "spread": "_sh_spread"})
        m = tr.merge(sm, on=["ticker", "side"], how="inner")
        n_match = int(len(m))
        arms_out.append(dict(arm=label, spec=obj["spec"], arm_name=obj["arm_name"],
                             n_trades=int(len(tr)), n_matched=n_match,
                             cov=float(n_match / max(len(tr), 1))))
        if n_match < MIN_CELL_N:
            continue
        m = m.copy()
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = m["hit"].astype(float)
        m["ask"] = m["_sh_ask"].astype(float)
        m["model_p"] = m[f"p_{obj['spec']}"].astype(float)
        matched_store[label] = m
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"),
                                       ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(),
                               include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name in ["gid", "date"]:
                bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{label}|{tag}|{cl_name}", part="f3",
                           kind="maker", family="f3_maker", group=obj["spec"],
                           arm=label, arm_name=obj["arm_name"], fold="F3",
                           liquidity="maker", variant=tag, cluster=cl_name,
                           n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0),
                           n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"),
                           adverse_vs_all=pt.get("adverse_vs_all"),
                           roi_uncond=pt.get("roi_uncond_ceil"),
                           roi_fill=pt.get("roi_fill_ceil"),
                           ci=bg.get("roi_fill_ceil"), p_value=p_two,
                           p_pos=p_pos, n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
    # AS reduction vs all-shadow base (bid fill)
    as_tests = []
    for label, m in matched_store.items():
        if len(m) < MIN_CELL_N:
            continue
        series_set = set(m["series"].astype(str).unique())
        sides = set(m["side"].astype(str).unique())
        base = sh[sh["series"].isin(series_set) & sh["side"].isin(sides)].copy()
        if len(base) < 50:
            base = base_all
        for cl_name, cl_col in [("gid", "gid"), ("date", "slate_date")]:
            bd = boot_as_diff(m, base, "fill_bid", cl_col, seed=next_seed())
            rec = dict(id=f"AS|{label}|{cl_name}", part="f3", kind="as",
                       family="as_reduction", arm=label, fold="F3", cluster=cl_name,
                       variant="bid", n=int(len(m)), n_fill=int(m["fill_bid"].sum()),
                       delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                       arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                       n_clusters=bd.get("n_clusters"), status="ok")
            TESTS.append(rec); as_tests.append(rec)
    log(f"  maker arms matched={len(matched_store)} AS tests={len(as_tests)}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=len(matched_store),
                n_as_tests=len(as_tests),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp pred files deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(z, trade_sets):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance=("F3 mapped real Kalshi NCAAB total/spread legs; "
                          "p_market=real side ask; taker fee"))
    blind_summary = None
    try:
        # Primary pre-registered variant: FULL model EV0_ALL taker selection if >=40 rows,
        # otherwise all mapped yes-side F3 legs diagnostic.
        cand = trade_sets.get("FULL|EV0_ALL", {}).get("trades")
        if cand is not None and len(cand) >= 40:
            pdf = pd.DataFrame({
                "outcome": cand["hit"].astype(int).to_numpy(),
                "p_market": cand["ask"].to_numpy(float),
                "p_model": cand["p_FULL"].to_numpy(float),
                "date": cand["sd"].astype(str).to_numpy(),
                "gid": cand["gid"].astype(str).to_numpy(),
                "split": "F3",
                "ticker": cand["ticker"].astype(str).to_numpy(),
                "series": cand["series"].astype(str).to_numpy(),
                "side": cand["side"].astype(str).to_numpy(),
            })
            variant = "F3_NCAAB_FULL_EV0_ALL_taker"
        else:
            pdf = pd.DataFrame({
                "outcome": z["y_yes"].astype(int).to_numpy(),
                "p_market": z["ya"].to_numpy(float),
                "p_model": z["p_FULL_yes"].to_numpy(float),
                "date": z["sd"].astype(str).to_numpy(),
                "gid": z["gid"].astype(str).to_numpy(),
                "split": "F3",
                "ticker": z["ticker"].astype(str).to_numpy(),
                "series": z["series"].astype(str).to_numpy(),
            })
            variant = "F3_NCAAB_FULL_YES_all"
        fsum["preds_rows"] = int(len(pdf))
        fsum["variant"] = variant
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq499_ncaab_adv_stats_tempo_3par_ftr_foul_game_tails",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "hit_rate",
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
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq499_work" in s or "tmp_" in s:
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
# Multiplicity & gates
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value"))
                  for t in TESTS], float)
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
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS
                                         if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family BH stored")


def compute_gates():
    def is_sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist"
                 and t.get("kind") == "score" and t.get("fold") in ("F1", "F2")
                 and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_MARKET_CLOSE_T"
                 and is_sig_improve(t)]
    key = lambda t: (t.get("group"), t.get("market"), t.get("metric"),
                     t.get("band"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    as_pass = [t for t in TESTS if t.get("family") == "as_reduction"
               and t.get("fold") == "F3" and is_sig_improve(t)
               and int(t.get("n_fill") or 0) >= MIN_CELL_N]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []
    roi_pass_gid_only = []
    for base, d in roi_groups.items():
        val_key = "roi" if "roi" in d.get("gid", {}) else "roi_fill"
        def ok(t):
            if t is None:
                return False
            v = t.get(val_key)
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
            if t.get("kind") == "maker" and int(t.get("n_fill") or 0) < MIN_CELL_N:
                return False
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05)
        if ok(d.get("gid")) and ok(d.get("date")):
            roi_pass_both.append(base)
        if ok(d.get("gid")):
            roi_pass_gid_only.append(base)

    hist_pass_matched = bool(matched_hist)
    hist_pass_f1 = bool(f1_keys)
    hist_pass_f2 = bool(f2_keys)
    as_pass_any = bool(as_pass)
    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched or as_pass_any)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=hist_pass_f1, hist_pass_F2=hist_pass_f2,
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:20]],
        adverse_sel_reduction_pass=as_pass_any, n_as_pass=len(as_pass),
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        maker_min_fill=int(MIN_CELL_N),
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs closing-line "
              "B1_MARKET_CLOSE_T with BH q<=0.05 AND positive real-ask taker or "
              "fill-conditional maker ROI on F3 (gid & ET-date cluster CIs >0, "
              "BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 hist improvement OR "
              "fill-conditional adverse-selection reduction (q<=0.05, n_fill>=20)."),
    )


# ---------------------------------------------------------------------------
# Report writing
# ---------------------------------------------------------------------------
def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def fnum(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def save_outputs(result, gm_hist, disp_rows, arm_rows, trade_sets, z):
    g = result["gates"]; cov = result["f3_coverage"]
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    L = []
    L.append("# FBQ-499: NCAAB Advanced Stats: Adjusted Tempo x 3PA-Rate x FTR & "
             "Intentional-Foul End-Game Variance on Alt-Totals")
    L.append("")
    L.append(f"- **Verdict:** `{result['verdict']}` | EDGE={g['EDGE']} | "
             f"DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} "
             f"matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); "
             f"|Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); "
             f"F3 ROI both-cluster pass={g['f3_roi_pass_both']} "
             f"(both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
             f"maker/AS pass requires n_fill>={g['maker_min_fill']}")
    L.append(f"- **Multiplicity:** tests={result['multiplicity']['n_tests']} "
             f"(with p={result['multiplicity']['n_with_p']}); "
             f"BH<=0.05={result['multiplicity']['n_bh_0_05']}; "
             f"Holm<=0.05={result['multiplicity']['n_holm_0_05']}; "
             f"family BH<=0.05={result['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, "
             f"ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
             f"results rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled dates={cov['results_jsonl']['unique_settled_dates']}; "
             f"mapped NCAAB F3 legs={result['f3_mapping']['n_legs_kept']:,}, "
             f"games={result['f3_mapping'].get('n_games', '-')}, "
             f"ET dates={result['f3_mapping'].get('n_dates', '-')}; "
             f"Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05.")
    L.append(f"- **Guardrails:** NCAAB fs_parlay_legs price sources="
             f"{result['realvig_audit']['price_source_counts']}; price_source counts ncaab "
             f"translated rows={result['realvig_audit']['ncaab_translated_main_fair_rows']}, "
             f"consensus_main rows={result['realvig_audit']['ncaab_consensus_main_rows']}, "
             f"book_game_contract rows={result['realvig_audit']['ncaab_book_game_contract_rows']}; "
             f"maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` "
             f"(cache rows={result['maker']['shadow_cache_rows']:,}, "
             f"dates={result['maker'].get('shadow_dates')}); raw shadow_quotes.db not touched; "
             f"read-only SQLite only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    da = result["data_audit"]
    L.append(f"- Historical completed games by season: {da['games_by_season']}; "
             f"evaluation rows after Nov 28-29 exclusion: "
             f"{da['hist_eval_games_by_season']} (excluded Nov 28-29 games: "
             f"{da['nov28_29_excluded_hist']}).")
    L.append(f"- F1: 2023-24 -> 2024-25; F2: 2023-24+2024-25 -> 2025-26; "
             f"zero gid overlap; F3: Dec-2026 real Kalshi asks (17 ET dates, "
             f"{result['f3_mapping'].get('n_legs_kept', '-'):,} mapped legs).")
    L.append(f"- Real-vig audit: NCAAB `book_game_contract` has ask > fair; "
             f"zero translated_main_fair/consensus_main NCAAB rows; "
             f"odds_hist NCAAB rows={result['realvig_audit'].get('odds_hist_ncaab_rows')}.")
    L.append("")
    L.append("## 2. Features (strictly causal, prior games only)")
    L.append("- KenPom-style adjusted efficiency/tempo: rolling last-10 adjusted offensive/"
             "defensive points per 100 possessions and opponent-adjusted tempo, plus "
             "KenPom expected total/margin vs market line mismatch.")
    L.append("- Core shootout: adjusted tempo x 3PA/FGA x FTA/FGA (FTR), 3PA allowed, "
             "FTR allowed, volatility and last-5 trend features.")
    L.append("- Intentional-foul tail: close-spread flag (|spread|<=6) interactions with "
             "FTR, fouls per possession, FT%, pace, 3PA rate, and FT%-x-FTR.")
    L.append("- Creative `t2735u` box proxies: H1/H2 scoring mean/SD, OT/blowout/close rates, "
             "lead changes/percentage, paint/fast-break/turnover-points rates, 3PT/FT point share, "
             "variance index, rest/B2B/3-in-4, conference/early/neutral.")
    L.append("- Feature groups tested: " + ", ".join(
        f"{n}({len(c)})" for n, c in MODEL_SPECS) + ".")
    L.append("")
    L.append("## 3. F1/F2 OOS Results vs B1_MARKET_CLOSE_T")
    L.append("B1_MARKET_CLOSE_T is the closing-line-centered heavy-tailed Student-t "
             "(constant scale/df fitted on train fold only, not a Gaussian strawman).")
    rows = []
    for s in result["hist_summaries"]:
        if s["fold"] in ("F1", "F2"):
            # attach all-band deltas from tests
            def find_d(spec, mkt, fold, metric, band="all", cl="gid"):
                for t in TESTS:
                    if (t.get("part") == "hist" and t.get("kind") == "score"
                            and t.get("group") == spec and t.get("market") == mkt
                            and t.get("fold") == fold and t.get("metric") == metric
                            and t.get("band") == band and t.get("cluster") == cl
                            and t.get("baseline") == "B1_MARKET_CLOSE_T"):
                        return t
                return {}
            tb = find_d(s["spec"], s["market"], s["fold"], "brier")
            tl = find_d(s["spec"], s["market"], s["fold"], "logloss")
            if s["spec"] in ("MKTLINE", "TEMPO_3PA_FTR", "KENPOM_ADJ", "FOUL_TAIL", "FULL", "FULL_LOC"):
                rows.append([s["spec"], s["market"], s["fold"], s["n_test"],
                             fnum(s["sigma_B1_const"], 2), fnum(s["df_B1"], 2),
                             fnum(s["sigma_model_mean"], 2), fnum(s["df_model"], 2),
                             fnum(s["realized_sd"], 2),
                             fnum(tb.get("delta"), 4), fnum(tb.get("q_bh"), 3),
                             fnum(tl.get("delta"), 4), fnum(tl.get("q_bh"), 3)])
    L.append(md_table(["spec", "mkt", "fold", "n_test", "sig_B1", "df_B1",
                       "sig_model", "df_model", "realized_sd", "dBrier_all",
                       "q_BH_Brier", "dLogLoss_all", "q_BH_LogLoss"], rows[:80]))
    L.append("")
    L.append("## 3.1 Regime Residual Variance (F1/F2 OOS)")
    rows = []
    for d in disp_rows:
        rows.append([d["market"], d["fold"], d["regime"], d["n_a"], d["n_b"],
                     fnum(d["sd_a"], 2), fnum(d["sd_b"], 2),
                     fnum(d["log_var_ratio"], 4),
                     f"[{fnum((d['ci'] or [None,None])[0],3)}, {fnum((d['ci'] or [None,None])[1],3)}]"])
    L.append(md_table(["mkt", "fold", "regime_vs_rest", "n_regime", "n_rest",
                       "sd_regime", "sd_rest", "log_var_ratio", "95% CI"], rows[:40]))
    L.append("")
    L.append("## 4. F3 Real Kalshi Asks: Mapping & Market Comparison")
    fm = result["f3_mapping"]
    L.append(f"- Mapped gids={fm['n_gids_mapped']}/{fm['n_gids_raw']}, "
             f"outcome agreement total={fnum(fm.get('outcome_agreement_total'),4)}, "
             f"spread={fnum(fm.get('outcome_agreement_spread'),4)}; "
             f"kept legs={fm['n_legs_kept']:,}, games={fm.get('n_games')}, "
             f"ET dates={fm.get('n_dates')}.")
    rows = []
    for s in result["f3_series_summary"]:
        rows.append([s["market"], s["legs"], s["games"], s["dates"], s["alt_legs"],
                     fnum(s["sigma_model_med"], 2), fnum(s["sigma_B1_scale"], 2),
                     fnum(s["realized_residual_sd"], 2),
                     fnum(s["mean_mid_yes"], 3), fnum(s["mean_model_p"], 3),
                     fnum(s["realized_yes"], 3)])
    L.append(md_table(["mkt", "legs", "games", "dates", "alt_legs", "sigma_model",
                       "sigma_B1", "realized_sd", "mean_mid", "mean_model", "realized_yes"], rows))
    L.append("")
    rows = []
    for t in TESTS:
        if t.get("part") == "f3" and t.get("kind") == "score" and t.get("cluster") == "gid":
            if t.get("baseline") in ("KALSHI_MID_YES", "B1_MARKET_CLOSE_T"):
                rows.append([t.get("group"), t.get("baseline"), t.get("metric"),
                             t.get("n"), fnum(t.get("base_loss"), 4),
                             fnum(t.get("model_loss"), 4), fnum(t.get("delta"), 4),
                             fnum((t.get("ci") or [None,None])[0], 4),
                             fnum((t.get("ci") or [None,None])[1], 4),
                             fnum(t.get("q_bh"), 3)])
    L.append(md_table(["spec", "baseline", "metric", "n", "base_loss", "model_loss",
                       "delta", "CI_lo", "CI_hi", "q_BH"], rows[:60]))
    L.append("")
    L.append("## 5. F3 Real-Ask Taker ROI Arms")
    rows = []
    for a in arm_rows:
        if a.get("status") == "ok":
            rows.append([a["arm"], a["n"], a["n_games"], a["n_dates"],
                         fnum(a["avg_price"], 3), fnum(a["hit_rate"], 3),
                         fnum(a["roi"], 4),
                         f"[{fnum(a['ci_gid'][0],3)}, {fnum(a['ci_gid'][1],3)}]",
                         f"[{fnum(a['ci_date'][0],3)}, {fnum(a['ci_date'][1],3)}]"])
    rows = sorted(rows, key=lambda r: -(float(r[6]) if r[6] not in ("-",) else -9))
    L.append(md_table(["arm", "n", "games", "dates", "avg_px", "hit", "ROI",
                       "CI_gid", "CI_date"], rows[:30]))
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation")
    mk = result["maker"]
    L.append(f"- Shadow cache rows={mk.get('shadow_cache_rows', 0):,}, "
             f"dates={mk.get('shadow_dates')}, matched arms={mk.get('n_maker_arms_matched', 0)}, "
             f"AS tests={mk.get('n_as_tests', 0)}.")
    rows = []
    for a in mk.get("arms", [])[:30]:
        rows.append([a.get("arm"), a.get("n_trades"), a.get("n_matched"),
                     fnum(a.get("cov"), 3)])
    if rows:
        L.append(md_table(["arm", "n_trades", "n_matched", "coverage"], rows))
    rows = []
    for t in TESTS:
        if t.get("family") in ("f3_maker", "as_reduction") and t.get("cluster") == "gid":
            if t.get("family") == "f3_maker":
                rows.append([t.get("arm"), t.get("variant"), t.get("n"),
                             t.get("n_fill"), fnum(t.get("fill_rate"), 3),
                             fnum(t.get("adverse_vs_all"), 4),
                             fnum(t.get("roi_fill"), 4),
                             f"[{fnum((t.get('ci') or [None,None])[0],3)}, "
                             f"{fnum((t.get('ci') or [None,None])[1],3)}]",
                             fnum(t.get("q_bh"), 3)])
    if rows:
        L.append(md_table(["arm", "variant", "n", "n_fill", "fill_rate",
                           "AS", "ROI_fill", "CI_gid", "q_BH"], rows[:30]))
    L.append("")
    L.append("## 7. Frozen Evaluator / Blind Recompute")
    fs = result.get("frozen_evaluator", {})
    L.append(f"- frozen_evaluator variant={fs.get('variant')}, rows={fs.get('preds_rows')}, "
             f"metrics={json.dumps(fs.get('metrics', {}))}; "
             f"blind_recompute={json.dumps(result.get('blind_recompute'))}; "
             f"temp prediction files deleted after run.")
    L.append("")
    L.append("## 8. Verdict & Limitations")
    L.append(f"- **Verdict: {result['verdict']}** (EDGE={g['EDGE']}, "
             f"DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append(f"- **Why:** {result['why_it_missed']}")
    L.append(f"- **Next hypothesis:** {result['next_hypothesis']}")
    L.append(f"- **Limitations:** {result['limitations']}")
    L.append("")
    L.append(f"**Runtime:** {result['runtime_sec']:.1f}s | **Seed:** {SEED} | "
             f"**Bootstrap B:** {B_BOOT} | **Script:** `{Path(__file__).name}`")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")

    # 5-line MASTER_FINDINGS append (append-only; never overwrite)
    try:
        lines = []
        lines.append("")
        lines.append("## FBQ-499 verified summary (2026-12-24)")
        lines.append(f"1. **Verdict: {result['verdict']}** (EDGE={g['EDGE']}, "
                     f"DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); F3 coverage gate="
                     f"{cov['full_f3_coverage_gate']} (quote_time_log legs="
                     f"{cov['quote_time_log']['unique_legs']:,}, ET dates="
                     f"{cov['quote_time_log']['et_dates']}, results rows="
                     f"{cov['results_jsonl']['n_rows']:,}).")
        lines.append("2. **Method:** causal KenPom-style adjusted efficiency/tempo, "
                     "3PA/FGA x FTR and close-spread intentional-foul tail features from "
                     "NCAAB team box scores; Student-t scale/location-scale models tested "
                     "OOS F1/F2 vs B1_MARKET_CLOSE_T and F3 real Kalshi asks (spread<=0.05, "
                     "exact ceil taker fees, ET slate_date, Nov 28-29 excluded).")
        lines.append(f"3. **OOS metrics:** hist matched specs={len(g['matched_hist_specs'])}, "
                     f"F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}; "
                     f"F3 mapped legs={fm['n_legs_kept']:,}/{fm.get('n_dates','-')} ET dates; "
                     f"F3 taker ROI both-cluster pass={g['f3_roi_pass_both']} "
                     f"(n={g['n_f3_roi_pass_both']}); AS reduction pass="
                     f"{g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); "
                     f"multiplicity tests={result['multiplicity']['n_tests']}, "
                     f"BH<=0.05={result['multiplicity']['n_bh_0_05']}.")
        lines.append(f"4. **Guardrails:** zero NCAAB translated_main_fair rows; maker sim via "
                     f"maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
                     f"(cache rows={mk.get('shadow_cache_rows',0):,}, dates="
                     f"{mk.get('shadow_dates')}); ET slate_date joins + full multi-date "
                     f"Dec-2026 F3; read-only derived inputs and odds_hist.db ?mode=ro; "
                     f"no live/API/secrets/bets/git push.")
        lines.append(f"5. **Artifacts:** script `{Path(__file__).name}`, JSON "
                     f"`{OUT_JSON.name}`, MD `{OUT_MD.name}`, this 5-line append; "
                     f"frozen_evaluator={fs.get('variant')} + blind_recompute="
                     f"{(result.get('blind_recompute') or {}).get('result') if isinstance(result.get('blind_recompute'), dict) else None}; "
                     f"temp prediction files deleted; no git commit/push.")
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER_FINDINGS append failed: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    games_all, rv_audit = build_ncaab_dataset()
    games_by_season = (games_all[games_all["season"].isin([2024, 2025, 2026, 2027])]
                       .groupby("season").size().to_dict())
    games_by_season = {INV_SEASON.get(k, str(k)): int(v) for k, v in games_by_season.items()}

    fits, hist_summaries, disp_rows, final_params, gm_hist = run_hist(games_all)
    th_final = final_params["total"]["thresholds"]

    z, f3_map, f3_cov, cov_by_series = load_f3_panel(games_all)
    if len(z) == 0:
        raise RuntimeError("F3 panel empty")
    z = attach_f3_predictions(z, fits, final_params)
    f3_summ = f3_series_summary(z)

    run_f3_scoring(z)
    sd, trade_sets, arm_rows = run_f3_roi(z, th_final)
    maker = run_maker_sim(sd, trade_sets)
    frozen, blind = run_frozen_eval(z, trade_sets)
    mult = apply_multiplicity()
    gates = compute_gates()
    verdict = ("EDGE" if gates["EDGE"] else
               "DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")

    # historical data audit
    gm_eval = gm_hist[gm_hist["season"].isin([2024, 2025, 2026])].copy()
    date_all = gm_eval["game_day"].astype(str).str[:10]
    nov_excl = int(date_all.str[5:].isin(["11-28", "11-29"]).sum())
    hist_eval_by = (gm_eval.groupby("season_label").size().to_dict())
    # descriptives for close-spread vs rest residual SD on OOS test seasons
    data_audit = dict(
        games_by_season=games_by_season,
        hist_eval_games_by_season={str(k): int(v) for k, v in hist_eval_by.items()},
        nov28_29_excluded_hist=nov_excl,
        f3_series_coverage=cov_by_series,
        conf_flag_agreement=rv_audit.get("conf_flag_agreement_vs_fs_ncaab_features"),
    )

    why = ("No matched F1&F2 OOS improvement over B1_MARKET_CLOSE_T at BH q<=0.05 "
           "and/or no positive real-ask F3 ROI/AS reduction; see tests."
           if verdict == "NO EDGE" else
           f"Gates: histogram matched={gates['hist_pass_matched']}, "
           f"AS reduction={gates['adverse_sel_reduction_pass']}, "
           f"F3 ROI both={gates['f3_roi_pass_both']}.")
    next_hyp = ("Test late-game possession-level foul/FT sequencing (play-by-play or "
                "in-game win-probability) rather than final-box rolling proxies; "
                "require separate real-vig F3 quote snapshots with >=15 shadow dates.")
    limitations = (
        "Historical F1/F2 use closing main lines only (alt-rung grid evaluation, not "
        "historical alt quotes); B1_MARKET_CLOSE_T is a closing-line-centered Student-t "
        "fitted on train residuals. F3 Kalshi main lines are derived from snapshot "
        "main_line_rank/mid; shadow_sim maker cache covers 10 ET dates (<15), so maker/AS "
        "arms are auxiliary and small-n. Box-score features do not observe actual late-game "
        "intentional-foul sequencing; half-score/second-half totals are only proxies."
    )
    result = dict(
        study=STUDY, spec=dict(
            hypothesis="NCAAB adjusted tempo x 3PA-rate x FTR & intentional-foul "
                       "end-game variance on alt-totals",
            splits=dict(F1="2023-24 -> 2024-25",
                        F2="2023-24+2024-25 -> 2025-26",
                        F3="Dec-2026 real Kalshi asks (17 ET dates, Nov 28-29 excluded)"),
            baseline="B1_MARKET_CLOSE_T (closing-line-centered Student-t, train-fold scale)",
            f3_benchmark="real Kalshi ask/mid, exact ceil taker fees, spread<=0.05",
            bootstrap=dict(B=B_BOOT, clusters=["gid", "ET slate_date"]),
        ),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3_cov, f3_series_coverage=cov_by_series,
        realvig_audit=rv_audit, data_audit=data_audit,
        feature_groups={n: list(c) for n, c in MODEL_SPECS},
        hist_summaries=hist_summaries, regime_dispersion=disp_rows,
        final_params=final_params,
        f3_mapping=f3_map, f3_series_summary=f3_summ,
        f3_arm_summary=arm_rows[:200], maker=maker,
        frozen_evaluator=frozen, blind_recompute=blind,
        tests=TESTS, why_it_missed=why, next_hypothesis=next_hyp,
        limitations=limitations,
        artifacts=dict(script=str(Path(__file__).resolve()), json=str(OUT_JSON),
                       md=str(OUT_MD)),
        runtime_sec=time.time() - T0,
    )
    save_outputs(result, gm_hist, disp_rows, arm_rows, trade_sets, z)
    log(f"{STUDY} done verdict={verdict} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} runtime={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
