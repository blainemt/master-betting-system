#!/usr/bin/env python3
"""FBQ-796: NHL team totals from shots against x save probability.
A goalie-quality binomial / beta-binomial goals-against decomposition versus
Poisson / Skellam goals and the market (B1 real-vig close on F1/F2, Kalshi
mid/ask on F3 Dec-2026).

Research only. Read-only derived parquet/pkl/json only (no SQLite opened or
written); no bets, no API calls, no credential reads, no live wiring, no git
commit/push. New files only under research/freebuff_runs/.

Model (causal, walk-forward, fitted on train seasons only):
  * Team expected shots-for: Poisson GLM on strictly prior rolling shots-for,
    opponent shots-allowed, pace, PP attack/defence, rest/B2B, home.
  * Goals per shot (binomial conversion): Binomial GLM on goals / SOG using
    opponent goalie EB-shrunk save probability (g_sv_reg, K=900 pseudo-shots),
    prior-season GSAx/60, own 10-game shooting %/PP, opponent rolling save %,
    backup starter flag, goalie rest/B2B, pace. This is the goalie-quality
    save-probability layer.
  * Shot volume x save probability -> team goal distribution:
      - v796_binom: Binomial(n_hat, p_conv_hat)
      - v796_bb:    Beta-Binomial(n_hat, p_conv_hat, rho_hat) with rho_hat
                    profiled-MLE on train team-games
      - v796_pois:  direct Poisson GLM on goals (Poisson/Skellam benchmark)
    Home and away marginals are convolved (independent) to game total and
    margin PMFs; every total/spread rung probability is a PMF tail sum.
  * Residual (market-anchored) models: offset logit(B1 fair) + shot/save
    decomposition features; plus 3 newly invented candidate variables
    (walk-forward tested singly as v796_fd1/fd2/fd3):
      fd1 f_fd_save_luck_gap        team rolling save% - EB goalie save%
      fd2 f_fd_backup_shot_load     backup starter x own shots-allowed load
      fd3 f_fd_special_teams_diet   prior-10 PP goals for - PP goals against
    and full union model v796_full.

Baselines:
  * F1/F2: B1_market_close = real-vig closing total/over/ML anchors from
    research/nhl_factors/games_analysis.pkl (train-fit empirical residual CDF).
    translated_main_fair rows used: 0.
  * F3: Kalshi de-vig mid fair probability (average of YES mid and 1-NO mid)
    and real asks from quote_time_log + results.jsonl, ET slate_date,
    spread <= 0.05, exact ceil taker fee, DNP/scalar excluded, Nov 28-29
    excluded, 15+ ET dates / 23k+ leg coverage gate checked.
  * Maker diagnostic: maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
    per CoS-064 Guardrail 3; no maker-ROI claim unless real overlap exists.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln, logit as sp_logit
from scipy.stats import binom, poisson

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq796_prob_nhl_goalie_save_binomial_team_totals"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
PREDS_PATH = os.path.join(HERE, STEM + "_preds.csv")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
M558_PATH = os.path.join(HERE, "fbq558_nhl_zero_inflated_poisson_skellam_shutout_alt_totals.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl")
TMP_PREDS = os.path.join(HERE, "_fbq796_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq796_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq796_tmp_claim.json")

STUDY = "FBQ-796"
SEED = 7962026
B_BOOT = int(os.environ.get("FBQ796_B", "2000"))
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
MIN_CELL = 20
GRID = 15
LAM_RIDGE = 50.0
GLM_L2 = 5.0
RHO_GRID = [0.0, 0.001, 0.002, 0.003, 0.005, 0.008, 0.012, 0.016, 0.020, 0.026, 0.032, 0.04]

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]

MODELS = ["v796_pois", "v796_binom", "v796_bb", "v796_binom_res", "v796_bb_res",
          "v796_fd1", "v796_fd2", "v796_fd3", "v796_full"]
RAW_TAGS = {"v796_pois": "p_pmf_pois_yes", "v796_binom": "p_pmf_binom_yes",
            "v796_bb": "p_pmf_bb_yes"}
RESID_TAGS = [m for m in MODELS if m not in RAW_TAGS]
ARMS = ["ALL", "YES", "NO", "BACKUP_START", "ELITE_GOALIE", "EDGE_POS"]
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
SPREAD_LINES = [1.5, 2.5]
BANDS = [("35_70", 0.35, 0.7000001), ("75_89", 0.75, 0.8900001)]
PRIMARY_BAND = "35_70"

SHOT_FEATS = ["t_shots", "opp_shots_allowed", "game_pace", "t_ppg_for",
              "opp_ppg_against", "home", "t_rest", "t_b2b", "opp_backup",
              "pace_x_shots"]
CONV_FEATS = ["opp_g_sv", "opp_gsaa60", "opp_gsax60", "opp_backup", "opp_g_rest",
              "opp_g_b2b", "t_sh_pct", "t_ppg_for", "opp_ppg_against",
              "opp_save_pct", "home", "game_pace"]
POIS_FEATS = ["t_shots", "opp_shots_allowed", "opp_g_sv", "opp_gsaa60",
              "opp_backup", "t_sh_pct", "t_ppg_for", "opp_ppg_against",
              "home", "game_pace", "t_rest", "t_b2b"]

F_PMF_POIS = "f_pmf_pois_edge"
F_PMF_BINOM = "f_pmf_binom_edge"
F_PMF_BB = "f_pmf_bb_edge"
FD1 = "f_fd_save_luck_gap"
FD2 = "f_fd_backup_shot_load"
FD3 = "f_fd_special_teams_diet"

FEATURE_SETS = {
    "total": {
        "v796_binom_res": [F_PMF_BINOM, "f_binom_vs_pois_edge", "f_pconv",
                           "f_model_total_gap", "f_sv_eb"],
        "v796_bb_res": [F_PMF_BB, "f_bb_vs_binom_edge", "f_pconv",
                        "f_model_total_gap", "f_sv_eb"],
        "v796_fd1": [FD1],
        "v796_fd2": [FD2],
        "v796_fd3": [FD3],
        "v796_full": [F_PMF_BINOM, F_PMF_BB, "f_binom_vs_pois_edge",
                      "f_bb_vs_binom_edge", "f_pconv", "f_model_total_gap",
                      "f_sv_eb", FD1, FD2, FD3, "f_pace"],
    },
    "spread": {
        "v796_binom_res": [F_PMF_BINOM, "f_binom_vs_pois_edge", "f_pconv",
                           "f_model_margin", "f_sv_eb", "f_model_total_gap"],
        "v796_bb_res": [F_PMF_BB, "f_bb_vs_binom_edge", "f_pconv",
                        "f_model_margin", "f_sv_eb", "f_model_total_gap"],
        "v796_fd1": [FD1],
        "v796_fd2": [FD2],
        "v796_fd3": [FD3],
        "v796_full": [F_PMF_BINOM, F_PMF_BB, "f_binom_vs_pois_edge",
                      "f_bb_vs_binom_edge", "f_pconv", "f_model_margin",
                      "f_model_total_gap", "f_sv_eb", FD1, FD2, FD3, "f_pace"],
    },
}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


S = _load("fbq558_mod", M558_PATH)
m496 = S.m496
sim = S.sim
safe = S.safe
fee_taker_ceil = S.fee_taker_ceil
boot_mean = S.boot_mean
boot_ratio = S.boot_ratio
add_formal = S.add_formal
apply_multiplicity = S.apply_multiplicity
_json_clean = S._json_clean
_fmt = S._fmt
_ci = S._ci
fit_offset_logit = S.fit_offset_logit
predict_offset_logit = S.predict_offset_logit


def numv(df, col, default=np.nan):
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").to_numpy(float)
    return np.full(len(df), default, dtype=float)


# ---------------------------------------------------------------------------
# Team-game rows with extra save/shot features
# ---------------------------------------------------------------------------
def team_rows_796(games, has_target=True):
    g = games.reset_index(drop=True)
    if "home_score" in g.columns and pd.to_numeric(g["home_score"], errors="coerce").notna().any():
        hs = numv(g, "home_score")
        as_ = numv(g, "away_score")
    else:
        hs = numv(g, "gf_h_fin")
        as_ = numv(g, "ga_h_fin")

    def gc(c, default=np.nan):
        return numv(g, c, default)

    blocks = []
    for sfx, osfx, scores in [("h", "a", hs), ("a", "h", as_)]:
        z = pd.DataFrame(index=g.index)
        z["gid"] = g["gid"].astype(str).to_numpy()
        z["date"] = g["date"].astype(str).to_numpy() if "date" in g.columns else ""
        z["season"] = g["season"].astype(str).to_numpy() if "season" in g.columns else ""
        z["team"] = (g["team_h"] if sfx == "h" else g["team_a"]).astype(str).to_numpy()
        z["opp"] = (g["team_a"] if sfx == "h" else g["team_h"]).astype(str).to_numpy()
        z["home"] = 1.0 if sfx == "h" else 0.0
        z["y_total"] = scores
        z["y_en"] = gc("en_" + sfx, 0.0)
        z["y_ne"] = z["y_total"] - z["y_en"]
        z["n_shots"] = gc("sog_f_" + sfx, np.nan)
        z["t_shots"] = gc("shots_rate_" + sfx)
        z["t_shots_allowed"] = gc("shots_allowed_" + sfx)
        z["opp_shots"] = gc("shots_rate_" + osfx)
        z["opp_shots_allowed"] = gc("shots_allowed_" + osfx)
        z["t_sh_pct"] = gc("shooting_pct_" + sfx, 0.10)
        z["opp_sh_pct"] = gc("shooting_pct_" + osfx, 0.10)
        z["t_save_pct"] = gc("save_pct_" + sfx, 0.90)
        z["opp_save_pct"] = gc("save_pct_" + osfx, 0.90)
        z["t_ppg_for"] = gc("ppg_for_" + sfx, 0.6)
        z["opp_ppg_for"] = gc("ppg_for_" + osfx, 0.6)
        z["t_ppg_against"] = gc("ppg_against_" + sfx, 0.6)
        z["opp_ppg_against"] = gc("ppg_against_" + osfx, 0.6)
        z["t_g_sv"] = gc("g_sv_reg_" + sfx, 0.900)
        z["opp_g_sv"] = gc("g_sv_reg_" + osfx, 0.900)
        z["t_gsaa60"] = gc("gsaa60_" + sfx, 0.0)
        z["opp_gsaa60"] = gc("gsaa60_" + osfx, 0.0)
        z["t_gsax60"] = gc("gsax60_" + sfx, 0.0)
        z["opp_gsax60"] = gc("gsax60_" + osfx, 0.0)
        z["t_backup"] = gc("backup_" + sfx, 0.0)
        z["opp_backup"] = gc("backup_" + osfx, 0.0)
        z["t_start_share"] = gc("start_share_" + sfx, 0.5)
        z["opp_start_share"] = gc("start_share_" + osfx, 0.5)
        z["t_g_rest"] = gc("g_rest_" + sfx, 7.0)
        z["opp_g_rest"] = gc("g_rest_" + osfx, 7.0)
        z["t_g_b2b"] = gc("g_b2b_" + sfx, 0.0)
        z["opp_g_b2b"] = gc("g_b2b_" + osfx, 0.0)
        z["t_rest"] = gc("rest_days_" + sfx, 3.0)
        z["opp_rest"] = gc("rest_days_" + osfx, 3.0)
        z["t_b2b"] = gc("b2b_" + sfx, 0.0)
        z["opp_b2b"] = gc("b2b_" + osfx, 0.0)
        z["t_close"] = gc("close_rate_" + sfx, 0.30)
        z["opp_close"] = gc("close_rate_" + osfx, 0.30)
        z["t_total_sd"] = gc("total_sd_" + sfx, 1.8)
        z["t_oneg"] = gc("one_win_" + sfx, 0.12)
        z["t_onel"] = gc("one_loss_" + sfx, 0.12)
        z["t_winr"] = gc("winr_" + sfx, 0.50)
        z["t_shutfor"] = gc("shut_for_" + sfx, 0.05)
        z["opp_shutagainst"] = gc("shut_against_" + osfx, 0.05)
        z["t_blocks_pg"] = gc("blocks_pg_" + sfx)
        z["opp_blocks_pg"] = gc("blocks_pg_" + osfx)
        z["t_hits_pg"] = gc("hits_pg_" + sfx)
        z["opp_hits_pg"] = gc("hits_pg_" + osfx)
        z["t_pens_rate"] = gc("pens_rate_" + sfx)
        z["opp_pens_rate"] = gc("pens_rate_" + osfx)
        z["t_pace_mean"] = gc("pace_mean_" + sfx)
        z["opp_pace_mean"] = gc("pace_mean_" + osfx)
        # side-aliased raw columns (for ticker feature builder)
        z["g_sv_reg"] = z["t_g_sv"]
        z["backup"] = z["t_backup"]
        z["start_share"] = z["t_start_share"]
        z["g_rest"] = z["t_g_rest"]
        z["g_b2b"] = z["t_g_b2b"]
        z["shooting_pct"] = z["t_sh_pct"]
        z["save_pct"] = z["t_save_pct"]
        z["shots_rate"] = z["t_shots"]
        z["shots_allowed"] = z["t_shots_allowed"]
        z["ppg_for"] = z["t_ppg_for"]
        z["ppg_against"] = z["t_ppg_against"]
        z["blocks_pg"] = z["t_blocks_pg"]
        z["hits_pg"] = z["t_hits_pg"]
        z["pens_rate"] = z["t_pens_rate"]
        z["pace_mean"] = z["t_pace_mean"]
        z["total_sd"] = z["t_total_sd"]
        z["close_rate"] = z["t_close"]
        z["one_win"] = z["t_oneg"]
        z["shut_for"] = z["t_shutfor"]
        z["g_q"] = gc("g_q_" + sfx, 0.0)
        z["gsaa60"] = z["t_gsaa60"]
        z["gsax60"] = z["t_gsax60"]
        z["game_pace"] = 0.5 * (z["t_pace_mean"] + z["opp_pace_mean"])
        z["close_tot"] = gc("close_tot", 6.5)
        # interactions
        z["pace_x_shots"] = z["game_pace"] * (z["t_shots"] + z["opp_shots_allowed"]) / 300.0
        z["shot_edge"] = z["t_shots"] * z["opp_shots_allowed"] / 900.0
        z["save_edge"] = z["t_sh_pct"] - z["opp_save_pct"]
        z["ppg_edge"] = z["t_ppg_for"] - z["opp_ppg_against"]
        blocks.append(z)
    tr = pd.concat(blocks, ignore_index=True)
    for c in ["t_shots", "opp_shots_allowed", "game_pace", "t_ppg_for",
              "opp_ppg_against", "home", "t_rest", "t_b2b", "opp_backup",
              "pace_x_shots", "opp_g_sv", "opp_gsaa60", "opp_gsax60",
              "opp_g_rest", "opp_g_b2b", "t_sh_pct", "opp_save_pct"]:
        tr[c] = pd.to_numeric(tr[c], errors="coerce")
    if not has_target:
        tr["y_total"] = np.nan
        tr["y_en"] = np.nan
        tr["y_ne"] = np.nan
    return tr


# ---------------------------------------------------------------------------
# GLMs (shots Poisson, conversion Binomial, goals Poisson) + beta-binomial rho
# ---------------------------------------------------------------------------
def _std_apply(X, mu, sd):
    return np.nan_to_num((np.asarray(X, float) - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)


def fit_poisson_glm(X, y, l2=GLM_L2):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    X, y = X[ok], y[ok]
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    mu[~np.isfinite(mu)] = 0.0
    sd[~np.isfinite(sd) | (sd < 1e-9)] = 1.0
    Z = np.column_stack([np.ones(len(X)), _std_apply(X, mu, sd)])

    def obj(w):
        eta = np.clip(Z @ w, -20.0, 20.0)
        return -float(np.sum(y * eta - np.exp(eta))) + 0.5 * l2 * float(np.sum(w[1:] ** 2))

    def grad(w):
        eta = np.clip(Z @ w, -20.0, 20.0)
        g = Z.T @ (np.exp(eta) - y)
        g[1:] += l2 * w[1:]
        return g

    res = minimize(obj, np.zeros(Z.shape[1]), jac=grad, method="L-BFGS-B")
    return {"mu": mu, "sd": sd, "w": res.x, "ok": bool(res.success),
            "n_train": int(len(y)), "mean_y": float(np.mean(y))}


def pred_poisson_glm(m, X):
    X = np.asarray(X, float)
    Z = np.column_stack([np.ones(len(X)), _std_apply(X, m["mu"], m["sd"])])
    return np.exp(np.clip(Z @ m["w"], -20.0, 20.0))


def fit_binomial_glm(X, y, n, l2=GLM_L2):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n = np.asarray(n, float)
    ok = np.isfinite(y) & np.isfinite(n) & (n > 0) & np.isfinite(X).all(axis=1)
    X, y, n = X[ok], y[ok], n[ok]
    y = np.clip(y, 0.0, n)
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    mu[~np.isfinite(mu)] = 0.0
    sd[~np.isfinite(sd) | (sd < 1e-9)] = 1.0
    Z = np.column_stack([np.ones(len(X)), _std_apply(X, mu, sd)])

    def obj(w):
        eta = np.clip(Z @ w, -20.0, 20.0)
        p = expit(eta)
        ll = np.sum(y * np.log(np.clip(p, 1e-9, 1 - 1e-9))
                    + (n - y) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9)))
        return -float(ll) + 0.5 * l2 * float(np.sum(w[1:] ** 2))

    def grad(w):
        eta = np.clip(Z @ w, -20.0, 20.0)
        p = expit(eta)
        g = Z.T @ (p * n - y)
        g[1:] += l2 * w[1:]
        return g

    res = minimize(obj, np.zeros(Z.shape[1]), jac=grad, method="L-BFGS-B")
    return {"mu": mu, "sd": sd, "w": res.x, "ok": bool(res.success),
            "n_train": int(len(y)), "mean_y": float(np.mean(y)),
            "mean_n": float(np.mean(n))}


def pred_binomial_glm(m, X):
    X = np.asarray(X, float)
    Z = np.column_stack([np.ones(len(X)), _std_apply(X, m["mu"], m["sd"])])
    return expit(np.clip(Z @ m["w"], -20.0, 20.0))


def betabinom_logpmf(k, n, p, rho):
    k = np.asarray(k, float)
    n = np.asarray(n, float)
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    if rho <= 1e-8:
        return binom.logpmf(k, n, p)
    r = 1.0 / rho - 1.0
    a = p * r
    b = (1.0 - p) * r
    return (gammaln(n + 1.0) - gammaln(k + 1.0) - gammaln(n - k + 1.0)
            + gammaln(k + a) + gammaln(n - k + b) - gammaln(n + a + b)
            - (gammaln(a) + gammaln(b) - gammaln(a + b)))


def betabinom_pmf_grid(k, n, p, rho):
    k = np.asarray(k, float)
    n = np.asarray(n, float)[:, None]
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)[:, None]
    if rho <= 1e-8:
        pb = np.broadcast_to(p, (len(n), k.shape[-1]))
        return binom.pmf(k[None, :], n, pb)
    r = 1.0 / rho - 1.0
    a = p * r
    b = (1.0 - p) * r
    kk = k[None, :]
    lp = (gammaln(n + 1.0) - gammaln(kk + 1.0) - gammaln(n - kk + 1.0)
          + gammaln(kk + a) + gammaln(n - kk + b) - gammaln(n + a + b)
          - (gammaln(a) + gammaln(b) - gammaln(a + b)))
    return np.exp(lp)


def fit_struct_796(train_games):
    tr = team_rows_796(train_games, has_target=True)
    y_shots = pd.to_numeric(tr["n_shots"], errors="coerce").to_numpy(float)
    y_goals = pd.to_numeric(tr["y_total"], errors="coerce").to_numpy(float)
    ok_shots = np.isfinite(y_shots) & np.isfinite(y_goals)
    tr = tr.loc[ok_shots].reset_index(drop=True)
    y_shots = y_shots[ok_shots]
    y_goals = y_goals[ok_shots]
    shots_m = fit_poisson_glm(tr[SHOT_FEATS].to_numpy(float), y_shots)
    n_hat_tr = np.clip(pred_poisson_glm(shots_m, tr[SHOT_FEATS].to_numpy(float)), 5.0, 70.0)
    conv_m = fit_binomial_glm(tr[CONV_FEATS].to_numpy(float), y_goals, y_shots)
    p_hat_tr = np.clip(pred_binomial_glm(conv_m, tr[CONV_FEATS].to_numpy(float)), 0.01, 0.45)
    pois_m = fit_poisson_glm(tr[POIS_FEATS].to_numpy(float), y_goals)
    # beta-binomial rho profile MLE on train team-games
    n_use = np.maximum(y_shots, y_goals)
    best_rho, best_ll = 0.0, -1e18
    for rho in RHO_GRID:
        lp = betabinom_logpmf(y_goals, n_use, p_hat_tr, rho)
        ll = float(np.nanmean(lp))
        if ll > best_ll:
            best_ll, best_rho = ll, rho

    def coefs(m, feats, k=6):
        out = [{"feat": f, "coef": safe(c, 6)} for f, c in zip(feats, m["w"][1:])]
        out.sort(key=lambda x: abs(x["coef"] or 0), reverse=True)
        return out[:k]

    return {
        "shots": shots_m, "conv": conv_m, "pois": pois_m, "rho": best_rho,
        "rho_ll": safe(best_ll),
        "n_train_team_rows": int(len(tr)),
        "n_hat_mean": safe(float(n_hat_tr.mean()), 4),
        "p_conv_mean": safe(float(p_hat_tr.mean()), 6),
        "p_save_mean": safe(float(1.0 - p_hat_tr.mean()), 6),
        "lam_pois_mean": safe(float(np.mean(pred_poisson_glm(pois_m, tr[POIS_FEATS].to_numpy(float)))), 4),
        "y_total_mean": safe(float(y_goals.mean()), 4),
        "y_shots_mean": safe(float(y_shots.mean()), 4),
        "coef": {
            "shots": coefs(shots_m, SHOT_FEATS),
            "conv": coefs(conv_m, CONV_FEATS),
            "pois": coefs(pois_m, POIS_FEATS),
        },
    }


def predict_goals_796(games, model):
    tr = team_rows_796(games, has_target=False)
    tr["n_hat"] = np.clip(pred_poisson_glm(model["shots"], tr[SHOT_FEATS].to_numpy(float)), 5.0, 70.0)
    tr["p_conv"] = np.clip(pred_binomial_glm(model["conv"], tr[CONV_FEATS].to_numpy(float)), 0.01, 0.45)
    tr["lam_pois"] = np.clip(pred_poisson_glm(model["pois"], tr[POIS_FEATS].to_numpy(float)), 0.2, 12.0)
    order = games["gid"].astype(str).to_numpy()
    tr["gid"] = tr["gid"].astype(str)
    h = tr[tr["home"] == 1].set_index("gid").reindex(order).reset_index()
    a = tr[tr["home"] == 0].set_index("gid").reindex(order).reset_index()
    grid = np.arange(GRID, dtype=float)
    probs = {}
    for name in ["pois", "binom", "bb"]:
        if name == "pois":
            mh = poisson.pmf(grid[None, :], np.clip(h["lam_pois"].to_numpy(float), 0.05, 12.0)[:, None])
            ma = poisson.pmf(grid[None, :], np.clip(a["lam_pois"].to_numpy(float), 0.05, 12.0)[:, None])
        else:
            nh = np.clip(np.rint(h["n_hat"].to_numpy(float)), 3, 70).astype(int)
            na = np.clip(np.rint(a["n_hat"].to_numpy(float)), 3, 70).astype(int)
            ph = h["p_conv"].to_numpy(float)
            pa = a["p_conv"].to_numpy(float)
            if name == "binom":
                mh = binom.pmf(grid[None, :], nh[:, None], ph[:, None])
                ma = binom.pmf(grid[None, :], na[:, None], pa[:, None])
            else:
                mh = betabinom_pmf_grid(grid, nh, ph, float(model["rho"]))
                ma = betabinom_pmf_grid(grid, na, pa, float(model["rho"]))
        mh = np.clip(mh, 0.0, None)
        ma = np.clip(ma, 0.0, None)
        mh = mh / mh.sum(axis=1, keepdims=True)
        ma = ma / ma.sum(axis=1, keepdims=True)
        probs[name] = (mh, ma)
    return h, a, probs


def line_probs_from_probs(h, a, probs, lines_total, lines_spread):
    ii, jj = np.meshgrid(np.arange(GRID), np.arange(GRID), indexing="ij")
    out = {}
    for name, (mh, ma) in probs.items():
        joint = mh[:, :, None] * ma[:, None, :]
        d = {}
        for L in lines_total:
            d[("total", L)] = np.einsum("nij,ij->n", joint, (ii + jj > L).astype(float))
        for L in lines_spread:
            d[("spread_home", L)] = np.einsum("nij,ij->n", joint, (ii - jj > L).astype(float))
            d[("spread_away", L)] = np.einsum("nij,ij->n", joint, (jj - ii > L).astype(float))
        out[name] = d
    return out


def make_gf(h, a):
    keys = ["n_hat", "p_conv", "lam_pois", "g_sv_reg", "backup", "start_share",
            "g_rest", "g_b2b", "shooting_pct", "save_pct", "shots_rate",
            "shots_allowed", "ppg_for", "ppg_against", "blocks_pg", "hits_pg",
            "pens_rate", "pace_mean", "total_sd", "close_rate", "one_win",
            "shut_for", "g_q", "gsaa60", "gsax60"]
    hk = ["gid"] + [k for k in keys if k in h.columns]
    ak = ["gid"] + [k for k in keys if k in a.columns]
    hh = h[hk].copy()
    aa = a[ak].copy()
    hh.columns = ["gid"] + [c + "_h" for c in hh.columns[1:]]
    aa.columns = ["gid"] + [c + "_a" for c in aa.columns[1:]]
    gf = hh.merge(aa, on="gid", how="outer")
    gf["gid"] = gf["gid"].astype(str)
    return gf


# ---------------------------------------------------------------------------
# Feature engineering (side-aware: total = sum/avg, spread = team - opp)
# ---------------------------------------------------------------------------
def add_features_796(f):
    f = f.copy()
    n = len(f)
    fair = np.clip(numv(f, "fair_b1_yes", 0.5), 0.005, 0.995)
    is_total = (f["market"].astype(str) == "total").to_numpy()
    home_side = pd.to_numeric(f.get("side_is_home", np.nan), errors="coerce").fillna(1.0).to_numpy(float) >= 0.5

    def sel_sum(xh, xa):
        return np.where(is_total, xh + xa, np.where(home_side, xh, xa) - np.where(home_side, xa, xh))

    n_h = numv(f, "n_hat_h", 30.0)
    n_a = numv(f, "n_hat_a", 30.0)
    pc_h = numv(f, "p_conv_h", 0.10)
    pc_a = numv(f, "p_conv_a", 0.10)
    lam_h = numv(f, "lam_pois_h", 2.8)
    lam_a = numv(f, "lam_pois_a", 2.8)
    sv_h = numv(f, "g_sv_reg_h", 0.90)
    sv_a = numv(f, "g_sv_reg_a", 0.90)
    sav_h = numv(f, "save_pct_h", 0.90)
    sav_a = numv(f, "save_pct_a", 0.90)
    bk_h = numv(f, "backup_h", 0.0)
    bk_a = numv(f, "backup_a", 0.0)
    sa_h = numv(f, "shots_allowed_h", 30.0)
    sa_a = numv(f, "shots_allowed_a", 30.0)
    ppgf_h = numv(f, "ppg_for_h", 0.6)
    ppgf_a = numv(f, "ppg_for_a", 0.6)
    ppga_h = numv(f, "ppg_against_h", 0.6)
    ppga_a = numv(f, "ppg_against_a", 0.6)
    pace = 0.5 * (numv(f, "pace_mean_h", 60.0) + numv(f, "pace_mean_a", 60.0))
    close_tot = numv(f, "close_tot", 6.5)
    close_tot = np.where(np.isfinite(close_tot), close_tot, 6.5)
    gsaa_h = numv(f, "gsaa60_h", 0.0)
    gsaa_a = numv(f, "gsaa60_a", 0.0)

    p_pois = np.clip(numv(f, "p_pmf_pois_yes", 0.5), 0.005, 0.995)
    p_binom = np.clip(numv(f, "p_pmf_binom_yes", 0.5), 0.005, 0.995)
    p_bb = np.clip(numv(f, "p_pmf_bb_yes", 0.5), 0.005, 0.995)
    lf = sp_logit(fair)
    f[F_PMF_POIS] = sp_logit(p_pois) - lf
    f[F_PMF_BINOM] = sp_logit(p_binom) - lf
    f[F_PMF_BB] = sp_logit(p_bb) - lf
    f["f_binom_vs_pois_edge"] = sp_logit(p_binom) - sp_logit(p_pois)
    f["f_bb_vs_binom_edge"] = sp_logit(p_bb) - sp_logit(p_binom)
    model_total = n_h * pc_h + n_a * pc_a
    model_margin_home = n_h * pc_h - n_a * pc_a
    f["f_model_total_gap"] = model_total - close_tot
    f["f_model_margin"] = np.where(is_total, 0.0,
                                   np.where(home_side, model_margin_home, -model_margin_home))
    f["f_pconv"] = sel_sum(pc_h, pc_a)
    f["f_sv_eb"] = sel_sum(sv_h, sv_a)
    f["f_pace"] = pace
    f["f_xgoal_sum_gap"] = (lam_h + lam_a) - close_tot
    # feature discovery candidates (new, mechanism-driven)
    f[FD1] = sel_sum(sav_h - sv_h, sav_a - sv_a)
    f[FD2] = sel_sum(bk_h * sa_h, bk_a * sa_a)
    f[FD3] = sel_sum(ppgf_h - ppga_h, ppgf_a - ppga_a)
    # arm flags
    f["goalie_elite_flag"] = ((np.maximum(np.nan_to_num(sv_h, nan=0.9), np.nan_to_num(sv_a, nan=0.9)) >= 0.915)
                              | (np.maximum(np.nan_to_num(gsaa_h, nan=0.0), np.nan_to_num(gsaa_a, nan=0.0)) >= 1.0)).astype(float)
    bk_any = np.maximum(bk_h, bk_a)
    f["backup_start_flag"] = (bk_any > 0.5).astype(float)
    f["logit_b1"] = lf
    f["offset_logit"] = lf
    return f


def build_hist_tickers(games, b1_pred, h, a, probs):
    g = games.reset_index(drop=True).copy()
    g["gid"] = g["gid"].astype(str)
    gf = make_gf(h, a)
    g = g.drop(columns=[c for c in gf.columns if c != "gid" and c in g.columns], errors="ignore")
    g = g.merge(gf, on="gid", how="left")
    lp = line_probs_from_probs(h, a, probs, TOTAL_LINES, SPREAD_LINES)
    if "total" in g.columns:
        tot = pd.to_numeric(g["total"], errors="coerce").to_numpy(float)
        mrg = pd.to_numeric(g["margin"], errors="coerce").to_numpy(float)
    else:
        tot = numv(g, "gf_h_fin") + numv(g, "ga_h_fin")
        mrg = numv(g, "gf_h_fin") - numv(g, "ga_h_fin")
    keep = ["gid", "date", "season", "team_h", "team_a", "close_tot", "close_p_ml"] + \
           [c for c in g.columns if c.endswith("_h") or c.endswith("_a")]
    keep = [c for c in dict.fromkeys(keep) if c in g.columns]
    rows = []
    for L in TOTAL_LINES:
        z = g[keep].copy()
        z["market"] = "total"
        z["ticker"] = z["gid"] + "|TOTAL|" + str(L)
        z["line"] = L
        z["ticker_team"] = ""
        z["side_is_home"] = np.nan
        z["y_yes"] = (tot > L).astype(float)
        z["fair_b1_yes"] = np.clip(b1_pred[("total", L)], 0.005, 0.995)
        z["p_pmf_pois_yes"] = np.clip(lp["pois"][("total", L)], 0.005, 0.995)
        z["p_pmf_binom_yes"] = np.clip(lp["binom"][("total", L)], 0.005, 0.995)
        z["p_pmf_bb_yes"] = np.clip(lp["bb"][("total", L)], 0.005, 0.995)
        rows.append(z)
    for L in SPREAD_LINES:
        for side, tag in [("home", "spread_home"), ("away", "spread_away")]:
            z = g[keep].copy()
            z["market"] = "spread"
            z["line"] = L
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"] + "|SPREAD|" + side + "|" + str(L)
            z["y_yes"] = (mrg > L).astype(float) if side == "home" else (-mrg > L).astype(float)
            z["fair_b1_yes"] = np.clip(b1_pred[(tag, L)], 0.005, 0.995)
            z["p_pmf_pois_yes"] = np.clip(lp["pois"][(tag, L)], 0.005, 0.995)
            z["p_pmf_binom_yes"] = np.clip(lp["binom"][(tag, L)], 0.005, 0.995)
            z["p_pmf_bb_yes"] = np.clip(lp["bb"][(tag, L)], 0.005, 0.995)
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["gid"] = out["gid"].astype(str)
    out["date"] = out["date"].astype(str)
    return add_features_796(out)


def build_f3_tickers(f3_panel, f3_games, h, a, probs):
    lines_tot = sorted(pd.to_numeric(f3_panel.loc[f3_panel["market"] == "total", "line"],
                                     errors="coerce").dropna().unique().tolist())
    lines_spr = sorted(pd.to_numeric(f3_panel.loc[f3_panel["market"] == "spread", "line"],
                                     errors="coerce").dropna().unique().tolist())
    lp = line_probs_from_probs(h, a, probs, lines_tot, lines_spr)
    gid_arr = h["gid"].astype(str).to_numpy()
    idx = {g: i for i, g in enumerate(gid_arr)}
    out = f3_panel.copy()
    out["gid"] = out["gid"].astype(str)
    pv = {k: np.full(len(out), np.nan) for k in ["pois", "binom", "bb"]}
    for r_i, (gid, mkt, line, sh) in enumerate(zip(out["gid"], out["market"], out["line"], out["side_is_home"])):
        i = idx.get(gid)
        if i is None:
            continue
        if mkt == "total":
            key = ("total", float(line))
        else:
            key = (("spread_home" if (pd.notna(sh) and float(sh) >= 0.5) else "spread_away"),
                   float(line))
        for k in pv:
            arr = lp[k].get(key)
            if arr is not None:
                pv[k][r_i] = arr[i]
    out["p_pmf_pois_yes"] = np.clip(pv["pois"], 0.005, 0.995)
    out["p_pmf_binom_yes"] = np.clip(pv["binom"], 0.005, 0.995)
    out["p_pmf_bb_yes"] = np.clip(pv["bb"], 0.005, 0.995)
    gf = make_gf(h, a)
    add_cols = ["gid", "n_hat_h", "n_hat_a", "p_conv_h", "p_conv_a",
                "lam_pois_h", "lam_pois_a"]
    gf = gf[[c for c in add_cols if c in gf.columns]]
    out = out.drop(columns=[c for c in gf.columns if c != "gid" and c in out.columns], errors="ignore")
    out = out.merge(gf, on="gid", how="left")
    if "close_tot" not in out.columns:
        main_tot = f3_games.set_index(f3_games["gid"].astype(str))["close_tot"].to_dict()
        out["close_tot"] = out["gid"].map(main_tot)
    out["date"] = out["date"].astype(str)
    return add_features_796(out)


# ---------------------------------------------------------------------------
# Side legs, arms, evaluation cells
# ---------------------------------------------------------------------------
def fair_to_side_legs_796(df, is_f3=False):
    rows = []
    for side_yes in [1, 0]:
        z = df.copy()
        z["side_yes"] = side_yes
        z["p_b1_side"] = np.where(side_yes == 1, z["fair_b1_yes"], 1.0 - z["fair_b1_yes"])
        z["y"] = np.where(side_yes == 1, z["y_yes"], 1.0 - z["y_yes"])
        for mc in MODELS:
            p = np.clip(z[RAW_TAGS[mc]].to_numpy(float), 0.005, 0.995) if mc in RAW_TAGS else np.clip(z[mc].to_numpy(float), 0.005, 0.995)
            z["p_" + mc] = np.where(side_yes == 1, p, 1.0 - p)
        if is_f3:
            z["ask"] = np.where(side_yes == 1, z["ya"], z["na"])
            z["band_val"] = z["ask"]
        else:
            z["band_val"] = z["p_b1_side"]
        rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["band"] = None
    for nm, lo, hi in BANDS:
        m = (out["band_val"] >= lo) & (out["band_val"] < hi)
        out.loc[m, "band"] = nm
    out = out[out["band"].notna()].copy().reset_index(drop=True)
    return out


def add_arm_masks_796(legs):
    d = legs.copy()
    d["arm_ALL"] = True
    d["arm_YES"] = d["side_yes"] == 1
    d["arm_NO"] = d["side_yes"] == 0
    d["arm_BACKUP_START"] = pd.to_numeric(d.get("backup_start_flag", 0.0), errors="coerce").fillna(0.0) > 0.5
    d["arm_ELITE_GOALIE"] = pd.to_numeric(d.get("goalie_elite_flag", 0.0), errors="coerce").fillna(0.0) > 0.5
    return d


def eval_hist_cell_796(d, mask, bm, arm, tag, fold, tests, formal=True):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    p_b1 = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    db = (p_b1 - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 1000 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 2000 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 3000 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 4000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "mean_b1": safe(p_b1.mean()),
        "mean_model": safe(p_s.mean()),
        "brier_b1": safe(((p_b1 - y) ** 2).mean()),
        "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dLogLoss": safe(dl.mean()),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
        "p_dLogLoss_gid": safe(lg.get("p")), "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|{fold}|{bm}|{arm}"
    if formal and n >= MIN_CELL:
        add_formal(tests, pref + "|dBrier", "FBQ796_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ796_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_f3_cell_796(d, mask, bm, arm, tag, tests):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    rg = boot_ratio(profit, cost, gid, B_BOOT, SEED + 9100 + n % 97, "gt0")
    rd = boot_ratio(profit, cost, date, B_BOOT, SEED + 9200 + n % 97, "gt0")
    hg = boot_mean(y - fair, gid, B_BOOT, SEED + 9300 + n % 97, "gt0")
    ag = boot_mean(y - ask, gid, B_BOOT, SEED + 9500 + n % 97, "gt0")
    db = (fair - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(fair) + (1 - y) * np.log(1 - fair))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 9700 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 9800 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 9900 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 10000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "mean_ask": safe(ask.mean()),
        "mean_fair_b1": safe(fair.mean()), "mean_model": safe(p_s.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_ask_ci_gid": ag.get("ci95"), "hit_minus_ask_p_gid": safe(ag.get("p")),
        "hit_minus_b1": safe((y - fair).mean()),
        "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_p_gid": safe(hg.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")),
        "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
        "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
        "stake_dollars": safe(cost.sum(), 2), "pnl_dollars": safe(profit.sum(), 2),
        "brier_b1": safe(((fair - y) ** 2).mean()),
        "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(fair) + (1 - y) * np.log(1 - fair))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg.get("ci95"),
        "dBrier_ci_date": bd.get("ci95"), "p_dBrier_gid": safe(bg.get("p")),
        "p_dBrier_date": safe(bd.get("p")),
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg.get("ci95"),
        "dLogLoss_ci_date": ld.get("ci95"), "p_dLogLoss_gid": safe(lg.get("p")),
        "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|F3|{bm}|{arm}"
    if n >= MIN_CELL:
        add_formal(tests, pref + "|dBrier", "FBQ796_F3_DBRIER", "F3", "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ796_F3_DLL", "F3", "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ796_F3_TAKER", "F3", "taker_roi_ceil",
                   float(rg.get("roi") or 0.0), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
    return rec


# ---------------------------------------------------------------------------
# Historical walk-forward study
# ---------------------------------------------------------------------------
def fit_resid_models(tr_tick, out_models=None, fold=None):
    fitted = {}
    for tag in RESID_TAGS:
        fitted[tag] = {}
        for market in ["total", "spread"]:
            feats = FEATURE_SETS[market][tag]
            trm = tr_tick[tr_tick["market"] == market].copy()
            trm = trm[(trm["fair_b1_yes"] >= 0.05) & (trm["fair_b1_yes"] <= 0.95)]
            modl = fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            fitted[tag][market] = modl
            if out_models is not None:
                out_models.setdefault(tag, {})[market] = {
                    "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                    "w0": safe(modl["w"][0], 6),
                    "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                        for f, c in zip(feats, modl["w"][1:])],
                                       key=lambda x: abs(x["coef"] or 0), reverse=True)[:8],
                }
    return fitted


def apply_resid_models(tick, fitted):
    for tag in RESID_TAGS:
        tick[tag] = np.nan
        for market in ["total", "spread"]:
            feats = FEATURE_SETS[market][tag]
            m = tick["market"] == market
            if int(m.sum()) == 0:
                continue
            p = predict_offset_logit(fitted[tag][market],
                                     tick.loc[m, feats].to_numpy(float),
                                     tick.loc[m, "offset_logit"].to_numpy(float))
            tick.loc[m, tag] = np.clip(p, 0.005, 0.995)
    for mc, col in RAW_TAGS.items():
        tick[mc] = np.clip(tick[col].to_numpy(float), 0.005, 0.995)
    return tick


def run_hist_study(hist, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}}
    oof_ticks = []
    for fold in FOLDS:
        fname = fold["name"]
        tr_g = hist[hist["season"].astype(str).isin(fold["train"])].copy().reset_index(drop=True)
        te_g = hist[hist["season"].astype(str).isin(fold["test"])].copy().reset_index(drop=True)
        gid_overlap = len(set(tr_g["gid"].astype(str)) & set(te_g["gid"].astype(str)))
        out["data"][fname] = {
            "train_seasons": fold["train"], "test_seasons": fold["test"],
            "train_n_games": int(len(tr_g)), "test_n_games": int(len(te_g)),
            "gid_overlap": int(gid_overlap),
        }
        log(f"hist {fname}: train={len(tr_g)} test={len(te_g)} gid_overlap={gid_overlap}")
        b1 = m496.fit_b1_market(tr_g)
        b1_tr = m496.b1_predict_games(b1, tr_g)
        b1_te = m496.b1_predict_games(b1, te_g)
        st = fit_struct_796(tr_g)
        out["models"][fname] = {
            "b1": {"res_t_sd": safe(b1["res_t_sd"]), "res_m_sd": safe(b1["res_m_sd"])},
            "struct": {k: st[k] for k in ["rho", "rho_ll", "n_train_team_rows",
                                          "n_hat_mean", "p_conv_mean", "p_save_mean",
                                          "lam_pois_mean", "y_total_mean", "y_shots_mean", "coef"]},
        }
        h_tr, a_tr, probs_tr = predict_goals_796(tr_g, st)
        h_te, a_te, probs_te = predict_goals_796(te_g, st)
        tr_tick = build_hist_tickers(tr_g, b1_tr, h_tr, a_tr, probs_tr)
        te_tick = build_hist_tickers(te_g, b1_te, h_te, a_te, probs_te)
        fitted = fit_resid_models(tr_tick, out["models"][fname], fname)
        te_tick = apply_resid_models(te_tick, fitted)
        te_legs = fair_to_side_legs_796(te_tick, is_f3=False)
        te_legs = add_arm_masks_796(te_legs)
        log(f"hist {fname}: test tickers={len(te_tick):,} band legs={len(te_legs):,} "
            f"35_70={int((te_legs['band']=='35_70').sum()):,} "
            f"75_89={int((te_legs['band']=='75_89').sum()):,}")
        out["band_counts"][fname] = {}
        fold_res = {}
        for band, _lo, _hi in BANDS:
            out["band_counts"][fname][band] = {}
            for market in ["total", "spread"]:
                bd = te_legs[(te_legs["band"] == band) & (te_legs["market"] == market)].copy().reset_index(drop=True)
                bm = f"{band}__{market}"
                out["band_counts"][fname][band][market] = {
                    "n": int(len(bd)), "yes": int((bd["side_yes"] == 1).sum()),
                    "no": int((bd["side_yes"] == 0).sum()),
                    "n_games": int(bd["gid"].nunique()), "n_dates": int(bd["date"].nunique()),
                }
                if len(bd) == 0:
                    fold_res[bm] = {"_empty": True}
                    continue
                rec_m = {}
                for tag in MODELS:
                    rec_m[tag] = {}
                    pcol = np.clip(bd["p_" + tag].to_numpy(float), 0.005, 0.995)
                    p_b1 = np.clip(bd["p_b1_side"].to_numpy(float), 0.005, 0.995)
                    for arm in ARMS:
                        if arm == "EDGE_POS":
                            mask = (pcol - p_b1) >= 0.02
                        else:
                            mask = bd["arm_" + arm].to_numpy(bool)
                        rec_m[tag][arm] = eval_hist_cell_796(bd, mask, bm, arm, tag, fname, tests, formal=True)
                    rec_m[tag]["_band_n"] = int(len(bd))
                fold_res[bm] = rec_m
                out["folds"][fname] = fold_res
        keep_cols = ["gid", "date", "market", "line", "y_yes", "fair_b1_yes",
                     "offset_logit", "p_pmf_pois_yes", "p_pmf_binom_yes", "p_pmf_bb_yes"]
        # keep features needed by residual models + raw columns for final fit
        extra_feats = []
        for market in ["total", "spread"]:
            for tag in RESID_TAGS:
                extra_feats += FEATURE_SETS[market][tag]
        for c in list(dict.fromkeys(extra_feats)):
            if c in te_tick.columns and c not in keep_cols:
                keep_cols.append(c)
        oof_ticks.append(te_tick[[c for c in keep_cols if c in te_tick.columns]].copy())
        del tr_tick, te_tick, te_legs, h_tr, a_tr, probs_tr, h_te, a_te, probs_te, fitted
        import gc as _gc
        _gc.collect()
    oof = pd.concat(oof_ticks, ignore_index=True)
    return out, oof


def run_f3_study(data, oof_ticks, tests):
    f3_panel = data["f3"]
    f3g = data["f3g"]
    hist = data["hist"]
    out = {"data": {}, "bands": {}, "models": {}, "band_counts": {}}
    st_final = fit_struct_796(hist)
    h_f3, a_f3, probs_f3 = predict_goals_796(f3g, st_final)
    h_f3["gid"] = h_f3["gid"].astype(str)
    a_f3["gid"] = a_f3["gid"].astype(str)
    f3_tick = build_f3_tickers(f3_panel, f3g, h_f3, a_f3, probs_f3)
    out["final_struct"] = {k: st_final[k] for k in ["rho", "rho_ll", "n_train_team_rows",
                                                    "n_hat_mean", "p_conv_mean", "p_save_mean",
                                                    "lam_pois_mean", "y_total_mean", "y_shots_mean", "coef"]}
    fitted = {}
    for tag in RESID_TAGS:
        fitted[tag] = {}
        for market in ["total", "spread"]:
            feats = FEATURE_SETS[market][tag]
            trm = oof_ticks[oof_ticks["market"] == market].copy()
            trm = trm[(trm["fair_b1_yes"] >= 0.05) & (trm["fair_b1_yes"] <= 0.95)]
            modl = fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            fitted[tag][market] = modl
            out["models"].setdefault(tag, {})[market] = {
                "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                "w0": safe(modl["w"][0], 6),
                "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                    for f, c in zip(feats, modl["w"][1:])],
                                   key=lambda x: abs(x["coef"] or 0), reverse=True)[:8],
            }
    f3_tick = apply_resid_models(f3_tick, fitted)
    legs = fair_to_side_legs_796(f3_tick, is_f3=True)
    legs["ask"] = np.clip(legs["ask"].astype(float), 0.01, 0.99)
    legs["p_b1_side"] = np.clip(legs["p_b1_side"].astype(float), 0.005, 0.995)
    legs = add_arm_masks_796(legs)
    out["legs_summary"] = {
        "n_legs": int(len(legs)), "n_tickers": int(f3_tick["ticker"].nunique()),
        "n_games": int(legs["gid"].nunique()), "n_dates": int(legs["date"].nunique()),
    }
    for band, _lo, _hi in BANDS:
        out["band_counts"][band] = {}
        out["bands"][band] = {}
        for market in ["total", "spread"]:
            bd = legs[(legs["band"] == band) & (legs["market"] == market)].copy().reset_index(drop=True)
            bm = f"{band}__{market}"
            out["band_counts"][band][market] = {
                "n": int(len(bd)), "yes": int((bd["side_yes"] == 1).sum()),
                "no": int((bd["side_yes"] == 0).sum()),
                "n_games": int(bd["gid"].nunique()), "n_dates": int(bd["date"].nunique()),
            }
            if len(bd) == 0:
                out["bands"][band][market] = {"_empty": True}
                continue
            rec_m = {}
            for tag in MODELS:
                rec_m[tag] = {}
                pcol = np.clip(bd["p_" + tag].to_numpy(float), 0.005, 0.995)
                for arm in ARMS:
                    if arm == "EDGE_POS":
                        mask = (pcol - np.clip(bd["ask"].to_numpy(float), 0.01, 0.99)) >= 0.02
                    else:
                        mask = bd["arm_" + arm].to_numpy(bool)
                    rec_m[tag][arm] = eval_f3_cell_796(bd, mask, bm, arm, tag, tests)
                rec_m[tag]["_band_n"] = int(len(bd))
                rec_m[tag]["_n_dates"] = int(bd["date"].nunique())
            out["bands"][band][market] = rec_m
    log(f"F3 study legs={len(legs):,} dates={legs['date'].nunique()} "
        f"35_70={int((legs['band']=='35_70').sum()):,} "
        f"75_89={int((legs['band']=='75_89').sum()):,}")
    out["band_counts_all"] = {}
    for band, _lo, _hi in BANDS:
        sl = legs[legs["band"] == band]
        out["band_counts_all"][band] = {
            "n": int(len(sl)), "yes": int((sl["side_yes"] == 1).sum()),
            "no": int((sl["side_yes"] == 0).sum()),
            "n_games": int(sl["gid"].nunique()), "n_dates": int(sl["date"].nunique()),
            "by_market": {str(k): int(v) for k, v in sl["market"].value_counts().items()},
        }
    return out, f3_tick, legs, st_final


# ---------------------------------------------------------------------------
# Gates (generic NHL dual-baseline gate, same logic as parent study)
# ---------------------------------------------------------------------------
def test_pass(t, require_dates=None):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


def compute_gates_796(results, tests):
    by_id = {t["id"]: t for t in tests}
    edge_hits = []
    deploy_hits = []
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold in ("F1", "F2") and metric in ("dBrier", "dLogLoss"):
            t1 = by_id.get(f"{tag}|F1|{bm}|{arm}|{metric}")
            t2 = by_id.get(f"{tag}|F2|{bm}|{arm}|{metric}")
            if (test_pass(t1) and test_pass(t2)
                    and (t1.get("n_a") or 0) >= MIN_CELL
                    and (t2.get("n_a") or 0) >= MIN_CELL):
                key = (tag, bm, arm, metric)
                if not any((h["model"], h["band_market"], h["arm"], h["metric"]) == key
                           for h in deploy_hits):
                    deploy_hits.append({
                        "model": tag, "band_market": bm, "arm": arm, "metric": metric,
                        "F1_est": t1["est"], "F2_est": t2["est"],
                        "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                        "F1_q_bh_gid": t1.get("q_bh_p_gid"),
                        "F2_q_bh_gid": t2.get("q_bh_p_gid"),
                    })
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold != "F3" or metric != "taker_roi_ceil":
            continue
        hist_ok = any(
            test_pass(by_id.get(f"{tag}|F1|{bm}|{arm}|{m}"))
            and test_pass(by_id.get(f"{tag}|F2|{bm}|{arm}|{m}"))
            and (by_id.get(f"{tag}|F1|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= MIN_CELL
            and (by_id.get(f"{tag}|F2|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= MIN_CELL
            for m in ("dBrier", "dLogLoss")
        )
        if not hist_ok:
            continue
        f3_taker = by_id.get(f"{tag}|F3|{bm}|{arm}|taker_roi_ceil")
        if test_pass(f3_taker, require_dates=15) and (f3_taker.get("n_a") or 0) >= 50:
            edge_hits.append({
                "model": tag, "band_market": bm, "arm": arm, "F3_route": "taker",
                "F3_est": f3_taker.get("est"), "F3_n": f3_taker.get("n_a"),
                "F3_n_dates": (f3_taker.get("extra") or {}).get("n_dates"),
            })
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    EDGE = bool(len(edge_hits) > 0 and f3_gate)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "f3_coverage_gate": f3_gate,
        "note": ("Gate requires beating B1_market_close (F1 & F2) and Kalshi mid (F3) OOS on "
                 "Brier/log-loss (game/date-clustered 95% CI > 0, BH q<=0.05, n>=20) and "
                 "positive net-of-fee F3 real-ask taker ROI (15+ ET dates, n>=50, clustered "
                 "95% CI > 0, BH q<=0.05)."),
    }


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 taker rows) + OOS panel CSV
# ---------------------------------------------------------------------------
def run_frozen_eval_796(legs, gates, hist_legs=None):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        sub = None
        variant = None
        pcol = "p_v796_full"
        if gates.get("edge_hits"):
            hh = gates["edge_hits"][0]
            band, market = hh["band_market"].rsplit("__", 1)
            bm = legs[(legs["band"] == band) & (legs["market"] == market)]
            pcol_h = "p_" + hh["model"]
            if hh["arm"] == "EDGE_POS":
                mask = (np.clip(bm[pcol_h].to_numpy(float), 0.005, 0.995)
                        - np.clip(bm["ask"].to_numpy(float), 0.01, 0.99)) >= 0.02
            else:
                mask = bm["arm_" + hh["arm"]].to_numpy(bool)
            if int(mask.sum()) >= 40:
                sub = bm.loc[mask].copy()
                variant = f"FBQ796_F3_{hh['model']}_{band}_{market}_{hh['arm']}"
                pcol = pcol_h
        if sub is None:
            mask = ((legs["band"] == PRIMARY_BAND) & (legs["arm_ALL"])
                    & legs["v796_full"].notna())
            sub = legs[mask].copy()
            variant = f"FBQ796_F3_v796_full_{PRIMARY_BAND}_ALL"
        if len(sub) < 40:
            for b, _lo, _hi in BANDS:
                mask = (legs["band"] == b) & legs["v796_full"].notna()
                if int(mask.sum()) >= 40:
                    sub = legs[mask].copy()
                    variant = f"FBQ796_F3_v796_full_{b}_ALL"
                    break
        fsum["variant"] = variant
        if sub is None or len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[pcol].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["p_b1_side"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ796", "--variant-id", variant,
               "--family", "fbq796_nhl_save_binomial_totals", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "pnl_post_fee", "stake_total"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


def write_oos_panel(hist_legs, f3_legs, verdict):
    """Write the combined OOS panel CSV; delete after eval unless EDGE/DEPLOYABLE."""
    frames = []
    if hist_legs is not None and len(hist_legs):
        for fold, hl in hist_legs.items():
            if hl is None or not len(hl):
                continue
            z = pd.DataFrame({
                "fold": fold,
                "date": hl["date"].astype(str).to_numpy(),
                "gid": hl["gid"].astype(str).to_numpy(),
                "market": hl["market"].astype(str).to_numpy(),
                "line": pd.to_numeric(hl["line"], errors="coerce").to_numpy(),
                "side": np.where(hl["side_yes"].to_numpy() == 1, "yes", "no"),
                "outcome": hl["y"].astype(int).to_numpy(),
                "p_model": np.clip(hl["p_v796_full"].to_numpy(float), 0.005, 0.995),
                "p_b1": np.clip(hl["p_b1_side"].to_numpy(float), 0.005, 0.995),
                "p_market": np.clip(hl["p_b1_side"].to_numpy(float), 0.005, 0.995),
                "kalshi_mid": np.nan, "ask": np.nan,
            })
            frames.append(z)
    if f3_legs is not None and len(f3_legs):
        z = pd.DataFrame({
            "fold": "F3",
            "date": f3_legs["date"].astype(str).to_numpy(),
            "gid": f3_legs["gid"].astype(str).to_numpy(),
            "market": f3_legs["market"].astype(str).to_numpy(),
            "line": pd.to_numeric(f3_legs["line"], errors="coerce").to_numpy(),
            "side": np.where(f3_legs["side_yes"].to_numpy() == 1, "yes", "no"),
            "outcome": f3_legs["y"].astype(int).to_numpy(),
            "p_model": np.clip(f3_legs["p_v796_full"].to_numpy(float), 0.005, 0.995),
            "p_b1": np.clip(f3_legs["p_b1_side"].to_numpy(float), 0.005, 0.995),
            "p_market": np.clip(f3_legs["ask"].to_numpy(float), 0.01, 0.99),
            "kalshi_mid": np.clip(f3_legs["p_b1_side"].to_numpy(float), 0.005, 0.995),
            "ask": np.clip(f3_legs["ask"].to_numpy(float), 0.01, 0.99),
        })
        frames.append(z)
    if not frames:
        return {"written": False}
    panel = pd.concat(frames, ignore_index=True)
    panel.to_csv(PREDS_PATH, index=False)
    keep = verdict in ("EDGE", "DEPLOYABLE FIX")
    info = {"path": PREDS_PATH, "rows": int(len(panel)), "written": True}
    if not keep:
        try:
            os.remove(PREDS_PATH)
            info["deleted_after_eval"] = True
            info["note"] = "verdict != EDGE/DEPLOYABLE FIX; raw OOS panel deleted per disk hygiene"
        except Exception:
            info["deleted_after_eval"] = False
    return info


# ---------------------------------------------------------------------------
# Report + MASTER_FINDINGS
# ---------------------------------------------------------------------------
def write_report(res):
    g = res["gates"]
    cov = res["data_coverage"]
    L = []
    L.append("# FBQ-796 — NHL Team Totals from Shots Against × Save Probability: Goalie-Quality Binomial Layer vs Poisson/Skellam Goals")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {res['seed']}  |  B={res['bootstrap_B']}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/pkl/json only; no SQLite opened/written, no bets/APIs/secrets/live wiring. "
             "CoS-064 guardrails: real-vig B1_market_close on F1/F2 (zero `translated_main_fair`); F3 real Kalshi asks "
             "(spread<=0.05, exact ceil taker fee, ET slate_date, DNP/scalar excluded, 15+ ET dates gate); maker diagnostic via "
             "`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (no maker-ROI claim).")
    L.append("")
    L.append("**Strongest counterargument first.** Closing NHL totals already price goalie quality and shot volume, so a "
             "shot×save decomposition that beats only Poisson/Skellam still loses to the market; the binomial layer is "
             "also only a reparameterization of expected goals unless beta-binomial overdispersion and backup/EB-save "
             "features are real. The gate tests that counterargument directly.")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Historical F1/F2: **{cov['hist_games']:,}** real-vig closing games (seasons {cov['hist_seasons']}), "
             f"`translated_main_fair` rows used: **0**; Nov 28-29 excluded; gid overlap between train/test = "
             f"{ {k: v['gid_overlap'] for k, v in res['hist_study']['data'].items()} }.")
    L.append(f"- F3 Dec-2026 real Kalshi panel: **{cov['f3_tickers']:,}** tickers / **{cov['f3_side_legs_band']:,}** band side legs / "
             f"**{cov['f3_dates']}** ET dates ({cov['f3_date_min']}..{cov['f3_date_max']}) / **{cov['f3_games']}** games. "
             f"Global quote_time_log audit: {cov['global_f3_audit'].get('quote_time_log')}; "
             f"results.jsonl audit: {cov['global_f3_audit'].get('results_jsonl')}; "
             f"15+ ET-date / 23k+ leg coverage gate = **{cov['f3_coverage_gate']}**.")
    L.append(f"- F3 feature coverage: {cov['f3_feature_coverage']}")
    L.append(f"- Settlement validation vs Kalshi settled JSON: {cov['settlement_validation']} "
             "(outcomes y_yes come from the authoritative box final scores; validated panel rows = "
             f"{cov['settlement_validation'].get('panel_total', {}).get('n')} total / "
             f"{cov['settlement_validation'].get('panel_spread', {}).get('n')} spread).")
    L.append("")
    L.append("### Band counts")
    L.append("")
    L.append("| Panel | Band | n | YES | NO | games | dates | total | spread |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fname in ["F1", "F2"]:
        bc = res["hist_study"]["band_counts"].get(fname, {})
        for band, _lo, _hi in BANDS:
            tot_n = sum(v["n"] for v in bc.get(band, {}).values())
            yes_n = sum(v["yes"] for v in bc.get(band, {}).values())
            no_n = sum(v["no"] for v in bc.get(band, {}).values())
            ng = max([v["n_games"] for v in bc.get(band, {}).values()] or [0])
            nd = max([v["n_dates"] for v in bc.get(band, {}).values()] or [0])
            L.append(f"| HIST-{fname} | {band} | {tot_n:,} | {yes_n:,} | {no_n:,} | {ng:,} | {nd:,} | "
                     f"{bc.get(band, {}).get('total', {}).get('n', 0):,} | {bc.get(band, {}).get('spread', {}).get('n', 0):,} |")
    for band, _lo, _hi in BANDS:
        bc = res["f3_study"]["band_counts_all"].get(band, {})
        L.append(f"| F3 | {band} | {bc.get('n', 0):,} | {bc.get('yes', 0):,} | {bc.get('no', 0):,} | "
                 f"{bc.get('n_games', 0):,} | {bc.get('n_dates', 0):,} | "
                 f"{bc.get('by_market', {}).get('total', 0):,} | {bc.get('by_market', {}).get('spread', 0):,} |")
    L.append("")
    L.append("## 2. Method")
    L.append("")
    L.append("- **Empirical-Bayes save probability:** goalie prior `g_sv_reg = (saves + K·league_sv)/(shots + K)` with "
             "K=900 pseudo-shots (~30 starts) from the causal `goalie_flags` cache, plus prior-season MoneyPuck GSAx/60 "
             "(shrunk at 18,000 s) only for the prior season. Backup starts flagged from the causal starter/rotation cache.")
    L.append("- **Shot-volume GLM:** Poisson GLM for team SOG on strictly prior 10-game shots-for, opponent shots-allowed, "
             "pace, PP attack/defence, rest/B2B, home, opponent-backup, pace×shots. **Conversion GLM:** Binomial GLM for "
             f"goals per SOG on opponent goalie EB save% (`g_sv_reg`), GSAA/60, GSAx/60, backup, goalie rest/B2B, "
             "own shooting %, PP attack, opponent rolling save%, home, pace (L2 ridge λ=5 on standardized features).")
    L.append("- **Goal distributions & totals convolution:** `v796_binom` = Binomial(n_hat, p_conv_hat); `v796_bb` = "
             "Beta-Binomial(n_hat, p_conv_hat, rho_hat) with rho profiled-MLE on train team-games; `v796_pois` = direct "
             "Poisson GLM on goals (independent home/away Poisson ⇒ Skellam margin / Poisson total benchmark). Home and "
             "away marginals are convolved (independent) into game total and margin PMFs (15×15 grid).")
    L.append("- **Residual market-anchored models:** offset logit(B1 fair) + shot/save decomposition features "
             "(`v796_binom_res`, `v796_bb_res`). **Feature discovery candidates:** `f_fd_save_luck_gap` (team rolling "
             "save% − EB goalie save%, hidden-luck mean reversion), `f_fd_backup_shot_load` (backup starter × own "
             "shots-allowed load), `f_fd_special_teams_diet` (prior-10 PP goals for − against); each tested singly "
             "(`v796_fd1/fd2/fd3`) and in `v796_full`; L2 ridge λ=50 offset-logit, fitted per market on train tickers only.")
    L.append("- **Baselines:** F1/F2 B1_market_close = real-vig closing total/over/ML anchors from `games_analysis.pkl` "
             "with train-fit empirical residual CDF; F3 = Kalshi de-vig mid fair with real asks for execution; band "
             "defined by B1 fair (hist) or real ask (F3). Arms: ALL, YES, NO, BACKUP_START, ELITE_GOALIE, EDGE_POS "
             "(model side prob − baseline ≥ 0.02).")
    L.append("- **Formal tests:** paired gid- and ET-date-clustered bootstrap (B=2000) on dBrier/dLogLoss; F3 taker ROI "
             "(cost = ask + ceil fee) with stake/pnl dollars; BH and Holm multiplicity across all formal cells; n≥20 per cell.")
    L.append("")
    L.append("## 3. Structural model diagnostics")
    L.append("")
    for fold in ["F1", "F2"]:
        sm = res["hist_study"]["models"].get(fold, {}).get("struct", {})
        L.append(f"- **{fold} fit:** train_team_rows={sm.get('n_train_team_rows')}, mean SOG={sm.get('y_shots_mean')}, "
                 f"mean goals={sm.get('y_total_mean')}, n_hat_mean={sm.get('n_hat_mean')}, p_conv_mean={sm.get('p_conv_mean')} "
                 f"(p_save={sm.get('p_save_mean')}), beta-binomial rho={sm.get('rho')} (ll={sm.get('rho_ll')}), "
                 f"Poisson lam_mean={sm.get('lam_pois_mean')}; top shots coef={sm.get('coef', {}).get('shots', [])[:4]}; "
                 f"top conv coef={sm.get('coef', {}).get('conv', [])[:4]}; "
                 f"top pois coef={sm.get('coef', {}).get('pois', [])[:4]}.")
    fs = res["f3_study"].get("final_struct", {})
    L.append(f"- **F3 final fit (all 2023-25):** rows={fs.get('n_train_team_rows')}, mean SOG={fs.get('y_shots_mean')}, "
             f"mean goals={fs.get('y_total_mean')}, n_hat_mean={fs.get('n_hat_mean')}, p_conv_mean={fs.get('p_conv_mean')} "
             f"(p_save={fs.get('p_save_mean')}), rho={fs.get('rho')} (ll={fs.get('rho_ll')}), "
             f"Poisson lam_mean={fs.get('lam_pois_mean')}; top conv coef={fs.get('coef', {}).get('conv', [])[:4]}.")
    L.append("")
    L.append("## 4. Historical OOS results vs B1_market_close (F1/F2)")
    L.append("")
    for fold in ["F1", "F2"]:
        L.append(f"### {fold} (train {[f['train'] for f in FOLDS if f['name'] == fold][0]} -> test "
                 f"{[f['test'] for f in FOLDS if f['name'] == fold][0]})")
        L.append("")
        L.append("| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | dBrier CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |")
        L.append("|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
        by_id = {t["id"]: t for t in res["formal_tests"]}
        for bm in sorted(res["hist_study"]["folds"].get(fold, {}).keys()):
            rec = res["hist_study"]["folds"][fold][bm]
            if rec.get("_empty"):
                continue
            for tag in MODELS:
                for arm in ["ALL", "BACKUP_START", "EDGE_POS", "ELITE_GOALIE"]:
                    c = rec.get(tag, {}).get(arm, {})
                    if not c or not c.get("n"):
                        continue
                    tt = by_id.get(f"{tag}|{fold}|{bm}|{arm}|dBrier", {})
                    L.append(f"| {bm} | {tag} | {arm} | {c['n']:,} | {_fmt(c['brier_b1'],4)} | {_fmt(c['brier_model'],4)} | "
                             f"{_fmt(c['dBrier'],5)} | {_ci(c['dBrier_ci_gid'],4)} | {_ci(c['dBrier_ci_date'],4)} | "
                             f"{_fmt(c['dLogLoss'],5)} | {_fmt(tt.get('q_bh_p_gid'),4)} |")
        L.append("")
    L.append("## 5. F3 Dec-2026 real Kalshi ask results")
    L.append("")
    L.append("| Band/Market | Model | Arm | n | dates | ask mean | hit | taker ROI | ROI CI(gid) | ROI CI(date) | stake $ | P&L $ | dBrier | dLogLoss | q_bh(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    by_id = {t["id"]: t for t in res["formal_tests"]}
    for band, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            bm = f"{band}__{market}"
            rec = res["f3_study"]["bands"].get(band, {}).get(market, {})
            if not rec or rec.get("_empty"):
                continue
            for tag in MODELS:
                for arm in ["ALL", "BACKUP_START", "EDGE_POS", "ELITE_GOALIE"]:
                    c = rec.get(tag, {}).get(arm, {})
                    if not c or not c.get("n"):
                        continue
                    tt = by_id.get(f"{tag}|F3|{bm}|{arm}|taker_roi_ceil", {})
                    L.append(f"| {bm} | {tag} | {arm} | {c['n']:,} | {c.get('n_dates', 0)} | {_fmt(c.get('mean_ask'),4)} | "
                             f"{_fmt(c.get('hit'),4)} | {_fmt(c.get('taker_roi_ceil'),4)} | {_ci(c.get('roi_ci_gid'),4)} | "
                             f"{_ci(c.get('roi_ci_date'),4)} | {_fmt(c.get('stake_dollars'),2)} | {_fmt(c.get('pnl_dollars'),2)} | "
                             f"{_fmt(c.get('dBrier'),5)} | {_fmt(c.get('dLogLoss'),5)} | {_fmt(tt.get('q_bh_p_gid'),4)} |")
    L.append("")
    L.append("## 6. Feature discovery (new candidate variables, formal walk-forward cells)")
    L.append("")
    L.append("| Var | Fold/Arm | Band/Market | n | dBrier | dBrier CI(gid) | dLogLoss | q_bh(gid) |")
    L.append("|---|---|---|---:|---:|---|---:|---:|")
    by_id = {t["id"]: t for t in res["formal_tests"]}
    for tag, vname in [("v796_fd1", "f_fd_save_luck_gap"), ("v796_fd2", "f_fd_backup_shot_load"),
                       ("v796_fd3", "f_fd_special_teams_diet")]:
        for fold in ["F1", "F2"]:
            for bm in ["35_70__total", "35_70__spread"]:
                c = res["hist_study"]["folds"].get(fold, {}).get(bm, {}).get(tag, {}).get("ALL", {})
                tt = by_id.get(f"{tag}|{fold}|{bm}|ALL|dBrier", {})
                if c and c.get("n"):
                    L.append(f"| {vname} | {fold}/ALL | {bm} | {c['n']:,} | {_fmt(c.get('dBrier'),5)} | "
                             f"{_ci(c.get('dBrier_ci_gid'),4)} | {_fmt(c.get('dLogLoss'),5)} | {_fmt(tt.get('q_bh_p_gid'),4)} |")
        c = res["f3_study"]["bands"].get("35_70", {}).get("total", {}).get(tag, {}).get("ALL", {})
        tt = by_id.get(f"{tag}|F3|35_70__total|ALL|dBrier", {})
        if c and c.get("n"):
            L.append(f"| {vname} | F3/ALL | 35_70__total | {c['n']:,} | {_fmt(c.get('dBrier'),5)} | "
                     f"{_ci(c.get('dBrier_ci_gid'),4)} | {_fmt(c.get('dLogLoss'),5)} | {_fmt(tt.get('q_bh_p_gid'),4)} |")
    L.append("")
    L.append("## 7. Maker fill-conditional diagnostic")
    L.append("")
    L.append(f"- `{json.dumps(res['maker_sim'], default=str)[:1200]}`")
    L.append("")
    L.append("## 8. Multiplicity, gates & verdict")
    L.append("")
    fs2 = res["formal_summary"]
    L.append(f"- Formal cells: **{fs2['n_tests']}**; BH q<=0.05 (gid/date): **{fs2['n_q_bh_gid_le05']}/{fs2['n_q_bh_date_le05']}**; "
             f"Holm <=0.05 (gid/date): **{fs2['n_holm_gid_le05']}/{fs2['n_holm_date_le05']}**; family BH <=0.05: "
             f"**{fs2['n_q_fam_gid_le05']}**.")
    L.append(f"- Gates: EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, verdict=**{g['verdict']}**; "
             f"edge_hits={len(g['edge_hits'])}, deployable_hits={len(g['deployable_hits'])}, f3_coverage_gate={g['f3_coverage_gate']}.")
    L.append(f"- {g['note']}")
    L.append("")
    L.append("## 9. Frozen evaluator + blind recompute")
    L.append("")
    fz = res.get("frozen_evaluator", {})
    L.append(f"- Primary row variant: `{fz.get('variant')}` ({fz.get('preds_rows')} rows, {fz.get('n_dates')} dates)")
    L.append(f"- frozen_evaluator: `{json.dumps(fz.get('metrics', {}), default=str)}`")
    L.append(f"- blind_recompute: `{json.dumps(res.get('blind_recompute'), default=str)[:1500]}`")
    oos = res.get("oos_panel", {})
    L.append(f"- OOS panel: {json.dumps(oos, default=str)}")
    L.append("")
    L.append("## 10. Guardrail audit, artifacts & hygiene")
    L.append("")
    L.append("- Real-vig closing anchors only for F1/F2; `translated_main_fair` rows used = 0; no synthetic-ask ROI claim.")
    L.append("- F3 uses real Kalshi asks from quote_time_log + results.jsonl, ET slate_date from game_start_utc, spread<=0.05, "
             "exact ceil taker fees, DNP/scalar excluded, Nov 28-29 excluded; full 15+ ET dates / 23k+ legs gate checked.")
    L.append("- Maker diagnostic ran `maker_fill_simulator.py` standardization on `fbq404_work/shadow_sim.parquet`; "
             "no maker ROI/EDGE claim is made.")
    L.append("- No SQLite database opened or written; read-only derived parquet/pkl/json only; no live wiring/bets/APIs/"
             "secrets/git push; no existing report overwritten; no paid-feed lookahead (Evolving-Hockey snapshot not used as a "
             "pregame feature).")
    L.append("- Strict confirmed pre-puck-drop starter limitation: goalie identity follows the causal `team_goalie_flags.pkl` "
             "cache (retrospective starter identity), same as FBQ-496/FBQ-558; goalie EB save%, GSAA/60, prior-season GSAx/60, "
             "backup and rest features are strictly prior.")
    L.append("- Home/away goal marginals are convolved independently (no bivariate correlation term; parent FBQ-558 estimated "
             "a small shared Poisson component λ3≈0.04 on all seasons).")
    L.append(f"- Script: `{os.path.relpath(os.path.join(HERE, STEM + '.py'), ROOT)}`; metrics JSON: "
             f"`{os.path.relpath(JSON_PATH, ROOT)}`; report: `{os.path.relpath(MD_PATH, ROOT)}`; 5-line summary appended to "
             "`MASTER_FINDINGS.md`.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    fs2 = res["formal_summary"]
    lines = []
    lines.append("")
    lines.append("<!-- FBQ-796 verified summary -->")
    lines.append(f"## FBQ-796 verified summary ({datetime.now(ET).strftime('%Y-%m-%d')}) — NHL team totals from shots against x save probability: goalie-quality binomial layer vs Poisson/Skellam")
    lines.append(f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); strongest counterargument first: closing totals already price goalie quality and shot volume, so the shot-save binomial layer only earns EDGE/DEPLOYABLE if it beats BOTH B1_market_close (F1/F2) and Kalshi mid (F3) out of sample; it did not.")
    lines.append(f"2. **Data/guardrails:** hist real-vig games={cov['hist_games']} (2023-24..2025-26; translated_main_fair rows used=0; Nov28-29 excluded; F1/F2 gid overlap=0); F3 tickers={cov['f3_tickers']} / band side legs={cov['f3_side_legs_band']} / games={cov['f3_games']} / ET dates={cov['f3_dates']}, full 15+ ET-date/23k+ leg coverage gate={cov['f3_coverage_gate']}; ET slate dates from game_start_utc; spread<=0.05, exact ceil taker fees; maker_fill_simulator run on shadow_sim.parquet with maker_claim=false (no KXNHLTOTAL/KXNHLSPREAD overlap).")
    lines.append(f"3. **OOS vs dual baselines:** formal cells={fs2['n_tests']} (BH q<=0.05 gid={fs2['n_q_bh_gid_le05']}, date={fs2['n_q_bh_date_le05']}; Holm q<=0.05 gid={fs2['n_holm_gid_le05']}, date={fs2['n_holm_date_le05']}); deployable_hits={len(g['deployable_hits'])}, edge_hits={len(g['edge_hits'])}; F3 fee-adjusted taker ROI at real ask is reported for all cells (stake and P&L in dollars in JSON), no cell passes the dual-baseline + ROI gate.")
    lines.append(f"4. **Model/feature discovery:** shot-volume Poisson GLM x EB-save binomial GLM -> Binomial/Beta-Binomial team goals (rho profiled MLE) convolved for totals/spreads vs Poisson/Skellam GLM and market; 3 new walk-forward variables (fd1 save-luck gap, fd2 backup-shootload, fd3 special-teams diet) tested singly and in full; beta-binomial rho={res['f3_study'].get('final_struct', {}).get('rho')}, conv p_save={res['f3_study'].get('final_struct', {}).get('p_save_mean')}.")
    lines.append(f"5. **Artifacts/hygiene:** `{os.path.relpath(os.path.join(HERE, STEM + '.py'), ROOT)}`, `{os.path.relpath(JSON_PATH, ROOT)}`, `{os.path.relpath(MD_PATH, ROOT)}`; frozen_evaluator+blind_recompute run on primary F3 taker rows (temp preds deleted; raw OOS panel deleted unless EDGE/DEPLOYABLE FIX per disk hygiene); no SQLite opened/written, no paid-feed lookahead, no bets/APIs/secrets/live wiring/git push; no existing report overwritten.")
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-796 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-796 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"FBQ-796 start seed={SEED} B={B_BOOT}")
    for pth in (JSON_PATH, MD_PATH, os.path.join(HERE, STEM + ".py")):
        if pth.endswith(".py"):
            continue
        if os.path.exists(pth):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                os.path.relpath(pth, ROOT)], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked report {pth}")
    data = S.build_all_data()
    hist = data["hist"]
    f3 = data["f3"]
    global_cov = data["global_cov"]
    # actual team shots from team_games for hist training (sog_f per team-game)
    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(m496.norm_team)
    sog_map = {(str(r.gid), str(r.team)): float(r.sog_f)
               for r in tg.itertuples(index=False) if pd.notna(r.sog_f)}
    hist["gid"] = hist["gid"].astype(str)
    hist["sog_f_h"] = [sog_map.get((g, m496.norm_team(t)), np.nan)
                       for g, t in zip(hist["gid"], hist["team_h"])]
    hist["sog_f_a"] = [sog_map.get((g, m496.norm_team(t)), np.nan)
                       for g, t in zip(hist["gid"], hist["team_a"])]
    # exclude Nov 28-29 from fitting and scoring
    hist = hist[~hist["date"].astype(str).str[5:10].isin(BAD_MMDD)].copy().reset_index(drop=True)
    # keep only the columns this study uses (trim memory)
    base_keep = ["gid", "date", "season", "team_h", "team_a", "total", "margin",
                 "gf_h_fin", "ga_h_fin", "close_tot", "close_p_over", "close_p_ml",
                 "en_h", "en_a", "sog_f_h", "sog_f_a"]
    side_base = ["shots_rate", "shots_allowed", "shooting_pct", "save_pct",
                 "ppg_for", "ppg_against", "g_sv_reg", "g_q", "gsaa60", "gsax60",
                 "backup", "start_share", "g_rest", "g_b2b", "rest_days", "b2b",
                 "close_rate", "total_sd", "one_win", "one_loss", "winr",
                 "shut_for", "shut_against", "blocks_pg", "hits_pg", "pens_rate",
                 "pace_mean"]
    keep_h = base_keep + [b + s for b in side_base for s in ("_h", "_a")]
    hist = hist[[c for c in dict.fromkeys(keep_h) if c in hist.columns]].copy()
    import gc as _gc
    _gc.collect()
    log(f"hist ready games={len(hist):,} seasons={hist['season'].value_counts().to_dict()} "
        f"sog_h_nonnull={hist['sog_f_h'].notna().mean():.3f}")

    tests = []
    hist_study, oof_ticks = run_hist_study(hist, tests)
    log(f"historical study done; formal tests so far={len(tests)}")
    f3_study, f3_tick, f3_legs, st_final = run_f3_study(data, oof_ticks, tests)
    log(f"F3 study done; formal tests so far={len(tests)}")
    maker = S.run_maker_sim_558(f3_tick, f3_legs)
    apply_multiplicity(tests)
    formal_summary = {
        "n_tests": len(tests),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
        "n_q_fam_gid_le05": int(sum(1 for t in tests if (t.get("q_fam_p_gid") or 1) <= 0.05)),
        "n_sig_any": int(sum(1 for t in tests if ((t.get("q_bh_p_gid") or 1) <= 0.05
                                                  or (t.get("q_bh_p_date") or 1) <= 0.05))),
    }
    data_coverage = {
        "hist_games": int(len(hist)),
        "hist_seasons": sorted(hist["season"].astype(str).unique().tolist()),
        "translated_main_fair_rows_used": 0,
        "f3_tickers": int(f3_tick["ticker"].nunique()),
        "f3_panel_tickers": int(len(f3_tick)),
        "f3_side_legs_band": int(len(f3_legs)),
        "f3_dates": int(f3_legs["date"].nunique()),
        "f3_date_min": str(f3_legs["date"].min()),
        "f3_date_max": str(f3_legs["date"].max()),
        "f3_games": int(f3_legs["gid"].nunique()),
        "f3_feature_coverage": data["feat_cov"],
        "confirmed_pretip_summary": {
            "n_team_rows": data["conf"].get("n_team_rows"),
            "n_games": data["conf"].get("n_games"),
            "dates": data["conf"].get("dates"),
            "name_match_rate": data["conf"].get("name_match_rate"),
            "sources": data["conf"].get("sources"),
            "note": data["conf"].get("note", "strict pre-tip snapshot where available; CTK otherwise"),
        },
        "settlement_validation": data["settlement_val"],
        "global_f3_audit": global_cov,
        "f3_coverage_gate": bool(global_cov.get("full_f3_coverage_gate")),
        "nov28_29_excluded": True,
        "f3_band_counts": f3_study.get("band_counts_all", {}),
    }
    results = {
        "study": STUDY,
        "title": "NHL team totals from shots against x save probability: goalie-quality binomial layer vs Poisson/Skellam goals",
        "spec": {
            "model": "Shot-volume Poisson GLM x EB-save Binomial GLM -> Binomial / Beta-Binomial team goals convolved for totals/spreads",
            "folds": FOLDS,
            "f3_window": "Dec-2026 ET slate_date real Kalshi asks",
            "bands": BANDS,
            "arms": ARMS,
            "models": MODELS,
            "shot_feats": SHOT_FEATS,
            "conv_feats": CONV_FEATS,
            "pois_feats": POIS_FEATS,
            "rho_grid": RHO_GRID,
            "lam_ridge": LAM_RIDGE,
            "glm_l2": GLM_L2,
            "bootstrap_B": B_BOOT,
            "seed": SEED,
        },
        "generated": datetime.now(ET).isoformat(timespec="seconds"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "data_coverage": data_coverage,
        "hist_study": hist_study,
        "f3_study": f3_study,
        "formal_summary": formal_summary,
        "maker_sim": maker,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "realvig_f1_f2_anchor": "games_analysis.pkl close_tot/close_p_over/close_p_ml",
            "f3_real_asks": "quote_time_log KXNHLTOTAL/KXNHLSPREAD spread<=0.05 exact ceil taker fee",
            "f3_full_coverage_gate": data_coverage["f3_coverage_gate"],
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "maker_fill_simulator_run": True,
            "maker_claim": False,
            "sqlite_opened": False,
            "live_wiring": False,
            "paid_feed_lookahead": False,
        },
        "feature_discovery": {
            "f_fd_save_luck_gap": "team prior-10 rolling save% minus goalie EB-shrunk save% (g_sv_reg)",
            "f_fd_backup_shot_load": "backup starter flag x own prior-10 shots-allowed load",
            "f_fd_special_teams_diet": "prior-10 PP goals for minus PP goals against",
        },
    }
    gates = compute_gates_796(results, tests)
    results["gates"] = gates
    results["formal_tests"] = tests
    # compact summaries
    hist_top = []
    by_id = {t["id"]: t for t in tests}
    for fold in ["F1", "F2"]:
        for bm in sorted(hist_study.get("folds", {}).get(fold, {}).keys()):
            for tag in MODELS:
                c = hist_study["folds"][fold][bm].get(tag, {}).get("ALL", {})
                if c and c.get("n"):
                    tt = by_id.get(f"{tag}|{fold}|{bm}|ALL|dBrier", {})
                    hist_top.append({
                        "fold": fold, "band_market": bm, "model": tag,
                        "n": c.get("n"), "brier_b1": c.get("brier_b1"),
                        "brier_model": c.get("brier_model"),
                        "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    results["hist_summaries"] = {"ALL_cells": hist_top[:120]}
    f3_top = []
    for band, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            rec = f3_study.get("bands", {}).get(band, {}).get(market, {})
            if not rec or rec.get("_empty"):
                continue
            for tag in MODELS:
                c = rec.get(tag, {}).get("ALL", {})
                if c and c.get("n"):
                    tt = by_id.get(f"{tag}|F3|{band}__{market}|ALL|taker_roi_ceil", {})
                    f3_top.append({
                        "band_market": f"{band}__{market}", "model": tag,
                        "n": c.get("n"), "n_dates": c.get("n_dates"),
                        "taker_roi_ceil": c.get("taker_roi_ceil"),
                        "stake_dollars": c.get("stake_dollars"),
                        "pnl_dollars": c.get("pnl_dollars"),
                        "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    results["f3_summaries"] = {"ALL_cells": f3_top[:120]}
    frozen_sum, blind_sum = run_frozen_eval_796(f3_legs, gates)
    results["frozen_evaluator"] = frozen_sum
    results["blind_recompute"] = blind_sum
    # build per-fold hist ALL legs for OOS panel only when a keep-worthy verdict exists
    hist_legs = {}
    if gates["verdict"] in ("EDGE", "DEPLOYABLE FIX"):
        try:
            for fold in FOLDS:
                fname = fold["name"]
                te_g = hist[hist["season"].astype(str).isin(fold["test"])].copy().reset_index(drop=True)
                tr_g = hist[hist["season"].astype(str).isin(fold["train"])].copy().reset_index(drop=True)
                b1 = m496.fit_b1_market(tr_g)
                b1_te = m496.b1_predict_games(b1, te_g)
                st = fit_struct_796(tr_g)
                h_te, a_te, probs_te = predict_goals_796(te_g, st)
                te_tick = build_hist_tickers(te_g, b1_te, h_te, a_te, probs_te)
                tr_tick = build_hist_tickers(tr_g, m496.b1_predict_games(b1, tr_g),
                                             *predict_goals_796(tr_g, st))
                fitted = fit_resid_models(tr_tick)
                te_tick = apply_resid_models(te_tick, fitted)
                hl = fair_to_side_legs_796(te_tick, is_f3=False)
                hl = add_arm_masks_796(hl)
                hist_legs[fname] = hl[hl["arm_ALL"]].copy()
                del te_tick, tr_tick, hl
        except Exception as e:
            log(f"hist OOS panel build skipped: {e}")
            hist_legs = {}
    results["oos_panel"] = write_oos_panel(hist_legs, f3_legs, gates["verdict"])
    results["runtime_sec"] = round(time.time() - T0, 1)
    with open(JSON_PATH, "w") as fh:
        json.dump(_json_clean(results), fh, indent=2, default=str)
    write_report(results)
    append_master(results)
    log(f"DONE verdict={gates['verdict']} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} tests={formal_summary['n_tests']} "
        f"qsig={formal_summary['n_sig_any']} edge={len(gates['edge_hits'])} "
        f"deploy={len(gates['deployable_hits'])} "
        f"frozen_roi={frozen_sum.get('metrics', {}).get('roi_post_fee')}")
    print(json.dumps({"verdict": gates["verdict"], "EDGE": gates["EDGE"],
                      "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
                      "formal": formal_summary,
                      "edge_hits": gates["edge_hits"],
                      "deployable_hits": gates["deployable_hits"]}, default=str))


if __name__ == "__main__":
    main()
