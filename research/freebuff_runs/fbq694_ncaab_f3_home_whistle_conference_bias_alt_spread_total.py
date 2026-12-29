#!/usr/bin/env python3
"""FBQ-694: NCAAB custom stat (t2735u) - conference-specific home-court whistle /
free-throw differential -> KXNCAAMBSPREAD & KXNCAAMBTOTAL alt-rungs.

Research only. Read-only inputs. Zero live wiring. No bets, no trading APIs,
no SQLite writes, no credential reads, no git actions.

Strictly causal features:
- team prior pace / PPP / FTA rate / foul rate / 3PA / OREB / TOV from prior games
- conference home-whistle priors (in-conference games only, prior start_utc)
- venue home-whistle priors
- exact discrete FFT total & margin PMFs from causal team scoring priors

Historical folds (expanding, zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
Benchmark: real-vig multi-book consensus closing line B1_market_close
(closing_all_books, devigged; zero translated_main_fair rows).
F3: Dec-2026 real Kalshi asks (quote_time_log + results.jsonl, 15+ ET dates),
benchmarked vs Kalshi mid and B1 close; real-ask taker ROI with exact ceil fees,
spread <= 0.05, no DNP. Maker simulation uses maker_fill_simulator.py on
fbq404_work/shadow_sim.parquet (diagnostic: 10 shadow dates < 15).

All inference: B=2000 gid/ET-date clustered bootstrap, BH + Holm across formal tests.
Outputs: compact JSON + Markdown report + 5-line MASTER_FINDINGS append.
Temporary prediction dumps are deleted after frozen_evaluator / blind_recompute.
"""
from __future__ import annotations

import glob
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
CBB = os.path.join(ROOT, "data", "cbb")
QDIR = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")
RES = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")
LEGS = os.path.join(RUN, "ncaab_legs.parquet")
PARLAY_LEGS = os.path.join(RUN, "fs_parlay_legs.parquet")
REAL_COMBOS = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")

STEM = "fbq694_ncaab_f3_home_whistle_conference_bias_alt_spread_total"
OUT_JSON = os.path.join(RUN, STEM + ".json")
OUT_MD = os.path.join(RUN, STEM + ".md")
MASTER = os.path.join(RUN, "MASTER_FINDINGS.md")
WORK = os.path.join(RUN, "_fbq694_work")

STUDY = "FBQ-694_ncaab_f3_home_whistle_conference_bias_alt_spread_total"
ET = "America/New_York"
SEED = 6942026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
EDGE_MIN = 0.01
NOV_EXCL = {"11-28", "11-29"}
SEASON_LABEL = {2023: "2022-23", 2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"}
FOLDS = [
    {"name": "F1", "train": [2024], "test": 2025},
    {"name": "F2", "train": [2024, 2025], "test": 2026},
]

# Domain constants (fixed priors, not estimated on test data).
LEAGUE_FTA = 0.32
LEAGUE_FOUL = 0.29
LEAGUE_PACE = 68.0
LEAGUE_PPP = 1.03
LEAGUE_TPA = 0.33
LEAGUE_OREB = 0.30
LEAGUE_TOV = 0.17
K_SHRINK_TEAM = 8.0
K_SHRINK_CONF = 10.0
K_SHRINK_VENUE = 10.0
SD_TEAM = 12.5
FFT_G = 141
FFT_N = 512
SD_TOTAL_B1 = 18.0
SD_MARGIN_B1 = 15.0

_T0 = time.time()


def log(msg):
    print(f"[FBQ694 {time.time() - _T0:7.1f}s] {msg}", flush=True)


def et_date(series):
    return pd.to_datetime(series, utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def devig_pair(o1, o2):
    a = pd.to_numeric(o1, errors="coerce").to_numpy(float)
    b = pd.to_numeric(o2, errors="coerce").to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p1 = np.where(a >= 100, 100.0 / (a + 100.0), np.where(a <= -100, (-a) / (-a + 100.0), np.nan))
        p2 = np.where(b >= 100, 100.0 / (b + 100.0), np.where(b <= -100, (-b) / (-b + 100.0), np.nan))
        tot = p1 + p2
        return np.where(tot > 0, p1 / tot, np.nan)


def logit_safe(p, eps=1e-5):
    p = np.clip(np.asarray(p, float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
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
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * (m - np.arange(m))
    q = np.minimum.accumulate(q)
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def cluster_sum_boot(vals_list, clusters, B=B_BOOT, seed=0):
    """vals_list: list of per-row arrays. Returns B draws of per-cluster sums."""
    codes, uniques = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniques)
    if C < 2:
        return None
    M = np.vstack([np.bincount(codes, weights=np.asarray(v, float), minlength=C) for v in vals_list]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    S = np.empty((B, M.shape[1]), dtype=float)
    for k in range(M.shape[1]):
        S[:, k] = M[:, k][idx].sum(1)
    return S


def boot_score(y, p_model, p_base, gid, date, B=B_BOOT, seed=SEED):
    """Paired clustered bootstrap of Brier / logloss differences model - base.
    Negative delta = model better than base."""
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-5, 1 - 1e-5)
    pb = np.clip(np.asarray(p_base, float), 1e-5, 1 - 1e-5)
    bm = (pm - y) ** 2
    bb = (pb - y) ** 2
    lm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    d_b = bm - bb
    d_l = lm - lb
    out = {
        "n": int(len(y)),
        "brier_model": float(np.mean(bm)),
        "brier_base": float(np.mean(bb)),
        "logloss_model": float(np.mean(lm)),
        "logloss_base": float(np.mean(lb)),
        "d_brier": float(np.mean(d_b)),
        "d_ll": float(np.mean(d_l)),
        "se_brier_paired": float(np.std(d_b) / max(math.sqrt(len(y)), 1)),
        "se_ll_paired": float(np.std(d_l) / max(math.sqrt(len(y)), 1)),
    }
    for name, cl in [("gid", np.asarray(gid)), ("date", np.asarray(date))]:
        S = cluster_sum_boot([np.ones(len(y)), d_b, d_l], cl, B=B, seed=seed + (0 if name == "gid" else 100003))
        if S is None:
            out[f"ci_brier_{name}"] = [None, None]
            out[f"ci_ll_{name}"] = [None, None]
            out[f"p_brier_{name}"] = None
            out[f"p_ll_{name}"] = None
            continue
        db = S[:, 1] / np.maximum(S[:, 0], 1.0)
        dl = S[:, 2] / np.maximum(S[:, 0], 1.0)
        out[f"ci_brier_{name}"] = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
        out[f"ci_ll_{name}"] = [float(np.percentile(dl, 2.5)), float(np.percentile(dl, 97.5))]
        out[f"p_brier_{name}"] = float(min(1.0, 2 * min((db >= 0).mean(), (db <= 0).mean())))
        out[f"p_ll_{name}"] = float(min(1.0, 2 * min((dl >= 0).mean(), (dl <= 0).mean())))
    pb_vals = [v for v in [out.get("p_brier_gid"), out.get("p_brier_date")] if v is not None]
    pl_vals = [v for v in [out.get("p_ll_gid"), out.get("p_ll_date")] if v is not None]
    out["p_brier"] = float(min(1.0, 2 * min(pb_vals))) if pb_vals else None
    out["p_ll"] = float(min(1.0, 2 * min(pl_vals))) if pl_vals else None
    pv = [v for v in [out.get("p_brier"), out.get("p_ll")] if v is not None]
    out["p_value"] = float(max(pv)) if pv else None
    return out


def boot_roi(profit, cost, gid, date, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {"n_trades": int(len(profit)), "n_gid": int(len(pd.unique(gid))), "n_dates": int(len(pd.unique(date)))}
    if len(profit) == 0:
        out.update({"roi": None, "p_value": None, "ci_roi_gid": [None, None], "ci_roi_date": [None, None]})
        return out
    out["roi"] = float(profit.sum() / max(cost.sum(), 1e-9))
    out["mean_profit"] = float(profit.mean())
    out["mean_cost"] = float(cost.mean())
    for name, cl in [("gid", np.asarray(gid)), ("date", np.asarray(date))]:
        S = cluster_sum_boot([profit, cost], cl, B=B, seed=seed + 17 + (0 if name == "gid" else 100003))
        if S is None:
            out[f"ci_roi_{name}"] = [None, None]
            out[f"p_roi_{name}"] = None
            continue
        rb = S[:, 0] / np.maximum(S[:, 1], 1e-9)
        out[f"ci_roi_{name}"] = [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))]
        out[f"p_roi_{name}"] = float(min(1.0, 2 * min((rb <= 0).mean(), (rb >= 0).mean())))
    pv = [v for v in [out.get("p_roi_gid"), out.get("p_roi_date")] if v is not None]
    out["p_value"] = float(max(pv)) if pv else None
    return out


class OffsetLogit:
    """Logistic regression with offset, median impute, standardization, L2."""

    def __init__(self, C=0.05, lam=None):
        self.C = C
        self.lam = lam if lam is not None else 1.0 / max(C, 1e-6)

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        y = np.asarray(y, float)
        offset = np.asarray(offset, float)
        ok = np.isfinite(y) & np.isfinite(offset)
        X, y, offset = X[ok], y[ok], offset[ok]
        med = np.nanmedian(X, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        X = np.where(np.isfinite(X), X, med[None, :])
        mu = X.mean(0)
        sd = X.std(0)
        sd = np.where(sd > 1e-9, sd, 1.0)
        Z = (X - mu) / sd
        n, d = Z.shape
        self.med_, self.mu_, self.sd_ = med, mu, sd

        def obj(theta):
            w = theta[:d]
            b = theta[d]
            z = offset + b + Z @ w
            # stable logloss
            ll = np.logaddexp(0.0, z) - y * z
            return float(ll.mean() + 0.5 * self.lam / max(n, 1) * np.dot(w, w))

        def grad(theta):
            w = theta[:d]
            b = theta[d]
            z = offset + b + Z @ w
            p = expit(z)
            r = (p - y) / max(n, 1)
            gw = Z.T @ r + self.lam / max(n, 1) * w
            gb = r.sum()
            return np.concatenate([gw, [gb]])

        res = minimize(obj, np.zeros(d + 1), jac=grad, method="L-BFGS-B", options={"maxiter": 300})
        self.w_ = res.x[:d]
        self.b_ = float(res.x[d])
        self.success_ = bool(res.success)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        X = np.where(np.isfinite(X), X, self.med_[None, :])
        Z = (X - self.mu_) / self.sd_
        z = np.asarray(offset, float) + self.b_ + Z @ self.w_
        return np.clip(expit(z), 1e-5, 1.0 - 1e-5)


def e_value_brier(y, p_mod, p_base, lambdas=None):
    if lambdas is None:
        lambdas = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
    y = np.asarray(y, float)
    d = (np.clip(p_base, 1e-5, 1 - 1e-5) - y) ** 2 - (np.clip(p_mod, 1e-5, 1 - 1e-5) - y) ** 2
    logs = np.array([np.sum(np.log(np.clip(1.0 + lam * d, 1e-12, None))) for lam in lambdas])
    mx = logs.max()
    return float(np.exp(mx) * np.mean(np.exp(logs - mx)))


# ---------------------------------------------------------------------------
# Data loading and causal feature construction
# ---------------------------------------------------------------------------


def load_games():
    g = pd.read_parquet(os.path.join(CBB, "games.parquet"))
    g["game_id"] = pd.to_numeric(g["game_id"], errors="coerce")
    g = g[g["game_id"].notna()].copy()
    g["game_id"] = g["game_id"].astype(int)
    g["season"] = pd.to_numeric(g["season"], errors="coerce").astype(int)
    g["final"] = g["final"].fillna(False).astype(bool)
    g["neutral"] = g["neutral"].fillna(False).astype(bool)
    g["et_date"] = et_date(g["start_utc"])
    g["start_utc"] = pd.to_datetime(g["start_utc"], utc=True)
    for c in ["home_score", "away_score", "home_id", "away_id", "home_conference", "away_conference"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["total_points"] = g["home_score"] + g["away_score"]
    g["margin"] = g["home_score"] - g["away_score"]
    # venue from schedules
    sched = []
    for y in range(2023, 2028):
        p = os.path.join(CBB, f"schedule_{y}.parquet")
        if not os.path.exists(p):
            continue
        s = pd.read_parquet(p, columns=["id", "venue_id", "venue_full_name", "neutral_site", "conference_competition"])
        s["game_id"] = pd.to_numeric(s["id"], errors="coerce")
        s = s[s["game_id"].notna()].copy()
        s["game_id"] = s["game_id"].astype(int)
        sched.append(s[["game_id", "venue_id", "venue_full_name", "conference_competition"]])
    if sched:
        sch = pd.concat(sched, ignore_index=True).drop_duplicates("game_id")
        g = g.merge(sch, on="game_id", how="left")
    else:
        g["venue_id"] = np.nan
        g["venue_full_name"] = np.nan
        g["conference_competition"] = np.nan
    g["venue_key"] = g["venue_id"].fillna(-1).astype(int).astype(str)
    return g


def load_team_games(g):
    tfs = []
    cols = ["game_id", "team_id", "team_home_away", "team_score", "opponent_team_score", "fouls",
            "free_throws_attempted", "field_goals_attempted", "three_point_field_goals_attempted",
            "offensive_rebounds", "turnovers"]
    for y in range(2023, 2028):
        p = os.path.join(CBB, f"team_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        d = pd.read_parquet(p, columns=cols)
        d["season"] = y
        tfs.append(d)
    tb = pd.concat(tfs, ignore_index=True)
    for c in cols:
        tb[c] = pd.to_numeric(tb[c], errors="coerce") if c != "team_home_away" else tb[c]
    tb["game_id"] = pd.to_numeric(tb["game_id"], errors="coerce")
    tb = tb[tb["game_id"].notna()].copy()
    tb["game_id"] = tb["game_id"].astype(int)
    met = g[["game_id", "season", "start_utc", "et_date", "home_id", "away_id", "home_conference",
             "away_conference", "neutral", "margin", "total_points", "final", "venue_key"]].copy()
    tb = tb.merge(met, on="game_id", how="inner", suffixes=("", "_g"))
    if "season_g" in tb.columns:
        tb["season"] = tb["season_g"].fillna(tb["season"])
        tb.drop(columns=["season_g"], inplace=True)
    tb = tb[tb["final"].fillna(False)].copy()
    tb["is_home"] = tb["team_home_away"].astype(str).str.lower().eq("home")
    tb["poss"] = (tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"]
                  - tb["offensive_rebounds"] + tb["turnovers"])
    tb = tb[(tb["poss"] > 25) & (tb["poss"] < 140)].copy()
    tb["fta"] = tb["free_throws_attempted"].fillna(0)
    tb["fouls"] = tb["fouls"].fillna(0)
    tb["pts"] = tb["team_score"].fillna(0)
    tb["opp_pts"] = tb["opponent_team_score"].fillna(0)
    tb["fta_rate"] = tb["fta"] / tb["poss"]
    tb["foul_rate"] = tb["fouls"] / tb["poss"]
    tb["tpa_rate"] = tb["three_point_field_goals_attempted"].fillna(0) / tb["poss"]
    tb["oreb_rate"] = tb["offensive_rebounds"].fillna(0) / tb["field_goals_attempted"].clip(lower=1)
    tb["tov_rate"] = tb["turnovers"].fillna(0) / tb["poss"]
    tb["ppp"] = tb["pts"] / tb["poss"]
    tb["def_ppp"] = tb["opp_pts"] / tb["poss"]
    tb["pace"] = tb["poss"]
    return tb


def build_causal_features():
    log("load games + team_box; build strictly causal features")
    g = load_games()
    tb = load_team_games(g)
    # keep only teams that link to a game; sort by start_utc for strict as-of
    tb = tb.sort_values(["team_id", "start_utc", "game_id"]).reset_index(drop=True)
    team_groups = tb.groupby("team_id", sort=False)
    tb["n_prior"] = team_groups.cumcount()
    raw_cols = {
        "poss": "poss", "pts": "pts", "opp_pts": "opp_pts", "fta": "fta", "fouls": "fouls",
        "tpa": "three_point_field_goals_attempted", "oreb": "offensive_rebounds", "tov": "turnovers",
        "fga": "field_goals_attempted",
    }
    for key, col in raw_cols.items():
        s = tb[col].fillna(0)
        tb[f"sum_{key}"] = team_groups[col].cumsum() - s
    # home/away splits for FTA and fouls
    for key, col in [("fta", "fta"), ("fouls", "fouls")]:
        vh = np.where(tb["is_home"], tb[col].fillna(0), 0.0)
        va = np.where(~tb["is_home"], tb[col].fillna(0), 0.0)
        ch = tb["is_home"].astype(float)
        ca = (~tb["is_home"]).astype(float)
        tb[f"sum_{key}_h"] = pd.Series(vh, index=tb.index).groupby(tb["team_id"]).cumsum() - vh
        tb[f"sum_{key}_a"] = pd.Series(va, index=tb.index).groupby(tb["team_id"]).cumsum() - va
        tb[f"cnt_h"] = pd.Series(ch, index=tb.index).groupby(tb["team_id"]).cumsum() - ch
        tb[f"cnt_a"] = pd.Series(ca, index=tb.index).groupby(tb["team_id"]).cumsum() - ca
    n = tb["n_prior"].to_numpy(float)
    k = K_SHRINK_TEAM
    tb["team_pace"] = (tb["sum_poss"] + k * LEAGUE_PACE) / (n + k)
    tb["team_ppp"] = (tb["sum_pts"] + k * LEAGUE_PPP * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    tb["team_def_ppp"] = (tb["sum_opp_pts"] + k * LEAGUE_PPP * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    tb["team_fta"] = (tb["sum_fta"] + k * LEAGUE_FTA * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    tb["team_foul"] = (tb["sum_fouls"] + k * LEAGUE_FOUL * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    tb["team_tpa"] = (tb["sum_tpa"] + k * LEAGUE_TPA * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    tb["team_oreb"] = (tb["sum_oreb"] + k * LEAGUE_OREB * LEAGUE_PACE) / (tb["sum_fga"] + k * LEAGUE_PACE)
    tb["team_tov"] = (tb["sum_tov"] + k * LEAGUE_TOV * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    nh = tb["cnt_h"].to_numpy(float)
    na = tb["cnt_a"].to_numpy(float)
    tb["team_home_fta"] = (tb["sum_fta_h"] + k * LEAGUE_FTA * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    tb["team_away_fta"] = (tb["sum_fta_a"] + k * LEAGUE_FTA * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    tb["team_home_foul"] = (tb["sum_fouls_h"] + k * LEAGUE_FOUL * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    tb["team_away_foul"] = (tb["sum_fouls_a"] + k * LEAGUE_FOUL * LEAGUE_PACE) / (tb["sum_poss"] + k * LEAGUE_PACE)
    # Better home/away FTA rates use home/away game poss sums; approximate with total poss scaled by count share
    tb["rest_days"] = tb.groupby("team_id")["start_utc"].diff().dt.total_seconds() / 86400.0
    tb["rest_days"] = tb["rest_days"].fillna(7.0).clip(0.0, 14.0)
    # pivot home/away rows to game level
    keep = ["game_id", "team_id", "is_home", "fta_rate", "foul_rate", "pace", "ppp", "def_ppp",
            "tpa_rate", "oreb_rate", "tov_rate", "team_pace", "team_ppp", "team_def_ppp",
            "team_fta", "team_foul", "team_tpa", "team_oreb", "team_tov",
            "team_home_fta", "team_away_fta", "team_home_foul", "team_away_foul",
            "rest_days", "n_prior"]
    tg = tb[keep].copy()
    home = tg[tg["is_home"]].add_suffix("_h").rename(columns={"game_id_h": "game_id"})
    away = tg[~tg["is_home"]].add_suffix("_a").rename(columns={"game_id_a": "game_id"})
    hcols = [c for c in home.columns if c.endswith("_h") and c != "game_id"]
    acols = [c for c in away.columns if c.endswith("_a") and c != "game_id"]
    home = home[["game_id"] + hcols]
    away = away[["game_id"] + acols]
    gf = g.merge(home, on="game_id", how="left").merge(away, on="game_id", how="left")
    gf = gf[gf["final"] & gf["total_points"].notna()].copy()
    gf = gf.sort_values(["start_utc", "game_id"]).reset_index(drop=True)
    gf["is_conf"] = (gf["home_conference"] == gf["away_conference"]) & gf["home_conference"].notna()
    gf["is_conf"] = gf["is_conf"].astype(float)
    gf["neutral"] = gf["neutral"].astype(float)
    gf["diff_fta"] = gf["fta_rate_h"] - gf["fta_rate_a"]
    gf["diff_foul"] = gf["foul_rate_a"] - gf["foul_rate_h"]  # positive = away fouls more (home whistle)
    gf["total_fta"] = gf["fta_rate_h"] + gf["fta_rate_a"]
    gf["avg_poss"] = 0.5 * (gf["pace_h"] + gf["pace_a"])
    gf["home_margin"] = gf["margin"]

    # Conference-level prior home whistle (in-conference, non-neutral, strictly prior)
    cg = gf[(gf["is_conf"] > 0.5) & (gf["neutral"] < 0.5)].copy()
    cg = cg.sort_values(["home_conference", "start_utc", "game_id"]).reset_index(drop=True)
    cg["close_game_out"] = (cg["margin"].abs() <= 8).astype(float)
    cg["close_fta"] = cg["diff_fta"] * cg["close_game_out"]
    cg["diff_fta_sq"] = cg["diff_fta"] ** 2
    cg["home_win"] = (cg["margin"] > 0).astype(float)
    cg["tpa_avg"] = 0.5 * (cg["tpa_rate_h"] + cg["tpa_rate_a"])
    cg["oreb_avg"] = 0.5 * (cg["oreb_rate_h"] + cg["oreb_rate_a"])
    cg["tov_avg"] = 0.5 * (cg["tov_rate_h"] + cg["tov_rate_a"])
    cgrp = cg.groupby("home_conference", sort=False)
    cg["c_n"] = cgrp.cumcount()
    for col in ["diff_fta", "diff_foul", "total_fta", "avg_poss", "home_margin", "home_win",
                "close_fta", "close_game_out", "diff_fta_sq", "tpa_avg", "oreb_avg", "tov_avg"]:
        s = cg[col].fillna(0)
        cg[f"cs_{col}"] = cgrp[col].cumsum() - s
    cn = cg["c_n"].to_numpy(float)
    kc = K_SHRINK_CONF
    # prior values toward neutral/no-bias constants
    cg["p_conf_fta_diff"] = cg["cs_diff_fta"] / (cn + kc)
    cg["p_conf_foul_diff"] = cg["cs_diff_foul"] / (cn + kc)
    cg["p_conf_fta_total"] = (cg["cs_total_fta"] + kc * 2 * LEAGUE_FTA * LEAGUE_PACE) / (
        cg["cs_avg_poss"] * 0 + (cn + kc))  # placeholder fixed below
    # Simpler and consistent: store raw average with shrinkage on game count in rate space
    # Recompute directly from sums over games where each game total_fta already per-poss.
    cg["p_conf_fta_total"] = (cg["cs_total_fta"] + kc * 2 * LEAGUE_FTA) / (cn + kc)
    cg["p_conf_pace"] = (cg["cs_avg_poss"] + kc * LEAGUE_PACE) / (cn + kc)
    cg["p_conf_home_margin"] = cg["cs_home_margin"] / (cn + kc)
    cg["p_conf_home_win"] = (cg["cs_home_win"] + kc * 0.5) / (cn + kc)
    cg["p_conf_close_fta"] = (cg["cs_close_fta"] + kc * 0.010) / (cg["cs_close_game_out"] + kc)
    mean_sq = cg["cs_diff_fta_sq"] / (cn + kc)
    m1 = cg["p_conf_fta_diff"]
    cg["p_conf_fta_std"] = np.sqrt(np.clip(mean_sq - m1 ** 2, 0.0, None) + 1e-8)
    cg["p_conf_tpa"] = (cg["cs_tpa_avg"] + kc * LEAGUE_TPA) / (cn + kc)
    cg["p_conf_oreb"] = (cg["cs_oreb_avg"] + kc * LEAGUE_OREB) / (cn + kc)
    cg["p_conf_tov"] = (cg["cs_tov_avg"] + kc * LEAGUE_TOV) / (cn + kc)
    cfeats = ["p_conf_fta_diff", "p_conf_foul_diff", "p_conf_fta_total", "p_conf_pace",
              "p_conf_home_margin", "p_conf_home_win", "p_conf_close_fta", "p_conf_fta_std",
              "p_conf_tpa", "p_conf_oreb", "p_conf_tov"]
    # as-of merge by conference key and start_utc (strictly earlier)
    c_asof = cg[["home_conference", "start_utc"] + cfeats].sort_values("start_utc")
    for side, confcol in [("h", "home_conference"), ("a", "away_conference")]:
        targ = gf[["game_id", confcol, "start_utc"]].rename(columns={confcol: "home_conference"}).copy()
        targ = targ.dropna(subset=["home_conference"]).sort_values("start_utc")
        mm = pd.merge_asof(targ, c_asof, on="start_utc", by="home_conference",
                           direction="backward", allow_exact_matches=False)
        mm = mm.set_index("game_id")[cfeats].add_suffix("_" + side)
        gf = gf.merge(mm, on="game_id", how="left")
    # fill missing conf priors with neutral priors
    fills = {"p_conf_fta_diff": 0.0, "p_conf_foul_diff": 0.0, "p_conf_fta_total": 2 * LEAGUE_FTA,
             "p_conf_pace": LEAGUE_PACE, "p_conf_home_margin": 0.0, "p_conf_home_win": 0.5,
             "p_conf_close_fta": 0.010, "p_conf_fta_std": 0.06, "p_conf_tpa": LEAGUE_TPA,
             "p_conf_oreb": LEAGUE_OREB, "p_conf_tov": LEAGUE_TOV}
    for pref in ["_h", "_a"]:
        for c, v in fills.items():
            col = c + pref
            if col not in gf.columns:
                gf[col] = v
            gf[col] = pd.to_numeric(gf[col], errors="coerce").fillna(v)

    # Venue-level home whistle prior (strictly prior, non-neutral)
    vg = gf[gf["neutral"] < 0.5].sort_values(["venue_key", "start_utc", "game_id"]).reset_index(drop=True)
    vgrp = vg.groupby("venue_key", sort=False)
    vg["v_n"] = vgrp.cumcount()
    vg["v_close_flag"] = (vg["margin"].abs() <= 8).astype(float)
    vg["v_close_fta"] = vg["diff_fta"] * vg["v_close_flag"]
    for col in ["diff_fta", "v_close_fta", "v_close_flag"]:
        s = vg[col].fillna(0)
        vg[f"vs_{col}"] = vgrp[col].cumsum() - s
    kv = K_SHRINK_VENUE
    vg["p_venue_fta_diff"] = vg["vs_diff_fta"] / (vg["v_n"] + kv)
    vg["p_venue_close_fta"] = (vg["vs_v_close_fta"] + kv * 0.010) / (vg["vs_v_close_flag"] + kv)
    gf = gf.merge(vg[["game_id", "p_venue_fta_diff", "p_venue_close_fta"]], on="game_id", how="left")
    gf["p_venue_fta_diff"] = gf["p_venue_fta_diff"].fillna(0.0)
    gf["p_venue_close_fta"] = gf["p_venue_close_fta"].fillna(0.010)

    # Derived match-level features
    gf["conf_fta_diff"] = gf["p_conf_fta_diff_h"]
    gf["conf_foul_diff"] = gf["p_conf_foul_diff_h"]
    gf["conf_fta_total"] = gf["p_conf_fta_total_h"]
    gf["conf_pace"] = gf["p_conf_pace_h"]
    gf["away_conf_fta_diff"] = gf["p_conf_fta_diff_a"]
    gf["conf_home_margin"] = gf["p_conf_home_margin_h"]
    gf["conf_home_win"] = gf["p_conf_home_win_h"]
    gf["conf_close_fta"] = gf["p_conf_close_fta_h"]
    gf["conf_fta_std"] = gf["p_conf_fta_std_h"]
    gf["conf_tpa"] = gf["p_conf_tpa_h"]
    gf["conf_oreb"] = gf["p_conf_oreb_h"]
    gf["conf_tov"] = gf["p_conf_tov_h"]
    gf["conf_fta_contrast"] = gf["conf_fta_diff"] - gf["away_conf_fta_diff"]
    gf["team_fta_edge"] = gf["team_home_fta_h"] - gf["team_away_fta_a"]
    gf["team_foul_edge"] = gf["team_away_foul_a"] - gf["team_home_foul_h"]
    gf["venue_fta_diff"] = gf["p_venue_fta_diff"]
    gf["venue_close_fta"] = gf["p_venue_close_fta"]
    gf["rest_diff"] = np.clip(gf["rest_days_h"] - gf["rest_days_a"], -7.0, 7.0)
    gf["n_prior_avg"] = 0.5 * (gf["n_prior_h"] + gf["n_prior_a"])
    gf["early_season"] = (gf["n_prior_avg"] <= 5).astype(float)

    # Causal expected points from prior pace / efficiency (home court edge 1.2 pts)
    exp_poss = 0.5 * (gf["team_pace_h"] + gf["team_pace_a"])
    edge = np.where(gf["neutral"] > 0.5, 0.0, 1.2)
    off_h = gf["team_ppp_h"].fillna(LEAGUE_PPP)
    off_a = gf["team_ppp_a"].fillna(LEAGUE_PPP)
    def_h = gf["team_def_ppp_h"].fillna(LEAGUE_PPP)
    def_a = gf["team_def_ppp_a"].fillna(LEAGUE_PPP)
    exp_poss = exp_poss.fillna(LEAGUE_PACE)
    gf["exp_pts_h"] = exp_poss * 0.5 * (off_h + def_a) + edge
    gf["exp_pts_a"] = exp_poss * 0.5 * (off_a + def_h) - edge
    gf["exp_total"] = gf["exp_pts_h"] + gf["exp_pts_a"]
    gf["exp_margin"] = gf["exp_pts_h"] - gf["exp_pts_a"]
    gf["close_spread_flag"] = (gf["home_spread"].abs() <= 8).astype(float) if "home_spread" in gf.columns else 0.0
    return gf, {"team_rows": int(len(tb)), "games_feature": int(len(gf)),
                "conf_feature_rows": int(len(cg)), "venue_rows": int(len(vg))}


def fft_pmfs_batch(exp_h, exp_a, sd=SD_TEAM, G=FFT_G, NFFT=FFT_N, chunk=1500):
    """Return (total_pmf, margin_pmf, diag) for arrays of expected scores.
    total_pmf support 0..2G-2; margin_pmf index idx -> margin = idx - (G-1)."""
    exp_h = np.asarray(exp_h, float)
    exp_a = np.asarray(exp_a, float)
    n = len(exp_h)
    tot = np.zeros((n, 2 * G - 1), dtype=float)
    mar = np.zeros((n, 2 * G - 1), dtype=float)
    grid = np.arange(G, dtype=float)
    for st in range(0, n, chunk):
        en = min(st + chunk, n)
        m = en - st
        mh = exp_h[st:en][:, None]
        ma = exp_a[st:en][:, None]
        th = (grid[None, :] + 0.5 - mh) / sd
        ta = (grid[None, :] + 0.5 - ma) / sd
        cdfh = norm.cdf(th)
        cdfa = norm.cdf(ta)
        pmfh = np.empty((m, G), dtype=float)
        pmfa = np.empty((m, G), dtype=float)
        pmfh[:, 0] = cdfh[:, 0]
        pmfh[:, 1:] = np.diff(cdfh, axis=1)
        pmfa[:, 0] = cdfa[:, 0]
        pmfa[:, 1:] = np.diff(cdfa, axis=1)
        # tail beyond grid folded into last bin so each PMF sums to 1
        pmfh[:, -1] += 1.0 - cdfh[:, -1]
        pmfa[:, -1] += 1.0 - cdfa[:, -1]
        spec = np.fft.rfft(pmfh, n=NFFT, axis=1) * np.fft.rfft(pmfa, n=NFFT, axis=1)
        ct = np.fft.irfft(spec, n=NFFT, axis=1)[:, :2 * G - 1]
        b_rev = pmfa[:, ::-1]
        specm = np.fft.rfft(pmfh, n=NFFT, axis=1) * np.fft.rfft(b_rev, n=NFFT, axis=1)
        cm = np.fft.irfft(specm, n=NFFT, axis=1)[:, :2 * G - 1]
        tot[st:en] = np.clip(ct, 0, None)
        mar[st:en] = np.clip(cm, 0, None)
    # normalize
    ts = tot.sum(1, keepdims=True)
    tot = tot / np.where(ts > 0, ts, 1.0)
    ms = mar.sum(1, keepdims=True)
    mar = mar / np.where(ms > 0, ms, 1.0)
    diag = {}
    if n > 0:
        # direct convolution parity check for first 5 rows
        errs = []
        r0 = min(5, n)
        for i in range(r0):
            # rebuild pmf not kept; compare total sum and margin symmetry
            errs.append(abs(tot[i].sum() - 1.0) + abs(mar[i].sum() - 1.0))
        diag["max_norm_error"] = float(max(errs))
        # direct vs FFT check on row 0
        mh = float(exp_h[0]); ma = float(exp_a[0])
        cdfh = norm.cdf((grid + 0.5 - mh) / sd)
        pmfh = np.diff(np.concatenate([[0.0], cdfh]))
        pmfh[-1] += 1 - cdfh[-1]
        cdfa = norm.cdf((grid + 0.5 - ma) / sd)
        pmfa = np.diff(np.concatenate([[0.0], cdfa]))
        pmfa[-1] += 1 - cdfa[-1]
        direct = np.convolve(pmfh, pmfa)
        diag["direct_vs_fft_max_abs"] = float(np.max(np.abs(direct - tot[0][:len(direct)])))
    return tot, mar, diag


def lookup_total_surv(tot_pmf):
    surv = np.cumsum(tot_pmf[:, ::-1], axis=1)[:, ::-1]
    return surv


def lookup_margin_surv(mar_pmf):
    surv = np.cumsum(mar_pmf[:, ::-1], axis=1)[:, ::-1]
    return surv


def add_fft_probs(df, family_col="family", line_col="line", side_col="team_side", p_mkt_col="p_mkt"):
    """Add p_fft (yes-side probability) and fft_dev = logit(p_fft)-logit(p_mkt)."""
    d = df.copy()
    exp_h = d.get("exp_pts_h", pd.Series(72.5, index=d.index)).fillna(72.5).to_numpy(float)
    exp_a = d.get("exp_pts_a", pd.Series(72.5, index=d.index)).fillna(72.5).to_numpy(float)
    tot, mar, diag = fft_pmfs_batch(exp_h, exp_a)
    tot_surv = lookup_total_surv(tot)
    mar_surv = lookup_margin_surv(mar)
    n = len(d)
    line = pd.to_numeric(d[line_col], errors="coerce").fillna(0).to_numpy(float)
    fam = d[family_col].astype(str).to_numpy()
    if side_col in d.columns:
        side = pd.to_numeric(d[side_col], errors="coerce").fillna(1.0).to_numpy(float)
        side = np.where(side < 0, -1.0, 1.0)
    else:
        side = np.ones(n)
    p_fft = np.full(n, 0.5)
    # TOTAL: P(total > line) = P(total >= floor(line)+1)
    mt = fam == "TOTAL"
    if mt.any():
        idx = np.floor(line[mt]).astype(int) + 1
        maxidx = 2 * FFT_G - 2
        idx_c = np.clip(idx, 0, maxidx + 1)
        vals = np.zeros(len(idx_c))
        ok0 = idx_c <= 0
        vals[ok0] = 1.0
        ok1 = (idx_c > 0) & (idx_c <= maxidx)
        if ok1.any():
            vals[ok1] = tot_surv[np.arange(len(idx_c))[ok1], idx_c[ok1]]
        p_fft[mt] = vals
    ms = fam == "SPREAD"
    if ms.any():
        th = np.floor(line[ms]).astype(int) + 1  # signed margin >= th
        sd_idx = side[ms]
        rows = np.arange(int(ms.sum()))
        # margin support index idx -> m = idx - (FFT_G-1)
        p_yes = np.zeros(len(rows))
        # need P(margin >= th) for home; P(margin <= -th) for away
        # build a shifted survival lookup where th can be negative
        for j in range(len(rows)):
            s = sd_idx[j]
            t = th[j]
            if s > 0:
                # P(m >= t): mar_surv index = t + (G-1)
                k = t + (FFT_G - 1)
                if k <= 0:
                    p_yes[j] = 1.0
                elif k >= 2 * FFT_G - 1:
                    p_yes[j] = 0.0
                else:
                    p_yes[j] = mar_surv[rows[j], k]
            else:
                # P(-m >= t) = P(m <= -t) = 1 - P(m >= -t+1)
                k = (-t + 1) + (FFT_G - 1)
                if k <= 0:
                    p_yes[j] = 0.0
                elif k >= 2 * FFT_G - 1:
                    p_yes[j] = 1.0
                else:
                    p_yes[j] = 1.0 - mar_surv[rows[j], k]
        p_fft[ms] = p_yes
    p_fft = np.clip(p_fft, 1e-4, 1 - 1e-4)
    d["p_fft"] = p_fft
    if p_mkt_col in d.columns:
        p_m = np.clip(pd.to_numeric(d[p_mkt_col], errors="coerce").fillna(0.5).to_numpy(float), 1e-4, 1 - 1e-4)
        d["fft_dev"] = logit_safe(p_fft) - logit_safe(p_m)
    else:
        d["fft_dev"] = 0.0
    return d, diag


# ---------------------------------------------------------------------------
# Historical consensus close baseline & long market frame
# ---------------------------------------------------------------------------


def build_consensus_close():
    log("load closing_all_books and build real-vig B1_market_close consensus")
    cl = pd.read_parquet(os.path.join(CBB, "closing_all_books.parquet"))
    cl["game_id"] = pd.to_numeric(cl["game_id"], errors="coerce")
    cl = cl[cl["game_id"].notna()].copy()
    cl["game_id"] = cl["game_id"].astype(int)
    cl = cl[cl["phase"].astype(str).eq("explicit_close")].copy()
    for c in ["total", "home_spread"]:
        cl[c] = pd.to_numeric(cl[c], errors="coerce")
    cl["p_over"] = devig_pair(cl["over_odds"], cl["under_odds"])
    cl["p_home"] = devig_pair(cl["home_spread_odds"], cl["away_spread_odds"])
    cl = cl.dropna(subset=["total", "home_spread", "p_over", "p_home"]).copy()
    rows = []
    for gid, grp in cl.groupby("game_id"):
        tl = float(grp["total"].median())
        tsub = grp[np.isclose(grp["total"], tl)]
        if len(tsub) == 0:
            tsub = grp
        sl = float(grp["home_spread"].median())
        ssub = grp[np.isclose(grp["home_spread"], sl)]
        if len(ssub) == 0:
            ssub = grp
        rows.append((gid, tl, float(tsub["p_over"].median()), sl, float(ssub["p_home"].median()),
                     int(grp["book"].nunique())))
    cg = pd.DataFrame(rows, columns=["game_id", "total_close", "p_over_close", "spread_close",
                                     "p_home_close", "n_books"])
    aud = {
        "closing_rows": int(len(cl)), "closing_games": int(len(cg)),
        "books_total": int(cl["book"].nunique()),
        "seasons": cl["season"].value_counts().sort_index().to_dict() if "season" in cl.columns else {},
        "half_line_total": float(((cg["total_close"] * 2) % 2 != 0).mean()),
        "half_line_spread": float(((cg["spread_close"] * 2) % 2 != 0).mean()),
        "median_books_per_game": float(cg["n_books"].median()),
    }
    return cg, aud


def build_historical_long(gf, cg):
    log("build historical long market frame (TOTAL & SPREAD, B1 consensus close)")
    gf = gf.merge(cg, on="game_id", how="left")
    gf = gf[(gf["total_points"].notna()) & (gf["final"]) & (gf["neutral"] < 0.5)].copy()
    gf = gf[~gf["et_date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    tot = gf[gf["total_close"].notna() & gf["p_over_close"].notna()].copy()
    tot = tot[((tot["total_close"] * 2) % 2 != 0)].copy()
    tot["family"] = "TOTAL"
    tot["line"] = tot["total_close"].to_numpy(float)
    tot["p_mkt"] = tot["p_over_close"].to_numpy(float)
    tot["y"] = (tot["total_points"].to_numpy(float) > tot["line"].to_numpy(float)).astype(float)
    tot["team_side"] = 1.0
    spr = gf[gf["spread_close"].notna() & gf["p_home_close"].notna()].copy()
    spr = spr[((spr["spread_close"] * 2) % 2 != 0)].copy()
    spr["family"] = "SPREAD"
    spr["line"] = spr["spread_close"].to_numpy(float)
    spr["p_mkt"] = spr["p_home_close"].to_numpy(float)
    spr["y"] = ((spr["margin"].to_numpy(float) + spr["spread_close"].to_numpy(float)) > 0).astype(float)
    spr["team_side"] = 1.0
    cols = ["game_id", "season", "et_date", "start_utc", "family", "line", "p_mkt", "y", "team_side",
            "exp_pts_h", "exp_pts_a", "exp_total", "exp_margin", "conf_fta_diff", "conf_foul_diff",
            "conf_fta_total", "conf_pace", "conf_home_margin", "conf_home_win", "conf_close_fta",
            "conf_fta_std", "conf_tpa", "conf_oreb", "conf_tov", "conf_fta_contrast",
            "team_fta_edge", "team_foul_edge", "venue_fta_diff", "venue_close_fta",
            "rest_diff", "is_conf", "neutral", "n_prior_avg", "early_season"]
    hist = pd.concat([tot[cols], spr[cols]], ignore_index=True)
    hist, fft_diag = add_fft_probs(hist, p_mkt_col="p_mkt")
    hist = add_oriented_features(hist)
    aud = {
        "rows": int(len(hist)), "total_rows": int((hist["family"] == "TOTAL").sum()),
        "spread_rows": int((hist["family"] == "SPREAD").sum()),
        "by_season": hist.groupby(["season", "family"]).size().unstack(fill_value=0).to_dict(),
        "gids": int(hist["game_id"].nunique()), "dates": int(hist["et_date"].nunique()),
        "fft_diag": fft_diag,
    }
    return hist, aud


def add_oriented_features(df):
    """Orient directional features toward the yes-side team for SPREAD, neutral for TOTAL."""
    d = df.copy()
    fam = d["family"].astype(str).to_numpy()
    side = pd.to_numeric(d.get("team_side", pd.Series(1.0, index=d.index)), errors="coerce").fillna(1.0).to_numpy(float)
    side = np.where(side < 0, -1.0, 1.0)
    orient = np.where(fam == "SPREAD", side, 1.0)
    d["orient"] = orient
    d["m_conf_fta_diff"] = d["conf_fta_diff"].to_numpy(float) * orient
    d["m_conf_foul_diff"] = d["conf_foul_diff"].to_numpy(float) * orient
    d["m_team_fta_edge"] = d["team_fta_edge"].to_numpy(float) * orient
    d["m_team_foul_edge"] = d["team_foul_edge"].to_numpy(float) * orient
    d["m_venue_fta_diff"] = d["venue_fta_diff"].to_numpy(float) * orient
    d["m_rest_diff"] = d["rest_diff"].to_numpy(float) * orient
    d["m_exp_margin"] = d["exp_margin"].to_numpy(float) * orient
    d["m_exp_total"] = d["exp_total"].to_numpy(float)
    d["m_conf_fta_total"] = d["conf_fta_total"].to_numpy(float)
    d["m_conf_pace"] = d["conf_pace"].to_numpy(float)
    d["m_is_conf"] = d["is_conf"].to_numpy(float)
    d["m_neutral"] = d["neutral"].to_numpy(float)
    d["m_fft_dev"] = d["fft_dev"].to_numpy(float)
    d["m_cr_conf_close_fta"] = d["conf_close_fta"].to_numpy(float) * orient
    d["m_cr_conf_fta_std"] = d["conf_fta_std"].to_numpy(float)
    d["m_cr_conf_home_margin"] = d["conf_home_margin"].to_numpy(float) * orient
    d["m_cr_conf_home_win"] = (d["conf_home_win"].to_numpy(float) - 0.5) * orient
    d["m_cr_conf_fta_pace"] = d["conf_fta_diff"].to_numpy(float) * d["conf_pace"].to_numpy(float) * orient
    d["m_cr_conf_tpa"] = d["conf_tpa"].to_numpy(float)
    d["m_cr_conf_oreb"] = d["conf_oreb"].to_numpy(float)
    d["m_cr_conf_tov"] = d["conf_tov"].to_numpy(float)
    d["m_cr_conf_fta_contrast"] = d["conf_fta_contrast"].to_numpy(float) * orient
    d["m_cr_venue_close_fta"] = d["venue_close_fta"].to_numpy(float) * orient
    d["m_cr_rest_fta"] = d["rest_diff"].to_numpy(float) * d["conf_fta_diff"].to_numpy(float) * orient
    d["m_cr_exp_fta"] = ((d["exp_total"].to_numpy(float) - 145.0) / 10.0) * d["conf_fta_diff"].to_numpy(float) * orient
    d["m_cr_n_prior_avg"] = d["n_prior_avg"].to_numpy(float)
    d["m_early_season"] = d["early_season"].to_numpy(float)
    return d


CORE_MODEL_FEATS = [
    "m_conf_fta_diff", "m_conf_foul_diff", "m_conf_fta_total", "m_conf_pace",
    "m_team_fta_edge", "m_team_foul_edge", "m_venue_fta_diff", "m_rest_diff",
    "m_exp_margin", "m_exp_total", "m_is_conf", "m_neutral",
]
CREATIVE_MODEL_FEATS = CORE_MODEL_FEATS + [
    "m_cr_conf_close_fta", "m_cr_conf_fta_std", "m_cr_conf_home_margin", "m_cr_conf_home_win",
    "m_cr_conf_fta_pace", "m_cr_conf_tpa", "m_cr_conf_oreb", "m_cr_conf_tov",
    "m_cr_conf_fta_contrast", "m_cr_venue_close_fta", "m_cr_rest_fta", "m_cr_exp_fta",
    "m_cr_n_prior_avg", "m_early_season",
]
MODEL_SPECS = {
    "M_FFT": ["m_fft_dev"],
    "M_CORE": CORE_MODEL_FEATS,
    "M_CREATIVE": CREATIVE_MODEL_FEATS,
    "M_FULL": CREATIVE_MODEL_FEATS + ["m_fft_dev"],
}
CREATIVE_UNI = [c for c in CREATIVE_MODEL_FEATS if c not in CORE_MODEL_FEATS]


# ---------------------------------------------------------------------------
# F3 panel: quote_time_log real Kalshi asks + results.jsonl + mapping
# ---------------------------------------------------------------------------


def build_f3_panel(gf, cg=None):
    log("build F3 Dec-2026 NCAAB panel from quote_time_log + results.jsonl")
    files = sorted(glob.glob(os.path.join(QDIR, "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    sql = f"""
    WITH raw AS (
      SELECT series, event_ticker, game_key, ticker, yes_sub_title, line, game_id,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd_date,
        minutes_to_tip, side, bid, ask,
        row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), snapshot_ts_utc) rn
      FROM read_parquet({farr}, union_by_name=True)
      WHERE sport='NCAAB' AND series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD')
        AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
    )
    SELECT * FROM raw WHERE rn=1
    """
    q = con.execute(sql).df()
    con.close()
    aud = {"quote_rows_filtered": int(len(q)),
           "series_counts": q["series"].value_counts().to_dict() if len(q) else {},
           "raw_dates": int(q["sd_date"].astype(str).nunique()) if len(q) else 0}
    yes = q[q["side"] == "yes"][["ticker", "event_ticker", "game_id", "sd_date", "line", "bid", "ask",
                                  "yes_sub_title", "minutes_to_tip"]].rename(columns={"bid": "yb", "ask": "ya"})
    no = q[q["side"] == "no"][["ticker", "bid", "ask"]].rename(columns={"bid": "nb", "ask": "na"})
    m = yes.merge(no, on="ticker", how="inner")
    for c in ["yb", "ya", "nb", "na", "line"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    ok = (m[["yb", "ya", "nb", "na"]].notna().all(axis=1) & (m["ya"] > 0) & (m["ya"] < 1) &
          (m["na"] > 0) & (m["na"] < 1) & (m["ya"] >= m["yb"]) & (m["na"] >= m["nb"]) &
          ((m["ya"] - m["yb"]) <= SPREAD_MAX + 1e-9) & ((m["na"] - m["nb"]) <= SPREAD_MAX + 1e-9))
    m = m[ok].copy()
    aud["after_spread_filter"] = int(len(m))
    aud["after_spread_dates"] = int(m["sd_date"].astype(str).nunique())
    # results map
    res = {}
    with open(RES) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            r = o.get("result")
            if t and r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
    m["y_yes"] = m["ticker"].map(res)
    m = m[m["y_yes"].notna()].copy()
    m["y_yes"] = m["y_yes"].astype(int)
    aud["with_result"] = int(len(m))
    aud["with_result_dates"] = int(m["sd_date"].astype(str).nunique())
    m["series"] = m["ticker"].str.split("-").str[0]
    m["family"] = np.where(m["series"] == "KXNCAAMBTOTAL", "TOTAL", "SPREAD")
    m["sd"] = m["sd_date"].astype(str).str[:10]
    m["mid_yes"] = 0.5 * (m["yb"] + m["ya"])
    m = m[~m["sd"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    # game mapping: quote_time_log game_id + ncaab_legs FWD ticker map + games fuzzy
    gid_map = {}
    try:
        lg = pd.read_parquet(LEGS)
        fwd = lg[lg["split"] == "FWD"]
        for t, gid in fwd.drop_duplicates("ticker")[["ticker", "game_id"]].itertuples(index=False):
            if pd.notna(gid):
                gid_map[t] = int(gid)
        side_map = {}
        for t, ts in fwd.drop_duplicates("ticker")[["ticker", "team_side"]].itertuples(index=False):
            if pd.notna(ts):
                side_map[t] = float(ts)
        legs_is_main = {}
        for t, im in fwd.drop_duplicates("ticker")[["ticker", "is_main"]].itertuples(index=False):
            legs_is_main[t] = bool(im)
    except Exception:
        side_map, legs_is_main = {}, {}
    m["gid"] = m["game_id"]
    m["gid"] = m["gid"].fillna(m["ticker"].map(gid_map))
    # fuzzy event -> games mapping for remaining
    g27 = gf[gf["season"] == 2027][["game_id", "home_abbr", "away_abbr", "home_name", "away_name", "et_date"]].copy()
    by_date = {}
    for rec in g27.itertuples(index=False):
        by_date.setdefault(str(rec.et_date), []).append(rec)

    def _keys(abbr, name):
        keys = set()
        a = str(abbr or "").upper().strip()
        if a:
            keys.add(a)
            if len(a) >= 4 and a.startswith("U"):
                keys.add(a[1:])
            if len(a) >= 3:
                keys.add(a[:3])
            if len(a) >= 4:
                keys.add(a[:4])
        nm = str(name or "").upper()
        for w in nm.replace("-", " ").replace(".", " ").replace("'", " ").split():
            if len(w) >= 3:
                keys.add(w)
                keys.add(w[:3])
                keys.add(w[:4])
        return keys

    def resolve_event(ev, sd):
        code = str(ev).split("-")[-1].upper()
        # strip leading date token (7 chars) if present
        if len(code) >= 8 and code[:2].isdigit():
            code = code[7:]
        candidates = by_date.get(str(sd), [])
        best = None
        best_score = 0.0
        for rec in candidates:
            kh = _keys(rec.home_abbr, rec.home_name)
            ka = _keys(rec.away_abbr, rec.away_name)
            sh = max([len(k) for k in kh if k and k in code] or [0])
            sa = max([len(k) for k in ka if k and k in code] or [0])
            # require at least one strong and other >=2; if one side unmatched allow 2-letter abbr match
            if sh > 0 and sa > 0:
                sc = sh + sa + (2 if sh >= 3 and sa >= 3 else 0)
                if sc > best_score:
                    best_score = sc
                    best = rec.game_id
        if best_score >= 4:
            return int(best)
        return np.nan

    missing = m[m["gid"].isna()].copy()
    if len(missing):
        cache = {}
        newg = []
        for ev, sd in zip(missing["event_ticker"], missing["sd"]):
            key = (ev, sd)
            if key not in cache:
                cache[key] = resolve_event(ev, sd)
            newg.append(cache[key])
        m.loc[missing.index, "gid"] = newg
    m["gid"] = pd.to_numeric(m["gid"], errors="coerce")
    m = m[m["gid"].notna()].copy()
    m["gid"] = m["gid"].astype(int)
    aud["mapped_rows"] = int(len(m))
    aud["mapped_gids"] = int(m["gid"].nunique())
    aud["mapped_dates"] = int(m["sd"].nunique())
    # team_side for spread
    m["team_side"] = 1.0
    mask_sp = m["family"] == "SPREAD"
    m.loc[mask_sp, "team_side"] = m.loc[mask_sp, "ticker"].map(side_map).fillna(1.0)
    # fallback parse yes_sub_title for missing side_map
    need = mask_sp & (m["ticker"].map(side_map).isna())
    if need.any():
        gmeta = g27.set_index("game_id")[["home_abbr", "away_abbr", "home_name", "away_name"]].to_dict("index")
        vals = []
        for idx, row in m[need].iterrows():
            gm = gmeta.get(int(row["gid"]), {})
            title = str(row["yes_sub_title"] or "").upper()
            hab = str(gm.get("home_abbr", "")).upper()
            aab = str(gm.get("away_abbr", "")).upper()
            hn = str(gm.get("home_name", "")).upper()
            an = str(gm.get("away_name", "")).upper()
            sh = (hab in title) or (len(hn) >= 4 and hn.split()[0] in title)
            sa = (aab in title) or (len(an) >= 4 and an.split()[0] in title)
            vals.append(-1.0 if (sa and not sh) else 1.0)
        m.loc[need, "team_side"] = vals
    m["team_side"] = np.where(m["team_side"] < 0, -1.0, 1.0)
    m["line"] = pd.to_numeric(m["line"], errors="coerce")
    m = m.dropna(subset=["line"]).copy()
    # main line per event: closest mid to 0.5
    m["bal"] = (m["mid_yes"] - 0.5).abs()
    m["is_main"] = m["bal"] == m.groupby("event_ticker")["bal"].transform("min")
    m["line_type"] = np.where(m["is_main"], "main", "alt")
    # merge game features
    feat_cols = ["game_id", "season", "et_date", "start_utc", "home_id", "away_id", "home_abbr", "away_abbr",
                 "home_name", "away_name", "home_score", "away_score", "margin", "total_points",
                 "home_conference", "away_conference", "neutral", "is_conf", "conf_fta_diff", "conf_foul_diff",
                 "conf_fta_total", "conf_pace", "conf_home_margin", "conf_home_win", "conf_close_fta",
                 "conf_fta_std", "conf_tpa", "conf_oreb", "conf_tov", "conf_fta_contrast",
                 "team_fta_edge", "team_foul_edge", "venue_fta_diff", "venue_close_fta", "rest_diff",
                 "n_prior_avg", "early_season", "exp_pts_h", "exp_pts_a", "exp_total", "exp_margin"]
    fcols = [c for c in feat_cols if c in gf.columns]
    m = m.merge(gf[fcols].rename(columns={"game_id": "gid", "et_date": "game_et_date"}),
                on="gid", how="left")
    m["p_mkt"] = m["mid_yes"].to_numpy(float)
    m, fft_diag = add_fft_probs(m, p_mkt_col="p_mkt")
    # add B1 close baseline at Kalshi rung line
    if cg is None:
        cg, _ = build_consensus_close()
    cg2 = cg.rename(columns={"game_id": "gid"})
    m = m.merge(cg2[["gid", "total_close", "p_over_close", "spread_close", "p_home_close", "n_books"]],
                on="gid", how="left")
    p_b1 = np.full(len(m), np.nan)
    for fam in ["TOTAL", "SPREAD"]:
        idx = np.where(m["family"].to_numpy() == fam)[0]
        if len(idx) == 0:
            continue
        if fam == "TOTAL":
            lc = pd.to_numeric(m["total_close"].iloc[idx], errors="coerce").to_numpy(float)
            p0 = pd.to_numeric(m["p_over_close"].iloc[idx], errors="coerce").to_numpy(float)
            line = m["line"].iloc[idx].to_numpy(float)
            ok = np.isfinite(lc) & np.isfinite(p0)
            mu = lc + SD_TOTAL_B1 * norm.ppf(np.clip(p0, 0.01, 0.99))
            p = norm.sf((line - mu) / SD_TOTAL_B1)
            p_b1[idx] = np.where(ok, np.clip(p, 1e-5, 1 - 1e-5), np.nan)
        else:
            sc = pd.to_numeric(m["spread_close"].iloc[idx], errors="coerce").to_numpy(float)
            p0 = pd.to_numeric(m["p_home_close"].iloc[idx], errors="coerce").to_numpy(float)
            line = m["line"].iloc[idx].to_numpy(float)
            side = m["team_side"].iloc[idx].to_numpy(float)
            ok = np.isfinite(sc) & np.isfinite(p0)
            mu_home = (-sc) + SD_MARGIN_B1 * norm.ppf(np.clip(p0, 0.01, 0.99))
            mu_signed = mu_home * side
            p = norm.sf((line - mu_signed) / SD_MARGIN_B1)
            p_b1[idx] = np.where(ok, np.clip(p, 1e-5, 1 - 1e-5), np.nan)
    m["p_b1"] = p_b1
    m = add_oriented_features(m)
    m["f_has_b1"] = m["p_b1"].notna()
    aud.update({
        "final_dates": int(m["sd"].nunique()),
        "final_dates_list": sorted(m["sd"].unique().tolist()),
        "final_rows": int(len(m)),
        "final_gids": int(m["gid"].nunique()),
        "total_rows": int((m["family"] == "TOTAL").sum()),
        "spread_rows": int((m["family"] == "SPREAD").sum()),
        "main_rows": int(m["is_main"].sum()),
        "alt_rows": int((~m["is_main"]).sum()),
        "b1_close_rows": int(m["f_has_b1"].sum()),
        "b1_close_gids": int(m.loc[m["f_has_b1"], "gid"].nunique()),
        "gid_mapping_rate": float(len(m) / max(aud.get("with_result", 1), 1)),
        "fft_diag": fft_diag,
    })
    return m, aud, {"side_map": side_map, "legs_is_main": legs_is_main}


def global_quote_coverage():
    files = sorted(glob.glob(os.path.join(QDIR, "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    q = con.execute(f"""
      SELECT count(*) AS rows, count(DISTINCT ticker) AS legs,
             count(DISTINCT sport) AS sports,
             count(DISTINCT series) AS series,
             count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
             min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS min_et,
             max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS max_et
      FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    q = {k: (str(v) if isinstance(v, (pd.Timestamp, datetime)) else (v.item() if hasattr(v, "item") else v)) for k, v in q.items()}
    q["quote_files"] = len(files)
    con.close()
    # settled ticker-sides Dec from results.jsonl
    settled = set()
    with open(RES) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                settled.add(o.get("ticker"))
    q["settled_tickers_results"] = int(len(settled))
    q["settled_ncaab_tickers_results"] = int(sum(1 for t in settled if "NCAAMB" in str(t)))
    return q


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------


def fit_fold_models(train_df, test_df, feats_list, seed=SEED):
    out = {}
    for name, feats in feats_list.items():
        preds = {}
        for fam in ["TOTAL", "SPREAD"]:
            tr = train_df[train_df["family"] == fam]
            te = test_df[test_df["family"] == fam]
            if len(tr) < 50 or len(te) == 0:
                preds[fam] = np.full(len(te), 0.5)
                continue
            mdl = OffsetLogit(C=0.05).fit(tr[feats].to_numpy(float), tr["y"].to_numpy(float),
                                          logit_safe(tr["p_mkt"].to_numpy(float)))
            p = mdl.predict(te[feats].to_numpy(float), logit_safe(te["p_mkt"].to_numpy(float)))
            preds[fam] = p
        p_all = np.empty(len(test_df), dtype=float)
        for fam in ["TOTAL", "SPREAD"]:
            mask = (test_df["family"] == fam).to_numpy()
            p_all[mask] = preds[fam]
        out[name] = np.clip(p_all, 1e-5, 1 - 1e-5)
    return out


def run_historical_folds(hist, formal, creative_rows):
    folds_out = {}
    for fi, fold in enumerate(FOLDS):
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["game_id"]).intersection(set(te["game_id"])))
        log(f"{fold['name']}: train rows={len(tr)} test rows={len(te)} gid_overlap={overlap}")
        model_preds = fit_fold_models(tr, te, MODEL_SPECS)
        fold_rec = {"name": fold["name"], "train_seasons": [SEASON_LABEL[s] for s in fold["train"]],
                    "test_season": SEASON_LABEL[fold["test"]], "n_train": int(len(tr)), "n_test": int(len(te)),
                    "gid_overlap": int(overlap),
                    "date_overlap": int(len(set(tr["et_date"]).intersection(set(te["et_date"])))),
                    "models": {}, "creative": [], "kalshi_mid_available": False,
                    "b1_close_available": True}
        gid = te["game_id"].to_numpy()
        dte = te["et_date"].astype(str).to_numpy()
        y = te["y"].to_numpy(float)
        p_mkt = te["p_mkt"].to_numpy(float)
        for mi, (mname, pmod) in enumerate(model_preds.items()):
            by_fam = {}
            for fam in ["ALL", "TOTAL", "SPREAD"]:
                mask = np.ones(len(te), bool) if fam == "ALL" else (te["family"].to_numpy() == fam)
                if mask.sum() < 20:
                    continue
                ev = boot_score(y[mask], pmod[mask], p_mkt[mask], gid[mask], dte[mask],
                                B=B_BOOT, seed=SEED + 1000 * fi + 10 * mi + (0 if fam == "ALL" else 1))
                rec = {"family": "hist_score", "fold": fold["name"], "model": mname, "market": fam,
                       "baseline": "B1_market_close", "metric": "brier"}
                rec.update(ev)
                formal.append(rec)
                by_fam[fam] = ev
            fold_rec["models"][mname] = by_fam
            log(f"{fold['name']} {mname} ALL dBrier={by_fam.get('ALL', {}).get('d_brier', float('nan')):+.5f} "
                f"dLL={by_fam.get('ALL', {}).get('d_ll', float('nan')):+.5f} "
                f"p={by_fam.get('ALL', {}).get('p_value', float('nan')):.3g}")
        # creative univariate scan
        for ci, feat in enumerate(CREATIVE_UNI):
            preds = {}
            for fam in ["TOTAL", "SPREAD"]:
                trf = tr[tr["family"] == fam]
                tef = te[te["family"] == fam]
                if len(trf) < 50 or len(tef) == 0:
                    preds[fam] = np.full(len(tef), 0.5)
                    continue
                mdl = OffsetLogit(C=0.05).fit(trf[[feat]].to_numpy(float), trf["y"].to_numpy(float),
                                              logit_safe(trf["p_mkt"].to_numpy(float)))
                preds[fam] = mdl.predict(tef[[feat]].to_numpy(float), logit_safe(tef["p_mkt"].to_numpy(float)))
            pmod = np.empty(len(te), float)
            for fam in ["TOTAL", "SPREAD"]:
                mask = (te["family"] == fam).to_numpy()
                pmod[mask] = preds[fam]
            pmod = np.clip(pmod, 1e-5, 1 - 1e-5)
            ev = boot_score(y, pmod, p_mkt, gid, dte, B=B_BOOT, seed=SEED + 5000 + 100 * fi + ci)
            rec = {"family": "hist_creative", "fold": fold["name"], "model": "UNI_" + feat,
                   "feature": feat, "market": "ALL", "baseline": "B1_market_close", "metric": "brier"}
            rec.update(ev)
            formal.append(rec)
            creative_rows.append(rec)
        fold_rec["test_df"] = te
        folds_out[fold["name"]] = fold_rec
    return folds_out


def fit_final_models(hist):
    log("fit final models on 2023-24..2025-26 for F3")
    train = hist[hist["season"].isin([2024, 2025, 2026])].copy()
    final = {}
    for name, feats in MODEL_SPECS.items():
        models = {}
        for fam in ["TOTAL", "SPREAD"]:
            tr = train[train["family"] == fam]
            mdl = OffsetLogit(C=0.05).fit(tr[feats].to_numpy(float), tr["y"].to_numpy(float),
                                          logit_safe(tr["p_mkt"].to_numpy(float)))
            models[fam] = {"feats": feats, "model": mdl}
        final[name] = models
    return final, {"train_rows": int(len(train))}


def predict_f3(f3, final_models):
    preds = {}
    for name, models in final_models.items():
        p = np.full(len(f3), 0.5)
        for fam in ["TOTAL", "SPREAD"]:
            mask = (f3["family"] == fam).to_numpy()
            if not mask.any():
                continue
            mdl = models[fam]["model"]
            feats = models[fam]["feats"]
            p[mask] = mdl.predict(f3.loc[mask, feats].to_numpy(float),
                                  logit_safe(f3.loc[mask, "p_mkt"].to_numpy(float)))
        preds[name] = np.clip(p, 1e-5, 1 - 1e-5)
    return preds


def trade_sim_f3(y, p_yes, ya, na, gid, date, edge_min=EDGE_MIN, seed=SEED):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p_yes, float), 1e-5, 1 - 1e-5)
    ya = np.asarray(ya, float)
    na = np.asarray(na, float)
    fee_y = fee_ceil(ya)
    fee_n = fee_ceil(na)
    p_yes_c = np.clip(p, 1e-5, 1 - 1e-5)
    p_no_c = np.clip(1.0 - p, 1e-5, 1 - 1e-5)
    ey = p_yes_c - ya - fee_y
    en = p_no_c - na - fee_n
    choose_yes = ey >= en
    edge = np.where(choose_yes, ey, en)
    mask = np.isfinite(edge) & (edge > edge_min)
    out = {"n_trades": int(mask.sum()),
           "n_dates": int(len(pd.unique(np.asarray(date)[mask]))) if mask.any() else 0,
           "n_gid": int(len(pd.unique(np.asarray(gid)[mask]))) if mask.any() else 0,
           "yes_share": float(choose_yes[mask].mean()) if mask.any() else None,
           "avg_edge": float(edge[mask].mean()) if mask.any() else None,
           "avg_price": float(np.where(choose_yes, ya, na)[mask].mean()) if mask.any() else None,
           "win_rate": float(np.where(choose_yes, y, 1.0 - y)[mask].mean()) if mask.any() else None,
           "roi": None, "p_value": None, "ci_roi_gid": [None, None], "ci_roi_date": [None, None]}
    if not mask.any():
        return out
    price = np.where(choose_yes, ya, na)[mask]
    fee = np.where(choose_yes, fee_y, fee_n)[mask]
    cost = price + fee
    won = np.where(choose_yes, y, 1.0 - y)[mask]
    profit = won - price - fee
    br = boot_roi(profit, cost, np.asarray(gid)[mask], np.asarray(date)[mask], B=B_BOOT, seed=seed)
    out.update({"roi": br.get("roi"), "p_value": br.get("p_value"),
                "p_roi_gid": br.get("p_roi_gid"), "p_roi_date": br.get("p_roi_date"),
                "ci_roi_gid": br.get("ci_roi_gid"), "ci_roi_date": br.get("ci_roi_date"),
                "mean_profit": br.get("mean_profit"), "mean_cost": br.get("mean_cost"),
                "n_trades": br.get("n_trades", out["n_trades"]),
                "n_dates": br.get("n_dates", out["n_dates"]), "n_gid": br.get("n_gid", out["n_gid"])})
    out["e_value_roi"] = float(np.mean(profit)) if len(profit) else None
    return out


def evaluate_f3(f3, preds, formal):
    log(f"evaluate F3 panel rows={len(f3)} dates={f3['sd'].nunique()}")
    out_models = {}
    gid = f3["gid"].to_numpy()
    dte = f3["sd"].astype(str).to_numpy()
    y = f3["y_yes"].to_numpy(float)
    for mi, (mname, pmod) in enumerate(preds.items()):
        out_models[mname] = {}
        for subset in ["ALL", "MAIN", "ALT"]:
            if subset == "ALL":
                mask = np.ones(len(f3), bool)
            elif subset == "MAIN":
                mask = f3["is_main"].to_numpy(bool)
            else:
                mask = ~f3["is_main"].to_numpy(bool)
            for fam in ["ALL", "TOTAL", "SPREAD"]:
                m2 = mask & (np.ones(len(f3), bool) if fam == "ALL" else (f3["family"].to_numpy() == fam))
                if m2.sum() < 20:
                    continue
                # vs Kalshi mid
                ev_k = boot_score(y[m2], pmod[m2], f3["mid_yes"].to_numpy(float)[m2],
                                  gid[m2], dte[m2], B=B_BOOT,
                                  seed=SEED + 3000 + 100 * mi + 10 * {"ALL": 0, "MAIN": 1, "ALT": 2}[subset] + {"ALL": 0, "TOTAL": 1, "SPREAD": 2}[fam])
                rec = {"family": "f3_score", "fold": "F3", "model": mname, "market": fam,
                       "subset": subset, "baseline": "KALSHI_MID", "metric": "brier"}
                rec.update(ev_k)
                formal.append(rec)
                ev_b = None
                m3 = m2 & f3["p_b1"].notna().to_numpy()
                if m3.sum() >= 20:
                    ev_b = boot_score(y[m3], pmod[m3], f3["p_b1"].to_numpy(float)[m3],
                                      gid[m3], dte[m3], B=B_BOOT,
                                      seed=SEED + 4000 + 100 * mi + 10 * {"ALL": 0, "MAIN": 1, "ALT": 2}[subset] + {"ALL": 0, "TOTAL": 1, "SPREAD": 2}[fam])
                    rec2 = {"family": "f3_score", "fold": "F3", "model": mname, "market": fam,
                            "subset": subset, "baseline": "B1_market_close", "metric": "brier"}
                    rec2.update(ev_b)
                    formal.append(rec2)
                out_models[mname][f"{subset}|{fam}"] = {"kalshi_mid": ev_k, "b1_close": ev_b,
                                                        "n_kalshi": int(m2.sum()), "n_b1": int(m3.sum())}
        main_k = out_models[mname].get("ALL|ALL", {}).get("kalshi_mid", {})
        log(f"F3 {mname} vs Kalshi mid ALL dBrier={main_k.get('d_brier', float('nan')):+.5f} "
            f"dLL={main_k.get('d_ll', float('nan')):+.5f} p={main_k.get('p_value', float('nan')):.3g} n={main_k.get('n')}")
    return out_models


def run_f3_roi(f3, winner_pred, formal, winner):
    log(f"F3 real-ask taker ROI for winner={winner}")
    roi = {}
    gid_all = f3["gid"].to_numpy()
    dte_all = f3["sd"].astype(str).to_numpy()
    y_all = f3["y_yes"].to_numpy(float)
    for subset in ["ALL", "MAIN", "ALT"]:
        if subset == "ALL":
            mask = np.ones(len(f3), bool)
        elif subset == "MAIN":
            mask = f3["is_main"].to_numpy(bool)
        else:
            mask = ~f3["is_main"].to_numpy(bool)
        for fam in ["ALL", "TOTAL", "SPREAD"]:
            m2 = mask & (np.ones(len(f3), bool) if fam == "ALL" else (f3["family"].to_numpy() == fam))
            if m2.sum() < 10:
                continue
            tt = trade_sim_f3(y_all[m2], winner_pred[m2], f3["ya"].to_numpy(float)[m2],
                              f3["na"].to_numpy(float)[m2], gid_all[m2], dte_all[m2],
                              edge_min=EDGE_MIN, seed=SEED + 6000 + 10 * {"ALL": 0, "MAIN": 1, "ALT": 2}[subset] + {"ALL": 0, "TOTAL": 1, "SPREAD": 2}[fam])
            rec = {"family": "f3_roi", "fold": "F3", "model": winner, "market": fam,
                   "subset": subset, "baseline": "REAL_KALSHI_ASK", "metric": "roi"}
            rec.update(tt)
            formal.append(rec)
            roi[f"{subset}|{fam}"] = tt
    log(f"ROI ALL|ALL n={roi.get('ALL|ALL', {}).get('n_trades')} "
        f"roi={roi.get('ALL|ALL', {}).get('roi')} p={roi.get('ALL|ALL', {}).get('p_value')}")
    return roi


def run_maker_sim(winner_pred_by_ticker=None):
    log("maker fill simulation on shadow_sim.parquet (diagnostic: 10 shadow dates < 15)")
    result = {"available": False, "note": "shadow_sim.parquet missing", "cells": [], "tests": []}
    if not os.path.exists(SHADOW):
        return result
    sys.path.insert(0, RUN)
    import maker_fill_simulator as mfs
    sh = mfs.standardize_shadow_cache(SHADOW)
    sh = sh[sh["sport"].astype(str).eq("NCAAB") & sh["series"].astype(str).isin(
        ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"])].copy()
    if len(sh) == 0:
        result["note"] = "no NCAAB total/spread rows in shadow_sim"
        return result
    if winner_pred_by_ticker is not None:
        sh["model_p"] = sh["ticker"].map(winner_pred_by_ticker).fillna(sh.get("model_p"))
    # ask_crosses_bid_pretip conditional adverse selection
    ac = sh[sh["ask_crosses_bid_pretip"] == 1] if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0]
    cells = []
    tests = []
    for si, (series, side) in enumerate([("KXNCAAMBTOTAL", "yes"), ("KXNCAAMBTOTAL", "no"),
                                         ("KXNCAAMBSPREAD", "yes"), ("KXNCAAMBSPREAD", "no"),
                                         ("ALL", "yes"), ("ALL", "no")]):
        if series == "ALL":
            sub = sh[sh["side"].astype(str).str.lower() == side].copy()
        else:
            sub = sh[(sh["series"] == series) & (sh["side"].astype(str).str.lower() == side)].copy()
        if len(sub) < 10:
            continue
        for variant, limcol, filcol in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
            st = mfs.cell_stats(sub, limcol, filcol, B=B_BOOT, seed=SEED + 7000 + 100 * si)
            if st is None:
                continue
            pt = st["point"]
            cg = st.get("ci_gid", {})
            cd = st.get("ci_date", {})
            rec = {
                "cell": f"{series}_{side}_{variant}", "series": series, "side": side, "variant": variant,
                "n": pt.get("n"), "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                "adverse_vs_all": pt.get("adverse_vs_all"),
                "adverse_vs_unfilled": pt.get("adverse_vs_unfilled"),
                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                "ci_roi_gid": cg.get("roi_fill_ceil"), "ci_roi_date": cd.get("roi_fill_ceil"),
                "ci_as_gid": cg.get("adverse_vs_all"), "ci_as_date": cd.get("adverse_vs_all"),
                "p_roi_pos_gid": cg.get("p_roi_fill_pos"), "p_roi_pos_date": cd.get("p_roi_fill_pos"),
                "pass_dates_15": bool((pt.get("n_dates") or 0) >= 15),
            }
            cells.append(rec)
            trec = {"family": "maker_roi", "subset": "shadow_all", "model": rec["cell"]}
            trec.update(rec)
            trec["p_value"] = float(max(1.0 - (rec["p_roi_pos_gid"] or 0), 1.0 - (rec["p_roi_pos_date"] or 0))) if rec["p_roi_pos_gid"] is not None and rec["p_roi_pos_date"] is not None else None
            tests.append(trec)
    result.update({
        "available": True, "n_rows": int(len(sh)),
        "n_games": int(sh["gid"].nunique()), "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "ask_crosses_bid_hit_rate": float(ac["hit"].mean()) if len(ac) else None,
        "ask_crosses_bid_mean_ask": float(ac["ask"].mean()) if len(ac) else None,
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "cells": cells, "tests": tests,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} dates (<15 required); maker gate cannot qualify",
    })
    log("maker cells: " + "; ".join([f"{c['cell']} n={c['n']} fill={c['fill_rate']:.2f} "
                                     f"AS={c['adverse_vs_all']:+.3f} roi={c['roi_fill_ceil']:+.3f}"
                                     for c in cells]))
    return result


def audit_guardrails():
    out = {}
    # parlay legs audit (translated_main_fair banned)
    if os.path.exists(PARLAY_LEGS):
        pl = pd.read_parquet(PARLAY_LEGS, columns=["sport", "price_source", "season"])
        n = pl[pl["sport"] == "NCAAB"]
        vc = n["price_source"].value_counts().to_dict()
        out["parlay_legs_ncaab"] = {
            "rows": int(len(n)),
            "translated_main_fair_rows_audited_banned": int(vc.get("translated_main_fair", 0)),
            "consensus_main_rows": int(vc.get("consensus_main", 0)),
            "book_game_contract_rows": int(vc.get("book_game_contract", 0)),
            "used_translated_main_fair": 0,
        }
    else:
        out["parlay_legs_ncaab"] = {"rows": 0, "note": "missing"}
    # RFQ audit
    ncaab_combos = 0
    n_legs_hist = {}
    same_game_2_3 = 0
    if os.path.exists(REAL_COMBOS):
        with open(REAL_COMBOS) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                legs = o.get("legs") or []
                flat = []
                for l in legs:
                    if isinstance(l, dict):
                        flat.append(l)
                    elif isinstance(l, str):
                        flat.append({"ticker": l})
                    elif isinstance(l, (list, tuple)):
                        for x in l:
                            if isinstance(x, dict):
                                flat.append(x)
                            elif isinstance(x, str):
                                flat.append({"ticker": x})
                has_ncaab = any(str(l.get("sport", "")).lower() in ("ncaab", "cbb") or
                                "NCAAMB" in str(l.get("ticker", "")) for l in flat)
                if not has_ncaab:
                    continue
                ncaab_combos += 1
                nl = int(o.get("n_legs") or len(flat) or 0)
                n_legs_hist[str(nl)] = n_legs_hist.get(str(nl), 0) + 1
                if nl in (2, 3):
                    games = {str(l.get("game", "")) for l in flat if str(l.get("sport", "")).lower() in ("ncaab", "cbb") or "NCAAMB" in str(l.get("ticker", ""))}
                    if len(games) <= 1:
                        same_game_2_3 += 1
    out["rfq_audit"] = {
        "real_kalshi_combos_ncaab_entries": int(ncaab_combos),
        "n_legs_histogram": n_legs_hist,
        "same_game_2_3_leg_ncaab_spread_total_quotes": int(same_game_2_3),
        "nth_root_smearing_used": False,
        "note": "no 2/3-leg same-game NCAAB spread/total RFQ quotes; no combos used in ROI claims",
    }
    # shadow dates
    try:
        sh = pd.read_parquet(SHADOW, columns=["sport", "slate_date"])
        out["shadow_coverage"] = {
            "ncaab_dates": int(sh[sh["sport"] == "NCAAB"]["slate_date"].astype(str).nunique()),
            "total_rows": int(len(sh)),
        }
    except Exception:
        out["shadow_coverage"] = {}
    return out


def run_frozen_verification(f3, winner_pred, winner):
    log(f"frozen_evaluator + blind_recompute on primary F3 predictions ({winner})")
    os.makedirs(WORK, exist_ok=True)
    preds_path = os.path.join(WORK, "f3_preds_tmp.csv")
    eval_path = os.path.join(WORK, "f3_eval_tmp.json")
    claimed_path = os.path.join(WORK, "f3_claimed_tmp.json")
    out = pd.DataFrame({
        "ticker": f3["ticker"].astype(str).to_numpy(),
        "gid": f3["gid"].astype(str).to_numpy(),
        "date": f3["sd"].astype(str).to_numpy(),
        "outcome": f3["y_yes"].astype(float).to_numpy(),
        "p_market": np.clip(f3["mid_yes"].to_numpy(float), 1e-5, 1 - 1e-5),
        "p_model": np.clip(winner_pred.astype(float), 1e-5, 1 - 1e-5),
    })
    out.to_csv(preds_path, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, os.path.join(RUN, "frozen_evaluator.py"), "eval", "--preds", preds_path,
               "--study-id", "FBQ-694", "--variant-id", f"F3_NCAAB_SPREAD_TOTAL_{winner}_ALL_YES",
               "--family", "fbq694_ncaab_home_whistle", "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", eval_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["ran"] = (r.returncode == 0)
        frozen["returncode"] = r.returncode
        frozen["stderr_tail"] = r.stderr[-500:]
        if os.path.exists(eval_path):
            with open(eval_path) as fh:
                ej = json.load(fh)
            met = ej.get("metrics", ej) if isinstance(ej, dict) else {}
            frozen["metrics"] = met
            claimed = {"n": met.get("n"), "brier": met.get("brier"), "log_loss": met.get("log_loss"),
                       "roi_post_fee": met.get("roi_post_fee")}
            with open(claimed_path, "w") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, os.path.join(RUN, "blind_recompute.py"), "--preds", preds_path,
                    "--claimed", claimed_path, "--tol", "0.01", "--min-n", "40", "--liquidity", "taker",
                    "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            blind["ran"] = True
            blind["returncode"] = r2.returncode
            blind["stdout_tail"] = r2.stdout[-3000:]
            blind["stderr_tail"] = r2.stderr[-500:]
            try:
                blind["parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
        else:
            frozen["stdout_tail"] = r.stdout[-1000:]
    finally:
        for p in [preds_path, eval_path, claimed_path]:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
    log(f"frozen ran={frozen['ran']} blind ran={blind['ran']} rc={blind.get('returncode')}")
    return {"frozen": frozen, "blind": blind,
            "tmp_files_deleted": not any(os.path.exists(os.path.join(WORK, f)) for f in
                                         ["f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claimed_tmp.json"])}


# ---------------------------------------------------------------------------
# Gates, report, JSON, master append
# ---------------------------------------------------------------------------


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
        return None if not math.isfinite(v) else v
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    return o


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        return "-" if not math.isfinite(v) else f"{v:.{nd}f}"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def apply_multiplicity(formal):
    ps = [np.nan if t.get("p_value") is None else float(t["p_value"]) for t in formal]
    qbh = bh_adjust(ps)
    qhom = holm_adjust(ps)
    for t, qb, qh in zip(formal, qbh, qhom):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
        if t["family"] == "f3_roi" or t["family"] == "maker_roi":
            ci_g = t.get("ci_roi_gid") or [None, None]
            ci_d = t.get("ci_roi_date") or [None, None]
            pos = (ci_g[0] is not None and ci_d[0] is not None and ci_g[0] > 0 and ci_d[0] > 0)
            t["pass_ci_both_pos"] = bool(pos)
            t["pass_bh"] = bool(pos and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
            t["pass_holm"] = bool(pos and t.get("q_holm") is not None and t["q_holm"] <= 0.05)
        else:
            # improvement means delta brier/ll < 0 (model - base)
            cib = t.get("ci_brier_gid") or [None, None]
            cibd = t.get("ci_brier_date") or [None, None]
            cil = t.get("ci_ll_gid") or [None, None]
            cild = t.get("ci_ll_date") or [None, None]
            neg_b = (cib[1] is not None and cibd[1] is not None and cib[1] < 0 and cibd[1] < 0)
            neg_l = (cil[1] is not None and cild[1] is not None and cil[1] < 0 and cild[1] < 0)
            t["pass_ci_both_neg"] = bool(neg_b and neg_l)
            t["pass_bh"] = bool(t["pass_ci_both_neg"] and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
            t["pass_holm"] = bool(t["pass_ci_both_neg"] and t.get("q_holm") is not None and t["q_holm"] <= 0.05)


def compute_gates(result):
    # available baseline gates
    f3_models = result["f3_eval"]
    winner = result["winner"]
    # probability pass: F3 winner beats BOTH Kalshi mid and B1 close in MAJOR cells?
    # pass_f3_models: for each market (TOTAL/SPREAD) and metric brier/logloss, require pass_bh for Kalshi mid and B1 close.
    prob_f3_pass = True
    detail = {}
    for fam in ["TOTAL", "SPREAD"]:
        key = f"ALL|{fam}"
        wa = f3_models.get(winner, {}).get(key, {})
        k = wa.get("kalshi_mid") or {}
        b = wa.get("b1_close") or {}
        for metric in ["brier", "ll"]:
            ok_k = (k.get(f"ci_{metric}_gid") or [None, None])[1] is not None and (k.get(f"ci_{metric}_gid")[1] < 0) and (k.get(f"ci_{metric}_date")[1] < 0)
            ok_b = b and (b.get(f"ci_{metric}_gid") or [None, None])[1] is not None and (b.get(f"ci_{metric}_gid")[1] < 0) and (b.get(f"ci_{metric}_date")[1] < 0)
            detail[f"F3_{fam}_{metric}_vs_kalshi_mid"] = bool(ok_k)
            detail[f"F3_{fam}_{metric}_vs_b1_close"] = bool(ok_b)
            if not (ok_k and ok_b):
                prob_f3_pass = False
    # historical available baseline: beat B1 on F1 & F2 both markets both metrics
    prob_hist_b1_pass = True
    for fn in ["F1", "F2"]:
        fm = result["hist_eval"].get(fn, {}).get("models", {}).get(winner, {})
        for fam in ["TOTAL", "SPREAD"]:
            e = fm.get(fam) or {}
            for metric in ["brier", "ll"]:
                ci_g = e.get(f"ci_{metric}_gid") or [None, None]
                ci_d = e.get(f"ci_{metric}_date") or [None, None]
                ok = ci_g[1] is not None and ci_d[1] is not None and ci_g[1] < 0 and ci_d[1] < 0
                detail[f"HIST_{fn}_{fam}_{metric}_vs_b1_close"] = bool(ok)
                if not ok:
                    prob_hist_b1_pass = False
    # strict dual baseline historical requires Kalshi mid -> unavailable
    strict_dual_hist = False
    # F3 strict dual available
    strict_dual_f3 = bool(prob_f3_pass)
    # ROI pass F3: any ROI cell with pass_bh and dates>=15 and ci>0
    roi_pass = False
    best_roi = None
    for t in result["formal"]:
        if t["family"] == "f3_roi" and t.get("n_dates", 0) >= 15:
            if t.get("roi") is not None and (best_roi is None or t["roi"] > best_roi["roi"]):
                best_roi = t
            if t.get("pass_bh") and t.get("pass_ci_both_pos"):
                roi_pass = True
    # maker pass: require 15 dates and positive BH pass; shadow has 10 dates -> False
    maker_pass = False
    for t in result.get("maker", {}).get("tests", []):
        if t.get("n_dates", 0) >= 15 and t.get("pass_bh") and t.get("pass_ci_both_pos"):
            maker_pass = True
    # EDGE requires strict dual baseline F1/F2 + F3 + ROI
    edge = bool(prob_hist_b1_pass and strict_dual_hist and prob_f3_pass and roi_pass)
    # DEPLOYABLE FIX requires strict dual baseline OOS F1/F2 & F3 Brier/LL or cuts AS with BH
    deployable = bool(prob_hist_b1_pass and strict_dual_hist and (prob_f3_pass or maker_pass))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    reason = (f"strict F1/F2 dual-baseline (B1_market_close + Kalshi mid) unavailable: "
              f"historical NCAAB Kalshi mid absent locally; available-baseline gates "
              f"hist_B1_all_pass={prob_hist_b1_pass}, F3_dual_prob_pass={prob_f3_pass}, "
              f"F3_taker_ROI_pass={roi_pass}, maker_pass={maker_pass} "
              f"(shadow_sim has {result.get('maker', {}).get('n_dates')} dates < 15)")
    return {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "strict_dual_hist_available": strict_dual_hist,
        "strict_dual_f3_available": strict_dual_f3,
        "prob_hist_b1_pass": bool(prob_hist_b1_pass),
        "prob_hist_strict_dual_pass": bool(prob_hist_b1_pass and strict_dual_hist),
        "prob_f3_dual_pass": bool(prob_f3_pass),
        "roi_pass_f3": bool(roi_pass),
        "maker_pass": bool(maker_pass),
        "detail": detail,
        "best_roi_cell": {k: best_roi.get(k) for k in ["market", "subset", "roi", "n_trades", "n_dates", "ci_roi_gid", "ci_roi_date", "p_value", "q_bh"]} if best_roi else None,
        "reason": reason,
    }


def build_report(res):
    L = []
    L.append(f"# FBQ-694: NCAAB Custom Stat (t2735u) - Conference-Specific Home-Court Whistle / Free-Throw Differential -> KXNCAAMBSPREAD & KXNCAAMBTOTAL Alt-Rungs")
    L.append("")
    L.append(f"Generated: {res['generated_at']} | Verdict: **{res['verdict']}** | EDGE={res['gates']['EDGE']} | DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']}")
    L.append("")
    L.append("## 1. Summary and gates")
    L.append("")
    L.append(f"- Winner (selected on F1/F2 OOS dBrier vs B1_market_close): `{res['winner']}`; scores: `{json.dumps(res['winner_scores'], sort_keys=True)}`")
    L.append(f"- Strict historical dual-baseline (B1_market_close + Kalshi mid) available: `{res['gates']['strict_dual_hist_available']}` (historical NCAAB Kalshi mid absent locally).")
    L.append(f"- Available gate results: hist_B1_all_pass=`{res['gates']['prob_hist_b1_pass']}`, F3_dual_prob_pass=`{res['gates']['prob_f3_dual_pass']}`, F3_taker_ROI_pass=`{res['gates']['roi_pass_f3']}`, maker_pass=`{res['gates']['maker_pass']}`.")
    L.append(f"- Reason: {res['gates']['reason']}")
    L.append("")
    L.append("## 2. Data, coverage and guardrails")
    L.append("")
    L.append(f"- Global quote_time_log coverage: `{json.dumps(res['global_coverage'], sort_keys=True)}`")
    L.append(f"- F3 NCAAB panel audit: `{json.dumps(res['f3_audit'], sort_keys=True, default=str)}`")
    L.append(f"- Historical closing audit (real-vig multi-book consensus B1_market_close): `{json.dumps(res['closing_audit'], sort_keys=True)}`")
    L.append(f"- Historical market frame audit: `{json.dumps(res['hist_audit'], sort_keys=True)}`")
    L.append(f"- Guardrail audit (translated_main_fair banned, RFQ): `{json.dumps(res['guardrails'], sort_keys=True)}`")
    L.append(f"- ET slate_date joins used everywhere; Nov 28-29 excluded; translated_main_fair used=0; spread<=0.05; exact ceil taker fee; DNP excluded where applicable.")
    L.append("")
    L.append("## 3. Causal features and exact discrete FFT PMFs")
    L.append("")
    L.append(f"- Feature build audit: `{json.dumps(res['feature_audit'], sort_keys=True)}`")
    L.append(f"- Core features: `{res['config']['core_feats']}`")
    L.append(f"- Creative t2735u candidate features: `{res['config']['creative_feats']}`")
    L.append(f"- FFT total PMF max norm error / direct-vs-FFT max abs: hist={res['hist_audit'].get('fft_diag')} f3={res['f3_audit'].get('fft_diag')}")
    L.append(f"- e-values on primary F3 panel (winner vs Kalshi mid): `{json.dumps(res['evalue'], sort_keys=True)}`")
    L.append("")
    L.append("## 4. Historical OOS probability evaluation (F1/F2; baseline B1_market_close = real-vig consensus close)")
    L.append("")
    L.append("_dBrier and dLL are model minus baseline; negative values mean the model beats the baseline._")
    L.append("")
    L.append("| Fold | Model | Market | dBrier | CI_gid | p | dLL | CI_gid | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fn in ["F1", "F2"]:
        fm = res["hist_eval"].get(fn, {})
        for mname in ["M_FFT", "M_CORE", "M_CREATIVE", "M_FULL"]:
            for fam in ["ALL", "TOTAL", "SPREAD"]:
                e = fm.get("models", {}).get(mname, {}).get(fam)
                if not e:
                    continue
                L.append(f"| {fn} | {mname} | {fam} | {fmt(e.get('d_brier'),5)} | {fmt_ci(e.get('ci_brier_gid'),5)} | {fmt(e.get('p_value'),4)} | {fmt(e.get('d_ll'),5)} | {fmt_ci(e.get('ci_ll_gid'),5)} | - |")
    L.append("")
    L.append(f"- Fold audit: {json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ('test_df', 'creative')} for k, v in res['hist_eval'].items()}, sort_keys=True, default=str)}")
    L.append("")
    L.append("## 5. F3 Dec-2026 real Kalshi evaluation (17 ET dates, Kalshi mid AND B1 close baselines)")
    L.append("")
    L.append("_dBrier and dLL are model minus baseline; negative values mean the model beats the baseline._")
    L.append("")
    L.append("| Model | Subset | Market | Baseline | n | dBrier | CI_gid | p | dLL | CI_gid |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for mname in ["M_FFT", "M_CORE", "M_CREATIVE", "M_FULL"]:
        md = res["f3_eval"].get(mname, {})
        for key in ["ALL|ALL", "ALL|TOTAL", "ALL|SPREAD", "MAIN|ALL", "ALT|ALL"]:
            if key not in md:
                continue
            subset, fam = key.split("|")
            for bname, bkey in [("Kalshi mid", "kalshi_mid"), ("B1 close", "b1_close")]:
                e = md[key].get(bkey)
                if not e:
                    continue
                L.append(f"| {mname} | {subset} | {fam} | {bname} | {e.get('n')} | {fmt(e.get('d_brier'),5)} | {fmt_ci(e.get('ci_brier_gid'),5)} | {fmt(e.get('p_value'),4)} | {fmt(e.get('d_ll'),5)} | {fmt_ci(e.get('ci_ll_gid'),5)} |")
    L.append("")
    L.append("## 6. F3 real-ask taker ROI (exact ceil fees, spread<=0.05, 15+ ET dates)")
    L.append("")
    L.append("| Winner | Subset | Market | n | dates | ROI | CI_gid | p | q_BH |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for key, rr in res["roi"].items():
        subset, fam = key.split("|")
        L.append(f"| {res['winner']} | {subset} | {fam} | {rr.get('n_trades')} | {rr.get('n_dates')} | {fmt(rr.get('roi'),4)} | {fmt_ci(rr.get('ci_roi_gid'),4)} | {fmt(rr.get('p_value'),4)} | {fmt(rr.get('q_bh'),4)} |")
    L.append("")
    L.append("## 7. Maker fill-conditional simulation (shadow_sim.parquet, diagnostic only: 10 dates < 15)")
    L.append("")
    L.append(f"- Shadow coverage: `{json.dumps({k: res['maker'].get(k) for k in ['available','n_rows','n_games','n_dates','ask_crosses_bid_rows','E_y_given_ask_crosses_bid_pretip','note']}, sort_keys=True)}`")
    L.append("")
    L.append("| Cell | n | fill_rate | AdverseSel | ROI_fill | CI_gid | n_dates |")
    L.append("|---|---|---|---|---|---|---|")
    for c in res["maker"].get("cells", []):
        L.append(f"| {c['cell']} | {c['n']} | {fmt(c['fill_rate'],3)} | {fmt(c['adverse_vs_all'],4)} | {fmt(c['roi_fill_ceil'],4)} | {fmt_ci(c.get('ci_roi_gid'),4)} | {c.get('n_dates')} |")
    L.append("")
    L.append("## 8. Frozen evaluator / blind recompute and multiplicity")
    L.append("")
    L.append(f"- Frozen: `{json.dumps(res['frozen']['frozen'], sort_keys=True, default=str)[:1500]}`")
    L.append(f"- Blind: `{json.dumps(res['frozen']['blind'], sort_keys=True, default=str)[:1200]}`")
    L.append(f"- Temp prediction dumps deleted: `{res['frozen']['tmp_files_deleted']}`")
    L.append(f"- Formal tests: {res['formal_summary']['n']}; BH q<=0.05 pass={res['formal_summary']['pass_bh']}; Holm pass={res['formal_summary']['pass_holm']}; by family={res['formal_summary']['by_family']}")
    L.append("")
    L.append("## 9. Artifacts and compliance")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append("- Read-only inputs, zero live wiring, no bets, no trading APIs, no credential reads, no SQLite writes, no git push/commit.")
    return "\n".join(L) + "\n"


def append_master(res):
    marker = "<!-- FBQ-694 verified summary -->"
    if os.path.exists(MASTER):
        txt = open(MASTER, "r", encoding="utf-8", errors="ignore").read()
        if marker in txt:
            return {"appended": False, "reason": "marker already present"}
    g = res["gates"]
    w = res["winner"]
    f3a = res["f3_audit"]
    h = res["hist_eval"]
    f1 = h.get("F1", {}).get("models", {}).get(w, {}).get("ALL", {})
    f2 = h.get("F2", {}).get("models", {}).get(w, {}).get("ALL", {})
    f3e = res["f3_eval"].get(w, {}).get("ALL|ALL", {})
    f3k = f3e.get("kalshi_mid", {})
    f3b = f3e.get("b1_close", {}) or {}
    roi_all = res["roi"].get("ALL|ALL", {})
    maker = res["maker"]
    lines = [
        f"## FBQ-694 verified summary ({datetime.now().strftime('%Y-%m-%d')})",
        f"1. **Verdict/gates:** **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); winner=`{w}`; strict F1/F2 dual-baseline unavailable (no historical NCAAB Kalshi mid locally); available gates hist_B1_pass={g['prob_hist_b1_pass']}, F3_dual_prob_pass={g['prob_f3_dual_pass']}, F3_taker_ROI_pass={g['roi_pass_f3']}, maker_pass={g['maker_pass']}; formal tests={res['formal_summary']['n']}, BH q<=0.05={res['formal_summary']['pass_bh']}.",
        f"2. **Data/guardrails:** F3 quote_time_log NCAAB panel rows={f3a.get('final_rows')} (TOTAL={f3a.get('total_rows')}, SPREAD={f3a.get('spread_rows')}, main={f3a.get('main_rows')}, alt={f3a.get('alt_rows')}) over {f3a.get('final_dates')} ET dates / {f3a.get('final_gids')} gids; global quote_files={res['global_coverage'].get('quote_files')}, rows={res['global_coverage'].get('rows')}; B1 close rows={f3a.get('b1_close_rows')}; translated_main_fair used=0; Nov 28-29 excluded; spread<=0.05, exact ceil fees, ET slate_date joins.",
        f"3. **F1/F2 vs B1_market_close:** {w} ALL dBrier={fmt(f1.get('d_brier'),5)}/{fmt(f2.get('d_brier'),5)} (model-base; negative better; p={fmt(f1.get('p_value'),3)}/{fmt(f2.get('p_value'),3)}), dLL={fmt(f1.get('d_ll'),5)}/{fmt(f2.get('d_ll'),5)}; {len(res['config']['creative_feats'])} creative t2735u causal features WF-tested; FFT PMF direct-vs-FFT max abs={res['f3_audit'].get('fft_diag',{}).get('direct_vs_fft_max_abs')}.",
        f"4. **F3 Dec-2026 real asks:** vs Kalshi mid ALL dBrier={fmt(f3k.get('d_brier'),5)} (n={f3k.get('n')}, p={fmt(f3k.get('p_value'),3)}), vs B1 close dBrier={fmt(f3b.get('d_brier'),5)} (n={f3b.get('n')}, p={fmt(f3b.get('p_value'),3)}); taker ROI ALL={fmt(roi_all.get('roi'),4)} CI_gid={fmt_ci(roi_all.get('ci_roi_gid'),4)} (n={roi_all.get('n_trades')}, dates={roi_all.get('n_dates')}); maker shadow_sim rows={maker.get('n_rows')} dates={maker.get('n_dates')} (<15 diagnostic) E[y|ask_crosses_bid_pretip]={fmt(maker.get('E_y_given_ask_crosses_bid_pretip'),4)}.",
        f"5. **Verification/artifacts:** frozen_evaluator ran={res['frozen']['frozen'].get('ran')} blind_recompute ran={res['frozen']['blind'].get('ran')} tmp_deleted={res['frozen']['tmp_files_deleted']}; e-values Brier={fmt(res['evalue'].get('e_value_brier'),4)}; script=`research/freebuff_runs/{STEM}.py`, report=`research/freebuff_runs/{STEM}.md`, metrics=`research/freebuff_runs/{STEM}.json`; read-only inputs, zero live wiring/bets/API/secrets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + marker + "\n" + "\n".join(lines) + "\n")
    return {"appended": True, "marker": marker}


def main():
    log(f"Starting {STUDY}")
    if os.path.exists(WORK):
        for f in os.listdir(WORK):
            try:
                os.remove(os.path.join(WORK, f))
            except Exception:
                pass
    os.makedirs(WORK, exist_ok=True)
    # no-overwrite guard
    for p in [OUT_MD, OUT_JSON]:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", p], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: {p} is git-tracked; aborting.")
    gc = global_quote_coverage()
    log(f"global coverage: files={gc.get('quote_files')} rows={gc.get('rows')} et_dates={gc.get('et_dates')}")
    gf, feat_aud = build_causal_features()
    cg, close_aud = build_consensus_close()
    # set close spread columns on gf for feature close flag (not used causally)
    hist, hist_aud = build_historical_long(gf, cg)
    log(f"historical rows={len(hist)} total={hist_aud['total_rows']} spread={hist_aud['spread_rows']}")
    formal = []
    creative_rows = []
    folds = run_historical_folds(hist, formal, creative_rows)
    # winner selection among the whistle-feature models (M_FFT is a diagnostic arm)
    scores = {}
    for mname in ["M_FFT", "M_CORE", "M_CREATIVE", "M_FULL"]:
        vals = []
        for fn in ["F1", "F2"]:
            fm = folds[fn]["models"].get(mname, {})
            for fam in ["ALL", "TOTAL", "SPREAD"]:
                e = fm.get(fam)
                if e and e.get("d_brier") is not None:
                    vals.append(float(e["d_brier"]))
        scores[mname] = float(np.mean(vals)) if vals else 9.0
    whisper_models = [m for m in ["M_CORE", "M_CREATIVE", "M_FULL"]]
    winner = min(whisper_models, key=lambda m: scores.get(m, 9.0))
    log(f"Winner (whistle-feature candidate) by F1/F2 mean dBrier: {winner} scores={scores}")
    final_models, final_aud = fit_final_models(hist)
    # F3
    f3, f3_aud, aux = build_f3_panel(gf, cg)
    log(f"F3 panel rows={len(f3)} dates={f3['sd'].nunique()} gids={f3['gid'].nunique()} b1_rows={int(f3['f_has_b1'].sum())}")
    preds = predict_f3(f3, final_models)
    f3_eval = evaluate_f3(f3, preds, formal)
    winner_pred = preds[winner]
    roi = run_f3_roi(f3, winner_pred, formal, winner)
    # maker sim with winner model p mapped by ticker
    p_by_ticker = pd.Series(winner_pred, index=f3["ticker"].astype(str)).groupby(level=0).mean().to_dict()
    maker = run_maker_sim(p_by_ticker)
    guard = audit_guardrails()
    # e-values on primary F3 panel vs Kalshi mid
    evalue = {}
    if len(f3) > 0:
        y = f3["y_yes"].to_numpy(float)
        pm = np.clip(winner_pred, 1e-5, 1 - 1e-5)
        pb = np.clip(f3["mid_yes"].to_numpy(float), 1e-5, 1 - 1e-5)
        evalue["e_value_brier"] = e_value_brier(y, pm, pb)
        evalue["mean_brier_improvement"] = float(np.mean((pb - y) ** 2 - (pm - y) ** 2))
        evalue["mean_hit_minus_mid"] = float(np.mean(y - pb))
        evalue["n_rows"] = int(len(f3))
    # multiplicity
    apply_multiplicity(formal)
    # attach q values back to f3_eval/roi displays? report uses formal later
    res = {
        "study": "FBQ-694", "generated_at": datetime.now().isoformat(timespec="seconds"),
        "config": {
            "seed": SEED, "B_boot": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "edge_min": EDGE_MIN, "nov_excl": sorted(NOV_EXCL),
            "folds": FOLDS, "model_specs": {k: v for k, v in MODEL_SPECS.items()},
            "core_feats": CORE_MODEL_FEATS, "creative_feats": CREATIVE_UNI,
            "hist_baseline": "B1_market_close (real-vig multi-book closing consensus, closing_all_books)",
            "f3_baselines": ["KALSHI_MID", "B1_market_close"],
            "fft": {"grid_scores": FFT_G, "nfft": FFT_N, "sd_team": SD_TEAM,
                    "pmf": "exact discrete FFT convolution of home/away score PMFs (total + margin)"},
        },
        "global_coverage": gc,
        "feature_audit": feat_aud,
        "closing_audit": close_aud,
        "hist_audit": hist_aud,
        "f3_audit": f3_aud,
        "guardrails": guard,
        "hist_eval": {fn: {k: (v if k != "test_df" else None) for k, v in folds[fn].items()} for fn in folds},
        "creative_scan": creative_rows,
        "winner": winner, "winner_scores": scores,
        "final_model_audit": final_aud,
        "f3_eval": f3_eval,
        "roi": roi,
        "maker": maker,
        "evalue": evalue,
    }
    # compute gates before frozen? frozen needs primary panel
    frozen = run_frozen_verification(f3, winner_pred, winner)
    res["frozen"] = frozen
    res["formal"] = formal
    res["formal_summary"] = {
        "n": len(formal),
        "pass_bh": int(sum(1 for t in formal if t.get("pass_bh"))),
        "pass_holm": int(sum(1 for t in formal if t.get("pass_holm"))),
        "by_family": {fam: sum(1 for t in formal if t["family"] == fam) for fam in sorted({t["family"] for t in formal})},
    }
    res["gates"] = compute_gates(res)
    res["verdict"] = res["gates"]["verdict"]
    # attach q_bh to roi/f3 display copies in formal only; also update roi dict q
    for t in formal:
        if t["family"] == "f3_roi":
            key = f"{t.get('subset')}|{t.get('market')}"
            if key in res["roi"]:
                res["roi"][key]["q_bh"] = t.get("q_bh")
                res["roi"][key]["pass_bh"] = t.get("pass_bh")
        if t["family"] == "f3_score" and t.get("model") == winner:
            key = f"{t.get('subset')}|{t.get('market')}"
            bkey = "kalshi_mid" if t.get("baseline") == "KALSHI_MID" else "b1_close"
            if key in res["f3_eval"].get(winner, {}) and res["f3_eval"][winner][key].get(bkey) is not None:
                res["f3_eval"][winner][key][bkey]["q_bh"] = t.get("q_bh")
                res["f3_eval"][winner][key][bkey]["pass_bh"] = t.get("pass_bh")
    # write artifacts
    san = sanitize(res)
    with open(OUT_JSON, "w") as fh:
        json.dump(san, fh, indent=2, allow_nan=False)
    md = build_report(san)
    with open(OUT_MD, "w") as fh:
        fh.write(md)
    mast = append_master(san)
    res["master_append"] = mast
    # rewrite json with master append info
    san = sanitize(res)
    with open(OUT_JSON, "w") as fh:
        json.dump(san, fh, indent=2, allow_nan=False)
    log(f"Wrote {OUT_JSON} {OUT_MD}")
    summary = {
        "verdict": res["verdict"], "EDGE": res["gates"]["EDGE"], "DEPLOYABLE_FIX": res["gates"]["DEPLOYABLE_FIX"],
        "winner": winner, "winner_scores": scores,
        "gates": res["gates"],
        "f3_audit": {k: f3_aud.get(k) for k in ["final_rows", "final_dates", "final_gids", "b1_close_rows", "total_rows", "spread_rows", "main_rows", "alt_rows"]},
        "f3_all_kalshi": res["f3_eval"].get(winner, {}).get("ALL|ALL", {}).get("kalshi_mid"),
        "roi_all": res["roi"].get("ALL|ALL"),
        "maker_dates": maker.get("n_dates"),
        "frozen_ran": frozen["frozen"].get("ran"), "blind_ran": frozen["blind"].get("ran"),
        "tmp_deleted": frozen["tmp_files_deleted"],
        "formal": res["formal_summary"],
        "master_append": mast,
    }
    log("DONE " + json.dumps(sanitize(summary), sort_keys=True))


if __name__ == "__main__":
    main()
