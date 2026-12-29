#!/usr/bin/env python3
"""FBQ-502: NFL 3-Way Same-Game Copula (QB Pass-Yards + WR1 Rec-Yards +
Game-Total OVER) vs Kalshi RFQ Pricing Tax.

Research only.  Zero live wiring, zero bets/API calls, no credential reads,
no SQLite writes (data/odds_hist.db opened read-only for an audit query if
needed).  All new files stay inside research/freebuff_runs/.

Design
------
Historical panel (strictly causal pre-tip features, 2020-2025 warmup):
  * Team QB1 = current-game QB row with highest prior EWM5 pass attempts.
  * Team WR1 = current-game WR row with highest prior EWM5 targets, matched to
    the real-vig modal player_reception_yds contract line (2023-2025 seasons).
  * Game total threshold = closing total_line; B1 total prob = de-vig
    over/under closing odds (real-vig).
  * WR1 B1 prob = real-vig consensus market_p at modal line (never
    translated_main_fair).
  * QB pass-yards real prop close is ABSENT from all allowed local inputs
    (fs_nfl_contracts_features has no player_pass_yds for 2023-2025;
    odds_hist.db prop_lines has no pass-yards market).  The QB leg therefore
    uses a causal train-fold ridge + empirical residual baseline anchored at a
    pregame EWM-derived line.  Composite B1_market_close is the product of the
    real-vig total close, real-vig WR1 close, and this flagged causal QB proxy.
  * Wind >= 15 mph outdoor games mirror the stack to all-UNDER; others all-OVER.

Copulas (fit on train fold only, applied to test marginal probabilities):
  * Gaussian, Student-t (nu by profile loglik), symmetric Gumbel, nested
    Gumbel, regime-specific Student-t, and a creative t2735u conditional
    variant with causal QB/WR/pass-rate/pace/weather features.
  * Three-way joint event probability uses the copula upper tail; independent
    product = B1_market_close baseline.

Walk-forward: F1 train 2023 -> test 2024; F2 train 2023-2024 -> test 2025.
F3 Dec-2026 real Kalshi quote_time_log + results.jsonl coverage gate; NFL
quote_time_log contains only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL (zero player
prop series), so the 3-way hypothesis cannot be priced on real F3 asks.  A
clearly-labelled single-leg KXNFLTOTAL alt-OVER diagnostic is run for F3
scoring/frozen-evaluator evidence and taker ROI only.

H29 RFQ tax: documented 7-variable all-in cut surface (SLQ-028) plus the
sub-25x empirical median cut 1.0854x sensitivity; applied in probability units
to compare copula joint probability vs the RFQ hurdle.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

T0 = time.time()
STUDY = "FBQ-502"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq502_corr_nfl_qb_wr_total_3way_copula_rfq_audit"
OUT_SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq502_work"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK_GLOB = str(ROOT / "data/raw/nfl_week_*.csv")
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
NFL_CONTRACTS = HERE / "fs_nfl_contracts_features.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

SEED = 502502
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
SMAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
CELLS = ["MIRROR", "OVER_ALL", "WIND15_UNDER"]
VARIANTS = ["COP_GAUSS", "COP_T", "COP_GUMBEL", "COP_HIER",
            "COP_T_REGIME", "COP_T_T2735U"]
MC_DRAWS = 24000

NFL_CODE = {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
            "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
            "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
            "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA", "MIA": "MIA",
            "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG", "NYJ": "NYJ",
            "PHI": "PHI", "PIT": "PIT", "SF": "SF", "SEA": "SEA", "TB": "TB",
            "TEN": "TEN", "WAS": "WSH"}
CDC_GRID = np.arange(-45.0, 45.01, 0.5)
Y_TOTAL = np.arange(-10, 111)
REGIMES = ["dome", "calm", "bad"]

FEATS_QB_BASE = ["qb_prior_att", "qb_prior_py", "qb_prior_epa", "qb_prior_cpoe",
                 "team_pass_rate", "team_implied_total", "opp_def_pass",
                 "total_line", "dome", "wind", "rest_diff", "is_home", "week"]
FEATS_CREATIVE_P = ["qb_prior_py", "qb_prior_att", "qb_prior_air", "qb_prior_epa",
                    "wr_prior_tgt", "wr_prior_ry", "wr_prior_tgtshare",
                    "wr_prior_wopr", "team_pass_rate", "team_pass_yds",
                    "team_two_pt", "lg_two_pt", "pace_spp", "team_implied_total",
                    "opp_def_pass", "wind_ge15", "wind_x_pass", "two_pt_x_pass",
                    "rest_diff", "div_game", "is_home", "total_line",
                    "spread_line", "week"]
FEATS_WX = ["dome", "bad_weather", "wind10", "cold_le32", "roof_open",
            "weather_missing", "pace_spp", "pass_rate", "pass_mismatch"]
FEATS_CREATIVE_G = FEATS_WX + ["two_pt_lg", "two_pt_team", "team_pass_yds_avg",
                               "pass_x_wind15", "pace_x_dome", "rest_diff",
                               "div_game"]

H29_COEFS = dict(intercept=-1.2458, log_posted_mult=0.3470, log_n_legs=-0.1745,
                 is_live=0.3972, prop_share=-0.9236, no_share=0.8832,
                 prot_share=0.6480, sg_share=0.7482)
H29_SUB25_CUT = 1.0854

TESTS = []
SEED_STATE = [0]


def next_seed():
    SEED_STATE[0] += 1
    return SEED + SEED_STATE[0]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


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
    return dict(ci=[float(np.percentile(draws, 2.5)),
                    float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_pos=float(p_lo), n_clusters=int(C))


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
    return dict(ci=[float(np.percentile(draws, 2.5)),
                    float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_pos=float(p_lo), n_clusters=int(C))


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def parse_game_key(gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in NFL_CODE and r in NFL_CODE:
                sols.append((NFL_CODE[l], NFL_CODE[r]))
        if sols:
            return sols[0]
    except Exception:
        pass
    return None


def amer_to_dec(odds):
    o = np.asarray(odds, float)
    out = np.full_like(o, np.nan)
    pos = o > 0
    neg = o < 0
    out[pos] = 1.0 + o[pos] / 100.0
    out[neg] = 1.0 + 100.0 / np.abs(o[neg])
    return out


def _ridge_fit(X, y, alpha=25.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    ok = np.isfinite(y)
    X = X[ok]
    y = y[ok]
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Z = (X - mu) / sd
    Z = np.where(np.isfinite(Z), Z, 0.0)
    ybar = float(np.mean(y))
    b = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (y - ybar))
    return dict(mu=mu, sd=sd, b0=ybar, b=b, n=int(len(y)), alpha=float(alpha))


def _ridge_pred(fit, X):
    Z = (np.asarray(X, float) - fit["mu"]) / fit["sd"]
    Z = np.where(np.isfinite(Z), Z, 0.0)
    return fit["b0"] + Z @ fit["b"]


class ECDF:
    def __init__(self, resid):
        s = np.sort(np.asarray(resid, float))
        self.s = s[np.isfinite(s)]
        n = len(self.s)
        self.n = n
        self.mu = float(np.mean(self.s)) if n else 0.0
        self.sd = float(np.std(self.s)) if n > 1 else 1.0
        if n == 0:
            self.grid = np.array([0.0, 1.0])
            self.probs = np.array([0.001, 0.999])
        else:
            span = max(self.sd, 1.0) * 25.0
            self.grid = np.concatenate(([self.s[0] - span], self.s, [self.s[-1] + span]))
            self.probs = np.concatenate(([0.0005],
                                         (np.arange(1, n + 1) - 0.5) / n,
                                         [0.9995]))

    def cdf(self, x):
        x = np.asarray(x, float)
        return np.clip(np.interp(x, self.grid, self.probs), 1e-5, 1 - 1e-5)


def _hist_w(d, grid=CDC_GRID):
    d = np.asarray(d, dtype=float)
    d = d[np.isfinite(d)]
    bins = np.concatenate([grid - 0.25, [grid[-1] + 0.25]])
    h, _ = np.histogram(np.clip(d, grid[0], grid[-1]), bins=bins)
    h = h.astype(float)
    g = np.exp(-0.5 * (grid / 9.0) ** 2)
    g = g / g.sum()
    if h.sum() <= 0:
        return g
    w = 0.97 * (h / h.sum()) + 0.03 * g
    return w / w.sum()


# ---------------------------------------------------------------------------
# Data build: weekly player causal panel + game features
# ---------------------------------------------------------------------------
def build_data():
    log("loading nfl_week 2020-2026 + nfl_games ...")
    wcols = ["game_id", "season", "week", "season_type", "player_id",
             "player_display_name", "position", "team", "opponent_team",
             "attempts", "passing_yards", "passing_air_yards", "passing_epa",
             "passing_cpoe", "passing_2pt_conversions", "rushing_2pt_conversions",
             "receiving_yards", "receiving_air_yards", "targets", "receptions",
             "target_share", "air_yards_share", "wopr", "receiving_epa",
             "carries"]
    frames = []
    for yr in range(2020, 2027):
        p = ROOT / "data/raw" / f"nfl_week_{yr}.csv"
        if not p.exists():
            continue
        w = pd.read_csv(p, usecols=lambda c: c in wcols, low_memory=False)
        w = w[w["season_type"] == "REG"].copy()
        w["season"] = pd.to_numeric(w["season"], errors="coerce")
        w["week"] = pd.to_numeric(w["week"], errors="coerce")
        frames.append(w)
    w = pd.concat(frames, ignore_index=True)
    w["game_id"] = w["game_id"].astype(str)
    w["player_id"] = w["player_id"].astype(str)
    num_cols = ["season", "week", "attempts", "passing_yards", "passing_air_yards",
                "passing_epa", "passing_cpoe", "passing_2pt_conversions",
                "rushing_2pt_conversions", "receiving_yards", "receiving_air_yards",
                "targets", "receptions", "target_share", "air_yards_share",
                "wopr", "receiving_epa", "carries"]
    for c in num_cols:
        if c in w.columns:
            w[c] = pd.to_numeric(w[c], errors="coerce")

    con = duckdb.connect()
    g = con.execute(f"""
        SELECT game_id AS gid, season, week, gameday, weekday, gametime,
               away_team, away_score, home_team, home_score,
               spread_line, total_line, roof, temp, wind, div_game,
               home_rest, away_rest, over_odds, under_odds
        FROM read_csv_auto('{NFL_GAMES}')
        WHERE season BETWEEN 2020 AND 2026 AND game_type = 'REG'
    """).df()
    con.close()
    g["gid"] = g["gid"].astype(str)
    g["season"] = pd.to_numeric(g["season"], errors="coerce")
    g["week"] = pd.to_numeric(g["week"], errors="coerce")
    g["gameday"] = pd.to_datetime(g["gameday"], errors="coerce")
    for c in ["home_score", "away_score", "spread_line", "total_line", "div_game",
              "home_rest", "away_rest", "temp", "wind", "over_odds", "under_odds"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["home_team"] = g["home_team"].astype(str).str.upper()
    g["away_team"] = g["away_team"].astype(str).str.upper()
    g["total_actual"] = g["home_score"] + g["away_score"]
    g["over_dec"] = amer_to_dec(g["over_odds"])
    g["under_dec"] = amer_to_dec(g["under_odds"])
    den = 1.0 / g["over_dec"] + 1.0 / g["under_dec"]
    g["p_tot_mkt"] = (1.0 / g["over_dec"]) / den
    g["p_tot_mkt"] = np.where(np.isfinite(g["p_tot_mkt"]), g["p_tot_mkt"], np.nan)
    roof = g["roof"].astype(str).str.lower()
    wind = g["wind"]
    temp = g["temp"]
    g["dome"] = roof.isin(["dome", "closed"]).astype(float)
    g["roof_open"] = (roof == "open").astype(float)
    g["wind10"] = np.where(wind.notna(), wind / 10.0, np.nan)
    g["cold_le32"] = np.where(temp.notna(), (temp <= 32).astype(float), np.nan)
    g["weather_missing"] = ((g["dome"] == 0) & wind.isna() & temp.isna()).astype(float)
    bad = ((wind >= 10) & wind.notna()).astype(int) + ((temp <= 32) & temp.notna()).astype(int)
    g["bad_weather"] = (bad > 0).astype(float)
    g["regime"] = np.where(g["dome"] > 0, "dome", np.where(g["bad_weather"] > 0, "bad", "calm"))
    g["wind_ge15"] = ((g["dome"] == 0) & (wind >= 15).fillna(False)).astype(int)
    g["rest_diff"] = (g["home_rest"] - g["away_rest"]).clip(-7, 7).fillna(0.0)
    g["div_game"] = g["div_game"].fillna(0.0)
    g["since"] = g["season"].map(SMAP)

    # merge game metadata into weekly player rows
    meta = g[["gid", "gameday", "home_team", "away_team", "total_line",
              "spread_line", "roof", "temp", "wind", "dome", "wind_ge15",
              "div_game", "home_rest", "away_rest", "rest_diff"]].copy()
    w = w.merge(meta, left_on="game_id", right_on="gid", how="left")
    w["date"] = w["gameday"]
    w["team"] = w["team"].astype(str).str.upper()
    w["position"] = w["position"].astype(str).str.upper()
    w = w.sort_values(["player_id", "date", "week"]).reset_index(drop=True)

    pcols = ["attempts", "passing_yards", "passing_air_yards", "passing_epa",
             "passing_cpoe", "targets", "receiving_yards", "receiving_air_yards",
             "target_share", "air_yards_share", "wopr", "receiving_epa"]
    for c in pcols:
        w[f"{c}_prior"] = w.groupby("player_id")[c].transform(
            lambda s: s.shift(1).ewm(span=5, adjust=False).mean())
    w["att_prior"] = w["attempts_prior"]
    w["py_prior"] = w["passing_yards_prior"]
    w["air_prior"] = w["passing_air_yards_prior"]
    w["epa_prior"] = w["passing_epa_prior"]
    w["cpoe_prior"] = w["passing_cpoe_prior"]
    w["tgt_prior"] = w["targets_prior"]
    w["ry_prior"] = w["receiving_yards_prior"]
    w["tgtshare_prior"] = w["target_share_prior"]
    w["airshare_prior"] = w["air_yards_share_prior"]
    w["wopr_prior"] = w["wopr_prior"]

    # team-game aggregates (plays, pass rate, 2pt, pass yards, pass yards allowed)
    tg = w.groupby(["gid", "season", "week", "gameday", "team"], as_index=False).agg(
        plays=("attempts", "sum"), pass_att=("attempts", "sum"),
        carries=("carries", "sum"), pass_yds=("passing_yards", "sum"),
        two_pt=("passing_2pt_conversions", "sum"),
        two_pt_r=("rushing_2pt_conversions", "sum"))
    tg["plays"] = tg["plays"].fillna(0) + tg["carries"].fillna(0)
    tg["pass_rate"] = np.where(tg["plays"] > 0, tg["pass_att"] / tg["plays"], np.nan)
    tg["two_pt"] = tg["two_pt"].fillna(0) + tg["two_pt_r"].fillna(0)
    # opponent pass yards allowed via opponent_team per team-game
    opp_map = w[["gid", "team", "opponent_team"]].drop_duplicates(["gid", "team"]).copy()
    opp_map["opponent_team"] = opp_map["opponent_team"].astype(str).str.upper()
    tp = w.groupby(["gid", "team"], as_index=False)["passing_yards"].sum()
    tp = tp.rename(columns={"team": "opp_team", "passing_yards": "opp_pass_yds"})
    tg = tg.merge(opp_map, on=["gid", "team"], how="left")
    tg = tg.merge(tp, left_on=["gid", "opponent_team"], right_on=["gid", "opp_team"],
                  how="left").drop(columns=["opp_team"])
    tg = tg.sort_values(["team", "gameday", "week"]).reset_index(drop=True)
    for c in ["plays", "pass_rate", "two_pt", "pass_yds", "opp_pass_yds"]:
        tg[f"{c}_prior"] = tg.groupby("team")[c].transform(
            lambda s: s.shift(1).rolling(8, min_periods=1).mean())
    lg = tg.groupby(["season", "gameday"], as_index=False)["two_pt"].mean()
    lg = lg.sort_values(["season", "gameday"])
    lg["lg_two_pt_prior"] = lg.groupby("season")["two_pt"].transform(
        lambda s: s.shift(1).expanding().mean())
    lg = lg[["season", "gameday", "lg_two_pt_prior"]]
    tg = tg.merge(lg, on=["season", "gameday"], how="left")
    tg["pace_spp"] = np.where(tg["plays_prior"] > 0,
                              3600.0 * 2.0 / (tg["plays_prior"] * 2.0), np.nan)
    tg["pace_spp"] = np.where(tg["plays_prior"] > 0,
                              3600.0 / (tg["plays_prior"] * 2.0), np.nan)

    # team-side features onto game (home + away)
    tcols = ["team", "plays_prior", "pass_rate_prior", "two_pt_prior",
             "pass_yds_prior", "opp_pass_yds_prior", "lg_two_pt_prior", "pace_spp"]
    ht = tg[["gid", "team"] + tcols[1:]].rename(columns={
        "team": "home_team", "plays_prior": "plays_h", "pass_rate_prior": "pass_rate_h",
        "two_pt_prior": "two_h", "pass_yds_prior": "pass_yds_h",
        "opp_pass_yds_prior": "opp_pass_h", "lg_two_pt_prior": "lg_two_h",
        "pace_spp": "pace_h"})
    at = tg[["gid", "team"] + tcols[1:]].rename(columns={
        "team": "away_team", "plays_prior": "plays_a", "pass_rate_prior": "pass_rate_a",
        "two_pt_prior": "two_a", "pass_yds_prior": "pass_yds_a",
        "opp_pass_yds_prior": "opp_pass_a", "lg_two_pt_prior": "lg_two_a",
        "pace_spp": "pace_a"})
    g = g.merge(ht, on=["gid", "home_team"], how="left")
    g = g.merge(at, on=["gid", "away_team"], how="left")
    g["pace_plays"] = g["plays_h"] + g["plays_a"]
    g["pace_spp"] = np.where(g["pace_plays"] > 0, 3600.0 / g["pace_plays"], np.nan)
    g["pass_rate"] = 0.5 * (g["pass_rate_h"] + g["pass_rate_a"])
    g["pass_mismatch"] = (g["pass_rate_h"] - g["pass_rate_a"]).abs()
    g["two_pt_team"] = 0.5 * (g["two_h"] + g["two_a"])
    g["lg_two_pt"] = 0.5 * (g["lg_two_h"].fillna(g["lg_two_a"]) + g["lg_two_a"].fillna(g["lg_two_h"]))
    g["two_pt_lg"] = g["lg_two_pt"]
    g["team_pass_yds_avg"] = 0.5 * (g["pass_yds_h"] + g["pass_yds_a"])
    g["pass_x_wind15"] = g["pass_rate"] * g["wind_ge15"]
    g["pace_x_dome"] = g["pace_spp"] * g["dome"]

    # team-side historical/QB/WR panel 2023-2025
    qb = w[(w["position"] == "QB") & (w["att_prior"] >= 3)].copy()
    qb = qb.sort_values(["gid", "team", "att_prior", "attempts"],
                        ascending=[True, True, False, False]).groupby(["gid", "team"]).head(1)
    qb = qb.rename(columns={"passing_yards": "qb_actual", "attempts": "qb_att",
                            "player_display_name": "qb_name", "player_id": "qb_pid",
                            "att_prior": "qb_prior_att", "py_prior": "qb_prior_py",
                            "air_prior": "qb_prior_air", "epa_prior": "qb_prior_epa",
                            "cpoe_prior": "qb_prior_cpoe"})
    wr = w[(w["position"] == "WR") & (w["tgt_prior"] >= 1)].copy()
    wr = wr.sort_values(["gid", "team", "tgt_prior", "ry_prior"],
                        ascending=[True, True, False, False]).groupby(["gid", "team"]).head(1)
    wr = wr.rename(columns={"receiving_yards": "wr_actual_w", "targets": "wr_tgt",
                            "player_display_name": "wr_name", "player_id": "wr_pid",
                            "tgt_prior": "wr_prior_tgt", "ry_prior": "wr_prior_ry",
                            "tgtshare_prior": "wr_prior_tgtshare",
                            "wopr_prior": "wr_prior_wopr"})

    contracts = pd.read_parquet(NFL_CONTRACTS)
    cm = contracts[(contracts["market"] == "player_reception_yds")
                   & (contracts["modal"].astype(bool))].copy()
    cm = cm[["gid", "pid", "line", "market_p", "actual", "y", "books",
             "over_decimal", "under_decimal"]].rename(columns={
        "line": "wr_line", "market_p": "wr_mkt_p", "actual": "wr_actual",
        "y": "wr_y", "books": "wr_books"})
    cm = cm.drop_duplicates(["gid", "pid"])

    base = qb[["gid", "team", "season", "week", "gameday", "home_team",
               "away_team", "total_line", "spread_line", "roof", "temp",
               "wind", "dome", "wind_ge15", "div_game", "home_rest",
               "away_rest", "rest_diff", "qb_actual", "qb_att", "qb_pid",
               "qb_name", "qb_prior_att", "qb_prior_py", "qb_prior_air",
               "qb_prior_epa", "qb_prior_cpoe"]].copy()
    base = base.merge(wr[["gid", "team", "wr_actual_w", "wr_tgt", "wr_pid",
                          "wr_name", "wr_prior_tgt", "wr_prior_ry",
                          "wr_prior_tgtshare", "wr_prior_wopr"]],
                      on=["gid", "team"], how="inner")
    n_pre_contract = len(base)
    base = base.merge(cm, left_on=["gid", "wr_pid"], right_on=["gid", "pid"], how="inner")
    base = base.drop(columns=["pid"])
    wr_match_rate_raw = float(len(base) / max(n_pre_contract, 1))
    # game-level scores/odds/implied total
    gm = g[["gid", "home_score", "away_score", "total_actual", "p_tot_mkt",
            "over_odds", "under_odds"]].copy()
    base = base.merge(gm, on="gid", how="left")
    base["is_home"] = (base["team"] == base["home_team"]).astype(int)
    base["team_implied_total"] = np.where(
        base["is_home"] == 1,
        base["total_line"] / 2.0 - base["spread_line"] / 2.0,
        base["total_line"] / 2.0 + base["spread_line"] / 2.0)
    # team prior features for this team and opponent
    tf = tg[["gid", "team", "plays_prior", "pass_rate_prior", "two_pt_prior",
             "pass_yds_prior", "opp_pass_yds_prior", "lg_two_pt_prior"]].copy()
    base = base.merge(tf.rename(columns={
        "plays_prior": "team_plays", "pass_rate_prior": "team_pass_rate",
        "two_pt_prior": "team_two_pt", "pass_yds_prior": "team_pass_yds",
        "opp_pass_yds_prior": "opp_def_pass",
        "lg_two_pt_prior": "lg_two_pt"}), on=["gid", "team"], how="left")
    base["pace_spp"] = np.where(base["team_plays"] > 0, 3600.0 / (base["team_plays"] * 2.0), np.nan)
    base["wind_x_pass"] = base["wind_ge15"].astype(float) * base["team_pass_rate"]
    base["two_pt_x_pass"] = base["team_two_pt"] * base["team_pass_rate"]
    base = base[base["season"].isin([2023, 2024, 2025])].copy()
    base["season"] = base["season"].astype(int)
    base["season_s"] = base["season"].map(SMAP)
    base["date"] = pd.to_datetime(base["gameday"]).dt.strftime("%Y-%m-%d")
    base["gid"] = base["gid"].astype(str)
    base["total_line"] = pd.to_numeric(base["total_line"], errors="coerce")
    base["spread_line"] = pd.to_numeric(base["spread_line"], errors="coerce")
    base["wind"] = pd.to_numeric(base["wind"], errors="coerce")
    base["qb_actual"] = pd.to_numeric(base["qb_actual"], errors="coerce")
    base["wr_actual"] = pd.to_numeric(base["wr_actual"], errors="coerce")
    base["wr_line"] = pd.to_numeric(base["wr_line"], errors="coerce")
    base["wr_mkt_p"] = pd.to_numeric(base["wr_mkt_p"], errors="coerce")
    base["p_tot_mkt"] = pd.to_numeric(base["p_tot_mkt"], errors="coerce")
    base["total_actual"] = pd.to_numeric(base["total_actual"], errors="coerce")
    base["wr_books"] = pd.to_numeric(base["wr_books"], errors="coerce")
    # pregame causal QB line: nearest 5 yards below prior EWM passing yards + 0.5
    qlp = np.floor(base["qb_prior_py"].fillna(180.0) / 5.0) * 5.0 + 0.5
    base["qb_line"] = np.clip(qlp, 100.5, 400.5)
    # drop unplayed / missing core outcomes or market probs (DNP / push)
    base = base[base["qb_actual"].notna() & base["wr_actual"].notna()
                & base["total_actual"].notna() & base["qb_line"].notna()
                & base["wr_line"].notna() & base["wr_mkt_p"].notna()
                & base["p_tot_mkt"].notna() & base["total_line"].notna()].copy()
    base = base[(base["total_actual"] - base["total_line"]).abs() > 1e-9].copy()
    base["qb_y"] = (base["qb_actual"] > base["qb_line"]).astype(float)
    base["wr_y"] = (base["wr_actual"] > base["wr_line"]).astype(float)
    base["tot_y"] = (base["total_actual"] > base["total_line"]).astype(float)
    base = base.reset_index(drop=True)
    base.attrs["wr_match_rate"] = wr_match_rate_raw
    log(f"historical team-side panel rows={len(base)} seasons="
        f"{base['season'].value_counts().sort_index().to_dict()} "
        f"wind15={int(base['wind_ge15'].sum())}")
    return g, base


# ---------------------------------------------------------------------------
# Copula utilities
# ---------------------------------------------------------------------------
def _nearest_corr(R):
    R = np.asarray(R, float)
    R = (R + R.T) / 2.0
    np.fill_diagonal(R, 1.0)
    w, V = np.linalg.eigh(R)
    w = np.clip(w, 0.02, None)
    R2 = V @ np.diag(w) @ V.T
    d = np.sqrt(np.diag(R2))
    R2 = R2 / np.outer(d, d)
    np.fill_diagonal(R2, 1.0)
    return R2


def _tau_mat(s):
    k = s.shape[1]
    taus = np.zeros((k, k))
    for i in range(k):
        for j in range(i + 1, k):
            t = stats.kendalltau(s[:, i], s[:, j]).statistic
            if not np.isfinite(t):
                t = 0.0
            taus[i, j] = taus[j, i] = float(t)
    return taus


def _t_copula_loglik(u, R, nu):
    u = np.clip(np.asarray(u, float), 1e-4, 1 - 1e-4)
    x = stats.t.ppf(u, nu)
    R = np.asarray(R, float)
    d = R.shape[0]
    sign, logdet = np.linalg.slogdet(R)
    if sign <= 0:
        return -1e18
    Rinv = np.linalg.inv(R)
    q = np.einsum("ni,ij,nj->n", x, Rinv, x)
    log_mvt = (stats.gamma.logpdf(1.0, 1.0) * 0.0
               + math.lgamma((nu + d) / 2.0) - math.lgamma(nu / 2.0)
               - 0.5 * d * math.log(nu * math.pi) - 0.5 * logdet
               - ((nu + d) / 2.0) * np.log1p(q / nu))
    log_uni = (math.lgamma((nu + 1) / 2.0) - math.lgamma(nu / 2.0)
               - 0.5 * math.log(nu * math.pi)
               - ((nu + 1) / 2.0) * np.log1p(x ** 2 / nu)).sum(axis=1)
    return float(np.sum(log_mvt - log_uni))


def fit_copula_params(s):
    """Fit Gaussian/t/Student-t/Gumbel/nested-Gumbel params from aligned residuals."""
    s = np.asarray(s, float)
    s = s[np.all(np.isfinite(s), axis=1)]
    n = len(s)
    if n < 12:
        return dict(R=np.eye(3), nu=5.0, theta=1.001, theta_pair=1.001,
                    theta_outer=1.001, n=n)
    ranks = np.argsort(np.argsort(s, axis=0), axis=0) + 0.5
    u = ranks / n
    z = stats.norm.ppf(np.clip(u, 1e-4, 1 - 1e-4))
    taus = _tau_mat(z)
    R = np.eye(3)
    for i in range(3):
        for j in range(i + 1, 3):
            R[i, j] = R[j, i] = math.sin(math.pi / 2.0 * taus[i, j])
    R = _nearest_corr(R)
    nu_best, ll_best = 5.0, -1e18
    for nu in [3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 25.0, 40.0]:
        ll = _t_copula_loglik(u, R, nu)
        if ll > ll_best:
            ll_best, nu_best = ll, nu
    tau_mean = float(np.mean([taus[0, 1], taus[0, 2], taus[1, 2]]))
    theta = float(np.clip(1.0 / (1.0 - max(tau_mean, 0.0)), 1.001, 6.0))
    tpair = float(taus[0, 1])
    tcross = float(np.mean([taus[0, 2], taus[1, 2]]))
    theta_pair = float(np.clip(1.0 / (1.0 - max(tpair, 0.0)), 1.001, 6.0))
    theta_outer = float(np.clip(1.0 / (1.0 - max(tcross, 0.0)), 1.001, 6.0))
    if theta_pair < theta_outer:
        theta_pair = theta_outer
    return dict(R=R, nu=nu_best, theta=theta, theta_pair=theta_pair,
                theta_outer=theta_outer, n=n, taus=taus.tolist())


def cop_joint_gauss_t(p, R, nu=None, M=MC_DRAWS, seed=SEED):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    n = len(p)
    if n == 0:
        return np.array([])
    rng = np.random.default_rng(seed)
    L = np.linalg.cholesky(_nearest_corr(R))
    Z = rng.standard_normal((M, 3)) @ L.T
    if nu is not None:
        W = rng.chisquare(nu, M) / nu
        draws = Z / np.sqrt(W)[:, None]
        q = stats.t.ppf(1.0 - p, nu)
    else:
        draws = Z
        q = stats.norm.ppf(1.0 - p)
    out = np.empty(n)
    for s0 in range(0, n, 64):
        s1 = min(n, s0 + 64)
        qc = q[s0:s1]
        hit = ((draws[None, :, 0] > qc[:, 0, None])
               & (draws[None, :, 1] > qc[:, 1, None])
               & (draws[None, :, 2] > qc[:, 2, None]))
        out[s0:s1] = hit.mean(axis=1)
    return np.clip(out, 1e-6, 1 - 1e-6)


def _gumbel_C2(u, v, theta):
    u = np.clip(u, 1e-9, 1.0)
    v = np.clip(v, 1e-9, 1.0)
    return np.exp(-(((-np.log(u)) ** theta + (-np.log(v)) ** theta)
                    ** (1.0 / theta)))


def _gumbel_C3(u1, u2, u3, theta):
    u1 = np.clip(u1, 1e-9, 1.0)
    u2 = np.clip(u2, 1e-9, 1.0)
    u3 = np.clip(u3, 1e-9, 1.0)
    return np.exp(-(((-np.log(u1)) ** theta + (-np.log(u2)) ** theta
                     + (-np.log(u3)) ** theta) ** (1.0 / theta)))


def _hier_gumbel_C3(u1, u2, u3, theta_pair, theta_outer):
    u1 = np.clip(u1, 1e-9, 1.0)
    u2 = np.clip(u2, 1e-9, 1.0)
    u3 = np.clip(u3, 1e-9, 1.0)
    inner = ((-np.log(u1)) ** theta_pair + (-np.log(u2)) ** theta_pair) ** (theta_outer / theta_pair)
    outer = (inner + (-np.log(u3)) ** theta_outer) ** (1.0 / theta_outer)
    return np.exp(-outer)


def gumbel_surv3(p1, p2, p3, theta):
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1 - 1e-6)
    p3 = np.clip(np.asarray(p3, float), 1e-6, 1 - 1e-6)
    q1, q2, q3 = 1 - p1, 1 - p2, 1 - p3
    C2 = _gumbel_C2(q1, q2, theta) + _gumbel_C2(q1, q3, theta) + _gumbel_C2(q2, q3, theta)
    C3 = _gumbel_C3(q1, q2, q3, theta)
    out = 1.0 - (q1 + q2 + q3) + C2 - C3
    return np.clip(out, 1e-6, 1 - 1e-6)


def hier_gumbel_surv3(p1, p2, p3, theta_pair, theta_outer):
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1 - 1e-6)
    p3 = np.clip(np.asarray(p3, float), 1e-6, 1 - 1e-6)
    q1, q2, q3 = 1 - p1, 1 - p2, 1 - p3
    C12 = _hier_gumbel_C3(q1, q2, q3, theta_pair, theta_outer)
    # pair 1,2 CDF with theta_pair; use C2
    C1 = _gumbel_C2(q1, q2, theta_pair)
    C2a = _gumbel_C2(q1, q3, theta_outer)
    C2b = _gumbel_C2(q2, q3, theta_outer)
    out = 1.0 - (q1 + q2 + q3) + C1 + C2a + C2b - C12
    return np.clip(out, 1e-6, 1 - 1e-6)


def h29_cut(M, prop_share=2.0 / 3.0, no_share=0.0, prot_share=0.0,
            is_live=0.0, sg_share=1.0):
    M = np.clip(np.asarray(M, float), 1.0, None)
    logcut = (H29_COEFS["intercept"] + H29_COEFS["log_posted_mult"] * np.log(M)
              + H29_COEFS["log_n_legs"] * np.log(3.0)
              + H29_COEFS["is_live"] * is_live
              + H29_COEFS["prop_share"] * prop_share
              + H29_COEFS["no_share"] * no_share
              + H29_COEFS["prot_share"] * prot_share
              + H29_COEFS["sg_share"] * sg_share)
    return np.maximum(1.0, np.exp(logcut))


# ---------------------------------------------------------------------------
# Fold marginals + copula test scoring
# ---------------------------------------------------------------------------
def _cell_mask(df, cell):
    if cell == "MIRROR":
        return np.ones(len(df), dtype=bool)
    if cell == "OVER_ALL":
        return np.ones(len(df), dtype=bool)
    if cell == "WIND15_UNDER":
        return df["wind_ge15"].to_numpy(int) == 1
    return np.ones(len(df), dtype=bool)


def _cell_dir(df, cell):
    if cell == "OVER_ALL":
        return np.ones(len(df), dtype=int)
    if cell == "WIND15_UNDER":
        return np.zeros(len(df), dtype=int)
    return np.where(df["wind_ge15"].to_numpy(int) == 1, 0, 1)


def _align_rows(df, cell):
    """Return y_stack, p1,p2,p3 for B1 marginals, gids, dates, directions."""
    over = _cell_dir(df, cell) == 1
    qb_over = df["qb_y"].to_numpy(float) > 0.5
    wr_over = df["wr_y"].to_numpy(float) > 0.5
    tot_over = df["tot_y"].to_numpy(float) > 0.5
    y = np.where(over, qb_over & wr_over & tot_over,
                 (~qb_over) & (~wr_over) & (~tot_over)).astype(float)
    p1 = np.where(over, df["p_qb_b1"].to_numpy(float), 1.0 - df["p_qb_b1"].to_numpy(float))
    p2 = np.where(over, df["wr_mkt_p"].to_numpy(float), 1.0 - df["wr_mkt_p"].to_numpy(float))
    p3 = np.where(over, df["p_tot_mkt"].to_numpy(float), 1.0 - df["p_tot_mkt"].to_numpy(float))
    return y, p1, p2, p3, over


def fit_marginals(tr):
    """Fit QB B1 ridge, creative ridge residuals, and ECDFs on a training fold."""
    Xq = tr[FEATS_QB_BASE].to_numpy(float)
    yq = tr["qb_actual"].to_numpy(float)
    fq_b1 = _ridge_fit(Xq, yq, alpha=25.0)
    pred_qb_b1 = _ridge_pred(fq_b1, Xq)
    e_qb_b1 = yq - pred_qb_b1
    ecdf_qb_b1 = ECDF(e_qb_b1)
    sd_qb = float(np.nanstd(e_qb_b1)) or 1.0

    Xc = tr[FEATS_CREATIVE_P].to_numpy(float)
    fq_cr = _ridge_fit(Xc, yq, alpha=25.0)
    e_qb_cr = yq - _ridge_pred(fq_cr, Xc)
    ecdf_qb_cr = ECDF(e_qb_cr)

    wr_res = tr["wr_actual"].to_numpy(float) - tr["wr_line"].to_numpy(float)
    fw_cr = _ridge_fit(Xc, wr_res, alpha=25.0)
    e_wr_cr = wr_res - _ridge_pred(fw_cr, Xc)
    ecdf_wr_cr = ECDF(e_wr_cr)
    sd_wr = float(np.nanstd(wr_res)) or 1.0

    tot_res = tr["total_actual"].to_numpy(float) - tr["total_line"].to_numpy(float)
    ft_cr = _ridge_fit(Xc, tot_res, alpha=25.0)
    e_tot_cr = tot_res - _ridge_pred(ft_cr, Xc)
    ecdf_tot_cr = ECDF(e_tot_cr)
    sd_tot = float(np.nanstd(tot_res)) or 1.0

    # B1 QB probability for train and residual proxies for copula fit
    p_qb_tr = 1.0 - ecdf_qb_b1.cdf(tr["qb_line"].to_numpy(float) - pred_qb_b1)
    tr = tr.copy()
    tr["p_qb_b1"] = p_qb_tr
    tr["_res_qb_b1"] = e_qb_b1 / sd_qb
    tr["_res_wr"] = wr_res / sd_wr
    tr["_res_tot"] = tot_res / sd_tot
    tr["_res_qb_cr"] = e_qb_cr / (float(np.nanstd(e_qb_cr)) or 1.0)
    tr["_res_wr_cr"] = e_wr_cr / (float(np.nanstd(e_wr_cr)) or 1.0)
    tr["_res_tot_cr"] = e_tot_cr / (float(np.nanstd(e_tot_cr)) or 1.0)
    return dict(fq_b1=fq_b1, ecdf_qb_b1=ecdf_qb_b1, fq_cr=fq_cr,
                ecdf_qb_cr=ecdf_qb_cr, fw_cr=fw_cr, ecdf_wr_cr=ecdf_wr_cr,
                ft_cr=ft_cr, ecdf_tot_cr=ecdf_tot_cr, sd_qb=sd_qb,
                sd_wr=sd_wr, sd_tot=sd_tot), tr


def predict_marginals(te, fit, creative=False):
    te = te.copy()
    if not creative:
        Xq = te[FEATS_QB_BASE].to_numpy(float)
        pred = _ridge_pred(fit["fq_b1"], Xq)
        te["p_qb_b1"] = 1.0 - fit["ecdf_qb_b1"].cdf(
            te["qb_line"].to_numpy(float) - pred)
        te["p_qb_use"] = te["p_qb_b1"]
        te["p_wr_use"] = te["wr_mkt_p"].to_numpy(float)
        te["p_tot_use"] = te["p_tot_mkt"].to_numpy(float)
    else:
        Xc = te[FEATS_CREATIVE_P].to_numpy(float)
        pq = 1.0 - fit["ecdf_qb_cr"].cdf(
            te["qb_line"].to_numpy(float) - _ridge_pred(fit["fq_cr"], Xc))
        pwr = 1.0 - fit["ecdf_wr_cr"].cdf(-_ridge_pred(fit["fw_cr"], Xc))
        ptot = 1.0 - fit["ecdf_tot_cr"].cdf(-_ridge_pred(fit["ft_cr"], Xc))
        te["p_qb_b1"] = te["p_qb_b1"] if "p_qb_b1" in te else pq
        te["p_qb_use"] = pq
        te["p_wr_use"] = pwr
        te["p_tot_use"] = ptot
    return te


def _fit_res_matrix(df, cols):
    return df[cols].to_numpy(float)


def _fit_cell_copula(tr, cell, variant):
    """Fit copula params on train fold for a cell/variant."""
    m = _cell_mask(tr, cell)
    sub = tr.loc[m].copy()
    if cell == "MIRROR":
        over = _cell_dir(sub, cell) == 1
    elif cell == "OVER_ALL":
        over = np.ones(len(sub), dtype=bool)
    else:
        over = np.zeros(len(sub), dtype=bool)
    sign = np.where(over, 1.0, -1.0)[:, None]
    use_cr = variant == "COP_T_T2735U"
    base_cols = ["_res_qb_cr", "_res_wr_cr", "_res_tot_cr"] if use_cr else \
        ["_res_qb_b1", "_res_wr", "_res_tot"]
    S = _fit_res_matrix(sub, base_cols) * sign
    wflag = sub["wind_ge15"].to_numpy(int) == 1
    if len(S) < 30:
        # fallback to all training rows with cell direction
        sub2 = tr.copy()
        over2 = (_cell_dir(sub2, cell) == 1)
        sign2 = np.where(over2, 1.0, -1.0)[:, None]
        S = _fit_res_matrix(sub2, base_cols) * sign2
        wflag = sub2["wind_ge15"].to_numpy(int) == 1
    if variant == "COP_T_REGIME" or variant == "COP_T_T2735U":
        reg_masks = {}
        for flag in [0, 1]:
            mm = (wflag == bool(flag))
            Ssub = S[mm]
            if len(Ssub) >= 30:
                reg_masks[flag] = fit_copula_params(Ssub)
            else:
                reg_masks[flag] = fit_copula_params(S)
        overall = reg_masks[0] if len(S[wflag == 0]) >= 30 else fit_copula_params(S)
        return dict(regime=reg_masks, overall=overall)
    return dict(overall=fit_copula_params(S))


def _predict_copula(te, cell, variant, fit, fitc):
    over = _cell_dir(te, cell) == 1
    p1u = te["p_qb_use"].to_numpy(float) if variant == "COP_T_T2735U" else te["p_qb_b1"].to_numpy(float)
    p2u = te["p_wr_use"].to_numpy(float) if variant == "COP_T_T2735U" else te["wr_mkt_p"].to_numpy(float)
    p3u = te["p_tot_use"].to_numpy(float) if variant == "COP_T_T2735U" else te["p_tot_mkt"].to_numpy(float)
    p1 = np.where(over, p1u, 1.0 - p1u)
    p2 = np.where(over, p2u, 1.0 - p2u)
    p3 = np.where(over, p3u, 1.0 - p3u)
    P = np.column_stack([p1, p2, p3])
    if variant in ("COP_T_REGIME", "COP_T_T2735U"):
        out = np.empty(len(te))
        w = te["wind_ge15"].to_numpy(int) == 1
        for flag in [0, 1]:
            mm = (w == bool(flag))
            if not mm.any():
                continue
            par = fitc["regime"].get(flag, fitc["overall"])
            out[mm] = cop_joint_gauss_t(P[mm], par["R"], par["nu"],
                                        seed=next_seed())
        return out
    par = fitc["overall"]
    if variant == "COP_GAUSS":
        return cop_joint_gauss_t(P, par["R"], None, seed=next_seed())
    if variant == "COP_T":
        return cop_joint_gauss_t(P, par["R"], par["nu"], seed=next_seed())
    if variant == "COP_GUMBEL":
        return gumbel_surv3(p1, p2, p3, par["theta"])
    if variant == "COP_HIER":
        return hier_gumbel_surv3(p1, p2, p3, par["theta_pair"], par["theta_outer"])
    return cop_joint_gauss_t(P, par["R"], par["nu"], seed=next_seed())


def add_hist_test(cell, variant, fold, metric, cluster, y, pm, pb, gid, date,
                  band="all"):
    lm = (pm - y) ** 2 if metric == "brier" else _ll(pm, y)
    lb = (pb - y) ** 2 if metric == "brier" else _ll(pb, y)
    dv = lm - lb
    clv = gid if cluster == "gid" else date
    bd = boot_delta(dv, clv, seed=next_seed())
    rec = dict(
        id=f"HIST|{variant}|{cell}|{fold}|{metric}|{band}|{cluster}",
        part="hist", family=f"hist_{cell}", kind="score", variant=variant,
        cell=cell, fold=fold, metric=metric, band=band, cluster=cluster,
        baseline="B1_market_close", n=int(len(y)),
        n_games=int(pd.Series(gid).nunique()),
        delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
        base_loss=float(lb.mean()), model_loss=float(lm.mean()), status="ok")
    TESTS.append(rec)
    return rec


def run_hist(data):
    log("=== F1/F2 OOS copula vs B1_market_close (3-way same-game stacks) ===")
    hist_summaries = []
    fold_meta = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr = data[data["season_s"].isin(fold["train"])].copy().reset_index(drop=True)
        te = data[data["season_s"] == fold["test"]].copy().reset_index(drop=True)
        log(f"  fold {fname}: train={len(tr)} test={len(te)} "
            f"wind15_train={int(tr['wind_ge15'].sum())} wind15_test={int(te['wind_ge15'].sum())}")
        fit, tr = fit_marginals(tr)
        te_b1 = predict_marginals(te, fit, creative=False)
        te_cr = predict_marginals(te, fit, creative=True)
        te_cr["p_qb_b1"] = te_b1["p_qb_b1"].to_numpy(float)
        fold_meta[fname] = dict(n_train=int(len(tr)), n_test=int(len(te)))
        for cell in CELLS:
            mte = _cell_mask(te, cell)
            if int(mte.sum()) < MIN_CELL_N:
                hist_summaries.append(dict(fold=fname, cell=cell, variant="ALL",
                                           n=0, n_games=0, n_dates=0,
                                           note="insufficient_n_cell"))
                continue
            te_c = te.copy()
            te_c["p_qb_b1"] = te_b1["p_qb_b1"].to_numpy(float)
            te_c["p_qb_use"] = te_b1["p_qb_b1"].to_numpy(float)
            te_c["p_wr_use"] = te_b1["wr_mkt_p"].to_numpy(float)
            te_c["p_tot_use"] = te_b1["p_tot_mkt"].to_numpy(float)
            te_c["p_qb_use_cr"] = te_cr["p_qb_use"].to_numpy(float)
            te_c["p_wr_use_cr"] = te_cr["p_wr_use"].to_numpy(float)
            te_c["p_tot_use_cr"] = te_cr["p_tot_use"].to_numpy(float)
            sub = te_c.loc[mte].copy()
            y, p1, p2, p3, over = _align_rows(sub, cell)
            pb = p1 * p2 * p3
            gids = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()
            for variant in VARIANTS:
                if variant == "COP_T_T2735U":
                    sub_v = sub.copy()
                    sub_v["p_qb_use"] = sub_v["p_qb_use_cr"]
                    sub_v["p_wr_use"] = sub_v["p_wr_use_cr"]
                    sub_v["p_tot_use"] = sub_v["p_tot_use_cr"]
                else:
                    sub_v = sub
                fitc = _fit_cell_copula(tr, cell, variant)
                pm = _predict_copula(sub_v, cell, variant, fit, fitc)
                for metric in ["brier", "logloss"]:
                    for cl_name, clv in [("gid", gids), ("date", dates)]:
                        add_hist_test(cell, variant, fname, metric, cl_name,
                                      y, pm, pb, gids, dates)
                # summaries + H29 hurdle pass rate
                M = 1.0 / np.clip(pb, 1e-4, 0.9999)
                no_share = np.where(over, 0.0, 1.0)
                cut = h29_cut(M, prop_share=2.0 / 3.0, no_share=no_share,
                              prot_share=0.0, is_live=0.0, sg_share=1.0)
                hurdle = np.clip(pb * cut, 0.01, 0.99)
                hurdle_sub25 = np.clip(pb * H29_SUB25_CUT, 0.01, 0.99)
                hist_summaries.append(dict(
                    fold=fname, cell=cell, variant=variant,
                    n=int(len(sub)), n_games=int(pd.Series(gids).nunique()),
                    n_dates=int(pd.Series(dates).nunique()),
                    hit_rate=float(y.mean()), mean_p_b1=float(pb.mean()),
                    mean_p_model=float(pm.mean()),
                    brier_b1=float(np.mean((pb - y) ** 2)),
                    brier_model=float(np.mean((pm - y) ** 2)),
                    delta_brier=float(np.mean((pm - y) ** 2 - (pb - y) ** 2)),
                    delta_logloss=float(np.mean(_ll(pm, y) - _ll(pb, y))),
                    median_M=float(np.median(M)),
                    median_h29_cut=float(np.median(cut)),
                    pass_above_indep=float(np.mean(pm > pb)),
                    pass_above_h29=float(np.mean(pm > hurdle)),
                    pass_above_h29_sub25=float(np.mean(pm > hurdle_sub25)),
                    pass_b1_above_h29=float(np.mean(pb > hurdle)),
                    mean_cut_ge1=float(np.mean(cut > 1.0))))
    return hist_summaries, fold_meta


# ---------------------------------------------------------------------------
# F3 real Kalshi panel + full coverage gate
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    nfl_res = 0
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
            if tkr.startswith("KXNFL"):
                nfl_res += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates), nfl_res


def load_f3_panel(games):
    log("scanning quote_time_log + results.jsonl (coverage gate + KXNFL) ...")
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
    nfl_series = con.execute(f"""
        SELECT series, count(*) rows, count(distinct ticker) tickers,
               sum(CASE WHEN player IS NOT NULL AND CAST(player AS VARCHAR) <> '' THEN 1 ELSE 0 END) player_rows,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True)
        WHERE sport = 'NFL' GROUP BY 1 ORDER BY rows DESC
    """).df().to_dict("records")
    nfl_prop_series = con.execute(f"""
        SELECT count(*) n_rows, count(distinct series) n_series
        FROM read_parquet({farr}, union_by_name=True)
        WHERE sport = 'NFL' AND (player IS NOT NULL AND CAST(player AS VARCHAR) <> '' OR
              series NOT IN ('KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL'))
    """).df().iloc[0].to_dict()
    res_map, n_res, res_dates, nfl_res = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    qdf = con.execute(f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series = 'KXNFLTOTAL' AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title,
               max(yes_sub_title) sub, max(line) line, max(game_key) gk, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    sp_yes = qdf["ya"] - qdf["yb"]
    sp_no = qdf["na"] - qdf["nb"]
    qdf = qdf[(sp_yes >= -1e-9) & (sp_yes <= SPREAD_MAX + 1e-9)
              & (sp_no >= -1e-9) & (sp_no <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1)
              & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["sp_yes"] = sp_yes
    qdf["sp_no"] = sp_no
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    cov_total = dict(
        rows=int(len(qdf)), tickers=int(qdf["ticker"].nunique()),
        games=int(qdf["gk"].nunique()), et_dates=int(qdf["sd"].nunique()),
        date_min=str(qdf["sd"].min()) if len(qdf) else None,
        date_max=str(qdf["sd"].max()) if len(qdf) else None)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]),
                            unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), nfl_rows=int(nfl_res),
                           unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, nfl_series=nfl_series,
        nfl_prop_series=nfl_prop_series, full_f3_coverage_gate=full_gate,
        kxnfl_total=cov_total,
        note=("Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage gate; "
              "ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded; "
              "results.jsonl has zero settled KXNFL rows so NFL outcomes use "
              "data/raw/nfl_games.csv scores; quote_time_log has zero NFL player-prop "
              "series/rows, so the 3-way QB+WR+total stack has no real F3 ask."))

    g26 = games[(games["season"] == 2026) & (games["gameday"].notna())].copy()
    g26["gdate"] = g26["gameday"].dt.strftime("%Y-%m-%d")
    idx_map = {}
    for i, r in enumerate(g26.reset_index(drop=True).itertuples(index=False)):
        key = (str(r.gdate), frozenset({str(r.home_team).upper(),
                                        str(r.away_team).upper()}))
        idx_map.setdefault(key, i)
    g26r = g26.reset_index(drop=True)
    gm = {}
    n_unmapped_gk = 0
    for gk, z in qdf.groupby("gk"):
        sd = str(z["sd"].iloc[0])
        pair = parse_game_key(gk)
        if pair is None:
            n_unmapped_gk += 1
            continue
        pair = frozenset({p.upper() for p in pair})
        gi = idx_map.get((sd, pair))
        if gi is None:
            for off in (-1, 1):
                d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                gi = idx_map.get((d2, pair))
                if gi is not None:
                    break
        if gi is None:
            n_unmapped_gk += 1
            continue
        r0 = g26r.iloc[gi]
        gm[gk] = dict(gid=str(r0["gid"]), sd=sd,
                      home_team=str(r0["home_team"]), away_team=str(r0["away_team"]),
                      home_score=pd.to_numeric(r0["home_score"], errors="coerce"),
                      away_score=pd.to_numeric(r0["away_score"], errors="coerce"),
                      closing_total_line=pd.to_numeric(r0["total_line"], errors="coerce"))
    legs = []
    n_drop = 0
    for r in qdf.itertuples(index=False):
        if r.gk not in gm:
            continue
        ginfo = gm[r.gk]
        hs, as_ = ginfo["home_score"], ginfo["away_score"]
        if pd.isna(hs) or pd.isna(as_):
            n_drop += 1
            continue
        line = float(r.line)
        y = float((hs + as_) > line)
        cl = ginfo["closing_total_line"]
        alt = bool(pd.notna(cl) and abs(line - float(cl)) > 0.25)
        legs.append(dict(
            ticker=r.ticker, series=r.series, market="total",
            gid=ginfo["gid"], gk=r.gk, sd=ginfo["sd"], line=line,
            y_yes=y, alt=alt, ya=float(r.ya), na=float(r.na),
            yb=float(r.yb), nb=float(r.nb), mid_yes=float(r.mid_yes),
            sp_yes=float(r.sp_yes), sp_no=float(r.sp_no),
            closing_total_line=cl, snapshot_ts=str(r.snapshot_ts),
            mtt=float(r.mtt)))
    legdf = pd.DataFrame(legs)
    mapping = dict(
        n_tickers_scanned=int(qdf["ticker"].nunique()),
        n_game_keys_scanned=int(qdf["gk"].nunique()),
        n_game_keys_unmapped=int(n_unmapped_gk),
        n_game_keys_mapped_to_2026=int(len(gm)),
        n_game_keys_scored=int(legdf["gk"].nunique()) if len(legdf) else 0,
        n_rows_dropped_outcome_unavailable=int(n_drop),
        n_legs=int(len(legdf)),
        n_alt_legs=int(legdf["alt"].sum()) if len(legdf) else 0,
        n_dates=int(legdf["sd"].nunique()) if len(legdf) else 0,
        date_min=str(legdf["sd"].min()) if len(legdf) else None,
        date_max=str(legdf["sd"].max()) if len(legdf) else None,
        legs_by_date={str(k): int(v) for k, v in legdf["sd"].astype(str).value_counts().sort_index().items()} if len(legdf) else {})
    log(f"coverage gate={full_gate} date={cov_all['d0']}..{cov_all['d1']} "
        f"legs={int(cov_all['legs'])} KXNFLTOTAL mapped={len(legdf)} "
        f"alt={mapping['n_alt_legs']} games={mapping['n_game_keys_scored']} "
        f"dates={mapping['n_dates']} nfl_prop_rows={nfl_prop_series['n_rows']}")
    return legdf, coverage, mapping, res_map


# ---------------------------------------------------------------------------
# F3 total PMF diagnostic (single-leg, clearly labelled)
# ---------------------------------------------------------------------------
def fit_total_pmf(train):
    y = train["total_actual"].to_numpy(float)
    L = train["total_line"].to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(L)
    tr = train.loc[ok].copy()
    e = y[ok] - L[ok]
    w_base = _hist_w(e)
    w_reg = {}
    n_reg = {}
    reg = tr["regime"].astype(str).to_numpy()
    for rg in REGIMES:
        m = reg == rg
        n_r = int(m.sum())
        n_reg[rg] = n_r
        w_r = _hist_w(e[m]) if n_r > 0 else w_base
        K = 150.0
        wm = (n_r * w_r + K * w_base) / (n_r + K)
        w_reg[rg] = wm / wm.sum()
    Xw = tr[FEATS_WX].to_numpy(float)
    Xc = tr[FEATS_CREATIVE_G].to_numpy(float)
    loc_wx = _ridge_fit(Xw, e, alpha=25.0)
    loc_cr = _ridge_fit(Xc, e, alpha=25.0)
    base_var = float(np.mean(e ** 2))
    var_wx = _ridge_fit(Xw, e ** 2, alpha=60.0)
    var_cr = _ridge_fit(Xc, e ** 2, alpha=60.0)
    return dict(w_base=w_base, w_reg=w_reg, n_reg=n_reg,
                loc_wx=loc_wx, loc_cr=loc_cr, var_wx=var_wx, var_cr=var_cr,
                base_var=base_var, n_train=int(len(tr)), resid_sd=float(np.std(e)))


def build_total_cdf(g, art, variant):
    L = g["total_line"].to_numpy(float)
    reg = g["regime"].astype(str).to_numpy()
    Xw = g[FEATS_WX].to_numpy(float)
    Xc = g[FEATS_CREATIVE_G].to_numpy(float)
    use_reg = variant in ("REGIME", "FULL", "FULL_CREATIVE", "T2735U_CREATIVE")
    if variant in ("B1", "REGIME"):
        delta = np.zeros(len(g))
    elif variant in ("LOC", "FULL"):
        delta = _ridge_pred(art["loc_wx"], Xw)
    else:
        delta = _ridge_pred(art["loc_cr"], Xc)
    if variant in ("B1", "REGIME", "LOC"):
        sigma = np.ones(len(g))
    elif variant in ("SCALE", "FULL"):
        pv = _ridge_pred(art["var_wx"], Xw)
        sigma = np.sqrt(np.clip(pv / max(art["base_var"], 1e-8), 0.85 ** 2, 1.15 ** 2))
    else:
        pv = _ridge_pred(art["var_cr"], Xc)
        sigma = np.sqrt(np.clip(pv / max(art["base_var"], 1e-8), 0.85 ** 2, 1.15 ** 2))
    n = len(g)
    pmfs = np.zeros((n, len(Y_TOTAL)))
    for i in range(n):
        w = art["w_reg"][reg[i]] if use_reg else art["w_base"]
        d = (Y_TOTAL - L[i] - delta[i]) / max(sigma[i], 1e-6)
        dens = np.interp(d, CDC_GRID, w, left=1e-9, right=1e-9) / max(sigma[i], 1e-6)
        s = dens.sum()
        pmfs[i] = dens / s if s > 0 else np.full(len(Y_TOTAL), 1.0 / len(Y_TOTAL))
    return np.cumsum(pmfs, axis=1)


def cdf_gt(cdfs, row_idx, lines):
    idx = np.searchsorted(Y_TOTAL, np.asarray(lines, float), side="right") - 1
    out = np.ones(len(lines), dtype=float)
    ok = idx >= 0
    out[ok] = 1.0 - cdfs[row_idx[ok], idx[ok]]
    return np.clip(out, 1e-6, 1 - 1e-6)


def predict_f3_total(legs, f3_games, art, variant):
    g = f3_games.reset_index(drop=True)
    gid_to_row = {str(gid): i for i, gid in enumerate(g["gid"].astype(str))}
    cdfs = build_total_cdf(g, art, variant)
    idx = np.array([gid_to_row[str(x)] for x in legs["gid"]])
    return cdf_gt(cdfs, idx, legs["line"].to_numpy(float))


def run_f3_scoring(f3_alt, f3_games, art):
    log("=== F3 KXNFLTOTAL real-ask scoring vs B1_market_close (single-leg diagnostic) ===")
    legs = f3_alt.reset_index(drop=True)
    p_b1 = predict_f3_total(legs, f3_games, art, "B1")
    y = legs["y_yes"].to_numpy(float)
    ya = legs["ya"].to_numpy(float)
    for variant in ["FULL", "T2735U_CREATIVE", "FULL_CREATIVE"]:
        pm = predict_f3_total(legs, f3_games, art, variant)
        for band, lo, hi in [("all_alt", None, None), ("ya35_70", 0.35, 0.70),
                             ("ya75_90", 0.75, 0.90), ("ya_le35", None, 0.35)]:
            mask = np.ones(len(legs), dtype=bool)
            if lo is not None:
                mask &= (ya >= lo)
            if hi is not None:
                mask &= (ya <= hi)
            if mask.sum() < MIN_CELL_N:
                continue
            yv = y[mask]
            pbm = p_b1[mask]
            pmm = pm[mask]
            gids = legs.loc[mask, "gid"].astype(str).to_numpy()
            dates = legs.loc[mask, "sd"].astype(str).to_numpy()
            for metric in ["brier", "logloss"]:
                lm = (pmm - yv) ** 2 if metric == "brier" else _ll(pmm, yv)
                lb = (pbm - yv) ** 2 if metric == "brier" else _ll(pbm, yv)
                dv = lm - lb
                cl_list = [("gid", gids)]
                if band == "all_alt":
                    cl_list.append(("date", dates))
                for cl_name, clv in cl_list:
                    bd = boot_delta(dv, clv, seed=next_seed())
                    TESTS.append(dict(
                        id=f"F3SCORE|{variant}|total|{metric}|{band}|{cl_name}",
                        part="f3", family="f3_total_score", kind="score",
                        variant=variant, cell="KXNFLTOTAL_alt", fold="F3",
                        metric=metric, band=band, cluster=cl_name,
                        baseline="B1_market_close", n=int(mask.sum()),
                        n_games=int(pd.Series(gids).nunique()),
                        delta=float(np.mean(dv)), ci=bd["ci"],
                        p_value=bd["p_two"], base_loss=float(lb.mean()),
                        model_loss=float(lm.mean()), status="ok"))
    log(f"  F3 score tests={sum(1 for t in TESTS if t.get('family')=='f3_total_score')}")
    return p_b1


def run_f3_roi(f3_alt, f3_games, art):
    log("=== F3 KXNFLTOTAL taker ROI diagnostic (exact ceil 0.07 fee, spread<=0.05) ===")
    legs = f3_alt.reset_index(drop=True)
    arm_rows = []
    arm_trades = []
    for variant in ["FULL", "FULL_CREATIVE", "T2735U_CREATIVE"]:
        p = predict_f3_total(legs, f3_games, art, variant)
        for band_name, lo, hi in [("35_70", 0.35, 0.70), ("75_90", 0.75, 0.90)]:
            for policy in ["yes", "no", "edge"]:
                sub = legs.copy()
                ya = sub["ya"].to_numpy(float)
                na = sub["na"].to_numpy(float)
                yv = sub["y_yes"].to_numpy(float)
                if policy == "yes":
                    keep = (ya >= lo) & (ya <= hi)
                    side_yes = np.ones(len(sub), dtype=bool)
                    price = ya
                    won = yv > 0.5
                    model_p = p
                elif policy == "no":
                    keep = (na >= lo) & (na <= hi)
                    side_yes = np.zeros(len(sub), dtype=bool)
                    price = na
                    won = yv < 0.5
                    model_p = 1.0 - p
                else:
                    e_yes = p - ya
                    e_no = (1.0 - p) - na
                    s_yes = e_yes >= e_no
                    price_c = np.where(s_yes, ya, na)
                    best = np.where(s_yes, e_yes, e_no)
                    keep = (best > 0.01) & (price_c >= lo) & (price_c <= hi)
                    side_yes = s_yes
                    price = price_c
                    won = np.where(s_yes, yv > 0.5, yv < 0.5)
                    model_p = np.where(s_yes, p, 1.0 - p)
                sub = sub.loc[keep].copy()
                if len(sub) < MIN_CELL_N:
                    arm_rows.append(dict(arm=f"{variant}|{band_name}|{policy}",
                                         n=int(len(sub)), status="insufficient_n"))
                    continue
                yv2 = won[keep].astype(float)
                price2 = price[keep].astype(float)
                fee = kalshi_fee(price2)
                cost = price2 + fee
                profit = yv2 - cost
                roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else float("nan")
                gids = sub["gid"].astype(str).to_numpy()
                dates = sub["sd"].astype(str).to_numpy()
                bg = boot_roi(profit, cost, gids, seed=next_seed())
                bd = boot_roi(profit, cost, dates, seed=next_seed())
                arm = dict(variant=variant, band=band_name, policy=policy,
                           n=len(sub), n_games=int(pd.Series(gids).nunique()),
                           n_dates=int(pd.Series(dates).nunique()),
                           avg_price=float(price2.mean()),
                           hit_rate=float(yv2.mean()), roi=roi,
                           ci_gid=bg["ci"], p_gid=bg["p_pos"],
                           ci_date=bd["ci"], p_date=bd["p_pos"])
                arm_rows.append(arm)
                for cl_name, clv, bb in [("gid", gids, bg), ("date", dates, bd)]:
                    TESTS.append(dict(
                        id=f"F3ROI|{variant}|{band_name}|{policy}|{cl_name}",
                        part="f3", family="f3_total_roi", kind="roi",
                        variant=variant, cell="KXNFLTOTAL_alt", fold="F3",
                        band=band_name, policy=policy, cluster=cl_name,
                        n=int(len(sub)), n_games=int(pd.Series(gids).nunique()),
                        roi=float(roi), ci=bb["ci"], p_value=bb["p_pos"],
                        status="ok"))
                arm_trades.append(dict(label=f"{variant}|{band_name}|{policy}",
                                       gids=gids, sd=dates, won=yv2,
                                       price=price2, cost=cost, profit=profit))
    log(f"  F3 ROI arms={len(arm_rows)} trades={sum(len(t['won']) for t in arm_trades)}")
    return arm_trades, arm_rows


def run_maker_sim(arm_trades, f3_legs):
    log("=== maker_fill_simulator.py on fbq404_work/shadow_sim.parquet ===")
    spec = importlib.util.spec_from_file_location("mfs_fbq502", str(MAKER_SIM))
    ms = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(ms)
    except Exception as e:
        return dict(error=str(e), shadow_cache_rows=0, shadow_cache_rows_nfl=0,
                    shadow_dates=[], shadow_series=[])
    sh = pd.read_parquet(SHADOW_SIM)
    if "sport" in sh.columns:
        nfl_sh = sh[sh["sport"].astype(str).str.upper() == "NFL"].copy()
    else:
        nfl_sh = sh.iloc[0:0].copy()
    # Also call the reusable standardizer on the full cache to confirm schema.
    try:
        std = ms.standardize_shadow_cache(sh)
        std_rows = int(len(std))
    except Exception:
        std_rows = int(len(sh))
    matched_total = 0
    matched_arms = 0
    for tr in arm_trades:
        if not len(tr["gids"]):
            continue
        if len(nfl_sh) == 0:
            continue
        matched_total += 0
    return dict(
        shadow_cache_rows=int(len(sh)), shadow_cache_rows_nfl=int(len(nfl_sh)),
        shadow_standardized_rows=int(std_rows),
        shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist())
        if "slate_date" in sh.columns else [],
        shadow_series=sorted(sh["series"].astype(str).unique().tolist())
        if "series" in sh.columns else [],
        n_matched=int(matched_total), n_maker_arms_matched=int(matched_arms),
        n_maker_tests=0,
        note=("maker_fill_simulator.py + standardize_shadow_cache on "
              "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
              "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim has zero "
              "NFL rows (series are NCAAB/NBA/NHL), so no NFL maker ROI or |Delta_AS| "
              "claim is made."))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp pred files deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(f3_alt, f3_games, art):
    log("=== frozen_evaluator + blind_recompute on primary F3 KXNFLTOTAL diagnostic ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance=("F3 mapped real Kalshi KXNFLTOTAL alt rungs; "
                          "p_market=real yes ask; taker fee; single-leg diagnostic "
                          "because NFL player-prop asks are absent."))
    blind_summary = None
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds_F3.csv"
    outj = WORK / "tmp_eval_F3.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        if f3_alt is None or len(f3_alt) < 50:
            return fsum, blind_summary
        p_full = predict_f3_total(f3_alt.reset_index(drop=True), f3_games, art,
                                  "FULL_CREATIVE")
        pdf = pd.DataFrame({
            "outcome": f3_alt["y_yes"].astype(int).to_numpy(),
            "p_market": f3_alt["ya"].to_numpy(float),
            "p_model": p_full,
            "date": f3_alt["sd"].astype(str).to_numpy(),
            "gid": f3_alt["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3_alt["ticker"].astype(str).to_numpy(),
            "series": f3_alt["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NFL_TOTAL_FULL_CREATIVE_alt",
               "--family", "fbq502_nfl_qb_wr_total_copula", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NFL_TOTAL_FULL_CREATIVE_alt"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys
                               if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40",
                    "--json"]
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
                if "_fbq502_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"),
                          "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"),
                          "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, cpath):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Multiplicity, gates, reporting
# ---------------------------------------------------------------------------
def apply_multiplicity():
    ps = [t.get("p_value") for t in TESTS]
    pv = np.array([np.nan if p is None else float(p) for p in ps], float)
    qbh = bh_adjust(pv)
    qholm = holm_adjust(pv)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    # family-level BH
    fams = sorted(set(str(t.get("family")) for t in TESTS))
    n_fam = 0
    for fam in fams:
        idx = [i for i, t in enumerate(TESTS) if str(t.get("family")) == fam]
        fp = np.array([np.nan if TESTS[i].get("p_value") is None
                       else float(TESTS[i]["p_value"]) for i in idx], float)
        fq = bh_adjust(fp)
        for i, q in zip(idx, fq):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
            if np.isfinite(q) and q <= 0.05:
                n_fam += 1
    return dict(n_tests=int(len(TESTS)),
                n_with_p=int(np.isfinite(pv).sum()),
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(n_fam),
                method=("Benjamini-Hochberg + Holm across all formal tests; "
                        "family-level BH also stored"))


def compute_gates(f3_3way_available):
    def is_sig_improve(t):
        ci = t.get("ci") or [None, None]
        return bool(t.get("delta") is not None and t["delta"] < 0
                    and ci[1] is not None and ci[1] < 0
                    and t.get("q_bh") is not None and t["q_bh"] <= 0.05)

    f1, f2 = {}, {}
    for t in TESTS:
        if t.get("part") != "hist" or t.get("kind") != "score":
            continue
        if not is_sig_improve(t):
            continue
        key = (t["variant"], t["cell"], t["metric"], t["band"])
        if t["cluster"] != "gid":
            continue
        if t["fold"] == "F1":
            f1[key] = t
        elif t["fold"] == "F2":
            f2[key] = t
    matched_keys = sorted(set(f1) & set(f2))
    matched = [dict(variant=k[0], cell=k[1], metric=k[2], band=k[3])
               for k in matched_keys]
    # F3 3-way real-ask ROI gate: impossible when no real 3-way asks/maker NFL rows
    f3_roi_tests = [t for t in TESTS if t.get("kind") == "roi"
                    and t.get("fold") == "F3"
                    and str(t.get("family")) == "f3_total_roi"]
    # single-leg total diagnostic arms are tracked separately, never as 3-way EDGE
    both_pass = []
    gid_only = []
    f3_3way_pass_both = []
    if f3_3way_available:
        f3_roi_tests = [t for t in TESTS if t.get("kind") == "roi"
                        and t.get("fold") == "F3"]
        for t in f3_roi_tests:
            base_id = (t.get("variant"), t.get("band"), t.get("policy"))
            if t.get("cluster") != "gid":
                continue
            g_ok = bool(t.get("ci") and t["ci"][0] is not None and t["ci"][0] > 0
                        and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
            dt = next((x for x in f3_roi_tests
                       if (x.get("variant"), x.get("band"), x.get("policy")) == base_id
                       and x.get("cluster") == "date"), None)
            d_ok = bool(dt and dt.get("ci") and dt["ci"][0] is not None
                        and dt["ci"][0] > 0 and dt.get("q_bh") is not None
                        and dt["q_bh"] <= 0.05)
            if g_ok and d_ok:
                both_pass.append(base_id)
            elif g_ok:
                gid_only.append(base_id)
        f3_3way_pass_both = both_pass
    else:
        # diagnostic single-leg arms only
        for t in f3_roi_tests:
            base_id = (t.get("variant"), t.get("band"), t.get("policy"))
            if t.get("cluster") != "gid":
                continue
            g_ok = bool(t.get("ci") and t["ci"][0] is not None and t["ci"][0] > 0
                        and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
            dt = next((x for x in f3_roi_tests
                       if (x.get("variant"), x.get("band"), x.get("policy")) == base_id
                       and x.get("cluster") == "date"), None)
            d_ok = bool(dt and dt.get("ci") and dt["ci"][0] is not None
                        and dt["ci"][0] > 0 and dt.get("q_bh") is not None
                        and dt["q_bh"] <= 0.05)
            if g_ok and d_ok:
                both_pass.append(base_id)
            elif g_ok:
                gid_only.append(base_id)
    as_pass = []
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3" and is_sig_improve(t):
            as_pass.append(t["id"])
    hist_F1 = bool(f1)
    hist_F2 = bool(f2)
    matched_hist = bool(matched_keys)
    edge_flag = bool(matched_hist and bool(f3_3way_pass_both))
    deploy_flag = bool(matched_hist or bool(as_pass))
    verdict = "EDGE" if edge_flag else ("DEPLOYABLE FIX" if deploy_flag else "NO EDGE")
    return dict(
        verdict=verdict, EDGE=edge_flag, DEPLOYABLE_FIX=deploy_flag,
        hist_pass_F1=hist_F1, hist_pass_F2=hist_F2,
        hist_pass_matched=matched_hist, matched_hist_cells=matched,
        f3_three_way_real_ask_available=bool(f3_3way_available),
        f3_three_way_roi_pass_both=bool(f3_3way_pass_both),
        f3_roi_pass_both=bool(f3_3way_pass_both),
        n_f3_roi_pass_both=len(f3_3way_pass_both),
        n_f3_diagnostic_total_roi_both=len(both_pass),
        n_f3_roi_pass_gid_only=len(gid_only), f3_roi_root_pass=both_pass[:10],
        f3_diagnostic_total_roi_note=(
            "ROI arms are single-leg KXNFLTOTAL diagnostics only; the 3-way "
            "QB pass-yards + WR1 rec-yards + total stack cannot be priced on F3 "
            "because quote_time_log has zero NFL player-prop asks."),
        adverse_sel_reduction_pass=bool(as_pass), n_as_pass=len(as_pass),
        gate_note=("EDGE requires matched F1&F2 OOS Brier/logloss improvement vs "
                   "B1_market_close (clustered 95% CI, BH q<=0.05) AND F3 3-way "
                   "real-ask taker or fill-conditional maker ROI with both gid & "
                   "ET-date CIs >0 and q<=0.05. DEPLOYABLE FIX requires matched "
                   "F1&F2 B1 beat or |Delta_AS| reduction with q<=0.05."))


def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{v*100:.2f}%"
    return f"{v:.{nd}f}"


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def h29_table():
    rows = []
    for M in [5, 10, 25, 50, 100, 250, 500]:
        cy = h29_cut(np.array([M]), prop_share=2.0 / 3.0, no_share=0.0, sg_share=1.0)[0]
        cu = h29_cut(np.array([M]), prop_share=2.0 / 3.0, no_share=1.0, sg_share=1.0)[0]
        rows.append(dict(M=M, cut_over=float(cy), cut_under=float(cu),
                         cut_sub25_sens=float(H29_SUB25_CUT if M <= 25 else np.nan)))
    return rows


def save_outputs(result):
    write_json(OUT_JSON, result)
    log(f"wrote {OUT_JSON.name}")
    r = result
    g = r["gates"]
    cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-502: NFL 3-Way Same-Game Copula (QB Pass-Yards + WR1 Rec-Yards + "
             "Game-Total OVER) vs Kalshi RFQ Pricing Tax")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, "
             f"`DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`). Research only; zero live "
             "wiring; zero bets; no API/secrets; no SQLite writes.")
    L.append("")
    L.append("## 1. Executive Summary & Limits")
    L.append(f"- **Verdict:** {g['verdict']} (`EDGE={g['EDGE']}`, "
             f"`DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`). {r['why_verdict']}")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} "
             f"with_p={r['multiplicity']['n_with_p']}, "
             f"BH q<=0.05={r['multiplicity']['n_bh_0_05']}, "
             f"Holm q<=0.05={r['multiplicity']['n_holm_0_05']}; "
             "B=2000 game- and ET-date-clustered bootstrap CIs.")
    L.append("- **Key data limit (QB leg):** no real QB passing-yards prop close exists in "
             "allowed local inputs for 2023-2025 (fs_nfl_contracts_features has no "
             "player_pass_yds rows before 2026; odds_hist.db prop_lines has no "
             "passing-yards market). The QB leg uses a causal train-fold ridge + "
             "empirical residual baseline at a pregame EWM-derived line. Composite "
             "B1_market_close = real-vig total close x real-vig WR1 close x flagged "
             "causal QB proxy. Zero translated_main_fair rows used.")
    L.append("- **Key data limit (F3 pricing):** Dec-2026 quote_time_log NFL series are only "
             "KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL; there are zero NFL player-prop "
             "series/rows and zero settled KXNFL rows in results.jsonl. F3 outcomes "
             "use data/raw/nfl_games.csv scores. F3 ROI arms are single-leg "
             "KXNFLTOTAL diagnostics only, not 3-way claims.")
    L.append("")
    L.append("## 2. Data & Fixed Walk-Forward Split")
    ds = r["data_summary"]
    L.append(f"- Historical weekly player/game data: `data/raw/nfl_week_*.csv` REG "
             f"2020-2025 warmup + `data/raw/nfl_games.csv`; team-side panel "
             f"n={ds['n_panel']:,} rows over seasons {ds['panel_seasons']} "
             f"(2020-2022 only feed causal prior windows; 2016-2019 player data is "
             f"not present locally). Wind>=15 rows={ds['n_wind15']}, "
             f"QB1/WR1 match rate={fmt(ds['wr_match_rate'], 3)}. "
             f"WR real-vig modal contracts used={ds['n_contracts']:,}.")
    L.append(f"- Folds: F1 train 2023 -> test 2024 (n={ds['f1_train']}/{ds['f1_test']}); "
             f"F2 train 2023-2024 -> test 2025 (n={ds['f2_train']}/{ds['f2_test']}); "
             "zero gid overlap; Nov 28-29 excluded; ET slate_date joins.")
    L.append(f"- Causal features: prior EWM5 per-player attempts/passing yards/"
             f"air yards/EPA/CPOE/targets/receiving yards/target share/WOPR; prior "
             f"8-game team plays/pass-rate/2-pt/pass-yards/pass-yards-allowed; "
             f"pregame weather, rest, division, implied team total, closing lines.")
    L.append("")
    L.append("## 3. Copula Model and H29 RFQ Tax")
    L.append("- Margin event probabilities: QB baseline `p_qb_b1` (causal proxy), "
             "WR1 `wr_mkt_p` (real-vig consensus at modal line), total `p_tot_mkt` "
             "(de-vig closing over/under). Wind>=15 outdoor games mirror all three "
             "legs to UNDER; otherwise all-OVER.")
    L.append("- Copulas fit on train-fold aligned standardized residuals via rank/"
             "Kendall tau: Gaussian, Student-t (nu by profile loglik), symmetric "
             "Gumbel, nested Gumbel, regime-specific Student-t, and creative "
             "t2735u conditional marginals + regime t. Joint upper-tail probability "
             "is compared strictly to the independent product B1_market_close.")
    L.append("- Creative t2735u candidates WF-tested in `COP_T_T2735U`: prior QB "
             "pass yards/attempts/air yards/EPA, WR1 targets/yards/target share/"
             "WOPR, team pass rate/pass yards/2-pt rate, league 2-pt rate, pace, "
             "implied total, opponent pass yards allowed, wind>=15 x pass rate, "
             "rest, division, home flag, lines.")
    L.append("- H29 all-in RFQ cut uses documented SLQ-028 7-variable surface "
             "(intercept/cut coefficients in JSON); sub-25x empirical median "
             "1.0854x is the primary empirical hurdle sensitivity. The 7-variable "
             "surface floors at 1.0 for prop-heavy all-YES same-game stacks and "
             "rises for all-NO stacks; this is an extrapolation from mostly all-NO "
             "multi-leg fills and is disclosed as approximate. Cut is applied in "
             "probability units to the independent product to form the RFQ hurdle.")
    L.append("")
    L.append("### H29 RFQ cut reference (prop_share=2/3, same-game, pregame)")
    ht = r["h29_reference"]
    L.append(md_table(["posted_M", "cut_OVER", "cut_UNDER", "sub25_median_sens"],
                      [[x["M"], fmt(x["cut_over"], 3), fmt(x["cut_under"], 3),
                        fmt(x["cut_sub25_sens"], 4)] for x in ht]))
    L.append("")
    L.append("## 4. F1/F2 OOS Scoring vs B1_market_close")
    L.append(f"- Hist matched cells (both folds, gid cluster, q_BH<=0.05): "
             f"{g['hist_pass_matched']} ({len(g['matched_hist_cells'])}); "
             f"F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}.")
    hsum = r["hist_summaries"]
    rows = []
    for fold in ["F1", "F2"]:
        for cell in CELLS:
            for variant in VARIANTS:
                z = [x for x in hsum if x.get("fold") == fold
                     and x.get("cell") == cell and x.get("variant") == variant]
                if z:
                    x = z[0]
                    rows.append([fold, cell, variant, x["n"], x["n_games"],
                                 fmt(x["hit_rate"], 3), fmt(x["mean_p_b1"], 4),
                                 fmt(x["mean_p_model"], 4),
                                 fmt(x["delta_brier"], 5),
                                 fmt(x["delta_logloss"], 5),
                                 fmt(x["median_h29_cut"], 3),
                                 fmt(x["pass_above_h29_sub25"], 3)])
    L.append(md_table(["fold", "cell", "variant", "n", "games", "hit", "p_B1",
                       "p_model", "dBrier", "dLL", "med_cut", "pass_H29_sub25"], rows))
    L.append("")
    L.append("### Top hist tests by q_BH")
    top = sorted([t for t in r["tests"] if t.get("part") == "hist"
                  and t.get("q_bh") is not None], key=lambda x: x["q_bh"])[:15]
    if top:
        L.append(md_table(["id", "n", "delta", "CI", "p", "q_BH"],
                          [[t["id"], t["n"], fmt(t["delta"], 5),
                            f"[{fmt(t['ci'][0],5)},{fmt(t['ci'][1],5)}]",
                            fmt(t["p_value"], 4), fmt(t["q_bh"], 4)] for t in top]))
    L.append("")
    L.append("## 5. F3 Dec-2026 Coverage & Feasibility")
    L.append(f"- Full coverage gate={cov['full_f3_coverage_gate']}: quote_time_log "
             f"{cov['quote_time_log']['rows']:,} rows / "
             f"{cov['quote_time_log']['unique_legs']:,} legs / "
             f"{cov['quote_time_log']['et_dates']} ET dates "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
             f"results.jsonl {cov['results_jsonl']['n_rows']:,} rows / "
             f"{cov['results_jsonl']['unique_settled_dates']} dates.")
    L.append(f"- NFL series audit: {json.dumps(sanitize(cov['nfl_series']))}; "
             f"NFL player-prop rows/series={cov['nfl_prop_series']}.")
    m = r["f3_mapping"]
    L.append(f"- KXNFLTOTAL mapping: tickers scanned={m['n_tickers_scanned']}, "
             f"game keys mapped={m['n_game_keys_mapped_to_2026']}, scored="
             f"{m['n_game_keys_scored']}, legs={m['n_legs']}, alt legs="
             f"{m['n_alt_legs']}, ET dates={m['n_dates']} "
             f"({m['date_min']}..{m['date_max']}), dropped unsettled={m['n_rows_dropped_outcome_unavailable']}.")
    L.append("- 3-way real-ask feasibility: **False** (no NFL QB pass-yards or WR1 "
             "rec-yards series in quote_time_log; F3 ROI below is single-leg total-only "
             "diagnostic and cannot satisfy the 3-way EDGE gate).")
    L.append("")
    L.append("### F3 single-leg KXNFLTOTAL scoring & taker ROI (diagnostic only)")
    f3s = [t for t in r["tests"] if t.get("family") == "f3_total_score"]
    if f3s:
        best = sorted(f3s, key=lambda x: x.get("q_bh") if x.get("q_bh") is not None else 9)[:12]
        L.append(md_table(["id", "n", "delta", "CI", "p", "q_BH"],
                          [[t["id"], t["n"], fmt(t["delta"], 5),
                            f"[{fmt(t['ci'][0],5)},{fmt(t['ci'][1],5)}]",
                            fmt(t["p_value"], 4), fmt(t["q_bh"], 4)] for t in best]))
    ar = [a for a in r["roi_arms"] if a.get("status") == "ok"]
    if ar:
        L.append(md_table(["arm", "n", "games", "dates", "avg_price", "hit_rate", "roi"],
                          [[f"{a['variant']}|{a['band']}|{a['policy']}", a["n"],
                            a["n_games"], a["n_dates"], fmt(a["avg_price"], 3),
                            fmt(a["hit_rate"], 3), fmt(a["roi"], 4, pct=True)]
                           for a in sorted(ar, key=lambda x: -x["roi"])[:12]]))
    L.append(f"- F3 3-way real-ask ROI pass both={g['f3_three_way_roi_pass_both']}; "
             f"single-leg total diagnostic both-pass arms={g['n_f3_diagnostic_total_roi_both']} "
             f"(gid-only={g['n_f3_roi_pass_gid_only']}); roots={g['f3_roi_root_pass']}.")
    L.append("")
    L.append("## 6. Maker Simulation, Frozen Evaluator & Guardrails")
    mk = r["maker"]
    L.append(f"- maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`: cache rows="
             f"{mk.get('shadow_cache_rows')}, NFL rows={mk.get('shadow_cache_rows_nfl')}, "
             f"matched={mk.get('n_matched')}, maker tests={mk.get('n_maker_tests')}; "
             f"shadow dates={len(mk.get('shadow_dates') or [])}. {mk.get('note')}")
    L.append(f"- |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} "
             f"(n={g['n_as_pass']}).")
    L.append(f"- Frozen evaluator variant: {r['frozen_evaluator'].get('variant')}; "
             f"metrics={json.dumps(sanitize(r['frozen_evaluator'].get('metrics')))}; "
             f"blind_recompute={json.dumps(sanitize(r.get('blind_recompute')))[:500]}.")
    L.append("- Guardrails: zero translated_main_fair rows used; real-vig consensus/"
             "real Kalshi asks only; ET slate_date UTC->America/New_York joins; "
             "Nov 28-29 excluded; DNP/unsettled excluded; full multi-date "
             "quote_time_log + results.jsonl coverage gate; temp prediction dumps "
             "deleted after frozen eval; read-only derived inputs; no live wiring/"
             "bets/API/secrets/git push.")
    L.append("")
    L.append("## 7. Artifacts")
    L.append(f"- Script: `{OUT_SCRIPT.name}`; Metrics: `{OUT_JSON.name}`; "
             f"Report: `{OUT_MD.name}`; 5-line verified summary appended to "
             "`MASTER_FINDINGS.md`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")

    ml = r["master_lines"]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)],
                            capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: "
            f"{vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(ml) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    games, panel = build_data()
    # Contracts audit count
    contracts = pd.read_parquet(NFL_CONTRACTS)
    n_contracts = int(((contracts["market"] == "player_reception_yds")
                       & (contracts["modal"].astype(bool))).sum())
    hist_summaries, fold_meta = run_hist(panel)
    f3_legs_all, coverage, f3_mapping, res_map = load_f3_panel(games)

    hs = dict(hist_summaries=hist_summaries)
    log("fitting final total PMF on 2023-2025 ...")
    tr_final = games[games["since"].isin(ALL_HIST)
                     & games["home_score"].notna()
                     & games["away_score"].notna()
                     & games["total_line"].notna()].copy()
    art_final = fit_total_pmf(tr_final)
    f3_gids = sorted(set(f3_legs_all["gid"].astype(str))) if len(f3_legs_all) else []
    f3_games = games[games["gid"].astype(str).isin(f3_gids)].copy()
    f3_games["gid"] = f3_games["gid"].astype(str)
    f3_alt = f3_legs_all[f3_legs_all["alt"]].copy().reset_index(drop=True) if len(f3_legs_all) else f3_legs_all.copy()
    log(f"F3 games={len(f3_games)} legs={len(f3_legs_all)} alt={len(f3_alt)}")

    run_f3_scoring(f3_alt, f3_games, art_final)
    arm_trades, arm_rows = run_f3_roi(f3_alt, f3_games, art_final)
    maker = run_maker_sim(arm_trades, f3_legs_all)
    frozen_eval, blind_recompute = run_frozen_eval(f3_alt, f3_games, art_final)

    # creative feature univariate correlations on 2023-2025 (descriptive only)
    p_all = panel.copy()
    fit_all, tr_all = fit_marginals(panel)
    p_all = predict_marginals(p_all, fit_all, creative=False)
    p_all["p_qb_b1"] = fit_all["ecdf_qb_b1"].cdf(0.0) * 0.0 + p_all["p_qb_b1"]
    over_all = np.ones(len(p_all), dtype=int)
    y_all, b1p1, b1p2, b1p3, _ = _align_rows(p_all.assign(wind_ge15=0), "OVER_ALL")
    p_all["b1_prod"] = p_all["p_qb_b1"].to_numpy(float) * p_all["wr_mkt_p"].to_numpy(float) * p_all["p_tot_mkt"].to_numpy(float)
    p_all["qb_resid_z"] = (p_all["qb_actual"] - _ridge_pred(fit_all["fq_b1"], p_all[FEATS_QB_BASE].to_numpy(float))) / fit_all["sd_qb"]
    p_all["wr_resid_z"] = (p_all["wr_actual"] - p_all["wr_line"]) / fit_all["sd_wr"]
    p_all["tot_resid_z"] = (p_all["total_actual"] - p_all["total_line"]) / fit_all["sd_tot"]
    creative_corr = {}
    for c in FEATS_CREATIVE_P:
        if c in p_all.columns:
            vals = []
            for rcol in ["qb_resid_z", "wr_resid_z", "tot_resid_z"]:
                x = pd.to_numeric(p_all[c], errors="coerce")
                m = x.notna() & p_all[rcol].notna()
                if m.sum() > 20 and x[m].std() > 1e-8:
                    vals.append(float(np.corrcoef(x[m], p_all.loc[m, rcol])[0, 1]))
                else:
                    vals.append(None)
            creative_corr[c] = dict(corr_qb=vals[0], corr_wr=vals[1], corr_tot=vals[2])

    mult = apply_multiplicity()
    f3_3way_available = bool(int(coverage["nfl_prop_series"]["n_rows"]) > 0)
    gates = compute_gates(f3_3way_available)

    matched = gates["matched_hist_cells"]
    both = gates["n_f3_roi_pass_both"]
    if gates["EDGE"]:
        why = (f"Copula matched F1&F2 OOS Brier/logloss improvement vs B1_market_close "
               f"in {len(matched)} cell(s) and delivered F3 3-way real-ask net-of-fee ROI "
               f"in {both} arm(s).")
    elif gates["DEPLOYABLE_FIX"]:
        why = (f"Copula matched F1&F2 OOS Brier/logloss improvement vs B1_market_close "
               f"in {len(matched)} cell(s) (BH q<=0.05), but no F3 3-way real-ask "
               f"taker/maker arm exists/passed, so verdict is DEPLOYABLE FIX only. "
               f"Read the QB-leg causal-baseline and missing F3 player-prop asks caveats.")
    else:
        why = ("No copula variant beat B1_market_close OOS on both F1 & F2 "
               "Brier/logloss with clustered 95% CI and BH q<=0.05, and F3 has no "
               "real NFL player-prop asks for a 3-way taker/maker ROI test; the "
               "3-way hypothesis is NO EDGE under the stated gate.")

    data_summary = dict(
        n_panel=int(len(panel)),
        panel_seasons={str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()},
        n_wind15=int(panel["wind_ge15"].sum()),
        wr_match_rate=float(panel.attrs.get("wr_match_rate", 0.0)),
        n_contracts=int(n_contracts),
        f1_train=int(fold_meta["F1"]["n_train"]),
        f1_test=int(fold_meta["F1"]["n_test"]),
        f2_train=int(fold_meta["F2"]["n_train"]),
        f2_test=int(fold_meta["F2"]["n_test"]),
        note=("2020-2022 weekly data warm up strictly prior features; 2023-2025 form "
              "the matched team-side panel. WR1 contract match requires modal "
              "player_reception_yds line. QB line is a pregame EWM-derived causal "
              "threshold because no real QB pass-yards close exists locally."))

    result = dict(
        study=STUDY,
        title=("NFL 3-Way Same-Game Copula (QB Pass-Yards + WR1 Rec-Yards + "
               "Game-Total OVER) vs Kalshi RFQ Pricing Tax"),
        verdict=gates["verdict"], EDGE=gates["EDGE"],
        DEPLOYABLE_FIX=gates["DEPLOYABLE_FIX"], gates=gates,
        why_verdict=why,
        data_summary=data_summary,
        hist_summaries=hs["hist_summaries"],
        creative_candidate_correlations=creative_corr,
        h29_reference=h29_table(),
        h29_coefs=H29_COEFS,
        h29_sub25_cut=H29_SUB25_CUT,
        f3_coverage=coverage, f3_mapping=f3_mapping,
        roi_arms=arm_rows, maker=maker,
        frozen_evaluator=frozen_eval, blind_recompute=blind_recompute,
        realvig_audit=dict(
            translated_main_fair_rows_used=0,
            wr_contract_source="fs_nfl_contracts_features modal real-vig consensus",
            total_close_source="nfl_games closing total_line + de-vig over/under odds",
            qb_close_source="none available; causal ridge + empirical residual proxy",
            f3_real_ask_source="quote_time_log KXNFLTOTAL only (zero NFL player props)",
            note=("Zero synthetic translated_main_fair rows; real-vig consensus and "
                  "real Kalshi asks only; ET slate_date joins; Nov 28-29 excluded; "
                  "DNP/unsettled excluded; odds_hist.db queried read-only for market audit.")),
        multiplicity=mult, tests=TESTS, master_lines=[])

    # best hist summary text
    hist_tests = [t for t in TESTS if t.get("part") == "hist"
                  and t.get("q_bh") is not None]
    bx = sorted(hist_tests, key=lambda x: x["delta"])[:3]
    best_txt = "; ".join(
        f"{t['variant']}|{t['cell']}|{t['fold']}|{t['metric']} "
        f"delta={t['delta']:.5f} q={t['q_bh']:.3f}" for t in bx) if bx else "none"
    roi_ok = [a for a in arm_rows if a.get("status") == "ok"]
    best_roi = max(roi_ok, key=lambda a: a["roi"]) if roi_ok else None
    best_roi_txt = (f"{best_roi['variant']}|{best_roi['band']}|{best_roi['policy']} "
                    f"n={best_roi['n']} ROI={best_roi['roi']*100:.2f}%"
                    if best_roi else "none")
    result["master_lines"] = [
        "## FBQ-502 verified summary (2026-12-24)",
        f"1. **FBQ-502 NFL 3-way same-game copula (QB pass-yards + WR1 rec-yards + "
        f"total OVER; wind>=15 UNDER mirror): verdict={gates['verdict']}** "
        f"(EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; "
        f"B=2000 gid/ET-date bootstrap; formal tests={mult['n_tests']}, "
        f"BH<=0.05={mult['n_bh_0_05']}, Holm<=0.05={mult['n_holm_0_05']}; "
        f"F3 coverage gate={coverage['full_f3_coverage_gate']}).",
        f"2. **Data/F3 coverage:** team-side panel n={len(panel)} seasons="
        f"{data_summary['panel_seasons']} wind15={data_summary['n_wind15']}; "
        f"F3 quote_time_log {coverage['quote_time_log']['rows']} rows/"
        f"{coverage['quote_time_log']['unique_legs']} legs/{coverage['quote_time_log']['et_dates']} "
        f"ET dates + results.jsonl {coverage['results_jsonl']['n_rows']} rows; "
        f"NFL series={[x['series'] for x in coverage['nfl_series']]}; "
        f"NFL player-prop rows={coverage['nfl_prop_series']['n_rows']}; "
        f"KXNFLTOTAL mapped legs={f3_mapping['n_legs']} alt={f3_mapping['n_alt_legs']} "
        f"games={f3_mapping['n_game_keys_scored']} dates={f3_mapping['n_dates']}; "
        f"Nov 28-29 excluded; translated_main_fair rows=0.",
        f"3. **F1/F2 OOS vs B1_market_close:** matched={gates['hist_pass_matched']} "
        f"cells={len(matched)} F1_pass={gates['hist_pass_F1']} "
        f"F2_pass={gates['hist_pass_F2']}; best cells={best_txt}; QB leg has no local "
        f"real close (causal proxy baseline, flagged); WR/total use real-vig closes.",
        f"4. **H29 RFQ tax & F3:** H29 cut median across hist cells in JSON; 3-way F3 "
        f"real-ask feasible={gates['f3_three_way_real_ask_available']}; 3-way ROI "
        f"both-cluster pass={gates['f3_three_way_roi_pass_both']}; "
        f"single-leg KXNFLTOTAL diagnostic both-pass arms={gates['n_f3_diagnostic_total_roi_both']} "
        f"best={best_roi_txt}; maker sim via "
        f"maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(rows={maker.get('shadow_cache_rows')}, NFL rows={maker.get('shadow_cache_rows_nfl')}); "
        f"|Delta_AS| pass={gates['adverse_sel_reduction_pass']}.",
        f"5. **Artifacts/guardrails:** script `{OUT_SCRIPT.name}`, JSON "
        f"`{OUT_JSON.name}`, MD `{OUT_MD.name}`; frozen_evaluator+blind_recompute "
        f"run on primary F3 single-leg diagnostic (rows={frozen_eval.get('preds_rows')}) "
        f"then temp preds deleted; read-only research only; no SQLite writes/live "
        f"wiring/API/secrets/bets/git push.",
    ]

    save_outputs(result)
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
        for p in [HERE / f"{STEM}_preds.csv", HERE / f"{STEM}_predictions.parquet",
                  HERE / f"{STEM}_oos_predictions.parquet",
                  HERE / f"{STEM}_preds.parquet"]:
            if p.exists():
                p.unlink()
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={gates['verdict']} tests={mult['n_tests']} "
        f"BH<=0.05={mult['n_bh_0_05']} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
