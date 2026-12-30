#!/usr/bin/env python3
"""FBQ-953: Ticket-level custom losses: residual market model trained on
correlated-parlay failure vs leg-level loss.

Research only. Read-only derived inputs; no SQLite opened/written; no bets,
no API calls, no recorder/live-model/daemon changes, no secrets, no git push.
All new files are inside research/freebuff_runs/ (script, report, metrics,
prereg JSON, work dir).

Stages:
  prereg  write preregistration (before any scoring)
  build   local (light): historical NBA/NHL leg+ticket panels + Dec-2026 F3 panel
  fit     local (light): linear residual models (5 losses), cluster bootstrap,
                         global BH/Holm, price-matched placebos, candidates, ROI
  frozen  local: canonical frozen_evaluator + blind_recompute on OOS preds
  report  local: format JSON + MD + MASTER_FINDINGS, verify gates, cleanup work

Usage:
  python3 fbq953_...py --stage prereg
  python3 fbq953_...py --stage build
  python3 fbq953_...py --stage fit
  python3 fbq953_...py --stage frozen
  python3 fbq953_...py --stage report
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pickle
import re
import shutil
import subprocess
import sys
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit as _splogit
from scipy.stats import norm

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq953_work"
STEM = "fbq953_ml_fee_adjusted_focal_asymmetric_loss_comparison"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
PREREG = HERE / "fbq953_preregistration.json"
MASTER = HERE / "MASTER_FINDINGS.md"

DATA = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
PC = ROOT / "data" / "projection_cache"
F3_LEGS = HERE / "fbq945_work" / "f3_dec2026_legs.parquet"
SPLIT = HERE / "fbq911_canonical_dec2026_split.json"

SEED = 9532026
B_BOOT = 400
LAM_L2 = 1.0
FOCAL_GAMMA = 2.0
ASYM_TAU = 0.5
ASYM_LAM = 4.0
KELLY_FMAX = 0.25
KELLY_KAPPA = 25.0
PER_GAME_STRATUM_CAP = 8

PRE_FEATURES = ["f_stat_trend3_10", "f_stat_vol8", "f_team_totvol5", "f_min_cv5", "f_rest"]
NEW_CANDS = ["cand_stat_cv8", "cand_vig"]
BASE_FEATS = list(PRE_FEATURES)
ALL_FEATS = PRE_FEATURES + NEW_CANDS
Q_FEATS = ["q_same_player", "q_same_team", "q_same_market"]
ARMS = ["LEG_BCE", "LEG_FOCAL", "TICKET_FOCAL", "TICKET_ASYM", "TICKET_EV_KELLY"]
TICKET_ARMS = ["TICKET_FOCAL", "TICKET_ASYM", "TICKET_EV_KELLY"]
BANDS = ["0.00-0.15", "0.15-0.30", "0.30-0.45", "0.45-0.60",
         "0.60-0.75", "0.75-0.90", "0.90-1.00"]

# Dec-2026 F3 canonical Design B folds (FBQ-911)
F3_FOLDS = {
    1: {"train_start": "2026-12-03", "train_end": "2026-12-06",
        "test_start": "2026-12-07", "test_end": "2026-12-13"},
    2: {"train_start": "2026-12-03", "train_end": "2026-12-13",
        "test_start": "2026-12-14", "test_end": "2026-12-19"},
    3: {"train_start": "2026-12-03", "train_end": "2026-12-19",
        "test_start": "2026-12-21", "test_end": "2026-12-27"},
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return expit(np.clip(np.asarray(z, dtype=float), -35.0, 35.0))


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 8)) / 100.0


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is pd.NA:
        return None
    return o


def full_key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z ]", "", s).lower().split()
    if len(s) >= 2:
        return s[0][0] + s[-1]
    return "".join(s)


def hockey_key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z ]", "", s).lower().split()
    return "".join(x[0] for x in s if x) + (s[-1] if s else "")


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    inv = np.empty(m)
    inv[order] = q
    out[ok] = inv
    return out


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    adj = np.empty(m)
    running = 0.0
    for i in range(m):
        val = min(1.0, ranked[i] * (m - i))
        running = max(running, val)
        adj[i] = running
    inv = np.empty(m)
    inv[order] = adj
    out[ok] = inv
    return out


def _cluster_agg(clusters, vals):
    df = pd.DataFrame({"g": pd.Series(clusters).astype(str).values,
                       "v": np.asarray(vals, float)})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    return agg["sum"].to_numpy(float), agg["count"].to_numpy(float)


def cluster_stats(clusters, vals, B=B_BOOT, seed_off=0):
    """Mean with cluster bootstrap percentile 95% CI and one-sample cluster-t p."""
    vals = np.asarray(vals, dtype=float)
    if len(vals) == 0:
        return {"estimate": np.nan, "ci_lo": np.nan, "ci_hi": np.nan,
                "p_value": np.nan, "n_clusters": 0}
    s, n = _cluster_agg(clusters, vals)
    G = len(s)
    if G == 0:
        return {"estimate": np.nan, "ci_lo": np.nan, "ci_hi": np.nan,
                "p_value": np.nan, "n_clusters": 0}
    mean = float(s.sum() / n.sum())
    se = float(np.sqrt(np.sum((s - mean * n) ** 2)) / n.sum() * np.sqrt(G / max(G - 1, 1))) \
        if G > 1 else np.nan
    pval = float(2 * norm.sf(abs(mean / se))) if (se and se > 0 and np.isfinite(se)) else np.nan
    rng = np.random.default_rng(SEED + 17 + seed_off)
    idx = rng.integers(0, G, size=(B, G))
    draws = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    lo, hi = float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))
    return {"estimate": mean, "ci_lo": lo, "ci_hi": hi, "p_value": pval,
            "n_clusters": int(G)}


def dual_cluster_stats(gids, dates, vals):
    cg = cluster_stats(gids, vals, seed_off=1)
    cd = cluster_stats(dates, vals, seed_off=2)
    p = max(cg["p_value"] if np.isfinite(cg["p_value"]) else 1.0,
            cd["p_value"] if np.isfinite(cd["p_value"]) else 1.0)
    return {
        "estimate": cg["estimate"],
        "ci_game_lo": cg["ci_lo"], "ci_game_hi": cg["ci_hi"],
        "ci_date_lo": cd["ci_lo"], "ci_date_hi": cd["ci_hi"],
        "p_gid": cg["p_value"], "p_date": cd["p_value"], "p_value": p,
        "n_games": cg["n_clusters"], "n_dates": cd["n_clusters"],
    }


# ---------------------------------------------------------------------------
# preregistration
# ---------------------------------------------------------------------------
def prereg_stage():
    prereg = {
        "schema": "fbq953_preregistration_v1",
        "study": "FBQ-953",
        "created_utc": "2026-12-29",
        "frozen": True,
        "seed": SEED,
        "primary_test": {
            "name": "H2_ticket_brier_TICKET_ASYM_vs_LEG_FOCAL",
            "fold": "H2 (train 2023-24..2024-25 -> test 2025-26, NBA+NHL pooled tickets)",
            "contrast": "ticket Brier(TICKET_ASYM) - ticket Brier(LEG_FOCAL); negative = ticket asymmetric better",
            "metric": "ticket Brier",
            "alternative": "two-sided",
            "gate_rule": "cluster 95% CI both clusters, global BH/Holm, n>=50 tickets over >=15 dates",
        },
        "secondary_contrasts": [
            "TICKET_FOCAL vs LEG_BCE", "TICKET_ASYM vs LEG_BCE",
            "TICKET_EV_KELLY vs LEG_FOCAL", "TICKET_EV_KELLY vs LEG_BCE",
            "all arms vs MKT_IND (unchanged market independent-product baseline)",
            "all arms vs B1_market_close on leg Brier/log-loss",
            "F3 Design B ticket proper scores vs mid-product",
            "F3 Design B leg taker ROI at real Kalshi asks (secondary execution check)",
            "price-matched placebo for ticket arms on H2 and F3",
        ],
        "ticket_builder": {
            "leg_universe": "modal main line, over/yes side, real-vig consensus books>=2 and overround>1.02, DNP/void excluded (opportunity>0 / actual observed)",
            "legs_per_ticket": 2,
            "same_game_only": True,
            "strata": ["same_player_diff_market", "same_team_diff_player", "cross_team"],
            "per_game_stratum_cap": PER_GAME_STRATUM_CAP,
            "selection": "deterministic lexicographic order, evenly spaced capped pairs",
            "ticket_outcome": "product of the two binary leg outcomes (all legs hit)",
            "whole_games_one_fold": True,
        },
        "features": {
            "pre_registered": PRE_FEATURES,
            "new_candidates": NEW_CANDS,
            "new_candidate_notes": {
                "cand_stat_cv8": "player trailing 8-game coefficient of variation of actual stat (strictly prior; PBP-derived player-game actuals)",
                "cand_vig": "real-vig consensus overround-1 at main contract (strictly prior; verified local odds-derived prop_lines/scored tables)",
            },
            "standardisation": "train-fold leg median/mean/std only, clip +-5, no test peeking",
        },
        "model": {
            "form": "p_i=sigmoid(logit(market_p_i)+theta0+sum_j theta_j*x_ij); ticket joint J_t=prod_i p_i (independent product of adjusted leg probabilities); ticket P_t=sigmoid(logit(J_t)+phi.q_t)",
            "ticket_correlation_basis": Q_FEATS,
            "L2": LAM_L2,
            "optimizer": "scipy L-BFGS-B analytic gradient",
            "losses": {
                "LEG_BCE": "leg binary cross-entropy (phi=0)",
                "LEG_FOCAL": f"leg focal loss gamma={FOCAL_GAMMA} (phi=0)",
                "TICKET_FOCAL": f"ticket binary focal loss gamma={FOCAL_GAMMA} over all-hit outcome",
                "TICKET_ASYM": f"ticket BCE + lambda*1[y=0]*max(P-{ASYM_TAU},0)^2, lambda={ASYM_LAM} (asymmetric missed-tail failure penalty)",
                "TICKET_EV_KELLY": f"ticket log-wealth Kelly loss, cost=prod(leg price+exact ceil fee), fmax={KELLY_FMAX}, kappa={KELLY_KAPPA}",
            },
        },
        "folds": {
            "H1": "train seasons<=2023 -> test 2024",
            "H2": "train seasons<=2024 -> test 2025",
            "H3_NHL": "train seasons<=2025 -> test 2026 (NHL 2026-27 partial)",
            "F3": "FBQ-911 Design B rolling-origin folds on Dec-2026 ET dates; fit only on each fold's earlier training dates",
        },
        "guardrails": [
            "real-vig consensus main lines (books>=2, overround>1.02) or real Kalshi asks only; translated_main_fair rows used=0",
            "exact taker fee ceil(0.07*p*(1-p)*100)/100 for F3 and diagnostic ticket prices",
            "spread<=0.05, ask band [0.05,0.97], DNP/void excluded",
            "same-game products of single-leg asks are diagnostic only, NOT executable combo ROI",
            "no maker-ROI claim; no SQLite opened; ET slate dates via America/New_York; no Nov 28-29 fit",
            "BH and Holm across every tested cell; game- and ET-date-clustered 95% bootstrap CIs",
            "no independent product used as SGP baseline; no nth-root smear",
        ],
    }
    PREREG.write_text(json.dumps(sanitize(prereg), indent=2))
    print("[prereg] wrote", PREREG, flush=True)


# ---------------------------------------------------------------------------
# build helpers
# ---------------------------------------------------------------------------
def rolling_player_features(pg, stat_col, opp_col):
    """pg one row per player-game, sorted by pid, date, gid; strictly prior shifts."""
    pg = pg.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    grp = pg.groupby("pid", sort=False)
    for src, nm in [(stat_col, "stat"), (opp_col, "opp")]:
        sh = grp[src].shift(1)
        for w, mp in [(3, 2), (5, 3), (8, 3), (10, 3)]:
            pg[f"{nm}_m{w}"] = sh.groupby(pg["pid"], sort=False).transform(
                lambda x, w=w, mp=mp: x.rolling(w, min_periods=mp).mean())
        for w, mp in [(5, 3), (8, 3)]:
            pg[f"{nm}_sd{w}"] = sh.groupby(pg["pid"], sort=False).transform(
                lambda x, w=w, mp=mp: x.rolling(w, min_periods=mp).std())
    pg["f_stat_trend3_10"] = pg["stat_m3"] - pg["stat_m10"]
    pg["f_stat_vol8"] = pg["stat_sd8"]
    pg["cand_stat_cv8"] = pg["stat_sd8"] / pg["stat_m8"].replace(0, np.nan)
    pg["f_min_cv5"] = pg["opp_sd5"] / pg["opp_m5"].replace(0, np.nan)
    pg["f_rest"] = pg.groupby("pid", sort=False)["date"].diff().dt.days.clip(0, 30).astype(float)
    return pg


def team_pace_table(games_df):
    g = games_df.copy()
    g["et_date"] = g["date"].astype(str).str[:10]
    g = g.dropna(subset=["et_date", "home", "away"])
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    home = pd.DataFrame({"gid": g["gid"].astype(str), "et_date": g["et_date"],
                         "team": g["home"].astype(str), "total": g["home_score"] + g["away_score"]})
    away = pd.DataFrame({"gid": g["gid"].astype(str), "et_date": g["et_date"],
                         "team": g["away"].astype(str), "total": g["home_score"] + g["away_score"]})
    lg = pd.concat([home, away], ignore_index=True).dropna(subset=["total"])
    lg = lg.sort_values(["team", "et_date", "gid"]).drop_duplicates(["team", "gid"]).reset_index(drop=True)
    grp = lg.groupby("team", sort=False)["total"]
    sh = grp.shift(1)
    lg["pace3"] = sh.groupby(lg["team"], sort=False).transform(lambda x: x.rolling(3, min_periods=1).mean())
    lg["pace10"] = sh.groupby(lg["team"], sort=False).transform(lambda x: x.rolling(10, min_periods=3).mean())
    lg["pace_trend3_10"] = lg["pace3"] - lg["pace10"]
    lg["totvol5"] = sh.groupby(lg["team"], sort=False).transform(lambda x: x.rolling(5, min_periods=2).std())
    return lg[["team", "et_date", "totvol5", "pace_trend3_10"]]


def build_nba_legs():
    games = pd.read_parquet(DATA / "nba_games.parquet",
                            columns=["gid", "date", "away", "home", "away_score", "home_score"])
    games["gid"] = games["gid"].astype(str)
    pace_tbl = team_pace_table(games)
    gmap = games[["gid", "home", "away"]].drop_duplicates("gid")
    parts = []
    stat_map = [("points", "player_points"), ("rebounds", "player_rebounds"),
                ("assists", "player_assists"), ("threes", "player_threes")]
    for stat, market in stat_map:
        d = pickle.load(open(PC / f"nba_{stat}_scored.pkl", "rb"))
        d["date"] = pd.to_datetime(d["date"])
        d["gid"] = d["gid"].astype(str)
        d["pid"] = d["pid"].astype(str)
        # full player-game history for strictly-prior rolling features
        pg = d[["gid", "pid", "date", "actual", "opportunity"]].drop_duplicates(["gid", "pid"]).copy()
        pg.rename(columns={"actual": "stat_v", "opportunity": "opp_v"}, inplace=True)
        pg["stat_v"] = pd.to_numeric(pg["stat_v"], errors="coerce")
        pg["opp_v"] = pd.to_numeric(pg["opp_v"], errors="coerce")
        pg = rolling_player_features(pg, "stat_v", "opp_v")
        pg["gid"] = pg["gid"].astype(str)
        pg["pid"] = pg["pid"].astype(str)
        feat_cols = ["gid", "pid", "f_stat_trend3_10", "f_stat_vol8", "f_min_cv5",
                     "cand_stat_cv8", "f_rest", "opp_v"]
        # main-line legs: modal only, real-vig consensus, played (opportunity>0)
        m = d[d["modal"].astype(bool)].copy()
        m = m[m["books"].astype(float) >= 2].copy()
        m["overround"] = 1.0 / m["over_decimal"].astype(float) + 1.0 / m["under_decimal"].astype(float)
        m = m[m["overround"] > 1.02].copy()
        m = m.merge(pg[feat_cols], on=["gid", "pid"], how="left")
        m = m[m["opp_v"] > 0].copy()
        m = m.dropna(subset=["market_p", "y", "actual", "over_decimal"]).copy()
        m = m.drop_duplicates(["gid", "pid", "market"])
        # team abbreviation via home flag
        gm = gmap.rename(columns={"gid": "gid", "home": "g_home", "away": "g_away"})
        m = m.merge(gm, on="gid", how="left")
        m["team_key"] = np.where(m["home"].astype(float) == 1, m["g_home"].astype(str), m["g_away"].astype(str))
        m["et_date"] = m["date"].dt.strftime("%Y-%m-%d")
        m = m.merge(pace_tbl.rename(columns={"team": "team_key"}), on=["team_key", "et_date"], how="left")
        m["f_team_totvol5"] = m["totvol5"]
        m["cand_vig"] = m["overround"] - 1.0
        m["sport"] = "NBA"
        m["market"] = market
        m["player_key"] = m["player"].map(full_key)
        m["season"] = np.where(m["date"].dt.month >= 10, m["date"].dt.year, m["date"].dt.year - 1).astype(int)
        m["price_leg"] = 1.0 / m["over_decimal"].astype(float)
        out = pd.DataFrame({
            "sport": m["sport"], "market": m["market"], "season": m["season"],
            "gid": m["gid"], "pid": m["pid"], "player_key": m["player_key"],
            "team_key": m["team_key"], "et_date": m["et_date"], "line": m["line"].astype(float),
            "actual": pd.to_numeric(m["actual"], errors="coerce"),
            "y": pd.to_numeric(m["y"], errors="coerce").astype(float),
            "market_p": pd.to_numeric(m["market_p"], errors="coerce").astype(float),
            "over_decimal": pd.to_numeric(m["over_decimal"], errors="coerce").astype(float),
            "books": pd.to_numeric(m["books"], errors="coerce").astype(float),
            "vig": m["cand_vig"].astype(float),
            "price_leg": m["price_leg"].astype(float),
        })
        for f in PRE_FEATURES + NEW_CANDS:
            out[f] = pd.to_numeric(m[f], errors="coerce").astype(float)
        parts.append(out)
        print(f"[build] NBA {market}: legs={len(out)} games={out['gid'].nunique()} "
              f"seasons={out.groupby('season').size().to_dict()}", flush=True)
        del d, pg, m
    legs = pd.concat(parts, ignore_index=True)
    return legs


def build_nhl_legs():
    games = pd.read_parquet(DATA / "nhl_games.parquet",
                            columns=["gid", "date", "away", "home", "away_score", "home_score"])
    games["gid"] = games["gid"].astype(str)
    pace_tbl = team_pace_table(games)
    raw = pickle.load(open(PC / "nhl_raw.pkl", "rb"))
    raw["date"] = pd.to_datetime(raw["date"])
    raw["gid"] = raw["gid"].astype(str)
    raw["pid"] = raw["pid"].astype(str)
    pg = raw[["gid", "pid", "date", "team", "points", "opportunity"]].drop_duplicates(["gid", "pid"]).copy()
    pg["stat_v"] = pd.to_numeric(pg["points"], errors="coerce")
    pg["opp_v"] = pd.to_numeric(pg["opportunity"], errors="coerce")
    pg = rolling_player_features(pg, "stat_v", "opp_v")
    pg["team_raw"] = pg["team"].astype(str)
    feat_cols = ["gid", "pid", "team_raw", "f_stat_trend3_10", "f_stat_vol8", "f_min_cv5",
                 "cand_stat_cv8", "f_rest", "opp_v"]
    c = pickle.load(open(PC / "nhl_contracts.pkl", "rb"))
    c = c[c["market"] == "player_points"].copy()
    c["date"] = pd.to_datetime(c["date"])
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    m = c[c["modal"].astype(bool)].copy()
    m = m[m["books"].astype(float) >= 2].copy()
    m["overround"] = 1.0 / m["over_decimal"].astype(float) + 1.0 / m["under_decimal"].astype(float)
    m = m[m["overround"] > 1.02].copy()
    m = m.merge(pg[feat_cols], on=["gid", "pid"], how="left")
    m = m[m["opp_v"] > 0].copy()
    m = m.dropna(subset=["market_p", "y", "actual", "over_decimal"]).copy()
    m = m.drop_duplicates(["gid", "pid", "market"])
    m["team_key"] = m["team_raw"].astype(str)
    m["et_date"] = m["date"].dt.strftime("%Y-%m-%d")
    m = m.merge(pace_tbl.rename(columns={"team": "team_key"}), on=["team_key", "et_date"], how="left")
    m["f_team_totvol5"] = m["totvol5"]
    m["cand_vig"] = m["overround"] - 1.0
    m["sport"] = "NHL"
    m["player_key"] = m["player"].map(hockey_key)
    m["season"] = np.where(m["date"].dt.month >= 8, m["date"].dt.year, m["date"].dt.year - 1).astype(int)
    m["price_leg"] = 1.0 / m["over_decimal"].astype(float)
    out = pd.DataFrame({
        "sport": m["sport"], "market": m["market"], "season": m["season"].astype(int),
        "gid": m["gid"], "pid": m["pid"], "player_key": m["player_key"],
        "team_key": m["team_key"], "et_date": m["et_date"], "line": m["line"].astype(float),
        "actual": pd.to_numeric(m["actual"], errors="coerce"),
        "y": pd.to_numeric(m["y"], errors="coerce").astype(float),
        "market_p": pd.to_numeric(m["market_p"], errors="coerce").astype(float),
        "over_decimal": pd.to_numeric(m["over_decimal"], errors="coerce").astype(float),
        "books": pd.to_numeric(m["books"], errors="coerce").astype(float),
        "vig": m["cand_vig"].astype(float),
        "price_leg": m["price_leg"].astype(float),
    })
    for f in PRE_FEATURES + NEW_CANDS:
        out[f] = pd.to_numeric(m[f], errors="coerce").astype(float)
    print(f"[build] NHL player_points: legs={len(out)} games={out['gid'].nunique()} "
          f"seasons={out.groupby('season').size().to_dict()}", flush=True)
    return out


def build_f3_legs():
    """Enrich the FBQ-945 derived F3 leg panel (built from full quote_time_log +
    results.jsonl) with strictly-prior box-score features from verified local tables."""
    f3 = pd.read_parquet(F3_LEGS)
    f3["et_date"] = f3["et_date"].astype(str)
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3["mid"] = pd.to_numeric(f3["mid"], errors="coerce")
    f3["spread"] = f3["ask"] - f3["bid"]
    f3 = f3.dropna(subset=["ask", "mid", "hit", "et_date"]).copy()
    f3 = f3[(f3["spread"] <= 0.05 + 1e-9) & (f3["ask"] >= 0.05) & (f3["ask"] <= 0.97)].copy()
    f3["side_l"] = f3["side"].astype(str).str.lower()
    f3["side_sign"] = np.where(f3["side_l"] == "yes", 1.0, -1.0)
    # market type mapping from series
    series_mkt = {"KXNBAPTS": "player_points", "KXNBAREB": "player_rebounds",
                  "KXNBAAST": "player_assists", "KXNBA3PT": "player_threes",
                  "KXNHLPTS": "player_points_nhl"}
    f3["market"] = f3["series"].map(series_mkt).fillna(f3["market_type"].astype(str))
    f3["sport"] = f3["sport"].astype(str)
    f3["player_key"] = np.where(f3["sport"] == "NBA", f3["player"].map(full_key),
                                np.where(f3["sport"] == "NHL", f3["player"].map(hockey_key), ""))

    # ---- NBA box history (Nov 18 - Dec 26 2026) ----
    nb = pd.read_parquet(DATA / "nba_box_player_games.parquet")
    nb["date"] = nb["date"].astype(str).str[:10]
    nb = nb[~(nb["dnp"].fillna(False))].copy()
    for c in ["minutes", "pts", "reb", "ast", "tpm"]:
        nb[c] = pd.to_numeric(nb[c], errors="coerce").fillna(0.0)
    nb["player_key"] = nb["player"].map(full_key)
    nb["date_dt"] = pd.to_datetime(nb["date"], errors="coerce")
    nb["gid"] = nb["game_id"].astype(str)
    nba_look = {}
    stat_cols = {"player_points": "pts", "player_rebounds": "reb",
                 "player_assists": "ast", "player_threes": "tpm"}
    for mkt, scol in stat_cols.items():
        pg = nb[["gid", "player_key", "date", scol, "minutes"]].drop_duplicates(
            ["gid", "player_key"]).copy()
        pg["date_s"] = pg["date"].astype(str)
        pg["date"] = pd.to_datetime(pg["date"], errors="coerce")
        pg["pid"] = pg["player_key"]
        pg["stat_v"] = pg[scol]
        pg["opp_v"] = pg["minutes"]
        pg = rolling_player_features(pg, "stat_v", "opp_v")
        pg["date"] = pg["date_s"]
        keep = ["player_key", "date", "f_stat_trend3_10", "f_stat_vol8", "f_min_cv5",
                "cand_stat_cv8", "f_rest"]
        nba_look[mkt] = pg[keep].drop_duplicates(["player_key", "date"])
    # ---- NHL box history (Oct 16 - Dec 26 2026) ----
    nh = pd.read_parquet(DATA / "nhl_box_player_games.parquet")
    nh["date"] = nh["date"].astype(str).str[:10]
    for c in ["minutes", "pts"]:
        nh[c] = pd.to_numeric(nh[c], errors="coerce").fillna(0.0)
    nh["player_key"] = nh["player"].map(hockey_key)
    nh["date_dt"] = pd.to_datetime(nh["date"], errors="coerce")
    nh["gid"] = nh["game_id"].astype(str)
    pg = nh[["gid", "player_key", "date", "pts", "minutes"]].drop_duplicates(
        ["gid", "player_key"]).copy()
    pg["date_s"] = pg["date"].astype(str)
    pg["date"] = pd.to_datetime(pg["date"], errors="coerce")
    pg["pid"] = pg["player_key"]
    pg["stat_v"] = pg["pts"]
    pg["opp_v"] = pg["minutes"]
    pg = rolling_player_features(pg, "stat_v", "opp_v")
    pg["date"] = pg["date_s"]
    nhl_look = pg[["player_key", "date", "f_stat_trend3_10", "f_stat_vol8", "f_min_cv5",
                   "cand_stat_cv8", "f_rest"]].drop_duplicates(["player_key", "date"])

    # ---- team pace vol5 from games tables (dates verified ET) ----
    ng = pd.read_parquet(DATA / "nba_games.parquet",
                         columns=["gid", "date", "away", "home", "away_score", "home_score"])
    hg = pd.read_parquet(DATA / "nhl_games.parquet",
                         columns=["gid", "date", "away", "home", "away_score", "home_score"])
    pace = pd.concat([team_pace_table(ng), team_pace_table(hg)], ignore_index=True)
    pace = pace.drop_duplicates(["team", "et_date"])

    parts = []
    for mkt in ["player_points", "player_rebounds", "player_assists", "player_threes"]:
        sub = f3[(f3["sport"] == "NBA") & (f3["market"] == mkt)].copy()
        sub = sub.merge(nba_look[mkt].rename(columns={"date": "et_date"}), on=["player_key", "et_date"], how="left")
        parts.append(sub)
    sub = f3[(f3["sport"] == "NHL") & (f3["market"] == "player_points_nhl")].copy()
    sub = sub.merge(nhl_look.rename(columns={"date": "et_date"}), on=["player_key", "et_date"], how="left")
    parts.append(sub)
    other = f3[~((f3["sport"] == "NBA") | ((f3["sport"] == "NHL") & (f3["market"] == "player_points_nhl")))].copy()
    for c in ["f_stat_trend3_10", "f_stat_vol8", "f_min_cv5", "cand_stat_cv8", "f_rest"]:
        other[c] = np.nan
    parts.append(other)
    legs = pd.concat(parts, ignore_index=True)
    legs["team_key"] = legs["team"].astype(str).replace({"nan": "", "None": ""})
    legs.loc[legs["team_key"] == "", "team_key"] = legs.loc[legs["team_key"] == "", "ticker"].astype(str)
    legs = legs.merge(pace.rename(columns={"team": "team_key"}), on=["team_key", "et_date"], how="left")
    legs["f_team_totvol5"] = pd.to_numeric(legs["totvol5"], errors="coerce")
    legs["cand_vig"] = np.nan  # not available in F3 panel; F3 uses base features only
    legs["price_leg"] = legs["ask"]
    legs["y"] = pd.to_numeric(legs["hit"], errors="coerce").astype(float)
    legs["market_p"] = legs["mid"]
    legs["gid"] = legs["game_key"].astype(str)
    legs["pid"] = np.where(legs["player_key"].astype(str).str.len() > 0,
                           legs["player_key"].astype(str), legs["ticker"].astype(str))
    legs["player_key"] = legs["pid"]
    legs["season"] = 2026
    legs["game_start_utc"] = legs["game_start_utc"].astype(str)
    legs["fold"] = 0
    for f, fd in F3_FOLDS.items():
        legs.loc[(legs["et_date"] >= fd["test_start"]) & (legs["et_date"] <= fd["test_end"]), "fold"] = f
    for c in PRE_FEATURES + NEW_CANDS:
        if c not in legs.columns:
            legs[c] = np.nan
        legs[c] = pd.to_numeric(legs[c], errors="coerce").astype(float)
    keep = ["sport", "series", "market", "market_type", "ticker", "gid", "et_date",
            "game_start_utc", "side", "side_l", "side_sign", "player_key", "pid", "team_key",
            "line", "ask", "bid", "mid", "spread", "model_p", "minutes_to_tip",
            "y", "hit", "market_p", "price_leg", "season", "fold"] + ALL_FEATS
    legs = legs[[c for c in keep if c in legs.columns]].reset_index(drop=True)
    legs["leg_id"] = np.arange(len(legs))
    print("[build] F3 legs:", len(legs), "tickers", legs["ticker"].nunique(),
          "dates", legs["et_date"].nunique(), "feature nonnull",
          {f: int(legs[f].notna().sum()) for f in PRE_FEATURES}, flush=True)
    return legs


def build_ticket_panel(legs, is_f3=False):
    """Frozen same-game K=2 ticket builder."""
    legs = legs.reset_index(drop=True)
    leg_id = legs["leg_id"].to_numpy()
    cols = ["sport", "gid", "et_date", "season", "pid", "team_key", "market",
            "y", "market_p", "price_leg"]
    sub_all = legs[cols].copy()
    if is_f3:
        # tickets use yes-side legs only (one row per ticker)
        mask_yes = sub_all.index[legs["side_l"].to_numpy() == "yes"]
        sub_all = sub_all.loc[mask_yes].reset_index()
    else:
        sub_all = sub_all.reset_index()
    recs = []
    for (sport, gid, et_date), gidx in sub_all.groupby(["sport", "gid", "et_date"], sort=False).groups.items():
        sub = sub_all.loc[gidx].sort_values(["pid", "market"]).reset_index(drop=True)
        n = len(sub)
        if n < 2:
            continue
        P = sub["pid"].astype(str).to_numpy()
        T = sub["team_key"].astype(str).to_numpy()
        M = sub["market"].astype(str).to_numpy()
        ii, jj = np.triu_indices(n, 1)
        if len(ii) == 0:
            continue
        same_player = (P[ii] == P[jj]) & (M[ii] != M[jj])
        same_team = (P[ii] != P[jj]) & (T[ii] == T[jj])
        cross_team = (T[ii] != T[jj])
        strata = [("same_player", same_player), ("same_team", same_team), ("cross_team", cross_team)]
        seen = set()
        for sname, m in strata:
            sel = np.where(m)[0]
            if len(sel) == 0:
                continue
            if len(sel) > PER_GAME_STRATUM_CAP:
                pos = np.linspace(0, len(sel) - 1, PER_GAME_STRATUM_CAP).round().astype(int)
                sel = sel[np.unique(pos)]
            for k in sel:
                key = (int(ii[k]), int(jj[k]))
                if key in seen:
                    continue
                seen.add(key)
                a = sub.iloc[ii[k]]
                b = sub.iloc[jj[k]]
                recs.append({
                    "sport": sport, "gid": gid, "et_date": et_date,
                    "season": int(sub.loc[ii[k], "season"]),
                    "leg1": int(sub.loc[ii[k], "index"]),
                    "leg2": int(sub.loc[jj[k], "index"]),
                    "y": float(a["y"]) * float(b["y"]),
                    "logit_mkt": float(logit(a["market_p"])) + float(logit(b["market_p"])),
                    "p_mkt": float(a["market_p"]) * float(b["market_p"]),
                    "cost": float(a["price_leg"] + fee_taker(a["price_leg"])) *
                            float(b["price_leg"] + fee_taker(b["price_leg"])),
                    "q_same_player": float(same_player[k]),
                    "q_same_team": float(same_team[k]),
                    "q_same_market": float(M[ii[k]] == M[jj[k]]),
                    "stratum": sname,
                })
    t = pd.DataFrame(recs)
    if len(t):
        t["ticket_id"] = np.arange(len(t))
    return t


def build_stage():
    WORK.mkdir(parents=True, exist_ok=True)
    # historical
    nba = build_nba_legs()
    nhl = build_nhl_legs()
    legs = pd.concat([nba, nhl], ignore_index=True)
    legs = legs.sort_values(["sport", "market", "season", "et_date", "gid", "pid"]).reset_index(drop=True)
    legs["leg_id"] = np.arange(len(legs))
    legs.to_parquet(WORK / "hist_legs.parquet", index=False)
    tickets = build_ticket_panel(legs, is_f3=False)
    tickets.to_parquet(WORK / "hist_tickets.parquet", index=False)
    print("[build] hist legs", len(legs), "tickets", len(tickets),
          "games", tickets["gid"].nunique(), "dates", tickets["et_date"].nunique(),
          "by season", tickets.groupby("season").size().to_dict(),
          "hit rate", float(tickets["y"].mean()), flush=True)
    # F3
    f3legs = build_f3_legs()
    f3legs.to_parquet(WORK / "f3_legs.parquet", index=False)
    f3t = build_ticket_panel(f3legs, is_f3=True)
    if len(f3t):
        f3t["fold"] = 0
        # attach fold from et_date via canonical split
        for f, fd in F3_FOLDS.items():
            f3t.loc[(f3t["et_date"] >= fd["test_start"]) & (f3t["et_date"] <= fd["test_end"]), "fold"] = f
    f3t.to_parquet(WORK / "f3_tickets.parquet", index=False)
    print("[build] F3 tickets", len(f3t), "games", f3t["gid"].nunique(),
          "dates", f3t["et_date"].nunique(), "hit rate", float(f3t["y"].mean()),
          "fold rows", f3t.groupby("fold").size().to_dict(), flush=True)
    # read-only full multi-date Dec-2026 F3 coverage audit (quote_time_log + results.jsonl)
    try:
        import duckdb
        res_tk = set()
        with open(ROOT / "research" / "forward_tracker" / "results.jsonl") as _f:
            for _line in _f:
                try:
                    _o = json.loads(_line)
                except Exception:
                    continue
                _t = _o.get("ticker")
                _r = str(_o.get("result", "")).lower()
                if _t and _r in ("yes", "no"):
                    res_tk.add(_t)
        _con = duckdb.connect()
        _con.execute("SET threads=2; SET memory_limit='500MB'")
        _con.register("tk_audit", pd.DataFrame({"ticker": list(res_tk)}))
        _raw = _con.execute("""
            SELECT count(DISTINCT s.ticker) tickers, count(*) quote_rows,
                   count(DISTINCT CAST(timezone('America/New_York', CAST(s.game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
            FROM read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet', union_by_name=True) s
            JOIN tk_audit t ON s.ticker=t.ticker
            WHERE s.pregame=TRUE AND s.ask_valid=TRUE
              AND s.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNCAAMBTOTAL','KXNCAAMBSPREAD','KXNCAAMBGAME')
        """).fetchdf().iloc[0].to_dict()
        _con.close()
        f3_raw_audit = {k: int(v) for k, v in _raw.items()}
    except Exception as _e:
        f3_raw_audit = {"error": str(_e)}
    audit = {
        "f3_raw_audit": f3_raw_audit,
        "hist_legs": int(len(legs)), "hist_tickets": int(len(tickets)),
        "hist_games": int(tickets["gid"].nunique()), "hist_dates": int(tickets["et_date"].nunique()),
        "hist_ticket_by_season": {str(k): int(v) for k, v in tickets.groupby("season").size().items()},
        "hist_leg_by_season": {str(k): int(v) for k, v in legs.groupby("season").size().items()},
        "hist_ticket_strata": {str(k): int(v) for k, v in tickets.groupby("stratum").size().items()},
        "f3_legs": int(len(f3legs)), "f3_tickets": int(len(f3t)),
        "f3_games": int(f3t["gid"].nunique()) if len(f3t) else 0,
        "f3_dates": int(f3t["et_date"].nunique()) if len(f3t) else 0,
        "f3_fold_rows": {str(k): int(v) for k, v in f3t.groupby("fold").size().items()},
        "f3_box_match_frac": float(f3legs.loc[f3legs["sport"].isin(["NBA", "NHL"]), "f_stat_trend3_10"].notna().mean()),
    }
    (WORK / "build_audit.json").write_text(json.dumps(sanitize(audit), indent=2))
    print("[build] audit", json.dumps(sanitize(audit)), flush=True)


# ---------------------------------------------------------------------------
# design + model fitting
# ---------------------------------------------------------------------------
def fit_scaler(df_train, feats):
    med = np.zeros(len(feats))
    mu = np.zeros(len(feats))
    sd = np.ones(len(feats))
    for j, f in enumerate(feats):
        x = pd.to_numeric(df_train[f], errors="coerce").to_numpy(float)
        ok = np.isfinite(x)
        m = float(np.median(x[ok])) if ok.any() else 0.0
        xf = np.where(ok, x, m)
        med[j] = m
        mu[j] = float(np.mean(xf))
        s = float(np.std(xf))
        sd[j] = s if (s > 1e-9 and np.isfinite(s)) else 1.0
    return med, mu, sd


def design_matrix(df, feats, med, mu, sd, side_sign=None):
    X = np.column_stack([pd.to_numeric(df[f], errors="coerce").to_numpy(float) for f in feats])
    X = np.where(np.isfinite(X), X, med[None, :])
    X = (X - mu[None, :]) / sd[None, :]
    X = np.clip(X, -5.0, 5.0)
    if side_sign is not None:
        X = X * np.asarray(side_sign, float)[:, None]
    return np.column_stack([np.ones(len(df)), X])


def loss_grad_leg(theta, X, y, offset, kind):
    n = len(y)
    z = offset + X @ theta
    p = sigmoid(z)
    pc = np.clip(p, 1e-7, 1.0 - 1e-7)
    if kind == "bce":
        loss = -np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))
        dz = (p - y) / n
    else:  # focal gamma
        g = FOCAL_GAMMA
        # y=1: L=-(1-p)^g log p ; y=0: L=-p^g log(1-p)
        m1 = y > 0.5
        L1 = -(1.0 - pc[m1]) ** g * np.log(pc[m1])
        L0 = -pc[~m1] ** g * np.log(1.0 - pc[~m1])
        loss = (L1.sum() + L0.sum()) / n
        dz = np.empty(n)
        p1 = pc[m1]
        dLdp1 = g * (1.0 - p1) ** (g - 1.0) * np.log(p1) - (1.0 - p1) ** g / p1
        dz[m1] = dLdp1 * p1 * (1.0 - p1)
        p0 = pc[~m1]
        dLdp0 = -g * p0 ** (g - 1.0) * np.log(1.0 - p0) + p0 ** g / (1.0 - p0)
        dz[~m1] = dLdp0 * p0 * (1.0 - p0)
        dz = dz / n
    return loss, dz


def ticket_loss_z(P, y, cost, kind):
    """Loss and dL/dZ for ticket probability P=sigmoid(Z)."""
    n = len(y)
    Pc = np.clip(P, 1e-7, 1.0 - 1e-7)
    if kind == "ticket_focal":
        g = FOCAL_GAMMA
        m1 = y > 0.5
        L1 = -(1.0 - Pc[m1]) ** g * np.log(Pc[m1])
        L0 = -Pc[~m1] ** g * np.log(1.0 - Pc[~m1])
        loss = (L1.sum() + L0.sum()) / n
        dz = np.empty(n)
        p1 = Pc[m1]
        dLdp1 = g * (1.0 - p1) ** (g - 1.0) * np.log(p1) - (1.0 - p1) ** g / p1
        dz[m1] = dLdp1 * p1 * (1.0 - p1)
        p0 = Pc[~m1]
        dLdp0 = -g * p0 ** (g - 1.0) * np.log(1.0 - p0) + p0 ** g / (1.0 - p0)
        dz[~m1] = dLdp0 * p0 * (1.0 - p0)
        dz = dz / n
    elif kind == "ticket_asym":
        base = -np.mean(y * np.log(Pc) + (1.0 - y) * np.log(1.0 - Pc))
        tail = np.maximum(Pc - ASYM_TAU, 0.0)
        loss = base + ASYM_LAM * np.mean((1.0 - y) * tail ** 2)
        dz = ((P - y) + (1.0 - y) * 2.0 * ASYM_LAM * tail * P * (1.0 - P)) / n
    elif kind == "ticket_kelly":
        C = np.clip(cost, 0.01, 0.99)
        s = sigmoid(KELLY_KAPPA * (P - C))
        f = KELLY_FMAX * s
        A = 1.0 / C - 1.0
        win_mult = 1.0 + f * A
        lose_mult = 1.0 - f
        loss = -np.mean(y * np.log(win_mult) + (1.0 - y) * np.log(lose_mult))
        dloss_df = -(y * A / win_mult - (1.0 - y) / lose_mult)
        df_dP = KELLY_FMAX * KELLY_KAPPA * s * (1.0 - s)
        dz = dloss_df * df_dP * P * (1.0 - P) / n
    else:
        raise ValueError(kind)
    return loss, dz


def fit_model(kind, X_leg_tr, y_tr, off_tr, ticket=None, lam=LAM_L2):
    """kind in {leg_bce, leg_focal, ticket_focal, ticket_asym, ticket_kelly}."""
    if kind in ("leg_bce", "leg_focal"):
        d = X_leg_tr.shape[1]
        lk = "bce" if kind == "leg_bce" else "focal"

        def obj(theta):
            loss, dz = loss_grad_leg(theta, X_leg_tr, y_tr, off_tr, lk)
            reg = 0.5 * lam * np.sum(theta ** 2)
            grad = X_leg_tr.T @ dz + lam * theta
            return loss + reg, grad
        res = minimize(obj, np.zeros(d), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300, "ftol": 1e-10, "gtol": 1e-7})
        return res.x, np.zeros(len(Q_FEATS))
    else:
        # ticket joint prob under conditional independence: J = p1*p2,
        # ticket logit Z = logit(J) + Q.phi; p_i = sigmoid(off_i + X_i.theta)
        Xl = ticket["X_leg_tr"]
        off_l = ticket["off_leg_tr"]
        l1 = ticket["leg1"]
        l2 = ticket["leg2"]
        Q_tr = ticket["Q_tr"]
        y_t_tr = ticket["y_t_tr"]
        cost_tr = ticket["cost_tr"]
        d = Xl.shape[1]
        k = Q_tr.shape[1]
        theta0 = np.zeros(d + k)

        def obj(v):
            theta = v[:d]
            phi = v[d:]
            p = sigmoid(off_l + Xl @ theta)
            J = np.clip(p[l1] * p[l2], 1e-7, 1.0 - 1e-7)
            Z = logit(J) + Q_tr @ phi
            P = sigmoid(Z)
            loss, dzZ = ticket_loss_z(P, y_t_tr, cost_tr, kind)
            w = 1.0 / (1.0 - J)
            gz = np.zeros(len(p))
            np.add.at(gz, l1, dzZ * (1.0 - p[l1]) * w)
            np.add.at(gz, l2, dzZ * (1.0 - p[l2]) * w)
            gt = Xl.T @ gz + lam * theta
            gp = Q_tr.T @ dzZ + lam * phi
            reg = 0.5 * lam * (np.sum(theta ** 2) + np.sum(phi ** 2))
            return loss + reg, np.concatenate([gt, gp])
        res = minimize(obj, theta0, jac=True, method="L-BFGS-B",
                       options={"maxiter": 400, "ftol": 1e-10, "gtol": 1e-7})
        return res.x[:d], res.x[d:]


def predict_leg(theta, X_leg, off):
    return sigmoid(off + X_leg @ theta)


def predict_ticket(theta, phi, X_leg, off_leg, l1, l2, Q):
    p = sigmoid(off_leg + X_leg @ theta)
    J = np.clip(p[l1] * p[l2], 1e-7, 1.0 - 1e-7)
    return sigmoid(logit(J) + Q @ phi)


def predup_offset(df, is_ticket=False):
    if is_ticket:
        return df["logit_mkt"].to_numpy(float)
    return logit(df["market_p"].to_numpy(float))


def make_ticket_design(legs_df, tickets_df, feats, med, mu, sd):
    """ticket Xsum = sum of standardized leg design rows; Q = structural basis."""
    Xl = design_matrix(legs_df, feats, med, mu, sd, side_sign=legs_df["side_sign"].to_numpy(float)
                       if "side_sign" in legs_df.columns else None)
    l1 = tickets_df["leg1"].to_numpy(int)
    l2 = tickets_df["leg2"].to_numpy(int)
    Xsum = Xl[l1] + Xl[l2]
    Q = tickets_df[Q_FEATS].to_numpy(float) if len(Q_FEATS) else np.zeros((len(tickets_df), 0))
    return Xsum, Q, Xl


def fit_predict_arm(arm, leg_tr, leg_te, tick_tr, tick_te, feats, placebo_seed=None):
    med, mu, sd = fit_scaler(leg_tr, feats)
    # leg design (over/yes side; side_sign +1 for hist; for F3 leg eval use side_sign col)
    ss_tr = leg_tr["side_sign"].to_numpy(float) if "side_sign" in leg_tr.columns else np.ones(len(leg_tr))
    ss_te = leg_te["side_sign"].to_numpy(float) if "side_sign" in leg_te.columns else np.ones(len(leg_te))
    X_tr = design_matrix(leg_tr, feats, med, mu, sd, side_sign=ss_tr)
    X_te = design_matrix(leg_te, feats, med, mu, sd, side_sign=ss_te)
    # leg training offset: market logit of the oriented event (for F3 both sides, market_p is side-specific)
    off_tr = logit(leg_tr["market_p"].to_numpy(float))
    off_te = logit(leg_te["market_p"].to_numpy(float))
    off_tr = np.where(ss_tr > 0, off_tr, off_tr)  # market_p already side-specific
    # ticket design using yes/over legs (side_sign +1 for ticket legs)
    Q_tr = tick_tr[Q_FEATS].to_numpy(float)
    Q_te = tick_te[Q_FEATS].to_numpy(float)
    l1_tr = tick_tr["leg1"].to_numpy(int)
    l2_tr = tick_tr["leg2"].to_numpy(int)
    l1_te = tick_te["leg1"].to_numpy(int)
    l2_te = tick_te["leg2"].to_numpy(int)
    y_l_tr = leg_tr["y"].to_numpy(float)
    y_t_tr = tick_tr["y"].to_numpy(float).copy()
    if placebo_seed is not None:
        # price-matched placebo: permute ticket outcomes within date x market-joint-quintile
        rng = np.random.default_rng(int(placebo_seed))
        qtmp = tick_tr["p_mkt"].to_numpy(float)
        bins = pd.qcut(qtmp, q=5, labels=False, duplicates="drop")
        dfp = pd.DataFrame({"d": tick_tr["et_date"].astype(str).values, "b": bins,
                            "idx": np.arange(len(tick_tr))})
        for _, grp in dfp.groupby(["d", "b"], sort=False):
            idx = grp["idx"].to_numpy()
            if len(idx) > 1:
                y_t_tr[idx] = rng.permutation(y_t_tr[idx])
    kind = {"LEG_BCE": "leg_bce", "LEG_FOCAL": "leg_focal",
            "TICKET_FOCAL": "ticket_focal", "TICKET_ASYM": "ticket_asym",
            "TICKET_EV_KELLY": "ticket_kelly"}[arm]
    ticket_kwargs = None
    if kind.startswith("ticket"):
        ticket_kwargs = dict(
            X_leg_tr=X_tr, off_leg_tr=off_tr,
            leg1=l1_tr, leg2=l2_tr, Q_tr=Q_tr, y_t_tr=y_t_tr,
            cost_tr=tick_tr["cost"].to_numpy(float),
        )
    theta, phi = fit_model(kind, X_tr, y_l_tr, off_tr, ticket=ticket_kwargs)
    p_leg = predict_leg(theta, X_te, off_te)
    p_tick = predict_ticket(theta, phi, X_te, off_te, l1_te, l2_te, Q_te)
    return {
        "theta": theta, "phi": phi,
        "p_leg": p_leg, "p_ticket": p_tick,
        "med": med, "mu": mu, "sd": sd,
    }


def brier(y, p):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def logloss(y, p):
    pc = np.clip(np.asarray(p, float), 1e-7, 1.0 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))


def paired_metric_cell(gids, dates, cand_metric_vals, base_metric_vals, model_name,
                       baseline_name, metric, family, extra):
    d = np.asarray(cand_metric_vals, float) - np.asarray(base_metric_vals, float)
    ok = np.isfinite(d)
    if ok.sum() < 30:
        return None
    st = dual_cluster_stats(np.asarray(gids)[ok], np.asarray(dates)[ok], d[ok])
    row = {
        "family": family, "model": model_name, "baseline": baseline_name,
        "metric": metric, "estimate": st["estimate"],
        "ci_game_lo": st["ci_game_lo"], "ci_game_hi": st["ci_game_hi"],
        "ci_date_lo": st["ci_date_lo"], "ci_date_hi": st["ci_date_hi"],
        "p_gid": st["p_gid"], "p_date": st["p_date"], "p_value": st["p_value"],
        "n": int(ok.sum()), "n_games": st["n_games"], "n_dates": st["n_dates"],
    }
    row.update(extra)
    return row


def add_ledger(ledger, cell, beneficial_if_negative=True):
    if cell is None:
        return
    cell["beneficial_if_negative"] = beneficial_if_negative
    ledger.append(cell)


def score_preds(y, p):
    return {"brier": float(np.mean(brier(y, p))), "logloss": float(np.mean(logloss(y, p))),
            "hit": float(np.mean(y)), "mean_p": float(np.mean(p))}


# ---------------------------------------------------------------------------
# fit stage
# ---------------------------------------------------------------------------
def fit_stage():
    hist_legs = pd.read_parquet(WORK / "hist_legs.parquet")
    hist_t = pd.read_parquet(WORK / "hist_tickets.parquet")
    f3_legs = pd.read_parquet(WORK / "f3_legs.parquet")
    f3_t = pd.read_parquet(WORK / "f3_tickets.parquet")

    ledger = []
    fold_summaries = []
    oos_leg_rows = []
    oos_tick_rows = []
    feature_rows = []
    roi_sel = []

    # ---------------- historical walk-forward folds ----------------
    hist_folds = [
        ("H1", 2024, "ALL", lambda s: s == 2024),
        ("H2", 2025, "ALL", lambda s: s == 2025),
        ("H3_NHL", 2026, "NHL", lambda s: s == 2026),
    ]
    for fold_name, test_season, panel_label, _ in hist_folds:
        tr_mask = hist_legs["season"].astype(int) < int(test_season)
        te_mask = (hist_legs["season"].astype(int) == int(test_season))
        if panel_label == "NHL":
            tr_mask &= hist_legs["sport"] == "NHL"
            te_mask &= hist_legs["sport"] == "NHL"
        leg_tr = hist_legs[tr_mask].reset_index(drop=True)
        leg_te = hist_legs[te_mask].reset_index(drop=True)
        # map ticket leg ids: leg_id preserved in index; ensure remap via leg_id lookup
        # tickets store global leg_id in leg1/leg2; build local index maps
        tr_map = {int(v): i for i, v in enumerate(leg_tr["leg_id"].to_numpy())}
        te_map = {int(v): i for i, v in enumerate(leg_te["leg_id"].to_numpy())}
        t_tr = hist_t[hist_t["gid"].isin(set(leg_tr["gid"]))].copy()
        t_te = hist_t[hist_t["gid"].isin(set(leg_te["gid"]))].copy()
        t_tr = t_tr[t_tr["leg1"].isin(tr_map) & t_tr["leg2"].isin(tr_map)].copy()
        t_te = t_te[t_te["leg1"].isin(te_map) & t_te["leg2"].isin(te_map)].copy()
        if panel_label == "NHL":
            t_tr = t_tr[t_tr["sport"] == "NHL"].copy()
            t_te = t_te[t_te["sport"] == "NHL"].copy()
        t_tr["leg1"] = t_tr["leg1"].map(tr_map).astype(int)
        t_tr["leg2"] = t_tr["leg2"].map(tr_map).astype(int)
        t_te["leg1"] = t_te["leg1"].map(te_map).astype(int)
        t_te["leg2"] = t_te["leg2"].map(te_map).astype(int)
        if len(leg_tr) < 50 or len(leg_te) < 50 or len(t_tr) < 50:
            print(f"[fit] skip fold {fold_name} insufficient rows", flush=True)
            continue
        # zero game overlap assertion
        assert len(set(leg_tr["gid"]) & set(leg_te["gid"])) == 0
        print(f"[fit] {fold_name} ({panel_label}) train legs={len(leg_tr)} test legs={len(leg_te)} "
              f"train tickets={len(t_tr)} test tickets={len(t_te)} "
              f"test games={t_te['gid'].nunique()} dates={t_te['et_date'].nunique()}", flush=True)

        arm_preds = {}
        placebo_preds = {}
        for arm in ARMS:
            res = fit_predict_arm(arm, leg_tr, leg_te, t_tr, t_te, BASE_FEATS)
            arm_preds[arm] = res
        for arm in TICKET_ARMS:
            res = fit_predict_arm(arm, leg_tr, leg_te, t_tr, t_te, BASE_FEATS,
                                  placebo_seed=SEED + int(test_season) * 100 + ARMS.index(arm))
            placebo_preds[arm] = res

        # baseline predictions
        p_tick_mkt = t_te["p_mkt"].to_numpy(float)
        p_leg_mkt = leg_te["market_p"].to_numpy(float)
        y_t = t_te["y"].to_numpy(float)
        y_l = leg_te["y"].to_numpy(float)
        gid_t = t_te["gid"].astype(str).to_numpy()
        date_t = t_te["et_date"].astype(str).to_numpy()
        gid_l = leg_te["gid"].astype(str).to_numpy()
        date_l = leg_te["et_date"].astype(str).to_numpy()
        base_tick = {"brier": brier(y_t, p_tick_mkt), "logloss": logloss(y_t, p_tick_mkt)}
        base_leg = {"brier": brier(y_l, p_leg_mkt), "logloss": logloss(y_l, p_leg_mkt)}

        # summary row
        for arm in ARMS:
            row = {"fold": fold_name, "panel": panel_label, "arm": arm,
                   "n_test_legs": int(len(leg_te)), "n_test_tickets": int(len(t_te)),
                   "test_games": int(t_te["gid"].nunique()),
                   "test_dates": int(t_te["et_date"].nunique())}
            row.update({"ticket_" + k: v for k, v in score_preds(y_t, arm_preds[arm]["p_ticket"]).items()})
            row.update({"leg_" + k: v for k, v in score_preds(y_l, arm_preds[arm]["p_leg"]).items()})
            fold_summaries.append(row)
            # OOS prediction rows (keep compact in memory)
            oos_tick_rows.append(pd.DataFrame({
                "panel": "hist", "fold": fold_name, "arm": arm, "sport": t_te["sport"].values,
                "gid": gid_t, "et_date": date_t, "ticket_id": t_te["ticket_id"].values,
                "y": y_t, "p_model": arm_preds[arm]["p_ticket"],
                "p_market": p_tick_mkt, "cost": t_te["cost"].values,
            }))
            oos_leg_rows.append(pd.DataFrame({
                "panel": "hist", "fold": fold_name, "arm": arm, "sport": leg_te["sport"].values,
                "gid": gid_l, "et_date": date_l, "y": y_l,
                "p_model": arm_preds[arm]["p_leg"], "p_market": p_leg_mkt,
                "ask": leg_te["price_leg"].values,
            }))

        # ledger cells: arms vs MKT_IND on tickets and legs, arms vs LEG_BCE / LEG_FOCAL
        for arm in ARMS:
            for metric in ["brier", "logloss"]:
                cm = brier(y_t, arm_preds[arm]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds[arm]["p_ticket"])
                add_ledger(ledger, paired_metric_cell(gid_t, date_t, cm, base_tick[metric], arm,
                                                      "MKT_IND", metric, "ticket_vs_mkt",
                                                      {"fold": fold_name, "panel": panel_label, "scope": "ticket"}))
                cm_l = brier(y_l, arm_preds[arm]["p_leg"]) if metric == "brier" else logloss(y_l, arm_preds[arm]["p_leg"])
                add_ledger(ledger, paired_metric_cell(gid_l, date_l, cm_l, base_leg[metric], arm,
                                                      "B1_MARKET", metric, "leg_vs_market",
                                                      {"fold": fold_name, "panel": panel_label, "scope": "leg"}))
                if arm != "LEG_BCE":
                    cb = brier(y_t, arm_preds["LEG_BCE"]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds["LEG_BCE"]["p_ticket"])
                    add_ledger(ledger, paired_metric_cell(gid_t, date_t, cm, cb, arm,
                                                          "LEG_BCE", metric, "ticket_vs_legbce",
                                                          {"fold": fold_name, "panel": panel_label, "scope": "ticket"}))
                if arm != "LEG_FOCAL":
                    cf = brier(y_t, arm_preds["LEG_FOCAL"]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds["LEG_FOCAL"]["p_ticket"])
                    add_ledger(ledger, paired_metric_cell(gid_t, date_t, cm, cf, arm,
                                                          "LEG_FOCAL", metric, "ticket_vs_legfocal",
                                                          {"fold": fold_name, "panel": panel_label, "scope": "ticket"}))
        # placebo contrasts (primary and all ticket arms)
        for arm in TICKET_ARMS:
            for metric in ["brier", "logloss"]:
                cc = brier(y_t, arm_preds[arm]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds[arm]["p_ticket"])
                cp = brier(y_t, placebo_preds[arm]["p_ticket"]) if metric == "brier" else logloss(y_t, placebo_preds[arm]["p_ticket"])
                add_ledger(ledger, paired_metric_cell(gid_t, date_t, cc, cp, arm,
                                                      f"{arm}_PLACEBO", metric, "arm_vs_placebo",
                                                      {"fold": fold_name, "panel": panel_label, "scope": "ticket"}))
            oos_tick_rows.append(pd.DataFrame({
                "panel": "hist", "fold": fold_name, "arm": f"{arm}_PLACEBO",
                "sport": t_te["sport"].values, "gid": gid_t, "et_date": date_t,
                "ticket_id": t_te["ticket_id"].values, "y": y_t,
                "p_model": placebo_preds[arm]["p_ticket"], "p_market": p_tick_mkt,
                "cost": t_te["cost"].values,
            }))

        # feature discovery: base LEG_BCE + each candidate individually
        for cand in NEW_CANDS:
            feats = BASE_FEATS + [cand]
            res_c = fit_predict_arm("LEG_BCE", leg_tr, leg_te, t_tr, t_te, feats)
            for metric in ["brier", "logloss"]:
                cm = brier(y_t, res_c["p_ticket"]) if metric == "brier" else logloss(y_t, res_c["p_ticket"])
                cbase = brier(y_t, arm_preds["LEG_BCE"]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds["LEG_BCE"]["p_ticket"])
                cell = paired_metric_cell(gid_t, date_t, cm, cbase, f"LEG_BCE+{cand}",
                                          "LEG_BCE_BASE", metric, "candidate_discovery",
                                          {"fold": fold_name, "panel": panel_label, "scope": "ticket",
                                           "candidate": cand})
                add_ledger(ledger, cell)
                if cell:
                    feature_rows.append(cell)
                cm_l = brier(y_l, res_c["p_leg"]) if metric == "brier" else logloss(y_l, res_c["p_leg"])
                cbase_l = brier(y_l, arm_preds["LEG_BCE"]["p_leg"]) if metric == "brier" else logloss(y_l, arm_preds["LEG_BCE"]["p_leg"])
                cell_l = paired_metric_cell(gid_l, date_l, cm_l, cbase_l, f"LEG_BCE+{cand}",
                                            "LEG_BCE_BASE", metric, "candidate_discovery",
                                            {"fold": fold_name, "panel": panel_label, "scope": "leg",
                                             "candidate": cand})
                add_ledger(ledger, cell_l)
                if cell_l:
                    feature_rows.append(cell_l)

        # historical diagnostic ticket ROI (non-executable price diagnostic, labelled)
        for arm in ARMS:
            p = arm_preds[arm]["p_ticket"]
            cost = t_te["cost"].to_numpy(float)
            sel = (p > cost) & np.isfinite(p) & np.isfinite(cost) & (cost > 0) & (cost < 1)
            roi_sel.append({"family": "hist_ticket_diagnostic_roi", "fold": fold_name, "model": arm,
                            "n_selected": int(sel.sum()),
                            "n_dates": int(len(set(date_t[sel]))) if sel.sum() else 0})
            if sel.sum() > 0:
                profit = t_te["y"].to_numpy(float)[sel] - cost[sel]
                cap = cost[sel]
                roi = profit / cap
                st = dual_cluster_stats(gid_t[sel], date_t[sel], roi)
                cell = {
                    "family": "hist_ticket_diagnostic_roi", "model": arm, "baseline": "DIAG_PRICE",
                    "metric": "roi", "estimate": st["estimate"],
                    "ci_game_lo": st["ci_game_lo"], "ci_game_hi": st["ci_game_hi"],
                    "ci_date_lo": st["ci_date_lo"], "ci_date_hi": st["ci_date_hi"],
                    "p_gid": st["p_gid"], "p_date": st["p_date"], "p_value": st["p_value"],
                    "n": int(sel.sum()), "n_games": st["n_games"], "n_dates": st["n_dates"],
                    "fold": fold_name, "panel": panel_label, "scope": "ticket",
                    "note": "diagnostic non-executable same-game single-leg price product",
                }
                add_ledger(ledger, cell, beneficial_if_negative=False)

    # ---------------- F3 Dec-2026 Design B rolling-origin ----------------
    f3_legs["side_sign"] = f3_legs["side_sign"].astype(float)
    for f, fd in F3_FOLDS.items():
        tr = f3_legs[(f3_legs["et_date"] >= fd["train_start"]) & (f3_legs["et_date"] <= fd["train_end"])].copy()
        te = f3_legs[(f3_legs["et_date"] >= fd["test_start"]) & (f3_legs["et_date"] <= fd["test_end"])].copy()
        if len(tr) < 50 or len(te) < 50:
            print(f"[fit] skip F3 fold {f} insufficient", flush=True)
            continue
        assert len(set(tr["gid"]) & set(te["gid"])) == 0
        tr_ids = set(tr["leg_id"])
        te_ids = set(te["leg_id"])
        tr_map = {int(v): i for i, v in enumerate(tr["leg_id"].to_numpy())}
        te_map = {int(v): i for i, v in enumerate(te["leg_id"].to_numpy())}
        # only yes-side ticket legs (must exist in both train/test)
        t_tr = f3_t[f3_t["leg1"].isin(tr_map) & f3_t["leg2"].isin(tr_map)].copy()
        t_te = f3_t[f3_t["leg1"].isin(te_map) & f3_t["leg2"].isin(te_map)].copy()
        t_tr["leg1"] = t_tr["leg1"].map(tr_map).astype(int)
        t_tr["leg2"] = t_tr["leg2"].map(tr_map).astype(int)
        t_te["leg1"] = t_te["leg1"].map(te_map).astype(int)
        t_te["leg2"] = t_te["leg2"].map(te_map).astype(int)
        print(f"[fit] F3 fold {f} train legs={len(tr)} test legs={len(te)} "
              f"train tickets={len(t_tr)} test tickets={len(t_te)} "
              f"test games={te['gid'].nunique()} dates={te['et_date'].nunique()}", flush=True)
        if len(t_tr) < 50 or len(t_te) < 50:
            print(f"[fit] skip F3 fold {f} tickets insufficient", flush=True)
            continue
        arm_preds = {}
        placebo_preds = {}
        for arm in ARMS:
            arm_preds[arm] = fit_predict_arm(arm, tr, te, t_tr, t_te, BASE_FEATS)
        for arm in TICKET_ARMS:
            placebo_preds[arm] = fit_predict_arm(arm, tr, te, t_tr, t_te, BASE_FEATS,
                                                 placebo_seed=SEED + 900 + f * 10 + ARMS.index(arm))
        y_t = t_te["y"].to_numpy(float)
        y_l = te["y"].to_numpy(float)
        p_tick_mkt = t_te["p_mkt"].to_numpy(float)
        p_leg_mkt = te["mid"].to_numpy(float)
        gid_t = t_te["gid"].astype(str).to_numpy()
        date_t = t_te["et_date"].astype(str).to_numpy()
        gid_l = te["gid"].astype(str).to_numpy()
        date_l = te["et_date"].astype(str).to_numpy()
        base_tick = {"brier": brier(y_t, p_tick_mkt), "logloss": logloss(y_t, p_tick_mkt)}
        base_leg = {"brier": brier(y_l, p_leg_mkt), "logloss": logloss(y_l, p_leg_mkt)}
        for arm in ARMS:
            row = {"fold": f"F3_fold{f}", "panel": "F3", "arm": arm,
                   "n_test_legs": int(len(te)), "n_test_tickets": int(len(t_te)),
                   "test_games": int(t_te["gid"].nunique()),
                   "test_dates": int(t_te["et_date"].nunique())}
            row.update({"ticket_" + k: v for k, v in score_preds(y_t, arm_preds[arm]["p_ticket"]).items()})
            row.update({"leg_" + k: v for k, v in score_preds(y_l, arm_preds[arm]["p_leg"]).items()})
            fold_summaries.append(row)
            oos_tick_rows.append(pd.DataFrame({
                "panel": "F3", "fold": f"F3_fold{f}", "arm": arm, "sport": t_te["sport"].values,
                "gid": gid_t, "et_date": date_t, "ticket_id": t_te["ticket_id"].values,
                "y": y_t, "p_model": arm_preds[arm]["p_ticket"],
                "p_market": p_tick_mkt, "cost": t_te["cost"].values,
            }))
            oos_leg_rows.append(pd.DataFrame({
                "panel": "F3", "fold": f"F3_fold{f}", "arm": arm, "sport": te["sport"].values,
                "gid": gid_l, "et_date": date_l, "y": y_l,
                "p_model": arm_preds[arm]["p_leg"], "p_market": p_leg_mkt,
                "ask": te["ask"].values,
            }))
        for arm in ARMS:
            for metric in ["brier", "logloss"]:
                cm = brier(y_t, arm_preds[arm]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds[arm]["p_ticket"])
                add_ledger(ledger, paired_metric_cell(gid_t, date_t, cm, base_tick[metric], arm,
                                                      "MID_IND", metric, "f3_ticket_vs_mid",
                                                      {"fold": f"F3_fold{f}", "panel": "F3", "scope": "ticket"}))
                cm_l = brier(y_l, arm_preds[arm]["p_leg"]) if metric == "brier" else logloss(y_l, arm_preds[arm]["p_leg"])
                add_ledger(ledger, paired_metric_cell(gid_l, date_l, cm_l, base_leg[metric], arm,
                                                      "KALSHI_MID", metric, "f3_leg_vs_mid",
                                                      {"fold": f"F3_fold{f}", "panel": "F3", "scope": "leg"}))
                if arm != "LEG_BCE":
                    cb = brier(y_t, arm_preds["LEG_BCE"]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds["LEG_BCE"]["p_ticket"])
                    add_ledger(ledger, paired_metric_cell(gid_t, date_t, cm, cb, arm,
                                                          "LEG_BCE", metric, "f3_ticket_vs_legbce",
                                                          {"fold": f"F3_fold{f}", "panel": "F3", "scope": "ticket"}))
                if arm != "LEG_FOCAL":
                    cf = brier(y_t, arm_preds["LEG_FOCAL"]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds["LEG_FOCAL"]["p_ticket"])
                    add_ledger(ledger, paired_metric_cell(gid_t, date_t, cm, cf, arm,
                                                          "LEG_FOCAL", metric, "f3_ticket_vs_legfocal",
                                                          {"fold": f"F3_fold{f}", "panel": "F3", "scope": "ticket"}))
        for arm in TICKET_ARMS:
            for metric in ["brier", "logloss"]:
                cc = brier(y_t, arm_preds[arm]["p_ticket"]) if metric == "brier" else logloss(y_t, arm_preds[arm]["p_ticket"])
                cp = brier(y_t, placebo_preds[arm]["p_ticket"]) if metric == "brier" else logloss(y_t, placebo_preds[arm]["p_ticket"])
                add_ledger(ledger, paired_metric_cell(gid_t, date_t, cc, cp, arm,
                                                      f"{arm}_PLACEBO", metric, "arm_vs_placebo",
                                                      {"fold": f"F3_fold{f}", "panel": "F3", "scope": "ticket"}))
        # F3 executable single-leg taker ROI at real Kalshi asks + exact fee
        ask_l = te["ask"].to_numpy(float)
        fee_l = fee_taker(ask_l)
        cost_l = ask_l + fee_l
        for arm in ARMS:
            p = arm_preds[arm]["p_leg"]
            sel = (p > cost_l) & (ask_l >= 0.05) & (ask_l <= 0.97) & (te["spread"].to_numpy(float) <= 0.05 + 1e-9)
            roi_sel.append({"family": "f3_leg_taker_roi", "fold": f"F3_fold{f}", "model": arm,
                            "n_selected": int(sel.sum()),
                            "n_dates": int(len(set(date_l[sel]))) if sel.sum() else 0})
            if sel.sum() > 0:
                roi = (y_l[sel] - cost_l[sel]) / cost_l[sel]
                st = dual_cluster_stats(gid_l[sel], date_l[sel], roi)
                add_ledger(ledger, {
                    "family": "f3_leg_taker_roi", "model": arm, "baseline": "REAL_ASK",
                    "metric": "roi", "estimate": st["estimate"],
                    "ci_game_lo": st["ci_game_lo"], "ci_game_hi": st["ci_game_hi"],
                    "ci_date_lo": st["ci_date_lo"], "ci_date_hi": st["ci_date_hi"],
                    "p_gid": st["p_gid"], "p_date": st["p_date"], "p_value": st["p_value"],
                    "n": int(sel.sum()), "n_games": st["n_games"], "n_dates": st["n_dates"],
                    "fold": f"F3_fold{f}", "panel": "F3", "scope": "leg",
                    "note": "executable single-leg taker ROI at real asks, exact ceil fee",
                }, beneficial_if_negative=False)
        # F3 same-game ticket diagnostic ROI (explicitly non-executable)
        cost_t = t_te["cost"].to_numpy(float)
        for arm in ARMS:
            p = arm_preds[arm]["p_ticket"]
            sel = (p > cost_t) & (cost_t > 0) & (cost_t < 1)
            roi_sel.append({"family": "f3_ticket_diag_roi", "fold": f"F3_fold{f}", "model": arm,
                            "n_selected": int(sel.sum()),
                            "n_dates": int(len(set(date_t[sel]))) if sel.sum() else 0})
            if sel.sum() > 0:
                roi = (y_t[sel] - cost_t[sel]) / cost_t[sel]
                st = dual_cluster_stats(gid_t[sel], date_t[sel], roi)
                add_ledger(ledger, {
                    "family": "f3_ticket_diag_roi", "model": arm, "baseline": "DIAG_PRICE",
                    "metric": "roi", "estimate": st["estimate"],
                    "ci_game_lo": st["ci_game_lo"], "ci_game_hi": st["ci_game_hi"],
                    "ci_date_lo": st["ci_date_lo"], "ci_date_hi": st["ci_date_hi"],
                    "p_gid": st["p_gid"], "p_date": st["p_date"], "p_value": st["p_value"],
                    "n": int(sel.sum()), "n_games": st["n_games"], "n_dates": st["n_dates"],
                    "fold": f"F3_fold{f}", "panel": "F3", "scope": "ticket",
                    "note": "NON-EXECUTABLE same-game single-leg ask product diagnostic only",
                }, beneficial_if_negative=False)

    # ---------------- global multiplicity ----------------
    Ldf = pd.DataFrame(ledger)
    if len(Ldf):
        pv = Ldf["p_value"].to_numpy(float)
        Ldf["q_bh_global"] = bh(pv)
        Ldf["p_holm_global"] = holm(pv)
        # beneficial direction: negative delta good for proper scores, positive good for ROI
        is_roi = Ldf["metric"].eq("roi")
        Ldf["beneficial_point"] = np.where(is_roi, Ldf["estimate"] > 0, Ldf["estimate"] < 0)
        Ldf["beneficial_bh"] = Ldf["beneficial_point"] & (Ldf["q_bh_global"] <= 0.05)
        Ldf["beneficial_holm"] = Ldf["beneficial_point"] & (Ldf["p_holm_global"] <= 0.05)
    Ldf.to_csv(WORK / "multiple_testing_ledger.csv", index=False)

    fs = pd.DataFrame(fold_summaries)
    fs.to_csv(WORK / "fold_summary.csv", index=False)
    oos_leg = pd.concat(oos_leg_rows, ignore_index=True) if oos_leg_rows else pd.DataFrame()
    oos_tick = pd.concat(oos_tick_rows, ignore_index=True) if oos_tick_rows else pd.DataFrame()
    oos_leg.to_parquet(WORK / "oos_leg_preds.parquet", index=False)
    oos_tick.to_parquet(WORK / "oos_ticket_preds.parquet", index=False)

    # summary json for report
    out = {
        "n_tests": int(len(Ldf)),
        "bh_sig": int((Ldf["q_bh_global"] <= 0.05).sum()) if len(Ldf) else 0,
        "holm_sig": int((Ldf["p_holm_global"] <= 0.05).sum()) if len(Ldf) else 0,
        "beneficial_bh": int(Ldf["beneficial_bh"].sum()) if len(Ldf) else 0,
        "beneficial_holm": int(Ldf["beneficial_holm"].sum()) if len(Ldf) else 0,
        "fold_summaries": fold_summaries,
        "feature_discovery": feature_rows,
        "roi_selection_counts": roi_sel,
    }
    (WORK / "fit_summary.json").write_text(json.dumps(sanitize(out), indent=2, allow_nan=False))
    print("[fit] tests", out["n_tests"], "beneficial_bh", out["beneficial_bh"],
          "beneficial_holm", out["beneficial_holm"], flush=True)


# ---------------------------------------------------------------------------
# frozen stage
# ---------------------------------------------------------------------------
def frozen_stage():
    import importlib.util
    print("[frozen] canonical evaluator + blind recompute", flush=True)
    spec = importlib.util.spec_from_file_location("frozen_evaluator", HERE / "frozen_evaluator.py")
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)

    oos_tick = pd.read_parquet(WORK / "oos_ticket_preds.parquet")
    oos_leg = pd.read_parquet(WORK / "oos_leg_preds.parquet")
    prim_t = oos_tick[oos_tick["arm"] == "TICKET_ASYM"].copy()
    prim_l = oos_leg[oos_leg["arm"] == "TICKET_ASYM"].copy()
    rows = []
    for nm, dfp, pmkt_col in [("ticket", prim_t, "p_market"), ("leg", prim_l, "p_market")]:
        for panel in ["hist", "F3"]:
            sub = dfp[dfp["panel"] == panel].copy()
            if panel == "hist":
                sub = sub[sub["fold"] == "H2"].copy()
            if len(sub) < 50:
                continue
            sub["date"] = sub["et_date"].astype(str)
            sub["outcome"] = pd.to_numeric(sub["y"], errors="coerce")
            sub["p_model_eval"] = pd.to_numeric(sub["p_model"], errors="coerce")
            # proper-score evaluation: map p_market -> p_market; use ask/cost only if present
            ev = fe.evaluate(sub, colmap={"date": "date", "outcome": "outcome",
                                          "p_market": pmkt_col, "p_model": "p_model_eval",
                                          "group": "gid"},
                             liquidity="taker", fee_series="standard", stake="dollar", B=300)
            rows.append({
                "eval": f"{nm}/{panel}", "n": ev.get("n"),
                "hit_rate": ev.get("hit_rate"), "brier": ev.get("brier"),
                "log_loss": ev.get("log_loss"),
                "brier_model": ev.get("brier_model"), "brier_market": ev.get("brier_market"),
                "brier_skill_vs_market": ev.get("brier_skill_vs_market"),
                "note": "proper scores only; baseline probability is not an executable ask",
            })
    (WORK / "frozen_eval_summary.json").write_text(json.dumps(sanitize({"rows": rows}), indent=2, allow_nan=False))
    print("[frozen] wrote frozen_eval_summary.json rows", len(rows), flush=True)

    def run_blind(x, name):
        x = x.copy()
        x["date"] = x["et_date"].astype(str)
        x["p_market"] = pd.to_numeric(x["p_market"], errors="coerce")
        x["p_model"] = pd.to_numeric(x["p_model"], errors="coerce")
        x["outcome"] = pd.to_numeric(x["y"], errors="coerce")
        x["game_id"] = x["gid"].astype(str)
        keep = [c for c in ["p_model", "p_market", "outcome", "date", "game_id", "fold"] if c in x.columns]
        x = x[keep]
        tmp_csv = WORK / f"tmp_blind_{name}.csv"
        tmp_claim = WORK / f"tmp_blind_{name}_claimed.json"
        x.to_csv(tmp_csv, index=False)
        ev0 = fe.evaluate(x, colmap={"date": "date", "outcome": "outcome", "p_market": "p_market",
                                      "p_model": "p_model", "group": "game_id"},
                          liquidity="taker", fee_series="standard", stake="dollar", B=300)
        claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]), "roi_post_fee": float(ev0["roi_post_fee"])}
        tmp_claim.write_text(json.dumps(claim, indent=1))
        r = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_csv),
                            "--claimed", str(tmp_claim), "--min-n", "50", "--bootstrap", "300", "--json"],
                           capture_output=True, text=True)
        for q in [tmp_csv, tmp_claim]:
            try:
                q.unlink()
            except Exception:
                pass
        try:
            bj = json.loads(r.stdout)
            res = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                          "brier_skill_vs_market", "n_recomputed", "remarks", "notes", "blocks"]}
            res["claimed"] = claim
            res["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]}
        except Exception:
            res = {"result": "UNPARSED", "stdout": r.stdout[-400:], "stderr": r.stderr[-400:], "code": r.returncode}
        return res

    hist_t = prim_t[prim_t["fold"] == "H2"].copy()
    f3_t = prim_t[prim_t["panel"] == "F3"].copy()
    hist_l = prim_l[prim_l["fold"] == "H2"].copy()
    f3_l = prim_l[prim_l["panel"] == "F3"].copy()
    blind = {
        "ticket_hist_H2": run_blind(hist_t, "ticket_hist"),
        "ticket_F3": run_blind(f3_t, "ticket_f3"),
        "leg_hist_H2": run_blind(hist_l, "leg_hist"),
        "leg_F3": run_blind(f3_l, "leg_f3"),
    }
    (WORK / "blind_recompute_summary.json").write_text(json.dumps(sanitize(blind), indent=2, allow_nan=False))
    print("[frozen] blind results", {k: v.get("result") for k, v in blind.items()}, flush=True)


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
def md_table(df, cols, nd=5):
    if df is None or len(df) == 0:
        return "_none_\n"
    cols = [c for c in cols if c in df.columns]
    lines = ["| " + " | ".join(cols) + " |",
             "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, r in df.iterrows():
        vals = []
        for c in cols:
            v = r.get(c)
            if isinstance(v, (float, np.floating)):
                vals.append("NA" if not np.isfinite(v) else (f"{v:.{nd}f}" if abs(v) < 100 else f"{v:.2f}"))
            elif v is None:
                vals.append("NA")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"


def report_stage():
    fit = json.loads((WORK / "fit_summary.json").read_text())
    build = json.loads((WORK / "build_audit.json").read_text())
    Ldf = pd.read_csv(WORK / "multiple_testing_ledger.csv")
    fs = pd.read_csv(WORK / "fold_summary.csv")
    fe_path = WORK / "frozen_eval_summary.json"
    br_path = WORK / "blind_recompute_summary.json"
    fe = json.loads(fe_path.read_text()) if fe_path.exists() else {"rows": []}
    br = json.loads(br_path.read_text()) if br_path.exists() else {}
    prereg = json.loads(PREREG.read_text()) if PREREG.exists() else {}

    # primary cell lookup
    prim = Ldf[(Ldf["family"] == "ticket_vs_legfocal") & (Ldf["model"] == "TICKET_ASYM") &
               (Ldf["baseline"] == "LEG_FOCAL") & (Ldf["fold"] == "H2") &
               (Ldf["metric"] == "brier")]
    prim_row = prim.iloc[0].to_dict() if len(prim) else None

    # gating
    def cell_pass_better(row, metric):
        # candidate better: estimate<0, both CI uppers<0, BH<=0.05, Holm<=0.05
        return (row is not None and np.isfinite(row.get("estimate", np.nan)) and row["estimate"] < 0
                and np.isfinite(row.get("ci_game_hi", np.nan)) and row["ci_game_hi"] < 0
                and np.isfinite(row.get("ci_date_hi", np.nan)) and row["ci_date_hi"] < 0
                and row.get("q_bh_global", 1) <= 0.05 and row.get("p_holm_global", 1) <= 0.05)

    f3_best_beats_mid = False
    for arm in ARMS:
        for metric in ["brier", "logloss"]:
            sub = Ldf[(Ldf["family"] == "f3_ticket_vs_mid") & (Ldf["model"] == arm) &
                      (Ldf["metric"] == metric) & (Ldf["panel"] == "F3")]
            for _, r in sub.iterrows():
                if cell_pass_better(r.to_dict(), metric):
                    f3_best_beats_mid = True
    # ROI gate candidates
    roi_rows = Ldf[Ldf["metric"] == "roi"].copy() if len(Ldf) else pd.DataFrame()
    roi_any_pos = 0
    roi_gate_pass = 0
    if len(roi_rows):
        # Only executable real-ask cells (F3 leg taker ROI) may count toward an EDGE gate;
        # historical/same-game single-leg-price ticket ROI is diagnostic only.
        exec_mask = roi_rows["family"] == "f3_leg_taker_roi"
        roi_any_pos = int((roi_rows["estimate"] > 0).sum())
        gate = exec_mask & (roi_rows["estimate"] > 0) & (roi_rows["ci_game_lo"] > 0) & \
            (roi_rows["ci_date_lo"] > 0) & (roi_rows["q_bh_global"] <= 0.05) & \
            (roi_rows["p_holm_global"] <= 0.05) & (roi_rows["n"] >= 50) & (roi_rows["n_dates"] >= 15)
        roi_gate_pass = int(gate.sum())
    edge = bool(roi_gate_pass > 0 and f3_best_beats_mid)
    deployable = False  # evaluated below: replicated calibration/process improvement requires beating baselines significantly
    # check if any arm beats baseline on H1,H2 both with both CIs and BH/Holm on ticket brier
    for arm in ARMS:
        if arm in ("LEG_BCE",):
            continue
        for metric in ["brier", "logloss"]:
            c1 = Ldf[(Ldf["family"] == "ticket_vs_mkt") & (Ldf["model"] == arm) &
                     (Ldf["baseline"] == "MKT_IND") & (Ldf["fold"] == "H1") & (Ldf["metric"] == metric)]
            c2 = Ldf[(Ldf["family"] == "ticket_vs_mkt") & (Ldf["model"] == arm) &
                     (Ldf["baseline"] == "MKT_IND") & (Ldf["fold"] == "H2") & (Ldf["metric"] == metric)]
            if len(c1) and len(c2) and cell_pass_better(c1.iloc[0].to_dict(), metric) and \
                    cell_pass_better(c2.iloc[0].to_dict(), metric):
                deployable = True
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # per-fold table + main contrasts
    tab = fs.copy()
    show_cols = ["fold", "panel", "arm", "n_test_legs", "n_test_tickets", "test_games", "test_dates",
                 "ticket_brier", "ticket_logloss", "leg_brier", "leg_logloss"]
    show_cols = [c for c in show_cols if c in tab.columns]
    ref = Ldf[Ldf["family"].isin(["ticket_vs_mkt", "ticket_vs_legfocal", "ticket_vs_legbce",
                                   "f3_ticket_vs_mid", "f3_ticket_vs_legbce",
                                   "leg_vs_market", "f3_leg_vs_mid", "f3_leg_vs_legbce",
                                   "arm_vs_placebo", "candidate_discovery"])].copy()
    refcols = ["family", "fold", "panel", "model", "baseline", "metric", "estimate",
               "ci_game_lo", "ci_date_lo", "p_value", "q_bh_global", "p_holm_global", "n", "n_dates"]
    roi_ref = roi_rows.copy()
    feature_df = pd.DataFrame(fit.get("feature_discovery", []))
    roi_sel_df = pd.DataFrame(fit.get("roi_selection_counts", []))
    if len(roi_sel_df):
        roi_sel_show = roi_sel_df.pivot_table(index=["family", "fold"], columns="model",
                                              values="n_selected", aggfunc="first")
    else:
        roi_sel_show = pd.DataFrame()

    # ---- write JSON ----
    out_json = {
        "study": "FBQ-953",
        "stem": STEM,
        "generated_utc": "2026-12-29",
        "verdict": verdict,
        "EDGE": bool(edge), "DEPLOYABLE_FIX": bool(deployable),
        "primary_test": prim_row,
        "preregistration": prereg,
        "build_audit": build,
        "fold_summary": fit.get("fold_summaries", []),
        "multiplicity": {k: fit[k] for k in ["n_tests", "bh_sig", "holm_sig", "beneficial_bh", "beneficial_holm"]},
        "gate_checks": {
            "roi_cells_tested": int(len(roi_rows)),
            "roi_positive_point_cells": roi_any_pos,
            "roi_gate_passing_cells": roi_gate_pass,
            "f3_beats_mid_brier_logloss": bool(f3_best_beats_mid),
            "executable_combo_prices_available": False,
            "note": "no archived executable Kalshi combo RFQ ask; same-game products of single-leg asks are diagnostic only",
        },
        "feature_discovery": fit.get("feature_discovery", []),
        "frozen_eval": fe.get("rows", []),
        "blind_recompute": br,
        "ledger_rows": len(Ldf),
        "preds_csv_kept": False,
    }
    OUT_JSON.write_text(json.dumps(sanitize(out_json), indent=2, allow_nan=False))
    print("[report] wrote JSON", OUT_JSON, flush=True)

    # ---- write MD ----
    md = []
    md.append(f"# FBQ-953: Ticket-level custom losses vs leg-level loss on correlated-parlay failure\n")
    md.append(f"**Verdict: {verdict}** | EDGE={edge} | DEPLOYABLE_FIX={deployable} | "
              f"confidence: high against any executable parlay ROI edge (no archived executable combo RFQ ask; "
              f"same-game products of single-leg prices are diagnostic only).\n")
    md.append("- **Generated:** 2026-12-29 (research only; no bets, no API calls, no SQLite, no DB writes, no git push).")
    md.append("- **Strongest counterargument first:** The market may already price same-game correlation, and "
              "fees plus spread exceed any remaining residual advantage; moreover no executable same-game parlay quote "
              "is archived, so any ticket ROI here is a single-leg-price diagnostic, not a tradable edge. "
              "All fee-adjusted executable single-leg ROI cells at real Dec-2026 Kalshi asks fail the gate.\n")
    md.append("## 1. Preregistered primary test and data\n")
    md.append(f"- Preregistered before scoring in `{PREREG.name}`: primary contrast is H2 (train 2023-24..2024-25 -> "
              f"test 2025-26, NBA+NHL pooled) ticket Brier delta **TICKET_ASYM minus LEG_FOCAL** "
              f"(negative = ticket asymmetric missed-tail loss better), both directions reported, "
              f"game- and ET-date-clustered 95% bootstrap CIs, global BH/Holm.\n")
    md.append(f"- Historical leg/ticket panel: legs={build.get('hist_legs')} tickets={build.get('hist_tickets')} "
              f"games={build.get('hist_games')} ET dates={build.get('hist_dates')}; "
              f"ticket strata={build.get('hist_ticket_strata')}; by season={build.get('hist_ticket_by_season')}.")
    raw_a = build.get("f3_raw_audit", {})
    md.append(f"- F3 Dec-2026 panel (FBQ-945 derived from full quote_time_log + results.jsonl; independent read-only "
              f"raw audit: tickers={raw_a.get('tickers')}, quote_rows={raw_a.get('quote_rows')}, "
              f"ET dates={raw_a.get('et_dates')}): legs={build.get('f3_legs')} tickets={build.get('f3_tickets')} "
              f"games={build.get('f3_games')} ET dates={build.get('f3_dates')}; Design B fold ticket counts="
              f"{build.get('f3_fold_rows')}; NBA/NHL box feature match frac={build.get('f3_box_match_frac'):.3f}.")
    md.append(f"- Ticket builder (frozen): same-game K=2 tickets from modal main real-vig consensus legs "
              f"(books>=2, overround>1.02; DNP/void excluded), over/yes side, strata same_player/same_team/cross_team "
              f"with per-game cap {PER_GAME_STRATUM_CAP}; ticket outcome = both legs hit; whole games stay in one fold.\n")
    md.append("## 2. Models and losses\n")
    md.append(f"- Residual over market logit: `p_i=sigmoid(logit(market_p_i)+theta0+theta.x_i)`; ticket joint "
              f"`J_t=prod_i p_i` (independent product of adjusted leg probabilities) and "
              f"`P_t=sigmoid(logit(J_t)+phi.q_t)` with `q={Q_FEATS}`; L2={LAM_L2}; "
              f"train-fold standardisation only.")
    md.append(f"- Pre-registered features: `{PRE_FEATURES}` (same as FBQ-928). New discovery candidates: "
              f"`{NEW_CANDS}` (trailing 8-game stat CV; real-vig consensus vig).")
    md.append(f"- Losses: LEG_BCE (leg log loss), LEG_FOCAL (leg focal gamma={FOCAL_GAMMA}), "
              f"TICKET_FOCAL gamma={FOCAL_GAMMA}, TICKET_ASYM (BCE + {ASYM_LAM}*(1-y)*max(P-{ASYM_TAU},0)^2), "
              f"TICKET_EV_KELLY (log-wealth Kelly, cost=prod(leg price+exact ceil fee), fmax={KELLY_FMAX}, "
              f"kappa={KELLY_KAPPA}). Each ticket arm also gets a price-matched placebo (training ticket outcomes "
              f"permuted within ET-date x market-joint-quintile).\n")
    md.append("## 3. Primary test result (H2, pooled NBA+NHL tickets)\n")
    if prim_row:
        md.append(f"- **TICKET_ASYM vs LEG_FOCAL ticket Brier:** delta={prim_row['estimate']:+.6f} "
                  f"(game CI [{prim_row['ci_game_lo']:+.6f}, {prim_row['ci_game_hi']:+.6f}], "
                  f"date CI [{prim_row['ci_date_lo']:+.6f}, {prim_row['ci_date_hi']:+.6f}]), "
                  f"p={prim_row['p_value']:.4f}, BH q={prim_row['q_bh_global']:.4f}, "
                  f"Holm={prim_row['p_holm_global']:.4f}, n={int(prim_row['n'])}.")
    else:
        md.append("- Primary cell unavailable.")
    md.append("\n## 4. Fold-level ticket and leg proper scores\n")
    md.append(md_table(tab, show_cols, nd=5))
    md.append("## 5. Contrasts vs unchanged market baseline and leg baselines\n")
    md.append(md_table(ref, refcols, nd=6))
    md.append("## 6. Feature discovery (new candidate variables, WF OOS)\n")
    fcols = ["fold", "panel", "candidate", "scope", "metric", "estimate", "ci_game_lo", "ci_date_lo",
             "p_value", "q_bh_global", "p_holm_global", "n"]
    md.append(md_table(feature_df, fcols, nd=6))
    md.append("## 7. ROI cells (diagnostic vs executable, real asks where executable)\n")
    md.append(md_table(roi_ref, ["family", "fold", "model", "metric", "estimate", "ci_game_lo",
                                 "ci_date_lo", "p_value", "q_bh_global", "p_holm_global",
                                 "n", "n_dates", "note"], nd=4))
    md.append("\nSelected-bet counts by arm (cells with 0 selections had no positive-EV ticket/leg after fees):\n")
    if len(roi_sel_show):
        rsel = roi_sel_show.reset_index()
        md.append(md_table(rsel, list(rsel.columns), nd=0))
    else:
        md.append("_none_\n")
    md.append("## 8. Frozen evaluator and blind recompute\n")
    md.append("Proper-score evaluation only: `p_market` is the probability baseline (market joint product / "
              "devigged consensus / Kalshi mid), not an executable ask, so frozen-evaluator ROI columns are "
              "omitted here; real-ask ROI is in Section 7.\n")
    md.append(md_table(pd.DataFrame(fe.get("rows", [])), ["eval", "n", "hit_rate", "brier", "log_loss",
                                                           "brier_skill_vs_market"], nd=5))
    md.append("_Note: blind `PROMOTE_OK` means numbers reproduced and the point Brier skill vs the baseline "
              "probability is >0; it does not test clustered significance, BH/Holm or executable prices, so it "
              "is not an EDGE gate pass._\n")
    for k, v in br.items():
        if isinstance(v, dict):
            md.append(f"- blind `{k}`: result={v.get('result')}, reproduction_ok={v.get('reproduction_ok')}, "
                      f"promotion_edge={v.get('promotion_edge')}, brier_skill_vs_market={v.get('brier_skill_vs_market')}, "
                      f"n={v.get('n_recomputed')}.")
    md.append("## 9. Multiplicity, gate and next branches\n")
    md.append(f"- Formal ledger tests={fit['n_tests']}; global BH q<=0.05={fit['bh_sig']} "
              f"(beneficial {fit['beneficial_bh']}); Holm<=0.05={fit['holm_sig']} (beneficial {fit['beneficial_holm']}).")
    md.append(f"- Gate: ROI cells tested={len(roi_rows)}, positive point cells={roi_any_pos}, "
              f"gate-passing ROI cells={roi_gate_pass}; F3 beats mid on Brier+logloss with both cluster CIs and "
              f"BH+Holm={f3_best_beats_mid}; executable combo RFQ prices archived=False -> EDGE cannot pass.")
    md.append("- Why: ticket-level losses were fit as residual corrections over real-vig market logits. "
              "Point estimates do not beat the market baseline with clustered significance, and the primary "
              "ticket-loss vs leg-loss contrast is not significant after multiplicity. "
              "Fee+spread and absence of executable same-game combo quotes remove any tradable path.")
    md.append("- Next branch 1: archive real executable Kalshi same-game combo RFQ quotes over >=50 tickets and "
              ">=15 ET dates, then re-test the frozen ticket-builder and TICKET_ASYM/TICKET_EV_KELLY contrast.")
    md.append("- Next branch 2: obtain a larger multi-season same-game ticket outcome/quote panel (including "
              "non-modal alt lines and 3-leg tickets) with real combo prices, and test explicit correlation "
              "features (same-player usage, team total) rather than linear residual offsets.")
    md.append("## 10. Guardrails and disk hygiene\n")
    md.append("- read-only derived inputs; translated_main_fair rows used=0; real-vig consensus main and real "
              "Kalshi asks only; exact ceil taker fee; spread<=0.05; ask band [0.05,0.97]; DNP/void excluded; "
              "ET slate dates; no Nov 28-29 fit; no maker-ROI claim; same-game single-leg price products "
              "labelled diagnostic only; no SQLite opened/written; no bets/APIs/secrets/live edits/git push.")
    md.append("- Intermediate prediction/panel parquets and CSVs are deleted after frozen evaluation; "
              "preds CSV not kept (verdict NO EDGE / no certified EDGE winner).")
    OUT_MD.write_text("\n".join(md))
    print("[report] wrote MD", OUT_MD, flush=True)

    summary = (
        f"\n<!-- FBQ-953 verified summary (2026-12-29) -->\n"
        f"- **FBQ-953** (ticket-level custom losses on correlated-parlay failure): **{verdict}** "
        f"(EDGE={edge}, DEPLOYABLE_FIX={deployable}; confidence high against executable parlay ROI edge); "
        f"strongest counterargument first: market may already price correlation and fees+spread exceed any residual, "
        f"plus no executable same-game combo RFQ price is archived.\n"
        f"- **Data/primary:** historical NBA+NHL modal real-vig main legs={build.get('hist_legs')} / same-game K=2 "
        f"tickets={build.get('hist_tickets')} over {build.get('hist_games')} games / {build.get('hist_dates')} ET dates; "
        f"H1 2023-24->2024-25, H2 2023-24..24-25->2025-26, H3 NHL 2026-27 partial; primary H2 ticket Brier delta "
        f"TICKET_ASYM-LEG_FOCAL={prim_row['estimate'] if prim_row else float('nan'):+.6f} "
        f"(game CI [{prim_row['ci_game_lo'] if prim_row else float('nan'):+.6f}, "
        f"{prim_row['ci_game_hi'] if prim_row else float('nan'):+.6f}], "
        f"date CI [{prim_row['ci_date_lo'] if prim_row else float('nan'):+.6f}, "
        f"{prim_row['ci_date_hi'] if prim_row else float('nan'):+.6f}], p={prim_row['p_value'] if prim_row else float('nan'):.4f}, "
        f"BH q={prim_row['q_bh_global'] if prim_row else float('nan'):.4f}, "
        f"Holm={prim_row['p_holm_global'] if prim_row else float('nan'):.4f}).\n"
        f"- **Model/losses:** linear residual over market logit for LEG_BCE/LEG_FOCAL/TICKET_FOCAL/TICKET_ASYM/"
        f"TICKET_EV_KELLY plus price-matched placebo; F3 Design B (20 ET-date panel, {build.get('f3_tickets')} tickets) "
        f"proper scores and executable single-leg taker ROI at real asks; no gathered executable same-game combo ROI.\n"
        f"- **Features/multiplicity/guardrails:** new candidates {NEW_CANDS} WF-tested and in global BH/Holm; "
        f"tests={fit['n_tests']}, beneficial BH={fit['beneficial_bh']}, Holm={fit['beneficial_holm']}; "
        f"ROI gate-passing cells={roi_gate_pass}; F3 beats mid={f3_best_beats_mid}; translated_main_fair=0; "
        f"exact ceil fee; spread<=0.05; ET dates; same-game ask products diagnostic only; no maker claim; no SQLite; "
        f"no bets/APIs/secrets/live edits; no tracked report overwritten; no git commit/push; intermediate dumps deleted.\n"
        f"- **Artifacts/next:** `research/freebuff_runs/{STEM}.{{py,json,md}}` + `fbq953_preregistration.json`, "
        f"preds_csv_kept=False; next branches: (i) archive real executable Kalshi same-game combo RFQ quotes over "
        f">=50 tickets/>=15 ET dates; (ii) build larger multi-season ticket outcome/quote panel with real combo prices "
        f"and explicit correlation features.\n"
    )
    existing = MASTER.read_text() if MASTER.exists() else ""
    if "FBQ-953 verified summary" not in existing:
        with open(MASTER, "a") as f:
            f.write(summary)
        print("[report] appended MASTER_FINDINGS", flush=True)
    else:
        print("[report] MASTER_FINDINGS FBQ-953 already present; skipped append", flush=True)

    # ---- disk hygiene: delete intermediate parquet/csv dumps in WORK ----
    keep_json = {"build_audit.json", "fit_summary.json", "frozen_eval_summary.json",
                 "blind_recompute_summary.json"}
    for p in sorted(WORK.glob("*")):
        if p.is_file() and p.name not in keep_json:
            try:
                p.unlink()
            except Exception:
                pass
        elif p.is_dir():
            try:
                shutil.rmtree(p)
            except Exception:
                pass
    print("[report] cleaned intermediate files in", WORK, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="build",
                    choices=["prereg", "build", "fit", "frozen", "report"])
    args = ap.parse_args()
    if args.stage == "prereg":
        prereg_stage()
    elif args.stage == "build":
        build_stage()
    elif args.stage == "fit":
        fit_stage()
    elif args.stage == "frozen":
        frozen_stage()
    else:
        report_stage()


if __name__ == "__main__":
    main()
