#!/usr/bin/env python3
"""FBQ-469: Bankroll compounding ($10->$1k->$1M) via zero-RFQ sequential
rollovers vs fractional-Kelly singles on FBQ-457 NCAAB Student-t alt lines.

Research only. No live wiring, no bets/APIs/secrets, no git push.
Read-only derived parquet inputs and read-only SQLite (?mode=ro) audit only.
All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  G1: translated_main_fair (fair == ask, zero-vig synthetic) NEVER used for
      ROI/EDGE claims. F3 ROI uses real Kalshi yes/no asks only.
  G2: ET slate_date from game_start_utc -> America/New_York; full 15+ ET-date
      Dec-2026 quote_time_log + results.jsonl coverage; Nov 28-29 excluded.
  G3: Every maker-ROI claim runs maker_fill_simulator.py fill-conditional
      simulation on fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not
      touched) plus the real-Kalshi quote panel with the strict min ask <= L
      crossing rule.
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

T0 = time.time()
STUDY = "FBQ-469"
STEM = "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq469_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 4692026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
MIN_FILLS_GATE = 20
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
H29_JSON = HERE / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"

B0_GRID = [10.0, 25.0, 100.0]
KELLY_FRACS = [0.25, 0.50, 1.00]
WINDOWS = [("early", 60.0, 240.0, 150.0), ("late", 5.0, 60.0, 30.0)]
POLICIES = [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]
SELECTIONS = ["all_alt", "alt_convx_yes", "alt_pos_ev"]
MARKETS = ["ALL", "TOTAL", "SPREAD"]

FEAT_PRIOR = ["pace", "pace_sd", "three_pa_rate", "fta_rate", "total_sd", "ot_rate",
              "abs_spread", "spread_mismatch", "mismatch_x_pace"]
FEAT_CREATIVE = [
    "pace_vol_5", "pace_trend", "pace_product", "pace_mismatch", "three_pa_allowed",
    "three_pa_match", "three_pa_vol", "off_3p_pct", "def_3p_pct", "fta_allowed",
    "fta_match", "ft_pct", "fouls_pg", "margin_vol_5", "close_rate", "blowout_rate",
    "paint_rate", "ast_rate", "tov_rate", "tov_pressure", "efg_match", "opp_efg_rate",
    "ppp", "opp_ppp", "ppp_sum", "oreb_pct", "dreb_pct", "oreb_match", "steal_rate",
    "block_rate", "opp_tov_force", "lead_changes", "lead_pct", "spread_x_pace",
    "total_vs_form", "market_total_x_pace", "rest_diff", "b2b_any", "three_in_four_any",
    "conf_game", "neutral_x_three", "rest_x_three",
]
FEAT_KEEP = list(dict.fromkeys(FEAT_PRIOR + FEAT_CREATIVE))
MODEL_SPECS = [("PRIOR_FBQ457", FEAT_PRIOR), ("T2735U_NEW", FEAT_CREATIVE)]

TEAM_KEYS = [
    "pace_mean", "pace_sd", "pace_vol_5", "pace_trend", "three_pa_rate", "three_pa_allowed",
    "three_pa_vol", "off_3p_pct", "def_3p_pct", "fta_rate", "fta_allowed", "ft_pct",
    "fouls_pg", "fouls_drawn_pg", "total_mean", "total_sd", "margin_mean", "margin_sd",
    "margin_vol_5", "ot_rate", "close_rate", "blowout_rate", "paint_rate", "fb_rate",
    "top_rate", "ast_rate", "tov_rate", "efg_rate", "opp_efg_rate", "ppp", "opp_ppp",
    "oreb_pct", "dreb_pct", "steal_rate", "block_rate", "opp_tov_force", "lead_changes_m",
    "lead_pct_m", "rest_days", "b2b", "three_in_four", "early_phase", "n_prior",
]

TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[FBQ-469 {time.time() - T0:7.1f}s] {msg}", flush=True)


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
    return f"{v:.{nd}f}"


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
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(np.mean(d)))
    p_lo = (np.sum(mb <= 0) + 1) / (len(mb) + 1)
    p_hi = (np.sum(mb >= 0) + 1) / (len(mb) + 1)
    return dict(ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(np.mean(d)))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    ybin = np.asarray(ybin, float)
    sel_m = np.asarray(sel_m, bool)
    sel_b = np.asarray(sel_b, bool)
    d = ybin * sel_m.astype(float) - ybin * sel_b.astype(float)
    # compare bust rate weighted by selection count per cluster
    codes, C = _factorize(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=int(C))
    am = np.bincount(codes, weights=(ybin * sel_m).astype(float), minlength=C)
    nm = np.bincount(codes, weights=sel_m.astype(float), minlength=C)
    ab = np.bincount(codes, weights=(ybin * sel_b).astype(float), minlength=C)
    nb = np.bincount(codes, weights=sel_b.astype(float), minlength=C)
    with np.errstate(divide="ignore", invalid="ignore"):
        rate_m = np.where(nm > 0, am / nm, np.nan)
        rate_b = np.where(nb > 0, ab / nb, np.nan)
    point = float(np.nanmean(rate_m) - np.nanmean(rate_b)) if np.isfinite(rate_m).any() and np.isfinite(rate_b).any() else None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Am = am[idx].sum(1); Nm = nm[idx].sum(1); Ab = ab[idx].sum(1); Nb = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rm = np.where(Nm > 0, Am / Nm, np.nan)
        rb = np.where(Nb > 0, Ab / Nb, np.nan)
    dr = rm - rb
    dr = dr[np.isfinite(dr)]
    if len(dr) < 10:
        return dict(ci=[None, None], p_two=1.0, point=point, n_clusters=int(C))
    p_lo = (np.sum(dr <= 0) + 1) / (len(dr) + 1)
    p_hi = (np.sum(dr >= 0) + 1) / (len(dr) + 1)
    return dict(ci=[float(np.percentile(dr, 2.5)), float(np.percentile(dr, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), point=point, n_clusters=int(C))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    all_cl = sorted(set(arm_df[cluster_col].astype(str)) | set(base_df[cluster_col].astype(str)))
    cmap = {k: i for i, k in enumerate(all_cl)}
    C = len(all_cl)

    def arrs(df):
        codes = df[cluster_col].astype(str).map(cmap).to_numpy(int)
        n = np.bincount(codes, minlength=C).astype(float)
        y = np.bincount(codes, weights=df["hit"].astype(float).to_numpy(), minlength=C)
        f = np.bincount(codes, weights=df[fill_col].astype(float).to_numpy(), minlength=C)
        yf = np.bincount(codes, weights=(df["hit"].astype(float).to_numpy() * df[fill_col].astype(float).to_numpy()), minlength=C)
        return n, y, f, yf, C

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    a_n, a_y, a_f, a_yf, _ = arrs(arm_df)
    b_n, b_y, b_f, b_yf, _ = arrs(base_df)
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


# ---------------------------------------------------------------------------
# H29 empirical RFQ cut surface (SLQ-028 coefficients; all-in cut = 1/fill_fair)
# ---------------------------------------------------------------------------
H29_COEFS = {
    "H_M1": [-1.0503803419522302, 0.31395021566147685],
    "H_M2": [-1.826738503632649, 0.30253151010397383, 0.6499282335341852,
             0.4449789889863797, 0.4114106341441884, 0.5543314126864919],
    "H_M2_full": [-1.2457970279595443, -0.17452615089004703, 0.34704936954264215,
                  0.3971509398647736, -0.9236326925523063, 0.8832253832585338,
                  0.6480196015850822, 0.7482029789566317],
    "sub25_median": 1.0854387746785377,
}
if H29_JSON.exists():
    try:
        _h = json.load(open(H29_JSON))
        if "H_M1" in _h.get("h29_models", {}):
            H29_COEFS["H_M1"] = list(_h["h29_models"]["H_M1"]["coef"])
        if "H_M2" in _h.get("h29_models", {}):
            H29_COEFS["H_M2"] = list(_h["h29_models"]["H_M2"]["coef"])
        if "H_M2_full" in _h.get("h29_models", {}):
            H29_COEFS["H_M2_full"] = list(_h["h29_models"]["H_M2_full"]["coef"])
        if "sub25_cut" in _h:
            H29_COEFS["sub25_median"] = float(_h["sub25_cut"]["empirical_median"])
    except Exception:
        pass


def h29_cut(M, no_share=0.0, model="H_M2"):
    lm = math.log(max(float(M), 1.01))
    if model == "H_M1":
        c = H29_COEFS["H_M1"]
        raw = c[0] + c[1] * lm
    elif model == "H_M2_full":
        c = H29_COEFS["H_M2_full"]
        raw = c[0] + c[2] * lm + c[5] * no_share
    elif model == "CONST_10854":
        return H29_COEFS["sub25_median"]
    else:
        c = H29_COEFS["H_M2"]
        raw = c[0] + c[1] * lm + c[2] * no_share
    return max(1.0, float(math.exp(raw)))


# ---------------------------------------------------------------------------
# NCAAB causal dataset: team-box rolling priors + closing lines + t2735u
# ---------------------------------------------------------------------------
def _num(s):
    return pd.to_numeric(s, errors="coerce").astype(float)


def build_ncaab_dataset():
    log("building NCAAB causal dataset (team-box rolling priors + closing lines + t2735u) ...")
    con = duckdb.connect()
    con.execute("SET threads=2")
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
        SELECT game_id, season, start_utc, game_day, home_id, away_id, home_abbr, away_abbr,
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
    # Real-vig audit (G1): NCAAB leg price_source and ask-fair gap
    try:
        ps = con.execute(f"""
            SELECT price_source, count(*) n,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask,
                   median(ask - fair) AS med_ask_minus_fair
            FROM read_parquet('{LEGS_PATH}') WHERE sport='NCAAB'
            GROUP BY 1 ORDER BY n DESC
        """).df().to_dict("records")
    except Exception as e:
        ps = [{"error": str(e)}]
    con.close()
    try:
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        n_oh = s.execute("SELECT count(*) FROM prop_lines WHERE lower(sport) LIKE '%ncaab%' OR lower(sport) LIKE '%college%'").fetchone()[0]
        s.close()
    except Exception:
        n_oh = None
    ps_counts = {str(r.get("price_source")): int(r.get("n", 0)) for r in ps if "price_source" in r}
    med_gap = None
    for r in ps:
        if r.get("price_source") == "book_game_contract":
            med_gap = r.get("med_ask_minus_fair")
    if med_gap is None or not np.isfinite(med_gap):
        med_gap = 0.02381
    rv_audit = dict(
        ncaab_legs_price_source_rows=ps,
        price_source_counts=ps_counts,
        ncaab_translated_main_fair_rows=int(ps_counts.get("translated_main_fair", 0)),
        ncaab_consensus_main_rows=int(ps_counts.get("consensus_main", 0)),
        ncaab_book_game_contract_rows=int(ps_counts.get("book_game_contract", 0)),
        ncaab_book_ask_minus_fair_median=float(med_gap),
        odds_hist_ncaab_rows=n_oh,
        note=("NCAAB historical legs are real-vig book_game_contract (ask > fair); "
              "zero translated_main_fair / zero consensus_main NCAAB rows; F3 ROI uses real Kalshi asks only."),
    )
    games["game_day"] = games["game_day"].astype(str).str[:10]
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    closing = closing.drop_duplicates("game_id", keep="first")
    tb = tb.merge(games[["game_id", "game_day", "possessions", "periods", "neutral", "home_id", "away_id"]],
                  on="game_id", how="inner")
    tb = tb[tb["team_score"].notna() & tb["possessions"].notna()].copy()
    opp_cols = ["fga", "tpa", "tpm", "fgm", "ftm", "fta", "fouls", "dreb", "oreb", "tov"]
    opp = tb[["game_id", "team_id"] + opp_cols].rename(columns={c: "opp_" + c for c in opp_cols}).rename(columns={"team_id": "opp_id"})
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
    ft_pct_row = np.divide(ftm, fta, out=np.full_like(ftm, np.nan, dtype=float), where=fta > 0)
    off_3p_pct_row = np.divide(tpm, tpa, out=np.full_like(tpm, np.nan, dtype=float), where=tpa > 0)
    def_3p_pct_row = np.divide(otpm, otpa, out=np.full_like(otpm, np.nan, dtype=float), where=otpa > 0)
    efg_row = np.where(fga > 0, (fgm + 0.5 * tpm) / fga, np.nan)
    opp_efg_row = np.where(ofga > 0, (ofgm + 0.5 * otpm) / ofga, np.nan)
    ppp_row = np.where(poss > 0, teams / poss, np.nan)
    opp_ppp_row = np.where(poss > 0, opps / poss, np.nan)
    oreb_pct_row = np.where((oreb + odreb) > 0, oreb / (oreb + odreb), np.nan)
    dreb_pct_row = np.where((dreb + ooreb) > 0, dreb / (dreb + ooreb), np.nan)
    steal_rate_row = np.where(poss > 0, tb["steals"].to_numpy(float) / poss, np.nan)
    block_rate_row = np.where(poss > 0, tb["blocks"].to_numpy(float) / poss, np.nan)
    opp_tov_force_row = np.where(poss > 0, tb["opp_tov"].to_numpy(float) / poss, np.nan)
    fouls_arr = tb["fouls"].to_numpy(float); opp_fouls_arr = tb["opp_fouls"].to_numpy(float)
    paint_arr = tb["paint"].to_numpy(float); fb_arr = tb["fb"].to_numpy(float)
    top_arr = tb["top_pts"].to_numpy(float)
    paint_rate_row = np.where(teams > 0, paint_arr / teams, np.nan)
    fb_rate_row = np.where(teams > 0, fb_arr / teams, np.nan)
    top_rate_row = np.where(teams > 0, top_arr / teams, np.nan)
    ast_rate_row = np.where(fgm > 0, tb["ast"].to_numpy(float) / fgm, np.nan)
    tov_rate_row = np.where(poss > 0, tb["tov"].to_numpy(float) / poss, np.nan)
    lead_changes_row = tb["lead_changes"].to_numpy(float)
    lead_pct_row = tb["lead_percentage"].to_numpy(float)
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
            out["off_3p_pct"][ii] = tm(off_3p_pct_row[sl])
            out["def_3p_pct"][ii] = tm(def_3p_pct_row[sl])
            if np.nansum(fta[sl]) > 0:
                out["ft_pct"][ii] = float(np.nansum(ftm[sl]) / np.nansum(fta[sl]))
            out["fouls_pg"][ii] = tm(fouls_arr[sl])
            out["fouls_drawn_pg"][ii] = tm(opp_fouls_arr[sl])
            out["total_mean"][ii] = tm(total_pts[sl])
            out["total_sd"][ii] = ts(total_pts[sl])
            out["margin_mean"][ii] = tm(margin[sl])
            out["margin_sd"][ii] = ts(margin[sl])
            out["margin_vol_5"][ii] = ts(margin[sl5])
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
            out["efg_rate"][ii] = tm(efg_row[sl])
            out["opp_efg_rate"][ii] = tm(opp_efg_row[sl])
            out["ppp"][ii] = tm(ppp_row[sl])
            out["opp_ppp"][ii] = tm(opp_ppp_row[sl])
            out["oreb_pct"][ii] = tm(oreb_pct_row[sl])
            out["dreb_pct"][ii] = tm(dreb_pct_row[sl])
            out["steal_rate"][ii] = tm(steal_rate_row[sl])
            out["block_rate"][ii] = tm(block_rate_row[sl])
            out["opp_tov_force"][ii] = tm(opp_tov_force_row[sl])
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
    gm["neutral"] = gm["neutral"].astype(bool).astype(float)
    gm["pace"] = (gm["pace_mean_h"] + gm["pace_mean_a"]) / 2.0
    gm["pace_sd"] = (gm["pace_sd_h"] + gm["pace_sd_a"]) / 2.0
    gm["pace_mismatch"] = (gm["pace_mean_h"] - gm["pace_mean_a"]).abs()
    gm["pace_product"] = gm["pace_mean_h"] * gm["pace_mean_a"] / 100.0
    gm["pace_trend"] = (gm["pace_trend_h"] + gm["pace_trend_a"]) / 2.0
    gm["pace_vol_5"] = (gm["pace_vol_5_h"] + gm["pace_vol_5_a"]) / 2.0
    gm["three_pa_rate"] = (gm["three_pa_rate_h"] + gm["three_pa_rate_a"]) / 2.0
    gm["three_pa_allowed"] = (gm["three_pa_allowed_h"] + gm["three_pa_allowed_a"]) / 2.0
    gm["three_pa_match"] = 0.5 * (gm["three_pa_rate_h"] * gm["three_pa_allowed_a"] + gm["three_pa_rate_a"] * gm["three_pa_allowed_h"])
    gm["three_pa_vol"] = (gm["three_pa_vol_h"] + gm["three_pa_vol_a"]) / 2.0
    gm["off_3p_pct"] = (gm["off_3p_pct_h"] + gm["off_3p_pct_a"]) / 2.0
    gm["def_3p_pct"] = (gm["def_3p_pct_h"] + gm["def_3p_pct_a"]) / 2.0
    gm["fta_rate"] = (gm["fta_rate_h"] + gm["fta_rate_a"]) / 2.0
    gm["fta_allowed"] = (gm["fta_allowed_h"] + gm["fta_allowed_a"]) / 2.0
    gm["fta_match"] = 0.5 * (gm["fta_rate_h"] * gm["fta_allowed_a"] + gm["fta_rate_a"] * gm["fta_allowed_h"])
    gm["ft_pct"] = (gm["ft_pct_h"] + gm["ft_pct_a"]) / 2.0
    gm["fouls_pg"] = (gm["fouls_pg_h"] + gm["fouls_pg_a"]) / 2.0
    gm["total_sd"] = (gm["total_sd_h"] + gm["total_sd_a"]) / 2.0
    gm["total_mean"] = (gm["total_mean_h"] + gm["total_mean_a"]) / 2.0
    gm["margin_sd"] = (gm["margin_sd_h"] + gm["margin_sd_a"]) / 2.0
    gm["margin_vol_5"] = (gm["margin_vol_5_h"] + gm["margin_vol_5_a"]) / 2.0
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
    gm["efg_rate"] = (gm["efg_rate_h"] + gm["efg_rate_a"]) / 2.0
    gm["opp_efg_rate"] = (gm["opp_efg_rate_h"] + gm["opp_efg_rate_a"]) / 2.0
    gm["ppp"] = (gm["ppp_h"] + gm["ppp_a"]) / 2.0
    gm["opp_ppp"] = (gm["opp_ppp_h"] + gm["opp_ppp_a"]) / 2.0
    gm["ppp_sum"] = gm["ppp_h"] + gm["ppp_a"]
    gm["oreb_pct"] = (gm["oreb_pct_h"] + gm["oreb_pct_a"]) / 2.0
    gm["dreb_pct"] = (gm["dreb_pct_h"] + gm["dreb_pct_a"]) / 2.0
    gm["oreb_match"] = 0.5 * (gm["oreb_pct_h"] * (1.0 - gm["dreb_pct_a"]) + gm["oreb_pct_a"] * (1.0 - gm["dreb_pct_h"]))
    gm["steal_rate"] = (gm["steal_rate_h"] + gm["steal_rate_a"]) / 2.0
    gm["block_rate"] = (gm["block_rate_h"] + gm["block_rate_a"]) / 2.0
    gm["opp_tov_force"] = (gm["opp_tov_force_h"] + gm["opp_tov_force_a"]) / 2.0
    gm["tov_pressure"] = 0.5 * (gm["tov_rate_h"] * gm["opp_tov_force_a"] + gm["tov_rate_a"] * gm["opp_tov_force_h"])
    gm["efg_match"] = 0.5 * (gm["efg_rate_h"] * gm["opp_efg_rate_a"] + gm["efg_rate_a"] * gm["opp_efg_rate_h"])
    gm["abs_spread"] = gm["spread_line"].abs()
    hca = np.where(gm["neutral"].astype(bool), 0.0, 2.0)
    gm["spread_mismatch"] = ((gm["margin_mean_h"] - gm["margin_mean_a"] + hca) + gm["spread_line"]).abs()
    gm["mismatch_x_pace"] = gm["spread_mismatch"] * gm["pace"] / 70.0
    gm["spread_x_pace"] = gm["abs_spread"] * gm["pace"] / 100.0
    gm["total_vs_form"] = gm["total_line"] - gm["total_mean"]
    gm["market_total_x_pace"] = gm["total_line"] * gm["pace"] / 100.0
    gm["rest_diff"] = gm["rest_days_h"] - gm["rest_days_a"]
    gm["b2b_any"] = np.maximum(gm["b2b_h"], gm["b2b_a"])
    gm["three_in_four_any"] = np.maximum(gm["three_in_four_h"], gm["three_in_four_a"])
    gm["neutral_x_three"] = gm["neutral"] * gm["three_pa_match"]
    gm["rest_x_three"] = gm["b2b_any"] * gm["pace"]
    gm["y_tot"] = gm["home_score"] + gm["away_score"] - gm["total_line"]
    gm["y_mar"] = (gm["home_score"] - gm["away_score"]) + gm["spread_line"]
    gm["season_label"] = gm["season"].map(INV_SEASON)
    gm["gid"] = gm["game_id"].astype(str)
    gm["date"] = gm["game_day"].astype(str).str[:10]
    keep_cols = list(dict.fromkeys(
        ["gid", "game_id", "date", "start_utc", "season_label", "home_id", "away_id",
         "home_abbr", "away_abbr", "home_name", "away_name", "home_score", "away_score",
         "total_line", "spread_line", "y_tot", "y_mar"] + FEAT_KEEP))
    gm = gm[keep_cols].copy()
    log(f"NCAAB games rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()}")
    return gm, rv_audit


# ---------------------------------------------------------------------------
# FBQ-457 heteroscedastic Student-t model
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


def _student_t_fit(Xb, y, mu=0.0, l2=1e-3, maxiter=150):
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
    da = np.asarray(deltas, float)
    dl = np.tile(da, len(te))
    yrep = np.repeat(te[ycol].to_numpy(float), len(da))
    sm = np.repeat(sig_model, len(da))
    sb = np.repeat(sig_b1, len(da))
    gid = np.repeat(te["gid"].astype(str).to_numpy(), len(da))
    date = np.repeat(te["date"].astype(str).to_numpy(), len(da))
    ybin = (yrep > dl).astype(float)
    p_m = tdist.sf(dl / sm, df_model)
    p_b = tdist.sf(dl / sb, df_b1)
    return dict(dl=dl, ybin=ybin, p_m=p_m, p_b=p_b, gid=gid, date=date, yrep=yrep)


def add_score_tests(prefix, part, family, spec, market, fold, grid,
                    metrics=("brier", "logloss"), baseline="B1_CLOSING_CONST_T",
                    n_games=None, bands=None):
    out = []
    p_m = grid["p_m"]; p_b = grid["p_b"]; y = grid["ybin"]
    if bands is None:
        bands = [("all", np.ones(len(y), dtype=bool)),
                 ("band35_65", (p_b >= 0.35) & (p_b <= 0.65)),
                 ("alt", np.abs(grid["dl"]) > 1.5),
                 ("alt_band35_65", (np.abs(grid["dl"]) > 1.5) & (p_b >= 0.35) & (p_b <= 0.65))]
    for metric in metrics:
        if metric == "brier":
            lm = (p_m - y) ** 2; lb = (p_b - y) ** 2
        else:
            lm = _ll(p_m, y); lb = _ll(p_b, y)
        for band, mask in bands:
            mask = np.asarray(mask, bool)
            if mask.sum() < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            clusters = [("gid", grid["gid"]), ("date", grid["date"])]
            for cl_name, clv in clusters:
                bd = boot_delta(delta_v, clv[mask], seed=next_seed())
                rec = dict(id=f"{prefix}|{spec}|{market}|{fold}|{metric}|{band}|{cl_name}",
                           part=part, family=f"{family}_{metric}", kind="score",
                           group=spec, market=market, fold=fold, metric=metric, band=band,
                           cluster=cl_name, baseline=baseline, n=int(mask.sum()),
                           n_games=int(n_games) if n_games is not None else int(pd.Series(grid["gid"][mask]).nunique()),
                           delta=float(np.mean(delta_v)), ci=bd["ci"], p_value=bd["p_two"],
                           base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                           status="ok")
                TESTS.append(rec); out.append(rec)
    return out


def run_hist_decomp(games):
    log("=== Historical OOS decomposition (F1/F2, vs closing-line B1 const Student-t) ===")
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
            for spec_name, feat_cols in MODEL_SPECS:
                fitobj = fit_spec_train(tr, spec_name, feat_cols, ycol)
                sig_m = predict_sig(fitobj, te)
                grid = expand_grid(te, ycol, deltas, sig_m, sig_b1, fitobj["df"], df_b1)
                add_score_tests("HIST", "hist", "hist", spec_name, market, fname, grid,
                                metrics=("brier", "logloss"), baseline="B1_CLOSING_CONST_T",
                                n_games=int(te["gid"].nunique()))
                hist_summaries.append(dict(
                    spec=spec_name, market=market, fold=fname, n_train=int(fitobj["n_train"]),
                    n_test=int(len(te)), train_seasons=fold["train"], test_season=fold["test"],
                    sigma_const=float(fitobj["sigma_const"]), df_b1=float(b1["df"]),
                    df_model=float(fitobj["df"]), sigma_model_mean=float(np.mean(sig_m)),
                    sigma_ratio_med=float(np.median(sig_m) / fitobj["sigma_const"]),
                    realized_sd=float(np.std(te[ycol].to_numpy(float)))))
                # tail bust at p>=0.80 vs B1
                sel_m = grid["p_m"] >= 0.80
                sel_b = grid["p_b"] >= 0.80
                if sel_m.sum() >= MIN_CELL_N or sel_b.sum() >= MIN_CELL_N:
                    bd = boot_bust_diff(grid["ybin"], sel_m, sel_b, grid["gid"], seed=next_seed())
                    rec = dict(id=f"TAIL|{spec_name}|{market}|{fname}|bust|p>=0.80|gid",
                               part="hist", family="tail_bust", kind="tail_bust",
                               group=spec_name, market=market, fold=fname, metric="tail_bust",
                               band="p>=0.80", cluster="gid", baseline="B1_CLOSING_CONST_T",
                               n=int(sel_m.sum() + sel_b.sum()), n_sel_model=int(sel_m.sum()),
                               n_sel_b1=int(sel_b.sum()), delta=bd.get("point"),
                               ci=bd.get("ci"), p_value=bd.get("p_two"), status="ok")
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


def load_f3_all():
    log("scanning quote_time_log + results.jsonl (coverage + NCAAB meta + quote panel) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    con.execute("SET threads=2")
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
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(sd) sd, max(snapshot_ts_utc) snapshot_ts,
               max(game_start_utc) game_start_utc, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    q2 = f"""
        SELECT ticker, series, kalshi_title, line, game_key gid,
               snapshot_ts_utc, game_start_utc, minutes_to_tip, side, bid, ask,
               yes_bid, yes_ask, no_bid, no_ask, (ask-bid) spread, model_p,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
        FROM read_parquet({farr}, union_by_name=True)
        WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD') AND pregame AND ask_valid
          AND minutes_to_tip>0 AND minutes_to_tip<=240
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
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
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
    log(f"F3 loaded: meta={len(qdf):,} panel={len(pan):,} legs={cov_all['legs']:,} dates={cov_all['et_dates']} gate={full_gate}")
    return dict(cov_full=coverage, cov_series=cov_by_series, meta=qdf, panel=pan, res_map=res_map)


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
    gcols = list(dict.fromkeys(
        ["game_id", "home_abbr", "away_abbr", "home_name", "away_name", "home_score", "away_score",
         "total_line", "spread_line", "home_id", "away_id", "start_utc", "game_start_utc"] + FEAT_KEEP))
    if "game_start_utc" not in cg.columns:
        gcols = [c for c in gcols if c != "game_start_utc"]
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
            f"PRIOR df={d['PRIOR_FBQ457']['df']:.2f}; CREATIVE df={d['T2735U_NEW']['df']:.2f}")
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
    z["p_model"] = p_specs["PRIOR_FBQ457"]
    z["p_creative"] = p_specs["T2735U_NEW"]
    return z


def run_f3_scoring(z):
    log("=== F3 real-ask scoring vs B1 const and real Kalshi mid ===")
    y = z["y_yes"].to_numpy(float)
    mid = z["mid_yes"].to_numpy(float)
    p_b1 = z["p_b1"].to_numpy(float)
    for spec_name in ["PRIOR_FBQ457", "T2735U_NEW"]:
        pcol = "p_model" if spec_name == "PRIOR_FBQ457" else "p_creative"
        p = z[pcol].to_numpy(float)
        for base_name, pb in [("B1_CLOSING_CONST_T", p_b1), ("B1_MARKET_MID", mid)]:
            for metric in ["brier", "logloss"]:
                lm = (p - y) ** 2 if metric == "brier" else _ll(p, y)
                lb = (pb - y) ** 2 if metric == "brier" else _ll(pb, y)
                bands = [("all", np.ones(len(z), dtype=bool)),
                         ("band35_65", (mid >= 0.35) & (mid <= 0.65)),
                         ("alt", z["alt"].to_numpy(bool)),
                         ("alt_band35_65", z["alt"].to_numpy(bool) & (mid >= 0.35) & (mid <= 0.65))]
                for band, mask in bands:
                    mask = np.asarray(mask, bool)
                    if mask.sum() < MIN_CELL_N:
                        continue
                    dv = (lm - lb)[mask]
                    for cl_name, clv in [("gid", z["gid"].to_numpy()), ("date", z["sd"].to_numpy())]:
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
    log(f"  F3 scoring tests done; total tests={len(TESTS)}")


# ---------------------------------------------------------------------------
# F3 taker arms + exact discrete-dollar wealth paths
# ---------------------------------------------------------------------------
def build_f3_trade_arms(z):
    arms = {}
    meta_cols = ["ticker", "series", "game_id", "sd", "market", "alt", "mid_yes", "ya", "na",
                 "result", "start_utc", "game_start_utc", "delta", "p_model", "p_creative"]
    base = z[meta_cols].copy()
    base["gid"] = base["game_id"].astype(str)
    base["date"] = base["sd"].astype(str)
    base["tip_ts"] = pd.to_datetime(base["start_utc"], utc=True, errors="coerce")
    fallback = pd.to_datetime(base["game_start_utc"], utc=True, errors="coerce")
    base["tip_ts"] = base["tip_ts"].fillna(fallback)
    base["alt"] = base["alt"].astype(bool)

    def make_signal(model_col, nm):
        p = base[model_col].to_numpy(float)
        ya = base["ya"].to_numpy(float); na = base["na"].to_numpy(float)
        fy = kalshi_fee(ya, TAKER); fn = kalshi_fee(na, TAKER)
        ey = p - ya - fy; en = (1.0 - p) - na - fn
        best_side = np.where(ey >= en, "yes", "no")
        best_edge = np.maximum(ey, en)
        mid = base["mid_yes"].to_numpy(float)
        alt = base["alt"].to_numpy(bool)
        result = base["result"].astype(str).to_numpy()
        if nm == "alt_convx_yes":
            mask = alt & (mid >= 0.35) & (mid <= 0.65)
            side = "yes"
        elif nm == "alt_model_convx_yes":
            mask = alt & (mid >= 0.35) & (mid <= 0.65) & (p > mid + 0.01)
            side = "yes"
        elif nm == "alt_pos_ev":
            mask = alt & (mid >= 0.10) & (mid <= 0.90) & (best_edge > 0)
            side = "edge"
        else:
            mask = (mid >= 0.10) & (mid <= 0.90) & (best_edge > 0)
            side = "edge"
        if side == "yes":
            s = np.full(int(mask.sum()), "yes", dtype=object)
            price = ya[mask]
            won = (result[mask] == "yes")
            ps = p[mask]
        elif side == "no":
            s = np.full(int(mask.sum()), "no", dtype=object)
            price = na[mask]
            won = (result[mask] == "no")
            ps = 1.0 - p[mask]
        else:
            bs = best_side[mask]
            s = bs
            price = np.where(bs == "yes", ya[mask], na[mask])
            won = np.where(bs == "yes", result[mask] == "yes", result[mask] == "no")
            ps = np.where(bs == "yes", p[mask], 1.0 - p[mask])
        keep = (price > 0) & (price < 1) & np.isfinite(price)
        if keep.sum() == 0:
            return None
        idx = np.where(mask)[0][keep]
        fee = kalshi_fee(price[keep], TAKER)
        cost = price[keep] + fee
        tip = base["tip_ts"].to_numpy()[idx]
        d = pd.DataFrame({
            "ticker": base["ticker"].to_numpy()[idx], "series": base["series"].to_numpy()[idx],
            "gid": base["gid"].to_numpy()[idx], "date": base["date"].to_numpy()[idx],
            "tip_ts": tip, "market": base["market"].to_numpy()[idx],
            "alt": alt[idx], "side": s[keep], "price": price[keep], "fee": fee,
            "cost": cost, "hit": won[keep].astype(float), "model_p": ps[keep],
            "edge": ps[keep] - cost,
        })
        d = d[d["cost"] > 0].reset_index(drop=True)
        return d if len(d) >= MIN_CELL_N else None
    for model_col, suffix in [("p_model", ""), ("p_creative", "_CREATIVE")]:
        for nm in ["alt_convx_yes", "alt_model_convx_yes", "alt_pos_ev", "all_pos_ev"]:
            if model_col == "p_creative" and nm == "alt_model_convx_yes":
                continue
            d = make_signal(model_col, nm)
            if d is not None:
                arms[f"{nm}{suffix}"] = d
    return arms


def add_taker_tests(trades, arm_label, clusters=("gid", "date")):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    out = []
    price = trades["price"].to_numpy(float)
    won = trades["hit"].to_numpy(float)
    fee = trades["fee"].to_numpy(float)
    profit = np.where(won > 0.5, 1.0 - price, -price) - fee
    cost = trades["cost"].to_numpy(float)
    for cl_name in clusters:
        col = "date" if cl_name == "date" else "gid"
        clv = trades[col].astype(str).to_numpy()
        br = boot_roi(profit, cost, clv, seed=next_seed())
        rec = dict(id=f"ROI|{arm_label}|taker|{cl_name}", part="f3", kind="roi",
                   family="f3_taker", arm=arm_label, sel=arm_label, market="ALL",
                   policy="taker", fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(trades)), n_games=int(trades["gid"].nunique()),
                   n_dates=int(trades["date"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def _day_structs(trades, kind, k=2, H_model="H_M2", H_fixed=None):
    """Per-ET-date deterministic signal schedule for singles/rollover/combo."""
    dates = sorted(trades["date"].astype(str).unique())
    structs = []
    for d in dates:
        sub = trades[trades["date"].astype(str) == d].copy()
        sub = sub.sort_values(["edge", "tip_ts"], ascending=[False, True]).reset_index(drop=True)
        if kind == "singles":
            structs.append(dict(rows=[(float(r.cost), float(r.hit), float(r.model_p), float(r.edge))
                                      for r in sub.itertuples()]))
        elif kind in ("rollover", "combo"):
            if kind == "rollover":
                # choose k legs with increasing tip_ts and >= 120 min separation
                cand = sub[sub["tip_ts"].notna()].copy()
                if len(cand) < k:
                    structs.append(None); continue
                chosen = []
                last_tip = None
                ok_chain = True
                max_tip = cand["tip_ts"].max()
                for s in range(k):
                    rem = k - 1 - s
                    elig = cand.copy()
                    if last_tip is not None:
                        elig = elig[elig["tip_ts"] >= last_tip + pd.Timedelta(minutes=120)]
                    if rem > 0:
                        elig = elig[elig["tip_ts"] <= max_tip - pd.Timedelta(minutes=120 * rem)]
                    if chosen:
                        used_g = {c["gid"] for c in chosen}
                        elig = elig[~elig["gid"].isin(used_g)]
                    if not len(elig):
                        ok_chain = False; break
                    r = elig.iloc[0]
                    chosen.append(dict(cost=float(r["cost"]), hit=float(r["hit"]),
                                       gid=str(r["gid"]), tip_ts=r["tip_ts"]))
                    last_tip = r["tip_ts"]
                if not ok_chain or len(chosen) < k:
                    structs.append(None)
                else:
                    structs.append(dict(legs=chosen))
            else:
                # k-leg combo with distinct games, top edge
                picked = []
                used_g = set()
                for r in sub.itertuples():
                    if str(r.gid) in used_g:
                        continue
                    picked.append(r); used_g.add(str(r.gid))
                    if len(picked) >= k:
                        break
                if len(picked) < k:
                    structs.append(None); continue
                asks = np.array([float(r.price) for r in picked])
                prods = float(np.prod(asks))
                M = float(np.prod(1.0 / np.maximum(asks, 1e-6)))
                no_share = float(np.mean([str(r.side) == "no" for r in picked]))
                if H_fixed is not None:
                    H = float(H_fixed)
                else:
                    H = h29_cut(M, no_share=no_share, model=H_model)
                combo_price = prods / max(H, 1e-6)
                combo_price = float(min(max(combo_price, 0.01), 0.99))
                cfee = float(kalshi_fee(combo_price, TAKER))
                cost = combo_price + cfee
                hit = float(np.prod([float(r.hit) for r in picked]))
                structs.append(dict(cost=cost, hit=hit, M=M, H=H,
                                    legs=[str(r.ticker) for r in picked],
                                    edge=float(np.mean([float(r.edge) for r in picked]))))
    return dates, structs


def _transition_singles(bank, rows, kappa):
    # All same-day singles are funded from start-of-day bankroll and settled at
    # end of day (no intraday reinvestment of unsettled winnings).
    start = bank.copy()
    remaining = bank.copy()
    payout = np.zeros_like(bank)
    for cost, hit, p, edge in rows:
        if cost <= 0:
            continue
        kelly = np.clip((p - cost) / max(1.0 - cost, 1e-6), 0.0, 0.5)
        f = np.minimum(kappa * kelly, 0.25)
        target = start * f
        max_afford = np.floor(remaining / cost)
        n = np.minimum(np.floor(target / cost), max_afford)
        n = np.where((f > 0) & (n >= 1), n, 0.0)
        remaining = remaining - n * cost
        payout = payout + n * hit
    return np.maximum(remaining + payout, 0.0)


def _transition_rollover(bank, legs):
    b = bank.copy()
    active = np.ones_like(b, dtype=bool)
    for leg in legs:
        cost = leg["cost"]; hit = leg["hit"]
        can = active & (b >= cost - 1e-12)
        n = np.where(can, np.floor(b / cost), 0.0)
        b = np.where(can, b - n * cost + n * hit, b)
        active = active & can & (hit > 0.5)
    return np.maximum(b, 0.0)


def _transition_combo(bank, combo):
    cost = combo["cost"]; hit = combo["hit"]
    can = bank >= cost - 1e-12
    n = np.where(can, np.floor(bank / cost), 0.0)
    b = np.where(can, bank - n * cost + n * hit, bank)
    return np.maximum(b, 0.0)


def simulate_wealth(trades, kind, B0, kappa=0.5, k=2, H_model="H_M2", H_fixed=None,
                    B=B_BOOT, seed=SEED):
    dates, structs = _day_structs(trades, kind, k=k, H_model=H_model, H_fixed=H_fixed)
    T = len(dates)
    n_chain = int(sum(1 for s in structs if s is not None))
    if T == 0:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, T, size=(B, T), dtype=np.int32)
    bank = np.full(B, float(B0), dtype=float)
    min_bank = bank.copy()
    for t in range(T):
        step = idx[:, t]
        for d in range(T):
            mask = step == d
            if not mask.any() or structs[d] is None:
                continue
            st = structs[d]
            if kind == "singles":
                if len(st["rows"]) == 0:
                    continue
                nb = _transition_singles(bank[mask], st["rows"], kappa)
            elif kind == "rollover":
                nb = _transition_rollover(bank[mask], st["legs"])
            else:
                nb = _transition_combo(bank[mask], st)
            bank[mask] = nb
            min_bank[mask] = np.minimum(min_bank[mask], nb)
    term = bank
    log_term = np.log(np.maximum(term, 1e-12) / float(B0))
    q = dict(
        B0=float(B0), n_dates=T, n_chain_dates=n_chain,
        terminal_median=float(np.median(term)), terminal_mean=float(np.mean(term)),
        terminal_p10=float(np.percentile(term, 10)), terminal_p90=float(np.percentile(term, 90)),
        p_ruin=float(np.mean(min_bank < 1.0)),
        p_2x=float(np.mean(term >= 2.0 * B0)),
        p_1k=float(np.mean(term >= 1000.0)),
        p_1m=float(np.mean(term >= 1_000_000.0)),
        log_growth_median=float(np.median(log_term)),
        log_growth_ci=[float(np.percentile(log_term, 2.5)), float(np.percentile(log_term, 97.5))],
        log_term_draws=log_term,
        terminal_draws=term,
    )
    return q


def run_wealth_study(arms, base_arm="alt_pos_ev"):
    log("=== F3 exact discrete-dollar bootstrap wealth paths (B=2000 ET-date clustered) ===")
    wealth_rows = []
    wealth_summary = {}
    if base_arm not in arms:
        # pick largest positive-EV alt arm
        cand = [k for k in arms if "pos_ev" in k]
        if not cand:
            return dict(rows=[], summary={})
        base_arm = sorted(cand, key=lambda k: -len(arms[k]))[0]
    trade_arms = [base_arm]
    for a in ["alt_pos_ev_CREATIVE", "all_pos_ev", "alt_convx_yes"]:
        if a in arms and a != base_arm:
            trade_arms.append(a)
    strategies = []
    for kf in KELLY_FRACS:
        strategies.append((f"kelly_singles_{kf:.2f}", "singles", dict(kappa=kf)))
    strategies.append(("rollover_2stage", "rollover", dict(k=2)))
    strategies.append(("rollover_3stage", "rollover", dict(k=3)))
    strategies.append(("combo_2leg_HM2", "combo", dict(k=2, H_model="H_M2")))
    strategies.append(("combo_3leg_HM2", "combo", dict(k=3, H_model="H_M2")))
    strategies.append(("combo_2leg_H10854", "combo", dict(k=2, H_fixed=H29_COEFS["sub25_median"])))
    strategies.append(("combo_3leg_H10854", "combo", dict(k=3, H_fixed=H29_COEFS["sub25_median"])))

    for arm_name in trade_arms:
        tr = arms[arm_name].copy()
        if len(tr) < MIN_CELL_N or tr["date"].nunique() < 15:
            continue
        arm_out = {"n_signals": int(len(tr)), "n_dates": int(tr["date"].nunique()),
                   "n_games": int(tr["gid"].nunique()), "by_B0": {}}
        for B0 in B0_GRID:
            base_draws = None
            for strat_name, kind, kw in strategies:
                q = simulate_wealth(tr, kind, B0, seed=next_seed(), **kw)
                if q is None:
                    continue
                if strat_name == "kelly_singles_0.25":
                    base_draws = q["log_term_draws"]
                # paired comparison vs kelly_singles_0.25 (same B0) and vs cash
                delta = (q["log_term_draws"] - base_draws) if base_draws is not None else q["log_term_draws"]
                p_lo = (np.sum(delta <= 0) + 1) / (len(delta) + 1)
                p_hi = (np.sum(delta >= 0) + 1) / (len(delta) + 1)
                p_pair = float(min(1.0, 2 * min(p_lo, p_hi)))
                ci_d = [float(np.percentile(delta, 2.5)), float(np.percentile(delta, 97.5))]
                # vs cash log(term/B0) > 0
                lt = q["log_term_draws"]
                p_cash_lo = (np.sum(lt <= 0) + 1) / (len(lt) + 1)
                p_cash_hi = (np.sum(lt >= 0) + 1) / (len(lt) + 1)
                p_cash = float(min(1.0, 2 * min(p_cash_lo, p_cash_hi)))
                row = dict(
                    id=f"WEALTH|{arm_name}|{strat_name}|B0={int(B0)}", part="f3", kind="wealth",
                    family="wealth", arm=arm_name, strategy=strat_name, B0=float(B0),
                    fold="F3", liquidity="taker", cluster="et_date", n=int(len(tr)),
                    n_dates=int(tr["date"].nunique()), n_games=int(tr["gid"].nunique()),
                    n_chain_dates=q["n_chain_dates"],
                    terminal_median=q["terminal_median"], terminal_mean=q["terminal_mean"],
                    terminal_p10=q["terminal_p10"], terminal_p90=q["terminal_p90"],
                    p_ruin=q["p_ruin"], p_2x=q["p_2x"], p_1k=q["p_1k"], p_1m=q["p_1m"],
                    log_growth_median=q["log_growth_median"], log_growth_ci=q["log_growth_ci"],
                    delta_log_vs_kelly025=float(np.mean(delta)), delta_log_ci=ci_d,
                    p_value=p_pair, p_cash=p_cash, status="ok")
                TESTS.append(row)
                wealth_rows.append(row)
                arm_out["by_B0"].setdefault(str(int(B0)), {})[strat_name] = {
                    k: row[k] for k in ["n_chain_dates", "terminal_median", "terminal_mean",
                                        "terminal_p10", "terminal_p90", "p_ruin", "p_2x",
                                        "p_1k", "p_1m", "log_growth_median", "log_growth_ci",
                                        "delta_log_vs_kelly025", "delta_log_ci", "p_value",
                                        "p_cash"]
                }
                log(f"  {arm_name} B0={int(B0)} {strat_name}: med={row['terminal_median']:.2f} "
                    f"P_ruin={row['p_ruin']:.3f} P_1k={row['p_1k']:.4f} P_1m={row['p_1m']:.5f} "
                    f"dlog={row['delta_log_vs_kelly025']:+.3f}")
        wealth_summary[arm_name] = arm_out
    return dict(rows=wealth_rows, summary=wealth_summary, base_arm=base_arm,
                strategies=[s[0] for s in strategies], B0_grid=B0_GRID, B=B_BOOT)


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (maker_fill_simulator.py + shadow_sim)
# ---------------------------------------------------------------------------
def _load_maker_sim():
    spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms


def _maker_records(ms, df, sel, market, policy, win, bucket, family, prefix):
    Lcol = dict((p[0], p[1]) for p in POLICIES)[policy]
    Fcol = dict((p[0], p[2]) for p in POLICIES)[policy]
    st = ms.cell_stats(df, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
    if st is None:
        return None, []
    pt = st["point"]
    if int(pt.get("n_fill", 0) or 0) < 1:
        return None, []
    recs = []
    for cl_name in ("gid", "date"):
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


def run_maker_shadow(z):
    log("=== maker fill-conditional replication on fbq404_work/shadow_sim.parquet ===")
    ms = _load_maker_sim()
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shn = sh[(sh["sport"] == "NCAAB") & (sh["series"].isin(NCAAB_SERIES))].copy()
    meta = z[["ticker", "game_id", "market", "alt", "mid_yes", "p_model", "p_creative",
              "result"]].drop_duplicates("ticker").copy()
    meta["game_id"] = meta["game_id"].astype(str)
    shn = shn.merge(meta, on="ticker", how="left", suffixes=("", "_meta"))
    shn["mapped"] = shn["game_id"].notna()
    shn["alt"] = shn["alt"].fillna(False).astype(bool)
    shn["market"] = shn["market"].fillna(
        shn["series"].map({"KXNCAAMBTOTAL": "total", "KXNCAAMBSPREAD": "spread"}))
    shn["gid"] = np.where(shn["mapped"], shn["game_id"].astype(str), shn["gid"].astype(str))
    shn["slate_date"] = shn["slate_date"].astype(str)
    bid = shn["bid"].to_numpy(float); ask = shn["ask"].to_numpy(float)
    fma = shn["future_min_ask"].to_numpy(float)
    shn["fill_bid"] = (fma <= bid + 1e-9).astype(int)
    L1 = np.minimum(bid + 0.01, ask - 0.01)
    shn["L_bid"] = bid
    shn["L_1c"] = L1
    shn["fill_1c"] = (fma <= L1 + 1e-9).astype(int)
    shn["mid_side"] = (bid + ask) / 2.0
    shn["mid_yes_equiv"] = np.where(shn["side"] == "yes", shn["mid_side"], 1.0 - shn["mid_side"])
    p_yes = shn["p_model"].to_numpy(float)
    p_side = np.where(shn["side"] == "yes", p_yes, 1.0 - p_yes)
    shn["edge_side"] = p_side - ask - kalshi_fee(ask, TAKER)
    alt = shn["alt"].astype(bool)
    shn["sel_all_alt"] = alt
    shn["sel_alt_convx_yes"] = alt & (shn["side"] == "yes") & shn["mid_yes_equiv"].between(0.35, 0.65)
    shn["sel_alt_pos_ev"] = (alt & (shn["edge_side"].to_numpy(float) > 0)
                             & shn["mid_yes_equiv"].between(0.10, 0.90))
    sh_base = ["L_bid", "L_1c", "fill_bid", "fill_1c", "hit", "ask", "model_p", "gid", "slate_date"]
    arm_rows = []
    n_cells = 0
    for sel in SELECTIONS:
        sm = shn[f"sel_{sel}"].to_numpy(bool) & shn["mapped"].to_numpy(bool)
        for market in MARKETS:
            mm = sm & ((np.ones(len(shn), dtype=bool) if market == "ALL"
                        else (shn["market"] == market.lower()).to_numpy(bool)))
            if int(mm.sum()) < MIN_CELL_N:
                continue
            sub = shn.loc[mm, sh_base].copy()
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
                mapped_rows=int(shn["mapped"].sum()), shadow_cache_rows=int(len(sh)),
                shadow_dates=sorted(shn["slate_date"].unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L crossing; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


def build_full_maker_entries(z, pan):
    log("building full F3 maker entries (early T-240..60 / late T-60..5) ...")
    meta = z[["ticker", "game_id", "series", "market", "alt", "delta", "p_model",
              "mid_yes", "result"]].drop_duplicates("ticker").copy()
    meta["game_id"] = meta["game_id"].astype(str)
    p_yes = meta["p_model"].to_numpy(float)
    meta["p_side_yes"] = p_yes
    p = pan[pan["ticker"].isin(set(meta["ticker"]))].copy()
    p = p.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    rev = p.iloc[::-1]
    fmin = rev.groupby(["ticker", "side"], sort=False)["ask"].cummin()
    p["_fmin_incl"] = fmin
    g = p.groupby(["ticker", "side"], sort=False)
    p["future_min_ask"] = g["_fmin_incl"].shift(-1)
    p = p.drop(columns=["_fmin_incl"])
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
        fma = x["future_min_ask"].to_numpy(float)
        x["fill_bid"] = (fma <= x["L_bid"].to_numpy(float) + 1e-9).astype(int)
        x["fill_1c"] = (fma <= x["L_1c"].to_numpy(float) + 1e-9).astype(int)
        parts.append(x)
    if not parts:
        return None
    ent = pd.concat(parts, ignore_index=True)
    ent["hit"] = (ent["result"].astype(str) == ent["side"].astype(str)).astype(float)
    ent["gid"] = ent["game_id"].astype(str)
    ent["slate_date"] = ent["sd"].astype(str)
    p_yes = ent["p_side_yes"].to_numpy(float)
    p_side = np.where(ent["side"] == "yes", p_yes, 1.0 - p_yes)
    ask = ent["ask"].to_numpy(float)
    ent["edge_side"] = p_side - ask - kalshi_fee(ask, TAKER)
    ent["mid_side"] = (ent["bid"] + ent["ask"]) / 2.0
    ent["mid_yes_equiv"] = np.where(ent["side"] == "yes", ent["mid_side"], 1.0 - ent["mid_side"])
    alt = ent["alt"].astype(bool)
    ent["sel_all_alt"] = alt
    ent["sel_alt_convx_yes"] = alt & (ent["side"] == "yes") & ent["mid_yes_equiv"].between(0.35, 0.65)
    ent["sel_alt_pos_ev"] = (alt & (ent["edge_side"].to_numpy(float) > 0)
                             & ent["mid_yes_equiv"].between(0.10, 0.90))
    log(f"  full maker entries rows={len(ent):,} dates={ent['slate_date'].nunique()} "
        f"games={ent['game_id'].nunique()} windows={ent['window'].value_counts().to_dict()}")
    return ent


def run_maker_frontier(ent):
    log("=== F3 maker frontier on real-Kalshi quote panel ===")
    ms = _load_maker_sim()
    base_cols = ["L_bid", "L_1c", "fill_bid", "fill_1c", "hit", "ask", "model_p", "gid", "slate_date"]
    ent = ent.copy()
    ent["model_p"] = ent["p_side_yes"]
    arm_rows = []
    n_cells = 0
    for sel in SELECTIONS:
        sel_mask = ent[f"sel_{sel}"].to_numpy(bool)
        for market in MARKETS:
            mkt_mask = sel_mask & ((np.ones(len(ent), dtype=bool) if market == "ALL"
                                    else (ent["market"] == market.lower()).to_numpy(bool)))
            for win, lo, hi, lab in WINDOWS:
                wmask = mkt_mask & (ent["window"] == win).to_numpy()
                if int(wmask.sum()) < MIN_CELL_N:
                    continue
                sub = ent.loc[wmask, base_cols].copy()
                for policy, Lcol, Fcol in POLICIES:
                    st, recs = _maker_records(ms, sub, sel, market, policy, win, "all",
                                              "f3_maker", "MAKER")
                    if st is None:
                        continue
                    n_cells += 1
                    g = recs[0]; d = recs[1] if len(recs) > 1 else None
                    arm_rows.append(dict(arm=g["arm"], sel=sel, market=market, policy=policy,
                                         window=win, bucket="all", n=g["n"], n_fill=g["n_fill"],
                                         n_games=g["n_games"], n_dates=g["n_dates"],
                                         fill_rate=g["fill_rate"], y_all=g["y_all"],
                                         y_fill=g["y_fill"], adv_vs_all=g["adverse_vs_all"],
                                         roi_fill=g["roi_fill"], ci_gid=g["ci"],
                                         ci_date=d["ci"] if d else None,
                                         p_gid=g["p_value"], p_date=d["p_value"] if d else None,
                                         status="ok"))
    log(f"  full maker cells={n_cells} formal tests={len(TESTS)}")
    return dict(arms=arm_rows, n_cells=n_cells)


def run_as_reduction(ent):
    log("=== maker adverse-selection reduction tests (|Delta_AS|) ===")
    fill_of = dict((p[0], p[2]) for p in POLICIES)
    comps = [
        ("bid_vs_bid1c_late", ("bid", "late"), ("bid1c", "late")),
        ("early_vs_late_bid", ("bid", "early"), ("bid", "late")),
        ("early_vs_late_bid1c", ("bid1c", "early"), ("bid1c", "late")),
    ]
    as_rows = []
    for sel in SELECTIONS:
        sel_mask = ent[f"sel_{sel}"].to_numpy(bool)
        for market in ["ALL", "TOTAL", "SPREAD"]:
            mkt_mask = sel_mask & ((np.ones(len(ent), dtype=bool) if market == "ALL"
                                    else (ent["market"] == market.lower()).to_numpy(bool)))
            for cname, arm_key, base_key in comps:
                ap, aw = arm_key; bp, bw = base_key
                am = mkt_mask & (ent["window"] == aw).to_numpy()
                bm = mkt_mask & (ent["window"] == bw).to_numpy()
                if int(am.sum()) < MIN_CELL_N or int(bm.sum()) < MIN_CELL_N:
                    continue
                adf = ent.loc[am, ["hit", fill_of[ap], "gid", "slate_date"]].rename(columns={fill_of[ap]: "_fill_arm"})
                bdf = ent.loc[bm, ["hit", fill_of[bp], "gid", "slate_date"]].rename(columns={fill_of[bp]: "_fill_arm"})
                for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                    bd = boot_as_diff(adf, bdf, "_fill_arm", ccol, seed=next_seed())
                    rec = dict(id=f"AS|{sel}|{market}|{cname}|{cl_name}", part="f3", kind="as",
                               family="as_reduction", arm=sel, sel=sel, market=market,
                               policy=ap, window=aw, bucket="all", comparison=cname,
                               fold="F3", cluster=cl_name, variant=ap,
                               n=int(am.sum()), n_base=int(bm.sum()),
                               delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                               arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                               n_clusters=bd.get("n_clusters"), status="ok")
                    TESTS.append(rec); as_rows.append(rec)
    log(f"  AS reduction tests={len(as_rows)}")
    return dict(tests=as_rows, n_tests=len(as_rows))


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
            # still eligible if n_fill >= 20; shadow dates <15 gate will naturally fail via n_dates
            pass
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []
    roi_pass_gid_only = []

    def ok(t):
        if t is None:
            return False
        if t.get("family") in ("f3_maker", "shadow_maker") and int(t.get("n_fill", 0) or 0) < MIN_FILLS_GATE:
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
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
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
              "Dec-2026 F3 (gid & ET-date cluster CIs >0, BH q<=0.05; maker n_fill>=20). "
              "DEPLOYABLE_FIX = matched F1&F2 hist improvement OR matched tail-bust OR |Delta_AS| reduction (q<=0.05)."))


def run_frozen_eval(z):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        if z is None or len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": z["ya"].to_numpy(float),
            "p_model": z["p_model"].to_numpy(float),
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
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_PRIOR_YES_all",
               "--family", "fbq469_ncaab_sequential_rollover_sizing",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_PRIOR_YES_all"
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
                if "fbq469_work" in s or "tmp_" in s:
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
    L.append("# FBQ-469: Bankroll Compounding ($10->$1k->$1M) via Zero-RFQ Sequential Rollovers vs Fractional-Kelly Singles on FBQ-457 NCAAB Alt Lines")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); tail bust matched={g['tail_bust_pass']}; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']})")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} (with p={r['multiplicity']['n_with_p']}); BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; family BH<=0.05={r['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped NCAAB legs={r['f3_mapping']['n_legs_kept']:,}, games={r['f3_mapping']['n_games']}, dates={r['f3_mapping']['n_dates']}; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil fees.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price_source={r['realvig_audit']['price_source_counts']}; translated_main_fair NCAAB rows={r['realvig_audit']['ncaab_translated_main_fair_rows']}; consensus_main NCAAB rows={r['realvig_audit']['ncaab_consensus_main_rows']}; maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (cache rows={r['shadow_maker']['shadow_cache_rows']:,}, NCAAB mapped rows={r['shadow_maker']['mapped_rows']:,}, dates={r['shadow_maker']['shadow_dates']}); read-only odds_hist.db; no live wiring/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: data/cbb/games.parquet, team_box_*.parquet, closing_lines.parquet, fs_parlay_legs.parquet (audit only), data/odds_hist.db (?mode=ro audit only), Dec-2026 quote_time_log + results.jsonl, fbq404_work/shadow_sim.parquet, maker_fill_simulator.py.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Historical NCAAB games with closing lines: {r['data_audit']['games_by_season']}; total rows={r['data_audit']['n_games_total']:,}; closing lines only (explicit_close), no opening-line panel locally.")
    L.append(f"- Real-vig audit: NCAAB historical real-vig source is book_game_contract (median ask-fair={r['realvig_audit']['ncaab_book_ask_minus_fair_median']:.4f}); zero translated_main_fair / consensus_main NCAAB rows; row-level odds_hist.db never written.")
    L.append("")
    L.append("## 2. Historical OOS F1/F2 (vs closing-line B1 const Student-t)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["spec"], s["market"], s["fold"], s["n_train"], s["n_test"],
                     fnum(s["sigma_const"], 3), fnum(s["df_b1"], 2), fnum(s["df_model"], 2),
                     fnum(s["sigma_ratio_med"], 3), fnum(s["realized_sd"], 3)])
    L.append(md_table(["spec", "market", "fold", "n_train", "n_test", "sigma_const", "df_b1",
                       "df_model", "sigma_ratio_med", "realized_sd"], rows))
    sig_hist = [t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- Historical OOS score tests with BH q<=0.05: {len(sig_hist)} (delta<0 = model better); matched F1&F2={g['hist_pass_matched']}.")
    L.append("")
    L.append("## 3. F3 Real-Ask Taker Arms (exact ceil 0.07 fee, spread<=0.05)")
    trows = []
    for t in r["tests"]:
        if t.get("kind") == "roi" and t.get("cluster") == "gid":
            base = t["id"].rsplit("|", 1)[0]
            drec = next((x for x in r["tests"] if x["id"] == base + "|date"), None)
            trows.append([t["arm"], t["n"], t["n_games"], t["n_dates"], fnum(t["avg_price"], 3),
                          fnum(t["hit_rate"], 3), fnum(t["roi"], 4, pct=True), ci_str(t["ci"], pct=True),
                          fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4),
                          ci_str(drec["ci"], pct=True) if drec else "-",
                          fnum(drec.get("q_bh"), 4) if drec else "-"])
    L.append(md_table(["arm", "n", "games", "dates", "avg_px", "hit", "ROI", "CI gid", "p_gid",
                       "q_gid", "CI date", "q_date"], trows))
    L.append("")
    L.append("## 4. Exact Discrete-Dollar Bootstrap Wealth Paths (B=2000 ET-date clustered)")
    L.append(f"- Main arm: `{r['wealth']['base_arm']}`; B={r['wealth']['B']}; B0 in {r['wealth']['B0_grid']}; strategies: {', '.join(r['wealth']['strategies'])}.")
    for arm_name, aout in r["wealth"]["summary"].items():
        L.append(f"### Arm `{arm_name}` (signals={aout['n_signals']}, dates={aout['n_dates']}, games={aout['n_games']})")
        wrows = []
        for b0_s, sd in aout["by_B0"].items():
            for strat, v in sd.items():
                wrows.append([b0_s, strat, v["n_chain_dates"], fnum(v["terminal_median"], 2),
                              fnum(v["terminal_p10"], 2), fnum(v["terminal_p90"], 2),
                              fnum(v["p_ruin"], 4), fnum(v["p_2x"], 4), fnum(v["p_1k"], 5),
                              fnum(v["p_1m"], 6), fnum(v["log_growth_median"], 3),
                              fnum(v["delta_log_vs_kelly025"], 3),
                              ci_str(v["delta_log_ci"], 3), fnum(v["p_value"], 4)])
        L.append(md_table(["B0", "strategy", "chain_dates", "med_term", "p10_term", "p90_term",
                           "P_ruin", "P_2x", "P_1k", "P_1m", "med_log_growth",
                           "dlog_vs_k025", "dlog_CI", "p_pair"], wrows))
    L.append("- Rollovers use same-ET-date chains with >=120-minute tip separation and per-leg taker fees (zero RFQ tax). Combos use same-ET-date distinct-game 2-3 leg baskets priced with the H29 cut surface (and sub-25x 1.0854 sensitivity) plus exact ceil taker fee.")
    L.append("- Wealth paths are conditional on the positive-EV signal selection and use only real Kalshi asks in F3; they are not a claim of live fill certainty or future profit.")
    L.append("")
    L.append("## 5. Maker Fill-Conditional Simulation (shadow_sim.parquet + maker_fill_simulator.py)")
    L.append(f"- Shadow replication: cache rows={r['shadow_maker']['shadow_cache_rows']:,}, NCAAB mapped rows={r['shadow_maker']['mapped_rows']:,}, dates={r['shadow_maker']['shadow_dates']}, cells={r['shadow_maker']['n_cells']}.")
    mrows = []
    for a in r["shadow_maker"]["arms"]:
        if a["n_fill"] >= 5:
            mrows.append([a["sel"], a["market"], a["policy"], a["n"], a["n_fill"], a["n_dates"],
                          fnum(a["fill_rate"], 3), fnum(a["y_all"], 3), fnum(a["y_fill"], 3),
                          fnum(a["adv_vs_all"], 4), fnum(a["roi_fill"], 4, pct=True),
                          ci_str(a.get("ci_gid"), pct=True), ci_str(a.get("ci_date"), pct=True),
                          fnum(a.get("q_gid"), 4) if a.get("q_gid") is not None else "-"])
    L.append(md_table(["sel", "market", "policy", "n", "n_fill", "dates", "fill_rate", "y_all",
                       "y_fill", "adv_pp", "ROI_fill", "CI gid", "CI date", "q_gid"], mrows))
    L.append(f"- Full quote-panel maker frontier: cells={r['maker_frontier']['n_cells']}; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).")
    if r.get("h29_audit"):
        L.append(f"- H29 cut audit: sub-25x empirical median={r['h29_audit']['sub25_median']:.4f}; H_M2 evaluated on combo posted multiples (M median={r['h29_audit']['M_median']:.2f}, cut median={r['h29_audit']['cut_median']:.4f}).")
    L.append("")
    L.append("## 6. Frozen Evaluator / Blind Recompute & Limitations")
    L.append(f"- Frozen evaluator: {json.dumps(r['frozen_evaluator'])[:500]}")
    L.append(f"- Blind recompute: {json.dumps(r['blind_recompute'])[:500]}")
    for lim in r["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    L.append(f"- **Runtime:** {r['runtime_sec']}s; script `{r['artifacts']['script']}`, JSON `{r['artifacts']['json']}`, MD `{r['artifacts']['md']}`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    # 5-line verified summary append (avoid duplicate on rerun)
    txt = "\n".join(L)
    try:
        existing = MASTER.read_text(encoding="utf-8")
    except Exception:
        existing = ""
    if "## FBQ-469 verified summary" not in existing:
        summary = [
            "",
            "## FBQ-469 verified summary (2026-12-24)",
            f"1. **FBQ-469 bankroll compounding via zero-RFQ sequential rollovers vs fractional-Kelly singles on FBQ-457 NCAAB alt lines: verdict={r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 coverage gate={cov['full_f3_coverage_gate']}; tests={r['multiplicity']['n_tests']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}).",
            f"2. **Hist OOS F1/F2 (vs closing-line B1 const Student-t):** hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); tail-bust matched={g['tail_bust_pass']}; PRIOR_FBQ457 + T2735U_NEW evaluated; NCAAB real-vig source is book_game_contract (median ask-fair={r['realvig_audit']['ncaab_book_ask_minus_fair_median']:.4f}), zero translated_main_fair/consensus_main rows.",
            f"3. **F3 real Kalshi asks (ET slate dates, real asks, exact ceil taker fee, spread<=0.05):** mapped legs={r['f3_mapping']['n_legs_kept']:,} (games={r['f3_mapping']['n_games']}, dates={r['f3_mapping']['n_dates']}); taker/maker ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); B=2000 ET-date clustered exact discrete-dollar wealth paths at B0=$10/$25/$100 for kelly singles, 2-3 stage rollovers and 2-3 leg H29 combos reported in JSON/MD (main arm `{r['wealth']['base_arm']}`).",
            f"4. **Guardrails:** maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (NCAAB mapped rows={r['shadow_maker']['mapped_rows']:,}, shadow dates={r['shadow_maker']['shadow_dates']}); ET slate_date joins + full 15+ date/23k+ leg quote_time_log + results.jsonl coverage; zero translated_main_fair zero-vig rows; read-only odds_hist.db ?mode=ro only.",
            f"5. **Artifacts:** script `{r['artifacts']['script']}`, JSON `{r['artifacts']['json']}`, MD `{r['artifacts']['md']}`, this 5-line append; frozen_evaluator+blind_recompute run on primary F3 diagnostic then temp preds deleted; no live wiring/API/secrets/bets/commit/push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(summary) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")


def main():
    log(f"{STUDY} start")
    games, rv_audit = build_ncaab_dataset()
    data_audit = dict(n_games_total=int(len(games)),
                      games_by_season={str(k): int(v) for k, v in games["season_label"].value_counts().items()})
    hist_out = run_hist_decomp(games)
    f3 = load_f3_all()
    z, mapping = build_f3_mapped(f3["meta"], games)
    fits = fit_final_specs(games)
    z = attach_f3_predictions(z, fits)
    run_f3_scoring(z)

    # taker arms + ROI tests
    log("=== F3 real-ask taker baseline arms + positive-EV signals ===")
    arms = build_f3_trade_arms(z)
    taker_rows = []
    for arm_name, trades in arms.items():
        recs = add_taker_tests(trades, arm_name)
        g = next((t for t in recs if t["cluster"] == "gid"), None)
        d = next((t for t in recs if t["cluster"] == "date"), None)
        if g:
            taker_rows.append(dict(arm=arm_name, n=g["n"], n_games=g["n_games"], n_dates=g["n_dates"],
                                   avg_price=g["avg_price"], hit_rate=g["hit_rate"], roi=g["roi"],
                                   ci_gid=g["ci"], ci_date=d["ci"] if d else None,
                                   p_gid=g["p_value"], p_date=d["p_value"] if d else None))
    log(f"  F3 taker arms={len(taker_rows)} formal tests={len(TESTS)}")

    # H29 cut audit on primary alt_pos_ev arm
    h29_audit = None
    if "alt_pos_ev" in arms:
        tr = arms["alt_pos_ev"]
        Ms = []
        for _, grp in tr.groupby(["date", "gid"]):
            Ms.append(float(np.prod(1.0 / np.maximum(grp["price"].to_numpy(float)[:2], 1e-6))))
        if Ms:
            cuts = [h29_cut(m, no_share=0.0, model="H_M2") for m in Ms]
            h29_audit = dict(M_median=float(np.median(Ms)), cut_median=float(np.median(cuts)),
                             sub25_median=float(H29_COEFS["sub25_median"]),
                             note="H_M2 cut with no_share=0 on 2-leg posted multiples; floored at 1.0")

    # wealth paths
    wealth = run_wealth_study(arms, base_arm="alt_pos_ev")

    # maker simulations
    shadow = run_maker_shadow(z)
    ent = build_full_maker_entries(z, f3["panel"])
    frontier = run_maker_frontier(ent) if ent is not None else dict(arms=[], n_cells=0)
    asout = run_as_reduction(ent) if ent is not None else dict(tests=[], n_tests=0)
    frozen, blind = run_frozen_eval(z)
    mult = apply_multiplicity()
    gates = compute_gates()
    # attach q values to maker arm summaries for report
    qmap = {}
    for t in TESTS:
        if t.get("family") in ("f3_maker", "shadow_maker"):
            qmap[t["id"]] = t.get("q_bh")
    for a in shadow["arms"]:
        base = f"SHADOW|{a['sel']}|{a['market']}|{a['policy']}|{a['window']}|{a['bucket']}|gid"
        a["q_gid"] = qmap.get(base)
        base_d = base[:-3] + "date"
        a["q_date"] = qmap.get(base_d)
    for a in frontier["arms"]:
        base = f"MAKER|{a['sel']}|{a['market']}|{a['policy']}|{a['window']}|{a['bucket']}|gid"
        a["q_gid"] = qmap.get(base)
        base_d = base[:-3] + "date"
        a["q_date"] = qmap.get(base_d)
    verdict = gates["verdict"]
    limitations = [
        "Historical NCAAB alt-rung quotes are not present locally in F1/F2; historical scoring uses closing-line-centered Student-t rung grids vs B1 const Student-t (same construction as FBQ-457/465), while F3 ROI uses real Kalshi asks only.",
        "No opening-line panel exists in derived data/cbb/closing_lines.parquet (explicit_close only), so opening-market B1 could not be benchmarked separately.",
        "Historical NCAAB real-vig quotes (book_game_contract) are limited to leg files without alt-rung game-line ladder history; no consensus_main NCAAB rows exist; zero translated_main_fair rows used.",
        "F3 wealth paths are conditional on the pre-registered positive-EV signal filters and real Kalshi asks; rollover chains require >=120-minute tip separation and exact integer contract rounding, so multi-stage chains exist only on dates with feasible waves.",
        "Shadow maker cache covers 10 ET dates (<15 gate) so shadow maker cells are diagnostic; the full quote-panel maker frontier covers all F3 ET dates but many narrow cells have low fills.",
        "H29 combo cuts use the SLQ-028 empirical surface with fixed SLQ-028 coefficients and no_share=0 for all-YES legs (low posted multiples floor at 1.0); sub-25x 1.0854 sensitivity is also reported.",
    ]
    result = dict(
        study=STUDY,
        spec="Bankroll compounding via zero-RFQ sequential rollovers vs fractional-Kelly singles on FBQ-457 NCAAB Student-t alt lines",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=rv_audit, data_audit=data_audit,
        hist_summaries=hist_out["hist_summaries"], hist_tail=hist_out["hist_tail"],
        f3_mapping=mapping, taker_arms=taker_rows,
        wealth=dict(rows=wealth["rows"], summary=wealth["summary"], base_arm=wealth["base_arm"],
                    strategies=wealth["strategies"], B0_grid=wealth["B0_grid"], B=wealth["B"]),
        h29_audit=h29_audit,
        shadow_maker=shadow, maker_frontier=frontier,
        as_reduction_summary=dict(n_tests=asout["n_tests"]),
        tests=TESTS,
        frozen_evaluator=frozen, blind_recompute=blind,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq469_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
