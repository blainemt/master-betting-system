#!/usr/bin/env python3
"""FBQ-558: NHL Zero-Inflated Skellam & Bivariate-Poisson Goal Model
(Elite Goalie Shutout Mass + Empty-Net Right Tail) on KXNHLTOTAL/SPREAD.

Research only. Zero live wiring, zero bets/API calls, no credential reads, no
SQLite writes (this study opens NO SQLite at all; quote_time_log parquet and
derived parquet/pkl/json only). All new files stay under research/freebuff_runs/.

Model (causal, expanding walk-forward):
  * Team non-empty-net goals B_t ~ Zero-Inflated Poisson(lam_t, pi_t), fitted
    by ridge-regularized ZIP MLE on historical team-game rows (train seasons
    only). lam_t is a log-linear attack/defense/pace/rest/PP model; pi_t is the
    shutout point-mass logit driven by opponent elite-goalie quality
    (prior SV%, GSAA/60, prior-season GSAx/60, backup flag), opponent shot
    suppression / shutout tendency, and own finishing/drought features.
  * Empty-net jump: E_t ~ (1-q_t) delta0 + q_t [w1 delta1 + w2 delta2],
    q_t = logistic(features incl. expected margin, one-goal-win rate, close-game
    rate, rest; fitted on historical actual en_gf>0 from team_games.pkl);
    Y_t = B_t + E_t (empty-net +1/+2 right tail).
  * Joint home/away goals: zero-inflation mixture over active-inactive sides and
    a bivariate Poisson shared component lambda3 (Cov(B_h,B_a)=lambda3) for the
    both-active branch; then independent empty-net jump convolution.
  * All total/spread rung probabilities come from the resulting joint PMF grid.

Benchmarks:
  * F1/F2 (2023-24 -> 2024-25; 2023-24..2024-25 -> 2025-26): strictly
    B1_market_close = real-vig closing total/over/ML anchors from
    research/nhl_factors/games_analysis.pkl, market-anchored empirical residual
    distribution fit on train seasons only (shared FBQ-496 builder). Zero
    translated_main_fair rows; zero synthetic fair==ask rows.
  * F3 (Dec-2026, full 15+ ET slate_date quote_time_log + results.jsonl):
    real Kalshi asks (spread<=0.05, both sides valid, exact ceil taker fee,
    DNP/unmatched excluded). ET slate_date from game_start_utc -> America/New_York;
    Nov 28-29 excluded.
  * Head-to-head residual models use offset logit(B1_market_close / F3 mid) and
    add structural PMF edge, elite-goalie shutout-mass, empty-net-tail and
    t2735u creative features. Raw structural PMF model (v558_pmf) is also tested
    directly. B1_cont Gaussian contrast is never a gate baseline.
  * Any maker diagnostic runs maker_fill_simulator.py against
    fbq404_work/shadow_sim.parquet (strict min ask <= L pre-tip; no maker claim
    if zero KXNHLTOTAL/KXNHLSPREAD overlap).

Multiplicity / inference: B=2000 game- and ET-date-clustered bootstrap, BH and
Holm correction across all formal cells; n>=20 per formal cell.

Notes:
  * Reuses existing read-only data-builder helpers from FBQ-496 / FBQ-463 and
    maker_fill_simulator.py (no edits to those files; no heavy output dumps).
  * Local compute only (Python + NumPy + SciPy + pandas + DuckDB via shared
    FBQ-496 F3 parquet query); compact JSON/Markdown printed/saved.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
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
from scipy.stats import poisson

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq558_nhl_zero_inflated_poisson_skellam_shutout_alt_totals"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FBQ496_PATH = os.path.join(HERE, "fbq496_nhl_goalie_gsax_backup_shock_alt_totals_spreads.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl")
TMP_PREDS = os.path.join(HERE, "_fbq558_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq558_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq558_tmp_claim.json")

STUDY = "FBQ-558"
SEED = 5582026
B_BOOT = int(os.environ.get("FBQ558_B", "2000"))
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
BAD_MMDD = {"11-28", "11-29"}
MIN_CELL = 20

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
SPREAD_LINES = [1.5, 2.5]
BANDS = [("35_70", 0.35, 0.7000001), ("75_89", 0.75, 0.8900001)]
PRIMARY_BAND = "35_70"
MODELS = ["v558_pmf", "v558_goalie", "v558_en", "v558_full"]
RESID_TAGS = ["v558_goalie", "v558_en", "v558_full"]
ARMS = ["ALL", "YES", "NO", "ELITE_GOALIE", "SHUTOUT_HIGH", "EN_HIGH", "EDGE_POS"]
GRID_N = 18
LAM_RIDGE = 50.0
ZIP_L2 = 2.0

# Pre-tip feature lists for the structural goal model.
LAM_FEATS = [
    "t_shots", "t_sh_pct", "t_ppg_for", "opp_shots_allowed", "opp_save_pct",
    "opp_ppg_against", "opp_g_sv", "opp_g_q", "opp_gsaa60", "opp_gsax60",
    "opp_backup", "t_rest", "t_b2b", "game_pace", "home",
    "shot_edge", "save_edge", "ppg_edge", "b2b_x_att", "pace_x_shots",
]
PI_FEATS = [
    "opp_g_sv", "opp_g_q", "opp_gsaa60", "opp_gsax60", "opp_save_pct",
    "opp_shots_allowed", "opp_shutagainst", "t_sh_pct", "t_shots",
    "t_shutfor", "t_ppg_for", "t_rest", "t_b2b", "game_pace", "home",
    "goalie_x_close", "t_close", "save_edge",
]
Q_FEATS = [
    "pred_margin", "t_oneg", "t_onel", "t_close", "t_winr", "home",
    "t_rest", "game_pace", "t_b2b",
]

FEATURE_SETS = {
    "total": {
        "v558_goalie": ["f_pmf_edge", "f_goalie_elite", "f_pi_sum",
                        "f_goalie_x_shutout", "f_shut_for_mean"],
        "v558_en": ["f_pmf_edge", "f_q_sum", "f_en_proxy", "f_en_x_pi",
                    "f_lam_total_gap"],
        "v558_full": ["f_pmf_edge", "f_goalie_elite", "f_pi_sum",
                      "f_goalie_x_shutout", "f_shut_for_mean", "f_q_sum",
                      "f_en_proxy", "f_en_x_pi", "f_lam_total_gap",
                      "f_pi_diff", "f_lam_margin_abs", "f_save_edge_sum",
                      "f_ppg_edge_sum", "f_pace"],
    },
    "spread": {
        "v558_goalie": ["f_pmf_edge", "f_goalie_edge", "f_pi_team", "f_pi_opp",
                        "f_pi_diff_team", "f_goalie_x_close_team"],
        "v558_en": ["f_pmf_edge", "f_q_team", "f_q_opp", "f_en_proxy_team",
                    "f_en_x_pi", "f_lam_margin"],
        "v558_full": ["f_pmf_edge", "f_goalie_edge", "f_pi_team", "f_pi_opp",
                      "f_pi_diff_team", "f_goalie_x_close_team", "f_q_team",
                      "f_q_opp", "f_en_proxy_team", "f_en_x_pi",
                      "f_lam_margin", "f_pi_sum", "f_q_sum",
                      "f_save_edge_team", "f_ppg_edge_team", "f_rest_diff",
                      "f_lam_total_gap", "f_pace"],
    },
}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m496 = _load("fbq496_mod", FBQ496_PATH)
sim = _load("maker_fill_simulator", SIM_PATH)
safe = m496.safe
fee_taker_ceil = m496.fee_taker_ceil
boot_mean = m496.boot_mean
boot_ratio = m496.boot_ratio
add_formal = m496.add_formal
apply_multiplicity = m496.apply_multiplicity
_json_clean = m496._json_clean
_fmt = m496._fmt
_ci = m496._ci
fit_offset_logit = m496.fit_offset_logit
predict_offset_logit = m496.predict_offset_logit


# ---------------------------------------------------------------------------
# Extra causal rolling features (window=10, strictly prior team games)
# ---------------------------------------------------------------------------
EXTRA_KEYS = ["one_win", "one_loss", "close", "winr", "shut_for", "shut_against"]


def extra_rolling(team_df, window=10):
    x = team_df.copy()
    x["date_dt"] = pd.to_datetime(x["date"], errors="coerce")
    x["gid"] = x["gid"].astype(str)
    x["team"] = x["team"].map(m496.norm_team) if "team" in x.columns else x["team"]
    x = x.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    for c in ["gf", "ga"]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    out = {k: np.full(len(x), np.nan) for k in EXTRA_KEYS}
    gfA = x["gf"].to_numpy(float)
    gaA = x["ga"].to_numpy(float)
    for _, idx in x.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            if len(sl) == 0:
                continue
            gf = gfA[sl]
            ga = gaA[sl]
            mg = gf - ga
            out["one_win"][ii] = float(np.mean((gf > ga) & (np.abs(mg) == 1)))
            out["one_loss"][ii] = float(np.mean((gf < ga) & (np.abs(mg) == 1)))
            out["close"][ii] = float(np.mean(np.abs(mg) <= 1))
            out["winr"][ii] = float(np.mean(gf > ga))
            out["shut_for"][ii] = float(np.mean(gf == 0))
            out["shut_against"][ii] = float(np.mean(ga == 0))
    for k, v in out.items():
        x[k] = v
    return x


def merge_extra(df, team_cols, map_df):
    mp = {(str(r.gid), str(r.team)): tuple(getattr(r, k) for k in EXTRA_KEYS)
          for r in map_df.itertuples(index=False)}
    gid = df["gid"].astype(str).to_numpy()
    for sfx, tc in team_cols:
        tm = df[tc].map(m496.norm_team).astype(str).to_numpy()
        vals = [mp.get((g, t), (np.nan,) * len(EXTRA_KEYS)) for g, t in zip(gid, tm)]
        for j, k in enumerate(EXTRA_KEYS):
            df[f"{k}_{sfx}"] = [v[j] for v in vals]
    return df


# ---------------------------------------------------------------------------
# Structural ZIP + empty-net jump model
# ---------------------------------------------------------------------------
def team_rows(games, has_target=True):
    """Expand game-level frame to two team-game rows (home then away block)."""
    g = games.reset_index(drop=True)
    if "home_score" in g.columns and "away_score" in g.columns:
        home_scores = pd.to_numeric(g["home_score"], errors="coerce").to_numpy(float)
        away_scores = pd.to_numeric(g["away_score"], errors="coerce").to_numpy(float)
    else:
        home_scores = pd.to_numeric(g["gf_h_fin"], errors="coerce").to_numpy(float)
        away_scores = pd.to_numeric(g["ga_h_fin"], errors="coerce").to_numpy(float)
    blocks = []
    for sfx, osfx, scores in [("h", "a", home_scores), ("a", "h", away_scores)]:
        z = pd.DataFrame(index=g.index)
        z["gid"] = g["gid"].astype(str)
        z["date"] = g["date"].astype(str) if "date" in g.columns else ""
        z["season"] = g["season"].astype(str) if "season" in g.columns else ""
        z["team"] = g["team_" + sfx].astype(str) if ("team_" + sfx) in g.columns else g["team_h"].astype(str)
        z["opp"] = g["team_" + osfx].astype(str) if ("team_" + osfx) in g.columns else g["team_a"].astype(str)
        z["home"] = 1.0 if sfx == "h" else 0.0
        z["y_total"] = scores
        if ("en_" + sfx) in g.columns:
            z["y_en"] = pd.to_numeric(g["en_" + sfx], errors="coerce").fillna(0).to_numpy(float)
        else:
            z["y_en"] = 0.0

        def col(c, default=np.nan):
            if c in g.columns:
                return pd.to_numeric(g[c], errors="coerce").to_numpy(float)
            return np.full(len(g), default, dtype=float)

        z["t_shots"] = col(f"shots_rate_{sfx}")
        z["t_sh_pct"] = col(f"shooting_pct_{sfx}")
        z["t_ppg_for"] = col(f"ppg_for_{sfx}")
        z["opp_shots_allowed"] = col(f"shots_allowed_{osfx}")
        z["opp_save_pct"] = col(f"save_pct_{osfx}")
        z["opp_ppg_against"] = col(f"ppg_against_{osfx}")
        z["opp_g_sv"] = col(f"g_sv_reg_{osfx}")
        z["opp_g_q"] = col(f"g_q_{osfx}")
        z["opp_gsaa60"] = col(f"gsaa60_{osfx}")
        z["opp_gsax60"] = col(f"gsax60_{osfx}")
        z["opp_backup"] = col(f"backup_{osfx}")
        z["opp_start_share"] = col(f"start_share_{osfx}")
        z["t_rest"] = col(f"rest_days_{sfx}")
        z["t_b2b"] = col(f"b2b_{sfx}")
        z["t_close"] = col(f"close_rate_{sfx}")
        z["t_total_sd"] = col(f"total_sd_{sfx}")
        z["t_oneg"] = col(f"one_win_{sfx}")
        z["t_onel"] = col(f"one_loss_{sfx}")
        z["t_winr"] = col(f"winr_{sfx}")
        z["t_shutfor"] = col(f"shut_for_{sfx}")
        z["opp_shutagainst"] = col(f"shut_against_{osfx}")
        z["game_pace"] = 0.5 * (col(f"pace_mean_{sfx}") + col(f"pace_mean_{osfx}"))
        z["game_total_sd"] = 0.5 * (col(f"total_sd_{sfx}") + col(f"total_sd_{osfx}"))
        z["shot_edge"] = z["t_shots"] * z["opp_shots_allowed"] / 900.0
        z["save_edge"] = z["t_sh_pct"] - z["opp_save_pct"]
        z["goalie_x_close"] = z["opp_gsaa60"] * (z["t_close"] - 0.5)
        z["b2b_x_att"] = z["t_b2b"] * z["t_ppg_for"]
        z["ppg_edge"] = z["t_ppg_for"] - z["opp_ppg_against"]
        z["pace_x_shots"] = z["game_pace"] * (z["t_shots"] + z["opp_shots_allowed"]) / 300.0
        z["y_ne"] = z["y_total"] - z["y_en"] if has_target else np.nan
        blocks.append(z)
    return pd.concat(blocks, ignore_index=True)


def fit_zip(Xtr, Wtr, ytr, l2=ZIP_L2, maxiter=250):
    Xtr = np.asarray(Xtr, float)
    Wtr = np.asarray(Wtr, float)
    mx = np.nanmean(Xtr, axis=0)
    sx = np.nanstd(Xtr, axis=0)
    mx[~np.isfinite(mx)] = 0.0
    sx[~np.isfinite(sx) | (sx < 1e-9)] = 1.0
    mw = np.nanmean(Wtr, axis=0)
    sw = np.nanstd(Wtr, axis=0)
    mw[~np.isfinite(mw)] = 0.0
    sw[~np.isfinite(sw) | (sw < 1e-9)] = 1.0
    Z = np.column_stack([np.ones(len(Xtr)), np.nan_to_num((Xtr - mx) / sx, nan=0.0, posinf=0.0, neginf=0.0)])
    V = np.column_stack([np.ones(len(Wtr)), np.nan_to_num((Wtr - mw) / sw, nan=0.0, posinf=0.0, neginf=0.0)])
    p = Z.shape[1]
    q = V.shape[1]
    y = np.asarray(ytr, float)

    def obj(th):
        beta = th[:p]
        gam = th[p:]
        lam = np.exp(np.clip(Z @ beta, -6.0, 4.0))
        pi = expit(np.clip(V @ gam, -8.0, 8.0))
        a = np.exp(-lam)
        P0 = pi + (1.0 - pi) * a
        ll = np.where(y == 0, np.log(P0 + 1e-12),
                      -lam + y * np.log(lam + 1e-12) - gammaln(y + 1.0) + np.log(1.0 - pi + 1e-12))
        nll = -ll.sum() + 0.5 * l2 * (beta[1:] @ beta[1:] + gam[1:] @ gam[1:])
        gb = Z.T @ np.where(y == 0, -(1.0 - pi) * lam * a / (P0 + 1e-12), y - lam)
        gg = V.T @ np.where(y == 0, pi * (1.0 - pi) * (1.0 - a) / (P0 + 1e-12), -pi)
        gb[1:] += l2 * beta[1:]
        gg[1:] += l2 * gam[1:]
        return nll, -np.concatenate([gb, gg])

    th0 = np.zeros(p + q)
    th0[0] = math.log(max(float(np.nanmean(y)), 0.1))
    th0[p] = -4.0
    res = minimize(obj, th0, method="L-BFGS-B", jac=True,
                   options={"maxiter": maxiter, "maxfun": maxiter * 2})
    return {"mx": mx, "sx": sx, "mw": mw, "sw": sw,
            "beta": res.x[:p], "gam": res.x[p:], "ok": bool(res.success),
            "nit": int(res.nit), "train_ll": float(res.fun)}


def pred_zip(model, X, W):
    X = np.asarray(X, float)
    W = np.asarray(W, float)
    Z = np.column_stack([np.ones(len(X)), np.nan_to_num((X - model["mx"]) / model["sx"], nan=0.0, posinf=0.0, neginf=0.0)])
    V = np.column_stack([np.ones(len(W)), np.nan_to_num((W - model["mw"]) / model["sw"], nan=0.0, posinf=0.0, neginf=0.0)])
    lam = np.exp(np.clip(Z @ model["beta"], -6.0, 4.0))
    pi = expit(np.clip(V @ model["gam"], -8.0, 8.0))
    return lam, pi


def fit_logit_simple(Xtr, ytr, l2=5.0):
    Xtr = np.asarray(Xtr, float)
    mx = np.nanmean(Xtr, axis=0)
    sx = np.nanstd(Xtr, axis=0)
    mx[~np.isfinite(mx)] = 0.0
    sx[~np.isfinite(sx) | (sx < 1e-9)] = 1.0
    Z = np.column_stack([np.ones(len(Xtr)), np.nan_to_num((Xtr - mx) / sx, nan=0.0, posinf=0.0, neginf=0.0)])
    y = np.asarray(ytr, float)

    def obj(w):
        eta = np.clip(Z @ w, -30.0, 30.0)
        pr = expit(eta)
        ll = y * np.log(pr + 1e-12) + (1.0 - y) * np.log(1.0 - pr + 1e-12)
        nll = -ll.sum() + 0.5 * l2 * (w[1:] @ w[1:])
        g = Z.T @ (pr - y)
        g[1:] += l2 * w[1:]
        return nll, g

    res = minimize(obj, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B")
    return {"mx": mx, "sx": sx, "w": res.x}


def pred_logit_simple(model, X):
    X = np.asarray(X, float)
    Z = np.column_stack([np.ones(len(X)), np.nan_to_num((X - model["mx"]) / model["sx"], nan=0.0)])
    return expit(np.clip(Z @ model["w"], -30.0, 30.0))


def fit_struct(train_games):
    tr = team_rows(train_games, has_target=True)
    y_ne = pd.to_numeric(tr["y_ne"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y_ne)
    tr = tr.loc[ok].reset_index(drop=True)
    y_ne = y_ne[ok]
    zipm = fit_zip(tr[LAM_FEATS].to_numpy(float), tr[PI_FEATS].to_numpy(float), y_ne, ZIP_L2)
    lam, pi = pred_zip(zipm, tr[LAM_FEATS].to_numpy(float), tr[PI_FEATS].to_numpy(float))
    tr["lam"] = lam
    tr["pi"] = pi
    lm = tr[tr["home"] == 1].set_index("gid")["lam"]
    la = tr[tr["home"] == 0].set_index("gid")["lam"]
    tr["pred_margin"] = np.where(tr["home"] == 1,
                                 tr["gid"].map(lm) - tr["gid"].map(la),
                                 tr["gid"].map(la) - tr["gid"].map(lm))
    y_en = (pd.to_numeric(tr["y_en"], errors="coerce").fillna(0).to_numpy(float) > 0).astype(float)
    qm = fit_logit_simple(tr[Q_FEATS].to_numpy(float), y_en, l2=5.0)
    q = pred_logit_simple(qm, tr[Q_FEATS].to_numpy(float))
    tr["q"] = q
    en_vals = pd.to_numeric(tr["y_en"], errors="coerce").fillna(0).to_numpy(float)
    en_pos = en_vals[en_vals > 0]
    w1 = float(np.mean(en_pos == 1)) if len(en_pos) > 20 else 0.90
    w1 = float(np.clip(w1, 0.55, 0.98))
    hh = tr[tr["home"] == 1].sort_values("gid")
    aa = tr[tr["home"] == 0].sort_values("gid")
    try:
        cov = float(np.cov(hh["y_ne"].to_numpy(float), aa["y_ne"].to_numpy(float))[0, 1])
    except Exception:
        cov = 0.0
    lam3 = float(np.clip(cov, 0.0, 0.5))
    coef = {
        "lam_coef": sorted([{"feat": f, "coef": safe(c, 6)} for f, c in
                            zip(LAM_FEATS, zipm["beta"][1:])],
                           key=lambda x: abs(x["coef"] or 0), reverse=True)[:10],
        "pi_coef": sorted([{"feat": f, "coef": safe(c, 6)} for f, c in
                           zip(PI_FEATS, zipm["gam"][1:])],
                          key=lambda x: abs(x["coef"] or 0), reverse=True)[:10],
        "q_coef": sorted([{"feat": f, "coef": safe(c, 6)} for f, c in
                          zip(Q_FEATS, qm["w"][1:])],
                         key=lambda x: abs(x["coef"] or 0), reverse=True)[:8],
    }
    return {"zip": zipm, "qm": qm, "w1": w1, "w2": 1.0 - w1, "lam3": lam3,
            "n_train_team_rows": int(len(tr)), "lam_mean": float(lam.mean()),
            "pi_mean": float(pi.mean()), "q_mean": float(q.mean()),
            "zip_ok": zipm["ok"], "zip_nit": zipm["nit"], "coef": coef}


def predict_struct(games, st):
    tr = team_rows(games, has_target=False)
    lam, pi = pred_zip(st["zip"], tr[LAM_FEATS].to_numpy(float), tr[PI_FEATS].to_numpy(float))
    tr["lam"] = lam
    tr["pi"] = pi
    lm = tr[tr["home"] == 1].set_index("gid")["lam"]
    la = tr[tr["home"] == 0].set_index("gid")["lam"]
    tr["pred_margin"] = np.where(tr["home"] == 1,
                                 tr["gid"].map(lm) - tr["gid"].map(la),
                                 tr["gid"].map(la) - tr["gid"].map(lm))
    tr["q"] = pred_logit_simple(st["qm"], tr[Q_FEATS].to_numpy(float))
    h = tr[tr["home"] == 1].reset_index(drop=True)
    a = tr[tr["home"] == 0].reset_index(drop=True)
    fin = pmf_probs(h, a, st["w1"], st["w2"], st["lam3"])
    return h, a, fin


def pmf_probs(h, a, w1, w2, lam3, G=GRID_N):
    N = len(h)
    lamh = h["lam"].to_numpy(float)
    lama = a["lam"].to_numpy(float)
    pih = h["pi"].to_numpy(float)
    pia = a["pi"].to_numpy(float)
    qh = h["q"].to_numpy(float)
    qa = a["q"].to_numpy(float)
    lam3 = max(float(lam3), 1e-4)
    lh = np.maximum(lamh - lam3, 1e-5)
    la = np.maximum(lama - lam3, 1e-5)
    grid = np.arange(G)
    PX = poisson.pmf(grid[None, :], lh[:, None])
    PY = poisson.pmf(grid[None, :], la[:, None])
    ph = poisson.pmf(grid[None, :], lamh[:, None])
    pa = poisson.pmf(grid[None, :], lama[:, None])
    BP = np.zeros((N, G, G))
    for k in range(G):
        pc = float(poisson.pmf(k, lam3))
        if pc <= 1e-15:
            continue
        BP[:, k:, k:] += pc * np.einsum("nh,na->nha", PX[:, :G - k], PY[:, :G - k])
    ah = 1.0 - pih
    aa = 1.0 - pia
    base = (ah[:, None, None] * aa[:, None, None]) * BP
    base[:, :, 0] += ah[:, None] * pia[:, None] * ph
    base[:, 0, :] += pih[:, None] * aa[:, None] * pa
    base[:, 0, 0] += pih * pia
    # Empty-net jump convolution: independent per-team (1-q, q*w1, q*w2)
    fin = np.zeros_like(base)
    eh = [(1.0 - qh), qh * w1, qh * w2]
    ea = [(1.0 - qa), qa * w1, qa * w2]
    for dh in range(3):
        for da in range(3):
            wt = (eh[dh] * ea[da])[:, None, None]
            fin[:, dh:, da:] += wt * base[:, :G - dh, :G - da]
    return fin


def pmf_line_probs(games, h, a, fin, lines_total, lines_spread):
    N = len(h)
    ii, jj = np.meshgrid(np.arange(GRID_N), np.arange(GRID_N), indexing="ij")
    out = {}
    for L in lines_total:
        m = (ii + jj > L).astype(float)
        out[("total", L)] = np.einsum("nha,ha->n", fin, m)
    for L in lines_spread:
        mh = (ii - jj > L).astype(float)
        ma = (jj - ii > L).astype(float)
        out[("spread_home", L)] = np.einsum("nha,ha->n", fin, mh)
        out[("spread_away", L)] = np.einsum("nha,ha->n", fin, ma)
    return out


# ---------------------------------------------------------------------------
# Data builders (reuse shared read-only FBQ-496 pipeline)
# ---------------------------------------------------------------------------
def build_all_data():
    log("building causal goalie flags + moneypuck prior GSAx ...")
    flags = m496.build_goalie_flags()
    mp_map, prior = m496.load_gsax_prior()
    log("building historical NHL games panel (2023-24..2025-26) ...")
    hist = m496.build_hist_games(flags, mp_map, prior)
    hist["gid"] = hist["gid"].astype(str)
    # actual empty-net goals from team_games.pkl (team-game rows; 0/1/2)
    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(m496.norm_team)
    tg["en_gf"] = pd.to_numeric(tg.get("en_gf", 0), errors="coerce").fillna(0.0)
    en_map = {(str(r.gid), str(r.team)): float(r.en_gf) for r in tg.itertuples(index=False)}
    hist["en_h"] = [en_map.get((g, m496.norm_team(t)), 0.0)
                    for g, t in zip(hist["gid"], hist["team_h"])]
    hist["en_a"] = [en_map.get((g, m496.norm_team(t)), 0.0)
                    for g, t in zip(hist["gid"], hist["team_a"])]
    tg_hist = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    xt = extra_rolling(tg_hist)
    hist = merge_extra(hist, [("h", "team_h"), ("a", "team_a")], xt)
    hist["close_tot"] = pd.to_numeric(hist.get("close_tot"), errors="coerce")
    log(f"hist games={len(hist):,} seasons={hist['season'].value_counts().to_dict()} "
        f"en_h mean={hist['en_h'].mean():.3f} en>0={float((hist['en_h']>0).mean()):.3f}")

    log("parsing 2026-27 box scores + F3 Kalshi quote panel ...")
    gm_raw, tg_box = m496.parse_nhl_box()
    qdf, global_cov, _ = m496.build_f3_quote_panel()
    f3, conf, feat_cov = m496.build_f3_panel(qdf, gm_raw, flags, mp_map, prior)
    f3["gid"] = f3["gid"].astype(str)
    settlement_val = m496.validate_settlement(f3, gm_raw)

    # Extra causal rolling for F3 from 2026-27 box team rows (strictly prior)
    tb = tg_box.copy()
    tb["gid"] = tb["gid"].astype(str)
    tb["team"] = tb["team"].map(m496.norm_team)
    tb["season"] = tb["season"].astype(str)
    xtf = extra_rolling(tb)
    f3 = merge_extra(f3, [("h", "team_h"), ("a", "team_a")], xtf)
    # game-level F3 frame
    f3g = f3.sort_values("gid").drop_duplicates("gid").reset_index(drop=True)
    # median total line per game as market main-line reference (real Kalshi)
    main_tot = f3[f3["market"] == "total"].groupby("gid")["line"].median().to_dict()
    f3g["close_tot"] = f3g["gid"].map(main_tot)
    # ensure score columns
    if "home_score" not in f3g.columns:
        f3g["home_score"] = np.nan
        f3g["away_score"] = np.nan
    log(f"F3 tickers={len(f3):,} games={f3g['gid'].nunique()} dates={f3['sd'].nunique()} "
        f"lines_total={sorted(f3.loc[f3['market']=='total','line'].unique().tolist())} "
        f"lines_spread={sorted(f3.loc[f3['market']=='spread','line'].unique().tolist())}")
    return {"flags": flags, "mp_map": mp_map, "prior": prior, "hist": hist,
            "f3": f3, "f3g": f3g, "global_cov": global_cov,
            "conf": conf, "feat_cov": feat_cov,
            "settlement_val": settlement_val}


# ---------------------------------------------------------------------------
# Ticker-level feature engineering
# ---------------------------------------------------------------------------
def _num(df, c, default=np.nan):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce").to_numpy(float)
    return np.full(len(df), default, dtype=float)


def add_ticker_features(df):
    f = df.copy()
    n = len(f)
    fair = np.clip(_num(f, "fair_b1_yes", 0.5), 0.005, 0.995)
    pmf = np.clip(_num(f, "p_pmf_yes", 0.5), 0.005, 0.995)
    f["f_pmf_edge"] = sp_logit(pmf) - sp_logit(fair)
    lam_h = _num(f, "lam_h", 2.8)
    lam_a = _num(f, "lam_a", 2.8)
    pi_h = _num(f, "pi_h", 0.01)
    pi_a = _num(f, "pi_a", 0.01)
    q_h = _num(f, "q_h", 0.18)
    q_a = _num(f, "q_a", 0.18)
    close_tot = _num(f, "close_tot", 6.5)
    close_tot = np.where(np.isfinite(close_tot), close_tot, 6.5)
    gsaa_h = _num(f, "gsaa60_h", 0.0)
    gsaa_a = _num(f, "gsaa60_a", 0.0)
    sv_h = _num(f, "g_sv_reg_h", 0.90)
    sv_a = _num(f, "g_sv_reg_a", 0.90)
    one_h = _num(f, "one_win_h", 0.12)
    one_a = _num(f, "one_win_a", 0.12)
    close_h = _num(f, "close_rate_h", 0.30)
    close_a = _num(f, "close_rate_a", 0.30)
    shut_h = _num(f, "shut_for_h", 0.05)
    shut_a = _num(f, "shut_for_a", 0.05)
    shp_h = _num(f, "shooting_pct_h", 0.10)
    shp_a = _num(f, "shooting_pct_a", 0.10)
    sav_h = _num(f, "save_pct_h", 0.90)
    sav_a = _num(f, "save_pct_a", 0.90)
    ppgf_h = _num(f, "ppg_for_h", 0.6)
    ppgf_a = _num(f, "ppg_for_a", 0.6)
    ppga_h = _num(f, "ppg_against_h", 0.6)
    ppga_a = _num(f, "ppg_against_a", 0.6)
    rest_h = _num(f, "rest_days_h", 3.0)
    rest_a = _num(f, "rest_days_a", 3.0)
    pace = 0.5 * (_num(f, "pace_mean_h", 60.0) + _num(f, "pace_mean_a", 60.0))

    is_total = (f["market"] == "total").to_numpy()
    home_side = pd.to_numeric(f.get("side_is_home", np.nan), errors="coerce").fillna(1.0).to_numpy(float) >= 0.5
    # team-side aligned arrays
    sel = lambda xh, xa: np.where(is_total, 0.5 * (xh + xa), np.where(home_side, xh, xa))
    sel_o = lambda xh, xa: np.where(is_total, 0.5 * (xh + xa), np.where(home_side, xa, xh))
    gsaa_t = sel(gsaa_h, gsaa_a)
    gsaa_o = sel_o(gsaa_h, gsaa_a)
    sv_t = sel(sv_h, sv_a)
    sv_o = sel_o(sv_h, sv_a)
    one_t = sel(one_h, one_a)
    close_t = sel(close_h, close_a)
    close_o = sel_o(close_h, close_a)
    shp_t = sel(shp_h, shp_a)
    shp_o = sel_o(shp_h, shp_a)
    sav_t = sel(sav_h, sav_a)
    sav_o = sel_o(sav_h, sav_a)
    ppgf_t = sel(ppgf_h, ppgf_a)
    ppga_o = sel_o(ppga_h, ppga_a)
    rest_t = sel(rest_h, rest_a)
    rest_o = sel_o(rest_h, rest_a)

    f["f_goalie_elite"] = 0.5 * (gsaa_h + gsaa_a) + 25.0 * (0.5 * (sv_h + sv_a) - 0.9)
    f["f_goalie_edge"] = (gsaa_t + 25.0 * (sv_t - 0.9)) - (gsaa_o + 25.0 * (sv_o - 0.9))
    f["f_pi_sum"] = pi_h + pi_a
    f["f_pi_team"] = np.where(is_total, pi_h + pi_a, np.where(home_side, pi_h, pi_a))
    f["f_pi_opp"] = np.where(is_total, 0.0, np.where(home_side, pi_a, pi_h))
    f["f_pi_diff"] = np.abs(pi_h - pi_a)
    f["f_pi_diff_team"] = np.where(is_total, 0.0, f["f_pi_opp"] - f["f_pi_team"])
    f["f_q_sum"] = q_h + q_a
    f["f_q_team"] = np.where(is_total, q_h + q_a, np.where(home_side, q_h, q_a))
    f["f_q_opp"] = np.where(is_total, 0.0, np.where(home_side, q_a, q_h))
    f["f_en_proxy"] = 0.5 * (one_h + one_a)
    f["f_en_proxy_team"] = np.where(is_total, 0.5 * (one_h + one_a), one_t)
    f["f_shut_for_mean"] = 0.5 * (shut_h + shut_a)
    f["f_goalie_x_shutout"] = f["f_goalie_elite"] * f["f_pi_sum"]
    f["f_goalie_x_close_team"] = f["f_goalie_edge"] * (close_t - 0.30)
    f["f_en_x_pi"] = np.where(is_total, f["f_q_sum"] * f["f_pi_sum"], f["f_q_team"] * f["f_pi_opp"])
    f["f_lam_total_gap"] = (lam_h + lam_a) - close_tot
    f["f_lam_margin_abs"] = np.abs(lam_h - lam_a)
    f["f_lam_margin"] = np.where(is_total, 0.0, sel(lam_h, lam_a) - sel_o(lam_h, lam_a))
    f["f_save_edge_sum"] = np.where(is_total, (shp_h - sav_a) + (shp_a - sav_h), 0.0)
    f["f_save_edge_team"] = np.where(is_total, 0.0, shp_t - sav_o)
    f["f_ppg_edge_sum"] = (ppgf_h - ppga_a) + (ppgf_a - ppga_h)
    f["f_ppg_edge_team"] = ppgf_t - ppga_o
    f["f_rest_diff"] = np.where(is_total, 0.0, rest_t - rest_o)
    f["f_pace"] = pace
    f["goalie_elite_flag"] = ((np.maximum(np.nan_to_num(sv_h, nan=0.9), np.nan_to_num(sv_a, nan=0.9)) >= 0.915)
                              | (np.maximum(np.nan_to_num(gsaa_h, nan=0.0), np.nan_to_num(gsaa_a, nan=0.0)) >= 1.0)).astype(float)
    f["shutout_high_flag"] = (f["f_pi_sum"] >= 0.04).astype(float)
    f["en_high_flag"] = (f["f_q_sum"] >= 0.45).astype(float)
    f["logit_b1"] = sp_logit(fair)
    f["offset_logit"] = f["logit_b1"]
    return f


# ---------------------------------------------------------------------------
# Historical ticker builder + F3 ticker builder
# ---------------------------------------------------------------------------
def build_hist_tickers(games, b1_pred, h_df, a_df, fin):
    g = games.reset_index(drop=True).copy()
    g["gid"] = g["gid"].astype(str)
    h_map = h_df.assign(gid=h_df["gid"].astype(str)).set_index("gid")
    a_map = a_df.assign(gid=a_df["gid"].astype(str)).set_index("gid")
    g["lam_h"] = g["gid"].map(h_map["lam"]).to_numpy(float)
    g["pi_h"] = g["gid"].map(h_map["pi"]).to_numpy(float)
    g["q_h"] = g["gid"].map(h_map["q"]).to_numpy(float)
    g["lam_a"] = g["gid"].map(a_map["lam"]).to_numpy(float)
    g["pi_a"] = g["gid"].map(a_map["pi"]).to_numpy(float)
    g["q_a"] = g["gid"].map(a_map["q"]).to_numpy(float)
    prob = pmf_line_probs(g, h_df, a_df, fin, TOTAL_LINES, SPREAD_LINES)
    # build rows
    keep = ["gid", "date", "season", "team_h", "team_a", "close_tot",
            "lam_h", "lam_a", "pi_h", "pi_a", "q_h", "q_a",
            "gsaa60_h", "gsaa60_a", "g_sv_reg_h", "g_sv_reg_a",
            "one_win_h", "one_win_a", "close_rate_h", "close_rate_a",
            "shut_for_h", "shut_for_a", "shooting_pct_h", "shooting_pct_a",
            "save_pct_h", "save_pct_a", "ppg_for_h", "ppg_for_a",
            "ppg_against_h", "ppg_against_a", "rest_days_h", "rest_days_a",
            "pace_mean_h", "pace_mean_a"]
    keep = [c for c in keep if c in g.columns]
    rows = []
    for L in TOTAL_LINES:
        z = g[keep].copy()
        z["market"] = "total"
        z["ticker"] = z["gid"] + "|TOTAL|" + str(L)
        z["line"] = L
        z["ticker_team"] = ""
        z["side_is_home"] = np.nan
        z["y_yes"] = (pd.to_numeric(g["gf_h_fin"], errors="coerce")
                      + pd.to_numeric(g["ga_h_fin"], errors="coerce") > L).to_numpy(float)
        z["fair_b1_yes"] = np.clip(b1_pred[("total", L)], 0.005, 0.995)
        z["p_pmf_yes"] = np.clip(prob[("total", L)], 0.005, 0.995)
        rows.append(z)
    for L in SPREAD_LINES:
        for side, tag in [("home", "spread_home"), ("away", "spread_away")]:
            z = g[keep].copy()
            z["market"] = "spread"
            z["line"] = L
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"] + "|SPREAD|" + side + "|" + str(L)
            m = (pd.to_numeric(g["gf_h_fin"], errors="coerce") - pd.to_numeric(g["ga_h_fin"], errors="coerce")).to_numpy(float)
            z["y_yes"] = (m > L).astype(float) if side == "home" else (-m > L).astype(float)
            z["fair_b1_yes"] = np.clip(b1_pred[(tag, L)], 0.005, 0.995)
            z["p_pmf_yes"] = np.clip(prob[(tag, L)], 0.005, 0.995)
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["gid"] = out["gid"].astype(str)
    out["date"] = out["date"].astype(str)
    return add_ticker_features(out)


def build_f3_tickers(f3_panel, f3_games, h, a, fin, struct_out):
    # line probability lookup keyed by (gid, market, line, side)
    lines_tot = sorted(pd.to_numeric(f3_panel.loc[f3_panel["market"] == "total", "line"], errors="coerce").dropna().unique().tolist())
    lines_spr = sorted(pd.to_numeric(f3_panel.loc[f3_panel["market"] == "spread", "line"], errors="coerce").dropna().unique().tolist())
    prob = pmf_line_probs(f3_games, h, a, fin, lines_tot, lines_spr)
    gid_arr = h["gid"].astype(str).to_numpy()
    idx = {g: i for i, g in enumerate(gid_arr)}
    out = f3_panel.copy()
    out["gid"] = out["gid"].astype(str)
    pvals = np.full(len(out), np.nan)
    for r_i, (gid, mkt, line, sh) in enumerate(zip(out["gid"], out["market"], out["line"], out["side_is_home"])):
        i = idx.get(gid)
        if i is None:
            continue
        if mkt == "total":
            arr = prob.get(("total", float(line)))
        else:
            key = "spread_home" if (pd.notna(sh) and float(sh) >= 0.5) else "spread_away"
            arr = prob.get((key, float(line)))
        if arr is not None:
            pvals[r_i] = arr[i]
    out["p_pmf_yes"] = np.clip(pvals, 0.005, 0.995)
    # attach structural game features
    hh = pd.DataFrame({
        "gid": h["gid"].astype(str).to_numpy(),
        "lam_h": h["lam"].to_numpy(float), "pi_h": h["pi"].to_numpy(float),
        "q_h": h["q"].to_numpy(float),
        "lam_a": a["lam"].to_numpy(float), "pi_a": a["pi"].to_numpy(float),
        "q_a": a["q"].to_numpy(float),
    })
    out = out.drop(columns=[c for c in ["lam_h", "lam_a", "pi_h", "pi_a", "q_h", "q_a"]
                            if c in out.columns], errors="ignore")
    out = out.merge(hh, on="gid", how="left")
    if "close_tot" not in out.columns:
        main_tot = f3_games.set_index("gid")["close_tot"].to_dict()
        out["close_tot"] = out["gid"].map(main_tot)
    out["date"] = out["date"].astype(str)
    out = add_ticker_features(out)
    out["main_line"] = pd.to_numeric(out.get("main_line", 6.5), errors="coerce")
    return out


# ---------------------------------------------------------------------------
# Side leg expansion, arms, evaluation cells
# ---------------------------------------------------------------------------
def fair_to_side_legs(df, model_cols=MODELS, is_f3=False):
    rows = []
    for side_yes in [1, 0]:
        z = df.copy()
        z["side_yes"] = side_yes
        z["p_b1_side"] = np.where(side_yes == 1, z["fair_b1_yes"], 1.0 - z["fair_b1_yes"])
        z["y"] = np.where(side_yes == 1, z["y_yes"], 1.0 - z["y_yes"])
        for mc in model_cols:
            if mc in z.columns:
                z["p_" + mc] = np.where(side_yes == 1, z[mc], 1.0 - z[mc])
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


def add_arm_masks(legs):
    d = legs.copy()
    d["arm_ALL"] = True
    d["arm_YES"] = d["side_yes"] == 1
    d["arm_NO"] = d["side_yes"] == 0
    d["arm_ELITE_GOALIE"] = d.get("goalie_elite_flag", pd.Series(0.0, index=d.index)).fillna(0) > 0.5
    d["arm_SHUTOUT_HIGH"] = d.get("shutout_high_flag", pd.Series(0.0, index=d.index)).fillna(0) > 0.5
    d["arm_EN_HIGH"] = d.get("en_high_flag", pd.Series(0.0, index=d.index)).fillna(0) > 0.5
    return d


def eval_hist_cell_558(d, mask, bm, arm, tag, fold, tests, formal=True):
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
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_b1": safe(p_b1.mean()), "mean_model": safe(p_s.mean()),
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
        add_formal(tests, pref + "|dBrier", "FBQ558_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ558_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, len(d),
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_f3_cell_558(d, mask, bm, arm, tag, tests):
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
    hd = boot_mean(y - fair, date, B_BOOT, SEED + 9400 + n % 97, "gt0")
    ag = boot_mean(y - ask, gid, B_BOOT, SEED + 9500 + n % 97, "gt0")
    ad = boot_mean(y - ask, date, B_BOOT, SEED + 9600 + n % 97, "gt0")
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
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_ask": safe(ask.mean()), "mean_fair_b1": safe(fair.mean()),
        "mean_model": safe(p_s.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_ask_ci_gid": ag.get("ci95"), "hit_minus_ask_ci_date": ad.get("ci95"),
        "hit_minus_ask_p_gid": safe(ag.get("p")), "hit_minus_ask_p_date": safe(ad.get("p")),
        "hit_minus_b1": safe((y - fair).mean()),
        "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95"),
        "hit_minus_b1_p_gid": safe(hg.get("p")), "hit_minus_b1_p_date": safe(hd.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")),
        "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
        "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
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
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ558_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ558_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|hit_minus_b1", "FBQ558_F3_HIT_MINUS_B1", "F3",
                   "hit_minus_b1", float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier", "FBQ558_F3_DBRIER", "F3",
                   "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ558_F3_DLL", "F3",
                   "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band_market": bm, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
    return rec


# ---------------------------------------------------------------------------
# Historical walk-forward study
# ---------------------------------------------------------------------------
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
        # B1 market close anchor
        b1 = m496.fit_b1_market(tr_g)
        b1_tr = m496.b1_predict_games(b1, tr_g)
        b1_te = m496.b1_predict_games(b1, te_g)
        # structural ZI-Skellam model (fit on train seasons only)
        st = fit_struct(tr_g)
        out["models"][fname] = {
            "b1": {"bt": [safe(x, 6) for x in b1["bt"]],
                   "bm": [safe(x, 6) for x in b1["bm"]],
                   "res_t_sd": safe(b1["res_t_sd"]), "res_m_sd": safe(b1["res_m_sd"])},
            "struct": {"w1": safe(st["w1"]), "w2": safe(st["w2"]), "lam3": safe(st["lam3"]),
                       "n_train_team_rows": st["n_train_team_rows"],
                       "lam_mean": safe(st["lam_mean"]), "pi_mean": safe(st["pi_mean"]),
                       "q_mean": safe(st["q_mean"]), "zip_ok": st["zip_ok"],
                       "zip_nit": st["zip_nit"], "coef": st["coef"]},
        }
        # structural prediction on train and test
        h_tr, a_tr, fin_tr = predict_struct(tr_g, st)
        h_te, a_te, fin_te = predict_struct(te_g, st)
        def mk_tickers(games, b1p, h, a, fin):
            return build_hist_tickers(games, b1p, h, a, fin)
        tr_tick = mk_tickers(tr_g, b1_tr, h_tr, a_tr, fin_tr)
        te_tick = mk_tickers(te_g, b1_te, h_te, a_te, fin_te)
        # fit residual logit models (per market) on train tickers, predict test
        for tag in MODELS:
            te_tick[tag] = np.nan
        for tag in RESID_TAGS:
            for market in ["total", "spread"]:
                feats = FEATURE_SETS[market][tag]
                trm = tr_tick[tr_tick["market"] == market].copy()
                trm = trm[(trm["fair_b1_yes"] >= 0.05) & (trm["fair_b1_yes"] <= 0.95)]
                modl = fit_offset_logit(trm[feats].to_numpy(float),
                                        trm["y_yes"].to_numpy(float),
                                        trm["offset_logit"].to_numpy(float), LAM_RIDGE)
                out["models"][fname].setdefault(tag, {})[market] = {
                    "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                    "w0": safe(modl["w"][0], 6),
                    "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                        for f, c in zip(feats, modl["w"][1:])],
                                       key=lambda x: abs(x["coef"] or 0), reverse=True)[:10],
                }
                m_te = te_tick["market"] == market
                p = predict_offset_logit(modl,
                                         te_tick.loc[m_te, feats].to_numpy(float),
                                         te_tick.loc[m_te, "offset_logit"].to_numpy(float))
                te_tick.loc[m_te, tag] = np.clip(p, 0.005, 0.995)
        te_tick["v558_pmf"] = np.clip(te_tick["p_pmf_yes"].to_numpy(float), 0.005, 0.995)
        # side legs and arms
        te_legs = fair_to_side_legs(te_tick, model_cols=MODELS, is_f3=False)
        te_legs = add_arm_masks(te_legs)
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
                        rec_m[tag][arm] = eval_hist_cell_558(
                            bd, mask, bm, arm, tag, fname, tests, formal=True)
                    rec_m[tag]["_band_n"] = int(len(bd))
                fold_res[bm] = rec_m
                out["folds"][fname] = fold_res
        # store oof test ticker rows for final F3 residual model fit
        keep_cols = ["gid", "date", "market", "line", "y_yes", "fair_b1_yes",
                     "p_pmf_yes", "offset_logit"] + [c for c in
                     (FEATURE_SETS["total"]["v558_full"] + FEATURE_SETS["spread"]["v558_full"])
                     if c in te_tick.columns]
        keep_cols = list(dict.fromkeys(keep_cols))
        oof_ticks.append(te_tick[keep_cols].copy())
        out["models"][fname]["n_test_tickers"] = int(len(te_tick))
    oof = pd.concat(oof_ticks, ignore_index=True)
    log(f"hist OOF ticks for final F3 residual fit: {len(oof):,}")
    return out, oof


# ---------------------------------------------------------------------------
# F3 real Kalshi ask evaluation
# ---------------------------------------------------------------------------
def run_f3_study(data, oof_ticks, tests):
    f3_panel = data["f3"]
    f3g = data["f3g"]
    hist = data["hist"]
    out = {"data": {}, "bands": {}, "models": {}, "band_counts": {}}
    # final structural model fitted on all 2023-25 historical seasons
    st_final = fit_struct(hist)
    h_f3, a_f3, fin_f3 = predict_struct(f3g, st_final)
    h_f3["gid"] = h_f3["gid"].astype(str)
    a_f3["gid"] = a_f3["gid"].astype(str)
    f3_tick = build_f3_tickers(f3_panel, f3g, h_f3, a_f3, fin_f3, st_final)
    out["final_struct"] = {
        "w1": safe(st_final["w1"]), "w2": safe(st_final["w2"]),
        "lam3": safe(st_final["lam3"]), "lam_mean": safe(st_final["lam_mean"]),
        "pi_mean": safe(st_final["pi_mean"]), "q_mean": safe(st_final["q_mean"]),
        "n_train_team_rows": st_final["n_train_team_rows"],
        "zip_ok": st_final["zip_ok"], "zip_nit": st_final["zip_nit"],
        "coef": st_final["coef"],
    }
    # final residual models fitted on historical OOF test tickers (2024-26)
    for tag in RESID_TAGS:
        out["models"][tag] = {}
        for market in ["total", "spread"]:
            feats = FEATURE_SETS[market][tag]
            trm = oof_ticks[oof_ticks["market"] == market].copy()
            trm = trm[(trm["fair_b1_yes"] >= 0.05) & (trm["fair_b1_yes"] <= 0.95)]
            modl = fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            out["models"][tag][market] = {
                "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                "w0": safe(modl["w"][0], 6),
                "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                    for f, c in zip(feats, modl["w"][1:])],
                                   key=lambda x: abs(x["coef"] or 0), reverse=True)[:10],
            }
            fm = f3_tick["market"] == market
            p = predict_offset_logit(modl,
                                     f3_tick.loc[fm, feats].to_numpy(float),
                                     f3_tick.loc[fm, "offset_logit"].to_numpy(float))
            f3_tick.loc[fm, tag] = np.clip(p, 0.005, 0.995)
    f3_tick["v558_pmf"] = np.clip(f3_tick["p_pmf_yes"].to_numpy(float), 0.005, 0.995)
    legs = fair_to_side_legs(f3_tick, model_cols=MODELS, is_f3=True)
    legs["ask"] = np.clip(legs["ask"].astype(float), 0.01, 0.99)
    legs["p_b1_side"] = np.clip(legs["p_b1_side"].astype(float), 0.005, 0.995)
    legs = add_arm_masks(legs)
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
                "by_market_yes": int((bd["side_yes"] == 1).sum()),
            }
            if len(bd) == 0:
                out["bands"][band][market] = {"_empty": True}
                continue
            rec_m = {}
            for tag in MODELS:
                rec_m[tag] = {}
                pcol = np.clip(bd["p_" + tag].to_numpy(float), 0.005, 0.995)
                ask = np.clip(bd["ask"].to_numpy(float), 0.01, 0.99)
                for arm in ARMS:
                    if arm == "EDGE_POS":
                        mask = (pcol - ask) >= 0.02
                    else:
                        mask = bd["arm_" + arm].to_numpy(bool)
                    rec_m[tag][arm] = eval_f3_cell_558(bd, mask, bm, arm, tag, tests)
                rec_m[tag]["_band_n"] = int(len(bd))
                rec_m[tag]["_n_dates"] = int(bd["date"].nunique())
            out["bands"][band][market] = rec_m
    log(f"F3 study legs={len(legs):,} dates={legs['date'].nunique()} "
        f"35_70={int((legs['band']=='35_70').sum()):,} "
        f"75_89={int((legs['band']=='75_89').sum()):,}")
    # band counts across both markets for coverage summary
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
# Maker fill-conditional diagnostic (shadow_sim.parquet via simulator module)
# ---------------------------------------------------------------------------
def run_maker_sim_558(f3_tick, legs):
    log("running maker_fill_simulator standardization on fbq404_work/shadow_sim.parquet...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet"}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    sdf["side_l"] = sdf["side"].astype(str).str.lower()
    nhl = sdf[sdf["sport"] == "NHL"].copy()
    panel_keys = set(zip(legs["ticker"].astype(str),
                         np.where(legs["side_yes"] == 1, "yes", "no")))
    overlap_rows = int(sum(1 for k in zip(nhl["ticker"], nhl["side_l"]) if k in panel_keys))
    direct_overlap = int(sum(1 for k in zip(sdf["ticker"], sdf["side_l"])
                            if k[0].startswith("KXNHLTOTAL-") or k[0].startswith("KXNHLSPREAD-")))
    out.update({
        "available": True,
        "n_rows_total": int(len(sdf)),
        "n_rows_nhl": int(len(nhl)),
        "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
        "panel_tickers": int(f3_tick["ticker"].nunique()),
        "overlap_rows_nhl_panel": overlap_rows,
        "overlap_rows_kxnhl_game_series": direct_overlap,
        "overlap_frac_nhl": safe(overlap_rows / max(len(nhl), 1)),
        "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"],
        "maker_claim": False,
        "note": ("shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; zero overlap with "
                 "this study's game-line panel. Fill-conditional maker_fill_simulator was run "
                 "per CoS-064 Guardrail 3; no maker-priced ROI/EDGE claim is made."),
    })
    try:
        if "L_bid" in sdf.columns and "fill_bid" in sdf.columns:
            stg = sim.cell_stats(sdf, "L_bid", "fill_bid", B=B_BOOT, seed=SEED + 77, include_date=True)
            if stg is not None:
                pt = stg["point"]
                out["generic_shadow_cell"] = {
                    "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                    "fill_rate": pt.get("fill_rate"), "y_all": pt.get("y_all"),
                    "y_fill": pt.get("y_fill"), "adverse_vs_all": pt.get("adverse_vs_all"),
                    "roi_fill_ceil": pt.get("roi_fill_ceil"),
                    "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                    "p_roi_fill_pos_gid": stg.get("ci_gid", {}).get("p_roi_fill_pos"),
                }
    except Exception as e:
        out["generic_error"] = str(e)
    log(f"maker sim: nhl_rows={len(nhl)} series={out['nhl_series_counts']} "
        f"overlap={overlap_rows} kxnhl_direct={direct_overlap}")
    return out


# ---------------------------------------------------------------------------
# Gates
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


def compute_gates_558(results, tests):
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
        if fold != "F3" or metric not in ("dBrier", "dLogLoss"):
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
        if test_pass(f3_taker, require_dates=15):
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
        "note": ("Gate requires beating B1_market_close/real Kalshi ask OOS on F1 & F2 "
                 "Brier/log-loss (clustered 95% CI > 0, BH q<=0.05, n>=20) and positive "
                 "net-of-fee F3 real-ask taker ROI (15+ ET dates, clustered 95% CI > 0, "
                 "BH q<=0.05). Maker claims impossible: shadow_sim has zero KXNHLTOTAL/KXNHLSPREAD rows."),
    }


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 taker rows
# ---------------------------------------------------------------------------
def run_frozen_eval_558(legs, gates):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        sub = None
        variant = None
        pcol = "p_v558_full"
        if gates.get("edge_hits"):
            h = gates["edge_hits"][0]
            band, market = h["band_market"].rsplit("__", 1)
            bm = legs[(legs["band"] == band) & (legs["market"] == market)]
            pcol_h = "p_" + h["model"]
            if h["arm"] == "EDGE_POS":
                mask = (np.clip(bm[pcol_h].to_numpy(float), 0.005, 0.995)
                        - np.clip(bm["ask"].to_numpy(float), 0.01, 0.99)) >= 0.02
            else:
                mask = bm["arm_" + h["arm"]].to_numpy(bool)
            if int(mask.sum()) >= 40:
                sub = bm.loc[mask].copy()
                variant = f"FBQ558_F3_{h['model']}_{band}_{market}_{h['arm']}"
                pcol = pcol_h
        if sub is None:
            mask = ((legs["band"] == PRIMARY_BAND) & (legs["arm_ALL"])
                    & legs["v558_full"].notna())
            sub = legs[mask].copy()
            variant = f"FBQ558_F3_v558_full_{PRIMARY_BAND}_ALL"
        if len(sub) < 40:
            for b, _lo, _hi in BANDS:
                mask = (legs["band"] == b) & legs["v558_full"].notna()
                if int(mask.sum()) >= 40:
                    sub = legs[mask].copy()
                    variant = f"FBQ558_F3_v558_full_{b}_ALL"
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
               "--study-id", "FBQ558", "--variant-id", variant,
               "--family", "fbq558_nhl_zi_skellam_totals", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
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


# ---------------------------------------------------------------------------
# Report + MASTER_FINDINGS
# ---------------------------------------------------------------------------
def write_report(res):
    L = []
    g = res["gates"]
    cov = res["data_coverage"]
    L.append("# FBQ-558 — NHL Zero-Inflated Skellam / Bivariate-Poisson Goal Model (Elite Goalie Shutout Mass + Empty-Net Right Tail) on KXNHLTOTAL/SPREAD")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {res['seed']}  |  B={res['bootstrap_B']}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/pkl/json + existing modules; no SQLite opened/written, "
             "no bets/APIs/secrets/live wiring. CoS-064 guardrails: real-vig closing anchors only on F1/F2 "
             "(zero `translated_main_fair`); F3 real Kalshi asks (spread<=0.05, exact ceil taker fee, ET "
             "`slate_date`, DNP/scalar excluded); maker diagnostic via `maker_fill_simulator.py` on "
             "`fbq404_work/shadow_sim.parquet` (zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker claim).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Historical F1/F2 anchor: **{cov['hist_games']:,}** real-vig closing games "
             f"({cov['hist_seasons']}); `translated_main_fair` rows used: **0**; "
             f"actual EN goals merged from `team_games.pkl` (home EN mean={cov.get('hist_en_mean')}, "
             f"EN>0 rate={cov.get('hist_en_pos_rate')}).")
    L.append(f"- F3 Dec-2026 real Kalshi tickers: **{cov['f3_tickers']:,}** tickers / "
             f"**{cov['f3_side_legs_band']:,}** band side legs / **{cov['f3_dates']}** ET dates "
             f"({cov['f3_date_min']}..{cov['f3_date_max']}) / **{cov['f3_games']}** games. "
             f"Global `quote_time_log` audit: {cov['global_f3_audit'].get('quote_time_log')}; "
             f"`results.jsonl` audit: {cov['global_f3_audit'].get('results_jsonl')}; "
             f"15+ ET-date / 23k+ leg coverage gate = **{cov['f3_coverage_gate']}**.")
    L.append(f"- F3 feature coverage: {json.dumps(_json_clean(cov.get('f3_feature_coverage')), default=str)}")
    L.append(f"- Settlement validation (box final scores incl. OT/SO vs Kalshi settled JSON): "
             f"{json.dumps(_json_clean(cov.get('settlement_validation')), default=str)}")
    L.append(f"- Strict pre-puck-drop CONFIRMED starter coverage: {cov['confirmed_pretip_summary']}")
    L.append("")
    L.append("### Pre-registered ask/fair bands — counts")
    L.append("")
    L.append("| Panel | Band | n | YES | NO | games | dates | total | spread |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for panel_name, cnt in (("HIST", res.get("hist_band_counts", {})),
                            ("F3", res["f3_study"].get("band_counts_all", {}))):
        if panel_name == "HIST":
            for fold in ["F1", "F2"]:
                for band, _lo, _hi in BANDS:
                    c = ((cnt.get(fold, {}) or {}).get(band, {}) or {})
                    if not c:
                        continue
                    tot = sum((c.get(m, {}) or {}).get("n", 0) for m in ("total", "spread"))
                    tot_y = sum((c.get(m, {}) or {}).get("yes", 0) for m in ("total", "spread"))
                    tot_n = sum((c.get(m, {}) or {}).get("no", 0) for m in ("total", "spread"))
                    ng = max((c.get(m, {}) or {}).get("n_games", 0) for m in ("total", "spread"))
                    nd = max((c.get(m, {}) or {}).get("n_dates", 0) for m in ("total", "spread"))
                    L.append(f"| HIST-{fold} | {band} | {tot:,} | {tot_y:,} | {tot_n:,} | "
                             f"{ng:,} | {nd} | {(c.get('total', {}) or {}).get('n', 0):,} | "
                             f"{(c.get('spread', {}) or {}).get('n', 0):,} |")
        else:
            for band, _lo, _hi in BANDS:
                c = cnt.get(band, {})
                bm = c.get("by_market", {})
                L.append(f"| F3 | {band} | {c.get('n', 0):,} | {c.get('yes', 0):,} | "
                         f"{c.get('no', 0):,} | {c.get('n_games', 0):,} | {c.get('n_dates', 0)} | "
                         f"{bm.get('total', 0):,} | {bm.get('spread', 0):,} |")
    L.append("")
    L.append("## 2. Method")
    L.append("")
    L.append("- **Structural goal model (FBQ-558):** Team non-empty-net goals `B_t ~ Zero-Inflated "
             "Poisson(lam_t, pi_t)` fitted by ridge-regularized ZIP MLE on train-season team-game rows "
             f"(l2={ZIP_L2}). `lam_t` uses causal window-10 shots, shooting %, PP goals for, opponent "
             "shots allowed, save %, PP against, opponent goalie prior SV%/quality/GSAA60/prior-season "
             "GSAx60, backup, rest/B2B, game pace, home, and t2735u creative interactions "
             "(shot_edge, save_edge, ppg_edge, b2b_x_att, pace_x_shots). `pi_t` is the shutout point mass "
             "driven by opponent elite-goalie quality, opponent shot suppression/shutout tendency, own "
             "finishing/drought features, rest, home. "
             "Empty-net jump `E_t ~ (1-q_t) delta0 + q_t [w1 delta1 + w2 delta2]` with `q_t` logistic on "
             "expected margin, one-goal-win rate, close-game rate, win rate, rest, pace, home fitted on "
             "historical actual `en_gf>0` (`team_games.pkl`); `w1/w2` estimated from EN jump counts. "
             "Joint home/away: zero-inflation mixture with active/inactive branches and a bivariate-Poisson "
             "shared component `lambda3` (Cov=λ3) in the both-active branch, then independent EN-jump "
             "convolution over an 18x18 goal grid. Every total/spread rung probability is a PMF tail sum.")
    L.append("- **B1_market_close (F1/F2):** real-vig closing total/over/ML anchors from "
             "`research/nhl_factors/games_analysis.pkl`; market-anchored empirical residual distribution "
             "fit on train seasons only (OLS location on `close_tot` + `logit(close_p_over)` for total and "
             "`logit(close_p_ml)` + `close_tot` for margin; train empirical residual CDF for every alt line). "
             "`B1_cont` Gaussian contrast is never a gate baseline.")
    L.append("- **B1_market_close (F3):** Kalshi de-vig mid fair probability (average of YES mid and "
             "1-NO mid) with real asks for execution; band defined by real ask.")
    L.append("- **Models tested head-to-head:** `v558_pmf` = raw structural ZI-Skellam PMF probability; "
             "`v558_goalie` = offset logit(B1) + goalie-shutout-mass residual features; "
             "`v558_en` = offset logit(B1) + empty-net-tail residual features; "
             "`v558_full` = offset logit(B1) + all structural PMF-edge / goalie / EN / t2735u features "
             "(L2 ridge λ=50, fit separately per market on historical ticker YES rungs; F3 final residual "
             "models fit on historical OOF F1/F2 test tickers only).")
    L.append("- **Arms:** ALL, YES, NO, ELITE_GOALIE (max goalie prior SV%>=0.915 or GSAA60>=1.0), "
             "SHUTOUT_HIGH (pi_h+pi_a>=0.04), EN_HIGH (q_h+q_a>=0.45), EDGE_POS (model side prob - "
             "B1 fair / real ask >= 0.02).")
    L.append("- **Formal tests:** paired gid- and ET-date-clustered bootstrap (B=2000) on dBrier/dLogLoss "
             "(hist + F3), F3 taker ROI (cost=ask+ceil fee), hit_minus_ask, hit_minus_b1; BH and Holm "
             "multiplicity across all formal cells; n>=20 per cell.")
    L.append("")
    L.append("## 3. Structural model diagnostics")
    L.append("")
    for fold in ["F1", "F2"]:
        sm = res["hist_study"]["models"].get(fold, {}).get("struct", {})
        L.append(f"- **{fold} structural fit:** train_team_rows={sm.get('n_train_team_rows')}, "
                 f"lam_mean={sm.get('lam_mean')}, pi_mean={sm.get('pi_mean')}, q_mean={sm.get('q_mean')}, "
                 f"w1={sm.get('w1')}/w2={sm.get('w2')}, lam3={sm.get('lam3')}, zip_ok={sm.get('zip_ok')} "
                 f"(nit={sm.get('zip_nit')}); top lam coef={sm.get('coef', {}).get('lam_coef', [])[:5]}; "
                 f"top pi coef={sm.get('coef', {}).get('pi_coef', [])[:5]}; "
                 f"top q coef={sm.get('coef', {}).get('q_coef', [])[:5]}.")
    fs = res["f3_study"].get("final_struct", {})
    L.append(f"- **F3 final structural fit (all 2023-25):** rows={fs.get('n_train_team_rows')}, "
             f"lam_mean={fs.get('lam_mean')}, pi_mean={fs.get('pi_mean')}, q_mean={fs.get('q_mean')}, "
             f"w1={fs.get('w1')}/w2={fs.get('w2')}, lam3={fs.get('lam3')}, zip_ok={fs.get('zip_ok')}; "
             f"top pi coef={fs.get('coef', {}).get('pi_coef', [])[:5]}.")
    L.append("")
    L.append("## 4. Historical OOS results (F1/F2) vs B1_market_close")
    L.append("")
    for fold in ["F1", "F2"]:
        L.append(f"### {fold} ({res['hist_study']['data'][fold]['train_seasons']} -> "
                 f"{res['hist_study']['data'][fold]['test_seasons']})")
        L.append("")
        L.append("| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | dBrier CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |")
        L.append("|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
        fr = res["hist_study"]["folds"].get(fold, {})
        by_id_t = {t["id"]: t for t in res["formal_tests"]}
        printed = 0
        for bm in sorted(fr.keys()):
            for tag in MODELS:
                if tag not in fr[bm]:
                    continue
                for arm in ["ALL", "EDGE_POS", "ELITE_GOALIE", "EN_HIGH", "YES", "NO"]:
                    c = fr[bm][tag].get(arm, {})
                    if not c or not c.get("n"):
                        continue
                    tt = by_id_t.get(f"{tag}|{fold}|{bm}|{arm}|dBrier", {})
                    L.append(f"| {bm} | {tag} | {arm} | {c.get('n', 0):,} | "
                             f"{_fmt(c.get('brier_b1'), 5)} | {_fmt(c.get('brier_model'), 5)} | "
                             f"{_fmt(c.get('dBrier'), 5)} | {_ci(c.get('dBrier_ci_gid'))} | "
                             f"{_ci(c.get('dBrier_ci_date'))} | {_fmt(c.get('dLogLoss'), 5)} | "
                             f"{_fmt(tt.get('q_bh_p_gid'), 4)} |")
                    printed += 1
                    if printed >= 80:
                        break
                if printed >= 80:
                    break
            if printed >= 80:
                break
        if printed == 0:
            L.append("| - | - | - | 0 | - | - | - | - | - | - | - |")
        L.append("")
    L.append("## 5. F3 Dec-2026 real Kalshi ask results")
    L.append("")
    L.append("| Band/Market | Model | Arm | n | dates | ask mean | hit | taker ROI | ROI CI(gid) | ROI CI(date) | dBrier | dLogLoss | q_bh(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    by_id_t = {t["id"]: t for t in res["formal_tests"]}
    f3b = res["f3_study"]["bands"]
    printed = 0
    for band, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            bm = f"{band}__{market}"
            rec = (f3b.get(band, {}) or {}).get(market, {})
            if not rec or rec.get("_empty"):
                continue
            for tag in MODELS:
                if tag not in rec:
                    continue
                for arm in ["ALL", "EDGE_POS", "ELITE_GOALIE", "EN_HIGH", "YES", "NO"]:
                    c = rec[tag].get(arm, {})
                    if not c or not c.get("n"):
                        continue
                    tt = by_id_t.get(f"{tag}|F3|{bm}|{arm}|dBrier", {})
                    L.append(f"| {bm} | {tag} | {arm} | {c.get('n', 0):,} | {c.get('n_dates', 0)} | "
                             f"{_fmt(c.get('mean_ask'), 4)} | {_fmt(c.get('hit'), 4)} | "
                             f"{_fmt(c.get('taker_roi_ceil'), 4)} | {_ci(c.get('roi_ci_gid'))} | "
                             f"{_ci(c.get('roi_ci_date'))} | {_fmt(c.get('dBrier'), 5)} | "
                             f"{_fmt(c.get('dLogLoss'), 5)} | {_fmt(tt.get('q_bh_p_gid'), 4)} |")
                    printed += 1
                    if printed >= 80:
                        break
                if printed >= 80:
                    break
            if printed >= 80:
                break
        if printed >= 80:
            break
    if printed == 0:
        L.append("| - | - | - | 0 | - | - | - | - | - | - | - | - | - |")
    L.append("")
    L.append("### F3 band counts")
    L.append("")
    L.append(f"- `{json.dumps(_json_clean(res['f3_study'].get('band_counts_all', {})), default=str)[:1200]}`")
    L.append("")
    L.append("## 6. Maker fill-conditional diagnostic")
    L.append("")
    L.append(f"- `{json.dumps(_json_clean(res.get('maker_sim')), default=str)[:1500]}`")
    L.append("")
    L.append("## 7. Multiplicity, gates & verdict")
    L.append("")
    fsum = res["formal_summary"]
    L.append(f"- Formal cells: **{fsum['n_tests']}**; BH q<=0.05 (gid/date): "
             f"**{fsum['n_q_bh_gid_le05']}/{fsum['n_q_bh_date_le05']}**; "
             f"Holm <=0.05 (gid/date): **{fsum['n_holm_gid_le05']}/{fsum['n_holm_date_le05']}**.")
    L.append(f"- Gates: EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, "
             f"verdict=**{g['verdict']}**; edge_hits={len(g['edge_hits'])}, "
             f"deployable_hits={len(g['deployable_hits'])}.")
    if g["edge_hits"]:
        L.append(f"- Edge hits: `{json.dumps(_json_clean(g['edge_hits']), default=str)[:1200]}`")
    if g["deployable_hits"]:
        L.append(f"- Deployable hits: `{json.dumps(_json_clean(g['deployable_hits']), default=str)[:1200]}`")
    L.append("")
    L.append("## 8. Frozen evaluator + blind recompute")
    L.append("")
    L.append(f"- Primary row variant: `{res.get('frozen_evaluator', {}).get('variant')}` "
             f"({res.get('frozen_evaluator', {}).get('preds_rows')} rows, "
             f"{res.get('frozen_evaluator', {}).get('n_dates')} dates)")
    L.append(f"- frozen_evaluator: `{json.dumps(_json_clean(res.get('frozen_evaluator')), default=str)[:1000]}`")
    L.append(f"- blind_recompute: `{json.dumps(_json_clean(res.get('blind_recompute')), default=str)[:1000]}`")
    L.append("- Temp prediction CSV/JSON deleted after evaluation; no raw prediction dumps retained.")
    L.append("")
    L.append("## 9. Guardrail audit & reproducibility")
    L.append("")
    L.append("- Real-vig closing anchors only for F1/F2; `translated_main_fair` rows used = 0; "
             "no synthetic-ask ROI claim.")
    L.append("- F3 uses real Kalshi asks from quote_time_log + results.jsonl, ET `slate_date` from "
             "game_start_utc, spread<=0.05, exact ceil taker fees, DNP/scalar excluded, Nov 28-29 excluded; "
             "full 15+ ET dates / 23k+ legs gate checked.")
    L.append("- Maker diagnostic ran `maker_fill_simulator.py` standardization on "
             "`fbq404_work/shadow_sim.parquet`; zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker ROI claim.")
    L.append("- No SQLite database opened or written; read-only derived parquet/pkl/json only; "
             "no live wiring/bets/APIs/secrets/git push.")
    L.append("- Strict confirmed pre-tip starter limitation: goalie identity follows the causal "
             "`team_goalie_flags.pkl` cache (retrospective starter identity, CTK) as in FBQ-496; "
             "goalie prior SV%, GSAA/60, prior-season GSAx/60, backup and rest features are strictly prior.")
    L.append("- Historical F1/F2 have no real Kalshi alt-rung asks; B1_market_close is a train-fit "
             "market-anchored empirical residual distribution from real-vig closing total/ML, and no "
             "F1/F2 ROI claim is made.")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `{STEM}.json`; "
             f"report: `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L))


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    f3c = res["f3_study"].get("band_counts_all", {})
    lines = [
        "",
        "## FBQ-558 verified summary (2026-12-25)",
        f"1. **FBQ-558 NHL zero-inflated Skellam / bivariate-Poisson goal model (elite goalie shutout mass + empty-net right tail) on KXNHLTOTAL/SPREAD: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={fs['n_tests']}, BH q<=0.05 gid/date={fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}, "
        f"Holm={fs['n_holm_gid_le05']}; B=2000 gid/date cluster bootstrap).",
        f"2. **Data/coverage:** F1/F2 real-vig closing games={cov['hist_games']:,} (translated_main_fair used=0; actual EN targets from team_games); "
        f"F3 real Kalshi tickers={cov['f3_tickers']:,} / band side legs={cov['f3_side_legs_band']:,} / {cov['f3_dates']} ET dates "
        f"({cov['f3_date_min']}..{cov['f3_date_max']}) / {cov['f3_games']} games; global quote_time_log+results gate={cov['f3_coverage_gate']}; "
        f"settlement validation total/spread={cov['settlement_validation'].get('total', {}).get('rate')}/{cov['settlement_validation'].get('spread', {}).get('rate')}.",
        f"3. **Results:** F3 35_70c legs={f3c.get('35_70', {}).get('n', 0):,}, 75_89c legs={f3c.get('75_89', {}).get('n', 0):,}; "
        f"edge_hits={len(g['edge_hits'])}, deployable_hits={len(g['deployable_hits'])}; maker shadow overlap rows="
        f"{res.get('maker_sim', {}).get('overlap_rows_nhl_panel')} (NHL series={res.get('maker_sim', {}).get('nhl_series_counts')}); no maker claim.",
        f"4. **Guardrails:** zero translated_main_fair/synthetic-ask rows; F1/F2 real-vig closing anchors; F3 real asks spread<=0.05 exact ceil fees "
        f"ET slate_date Nov 28-29 excluded; maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet (zero game-line overlap); "
        f"frozen_evaluator={res.get('frozen_evaluator', {}).get('metrics', {}).get('roi_post_fee')} ROI, "
        f"blind={res.get('blind_recompute', {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; "
        f"no SQLite opened/written, no live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-558 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-558 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"FBQ-558 start seed={SEED} B={B_BOOT}")
    for pth in (JSON_PATH, MD_PATH):
        if os.path.exists(pth):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                os.path.relpath(pth, ROOT)], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked report {pth}")
    data = build_all_data()
    hist = data["hist"]
    f3 = data["f3"]
    global_cov = data["global_cov"]
    tests = []
    hist_study, oof_ticks = run_hist_study(hist, tests)
    log(f"historical study done; formal tests so far={len(tests)}")
    f3_study, f3_tick, f3_legs, st_final = run_f3_study(data, oof_ticks, tests)
    log(f"F3 study done; formal tests so far={len(tests)}")
    maker = run_maker_sim_558(f3_tick, f3_legs)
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
    hist_band_counts = hist_study.get("band_counts", {})
    f3_band_all = f3_study.get("band_counts_all", {})
    data_coverage = {
        "hist_games": int(len(hist)),
        "hist_seasons": sorted(hist["season"].astype(str).unique().tolist()),
        "hist_en_mean": safe(float(hist["en_h"].mean())),
        "hist_en_pos_rate": safe(float((hist["en_h"] > 0).mean())),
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
        "f3_band_counts": f3_band_all,
    }
    results = {
        "study": STUDY,
        "title": "NHL Zero-Inflated Skellam & Bivariate-Poisson Goal Model (Elite Goalie Shutout Mass + Empty-Net Right Tail) on KXNHLTOTAL/SPREAD",
        "spec": {
            "model": "Bivariate-Poisson + Zero-Inflated Shutout + Empty-Net Jump mixture",
            "folds": FOLDS,
            "f3_window": "Dec-2026 ET slate_date real Kalshi asks",
            "bands": BANDS,
            "arms": ARMS,
            "models": MODELS,
            "lam_feats": LAM_FEATS,
            "pi_feats": PI_FEATS,
            "q_feats": Q_FEATS,
            "zip_l2": ZIP_L2,
            "lam_ridge": LAM_RIDGE,
            "bootstrap_B": B_BOOT,
            "seed": SEED,
        },
        "generated": datetime.now(ET).isoformat(timespec="seconds"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "data_coverage": data_coverage,
        "hist_band_counts": hist_band_counts,
        "hist_study": hist_study,
        "f3_study": f3_study,
        "hist_summaries": {},
        "formal_summary": formal_summary,
        "maker_sim": maker,
        "t2735u_features": [
            "shot_edge (shots x opp shots allowed)",
            "save_edge (own shooting % - opp save %)",
            "ppg_edge (PP goals for - opp PP goals against)",
            "b2b_x_att (B2B x PP attack)",
            "pace_x_shots (pace x shot volume)",
            "goalie_x_close (opp GSAA60 x team close-game rate)",
            "f_goalie_x_shutout (elite goalie index x shutdown mass sum)",
            "f_en_x_pi (empty-net tail x shutout mass interaction)",
            "f_lam_total_gap (structural expected total - market total line)",
            "f_goalie_edge (team vs opp goalie quality edge on spread rungs)",
        ],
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
            "temp_preds_deleted": True,
        },
        "limitations": [
            "Strict pre-tip confirmed starter coverage is limited to a subset of F3 dates; other F3 and all historical games use retrospective box-score starter identity (CTK) for goalie flags as in FBQ-496, while goalie prior SV%/GSAA/prior-season GSAx/backup/rest features are strictly prior.",
            "Moneypuck prior-season GSAx/60 unavailable for 2023-24 (no 2022-23 cache); F1 learns from causal in-season GSAA/60, SV%, backup, rest, team features; F2/F3 add prior-season GSAx/60.",
            "Historical F1/F2 have no real Kalshi alt-rung asks; B1_market_close is a train-fit market-anchored empirical residual distribution from real-vig closing total/ML, and no F1/F2 ROI claim is made.",
            "F3 panel requires valid pregame quotes 5-240 min to tip with both sides and spread<=0.05; some games/dates lack qualifying snapshots.",
            "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; fill-conditional maker ROI and |Delta_AS| cannot be tested for this study's F3 markets; no maker claim is made.",
            "Empty-net jump on F3 is predicted from pre-tip rolling box-score proxies because 2026-27 team_games.pkl EN fields end Oct 20; historical EN targets (2023-25) come from team_games.pkl.",
        ],
    }
    gates = compute_gates_558(results, tests)
    results["gates"] = gates
    results["formal_tests"] = tests
    # compact top-cell summaries for quick reading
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
    results["hist_summaries"] = {"ALL_cells": hist_top[:80]}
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
                        "dBrier": c.get("dBrier"), "dLogLoss": c.get("dLogLoss"),
                        "q_bh_gid": tt.get("q_bh_p_gid"),
                    })
    results["f3_summaries"] = {"ALL_cells": f3_top[:40]}
    frozen_sum, blind_sum = run_frozen_eval_558(f3_legs, gates)
    results["frozen_evaluator"] = frozen_sum
    results["blind_recompute"] = blind_sum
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
