#!/usr/bin/env python3
"""FBQ-660: FBQ-625 Child #4 -- NHL Exact Skellam + ZINB Joint Pricing on Liquid F3
Series (KXNHLGAME, KXNHLPTS, KXNHLTOTAL, KXNHLSPREAD).

Research only. Read-only local parquets/pickles/JSON; zero live wiring; no SQLite
writes; no bets/APIs/secrets; all outputs under research/freebuff_runs/.

Hypotheses
----------
(A) Team_ML YES + Star_PTS YES (KXNHLGAME + KXNHLPTS): shared team-goal factor.
(B) Under_Total + Underdog_+1.5 (KXNHLTOTAL NO + favourite KXNHLSPREAD -1.5 NO):
    low-event variance compression (parity / underdispersed total / Skellam margin).

Walk-forward folds
------------------
F1: train 2023-24 -> test 2024-25 (real-vig book close B1 only; no historical Kalshi mid)
F2: train 2023-24..2024-25 -> test 2025-26 (real-vig book close B1 only)
F3: train 2023-24..2025-26 -> test Dec-2026 real Kalshi asks (16 ET dates)

CoS-064 guardrails
------------------
1) translated_main_fair (fair == ask) rows are banned from all ROI/EDGE claims;
   historical star odds use real-vig book_contract only; F3 uses real Kalshi
   asks with spread <= 0.05 (both sides) and exact ceil taker fees.
2) ET slate_date from UTC -> America/New_York; full multi-date Dec-2026
   quote_time_log + results.jsonl coverage audit.
3) Shadow maker pipeline (maker_fill_simulator.py on shadow_sim.parquet) is
   run as diagnostic only (shadow dates < 15; no maker ROI/EDGE claim).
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
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.special import expit, logit as sp_logit, gammaln, ndtri, ndtr, stdtr, stdtrit
from scipy.stats import binom, nbinom

warnings.filterwarnings("ignore")
T0 = time.time()

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq660_fbq625_c4_nhl_liquid_f3_team_win_star_pts_and_under_dog_skellam"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
TMP_PREDS = os.path.join(HERE, "_fbq660_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq660_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq660_tmp_claim.json")

F550_PATH = os.path.join(HERE, "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622_PATH = os.path.join(HERE, "fbq622_containment_sgp_vs_rfq.py")
F625_PATH = os.path.join(HERE, "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.py")
F496_PATH = os.path.join(HERE, "fbq496_nhl_goalie_gsax_backup_shock_alt_totals_spreads.py")
F638_PATH = os.path.join(HERE, "fbq638_nhl_pp_pk_differential_goalie_rebound_control_totals.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")

STUDY = "FBQ-660"
SEED = 6602026
B_BOOT = int(os.environ.get("FBQ660_B", "2000"))
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
RFQ_CUT_CONST = 1.0854
BAD_MMDD = {"11-28", "11-29"}
MIN_CELL_N = 50
MIN_ROI_N = 10
MIN_DATES = 15
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
F3_TRAIN = ["2023-24", "2024-25", "2025-26"]
CELL_A = "A_TEAMWIN_STAR_YES"
CELL_B = "B_UNDER_DOG_PLUS"
MODELS_A = ["SK_ZINB_IND", "SK_ZINB_SHARED", "SK_ZINB_T2735U", "SK_ZINB_COP_T4", "SK_ZINB_COP_GAUSS", "RESID_T2735U"]
MODELS_B = ["SK_IND_JOINT", "SK_TOTAL_IPF", "SK_TOTAL_IPF_T2735U", "SK_COP_T4", "SK_COP_GAUSS", "RESID_T2735U"]

# Prize/contract grid for margin/total IPF
M_MAX = 10
T_MAX = 16
T_VALS = np.arange(0, T_MAX + 1, dtype=float)
M_VALS = np.arange(-M_MAX, M_MAX + 1, dtype=float)
VALID_TM = ((T_VALS[:, None] >= np.abs(M_VALS[None, :])) &
            (((T_VALS[:, None] - M_VALS[None, :]) % 2) == 0) &
            (M_VALS[None, :] != 0) & (T_VALS[:, None] > 0))
POIS_K = 14
POIS_G = np.arange(0, POIS_K + 1, dtype=float)


def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time() - T0:6.1f}s | {rss:.0f}MB] {msg}", flush=True)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = _load("fbq550_mod", F550_PATH)
F622 = _load("fbq622_mod", F622_PATH)
F625 = _load("fbq625_mod", F625_PATH)
M496 = _load("fbq496_mod", F496_PATH)
M638 = _load("fbq638_mod", F638_PATH)
SIM = _load("maker_fill_simulator", SIM_PATH)
json_clean = M496._json_clean
norm_team = lambda x: M496.norm_team({"UTAH": "UTA"}.get(str(x).strip().upper(), x))
# robust alias wrapper
_ALIAS_LOCAL = dict(M496.ALIAS)
_ALIAS_LOCAL.update({"UTAH": "UTA", "UTAHH": "UTA", "UTA": "UTA", "WAS": "WSH", "WIN": "WPG"})


def norm_team(x):  # noqa: F811
    s = str(x).strip().upper()
    return _ALIAS_LOCAL.get(s, s)


def strip_acc(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c))


def norm_name(s):
    s = re.sub(r"[^a-z ]", "", strip_acc(s).lower())
    return re.sub(r"\s+", " ", s).strip()


def nkey_fn(full):
    toks = norm_name(full).split()
    if not toks:
        return ""
    if len(toks) == 1:
        return toks[0]
    return toks[0][0] + " " + toks[-1]


def mmdd(s):
    s = str(s)
    return s[5:10] if len(s) >= 10 else ""


def clamp(x, lo=1e-6, hi=1.0 - 1e-6):
    return np.clip(np.asarray(x, float), lo, hi)


def _num(df, c, default=np.nan):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce").to_numpy(float)
    return np.full(len(df), default, dtype=float)


# ---------------------------------------------------------------------------
# Poisson / Skellam / underdispersed total / parity IPF
# ---------------------------------------------------------------------------
def poisson_pmf_grid(lams, grid=POIS_G):
    lams = np.asarray(lams, float)[:, None]
    g = grid[None, :]
    return np.exp(-lams + g * np.log(np.maximum(lams, 1e-12)) - gammaln(g + 1.0))


def ot_win_prob(lh, la, grid=POIS_G):
    """P(team wins) with Poisson goals and tie -> OT/SO 50/50 (final margin +-1)."""
    Ph = poisson_pmf_grid(lh, grid)
    Pa = poisson_pmf_grid(la, grid)
    win = np.zeros(len(Ph))
    tie = np.zeros(len(Ph))
    for i in range(len(grid)):
        for j in range(len(grid)):
            prod = Ph[:, i] * Pa[:, j]
            if i > j:
                win += prod
            elif i == j:
                tie += prod
    return win + 0.5 * tie


def ot_margin_pmf(lh, la, grid=POIS_G):
    """Final margin PMF on M_VALS after OT tie reallocation (+-1 50/50)."""
    Ph = poisson_pmf_grid(lh, grid)
    Pa = poisson_pmf_grid(la, grid)
    N = len(Ph)
    out = np.zeros((N, len(M_VALS)))
    for i in range(len(grid)):
        for j in range(len(grid)):
            prod = Ph[:, i] * Pa[:, j]
            m = int(round(grid[i] - grid[j]))
            if m != 0 and abs(m) <= M_MAX:
                out[:, m + M_MAX] += prod
            elif m == 0:
                out[:, 1 + M_MAX] += 0.5 * prod
                out[:, -1 + M_MAX] += 0.5 * prod
    s = out.sum(axis=1, keepdims=True)
    return np.where(s > 0, out / s, out)


def _margin_probs_vec(lh, la, fav_home):
    pmf = ot_margin_pmf(lh, la)
    p_home = pmf[:, M_VALS > 0].sum(1)
    fav_home = np.asarray(fav_home, bool)
    p_fav_home = pmf[:, M_VALS >= 2].sum(1)
    p_fav_away = pmf[:, M_VALS <= -2].sum(1)
    return p_home, np.where(fav_home, p_fav_home, p_fav_away)


def solve_skellam_anchors(p_home, p_fav, fav_home):
    """Solve (log lam_h, log lam_a) to match market P(home win) and P(fav covers -1.5)."""
    p_home = clamp(p_home, 0.03, 0.97)
    p_fav = clamp(p_fav, 0.03, 0.97)
    N = len(p_home)
    s = expit(sp_logit(p_home) * 0.85)
    lh = 3.0 * s
    la = 3.0 * (1.0 - s)
    for _ in range(28):
        p1, p2 = _margin_probs_vec(lh, la, fav_home)
        r1 = p1 - p_home
        r2 = p2 - p_fav
        if max(np.max(np.abs(r1)), np.max(np.abs(r2))) < 2e-4:
            break
        eps = 1e-3
        p1a, p2a = _margin_probs_vec(lh * (1.0 + eps), la, fav_home)
        p1b, p2b = _margin_probs_vec(lh, la * (1.0 + eps), fav_home)
        J11 = (p1a - p1) / eps
        J12 = (p1b - p1) / eps
        J21 = (p2a - p2) / eps
        J22 = (p2b - p2) / eps
        det = J11 * J22 - J12 * J21
        det = np.where(np.abs(det) < 1e-8, np.where(det >= 0, 1e-8, -1e-8), det)
        dlh = (J22 * r1 - J12 * r2) / det
        dla = (-J21 * r1 + J11 * r2) / det
        lh = np.clip(lh * np.exp(np.clip(-dlh, -0.4, 0.4)), 0.15, 8.0)
        la = np.clip(la * np.exp(np.clip(-dla, -0.4, 0.4)), 0.15, 8.0)
    p1, p2 = _margin_probs_vec(lh, la, fav_home)
    err = float(max(np.mean(np.abs(p1 - p_home)), np.mean(np.abs(p2 - p_fav))))
    return lh, la, err


def total_pmf_underdisp(mu, phi):
    """Underdispersed discrete total PMF (binomial N=round(mu/(1-phi)), p=mu/N)."""
    mu = np.clip(np.asarray(mu, float), 0.5, 20.0)
    phi = float(np.clip(phi, 0.70, 1.10))
    q = max(1.0 - phi, 0.02)
    N = np.maximum(np.round(mu / q), 1.0)
    p = np.clip(mu / N, 0.02, 0.95)
    pmf = binom.pmf(T_VALS[None, :], N[:, None], p[:, None])
    pmf[:, 0] = 0.0
    s = pmf.sum(axis=1, keepdims=True)
    pmf = np.where(s > 0, pmf / s, pmf)
    return pmf


def solve_total_mean(p_over, line, phi):
    p_over = clamp(p_over, 0.02, 0.98)
    lo = np.full(len(p_over), 0.8)
    hi = np.full(len(p_over), 13.0)
    line = np.asarray(line, float)
    mask = T_VALS[None, :] > line[:, None]
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        pmf = total_pmf_underdisp(mid, phi)
        p = (pmf * mask).sum(1)
        too = p > p_over
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
    return 0.5 * (lo + hi)


def ipf_joint(t_pmf, m_pmf, iters=45):
    J = t_pmf[:, :, None] * m_pmf[:, None, :]
    J = J * VALID_TM[None, :, :]
    for _ in range(iters):
        rs = J.sum(axis=2, keepdims=True)
        J = np.where(rs > 1e-12, J * (t_pmf[:, :, None] / np.maximum(rs, 1e-12)), J)
        cs = J.sum(axis=1, keepdims=True)
        J = np.where(cs > 1e-12, J * (m_pmf[:, None, :] / np.maximum(cs, 1e-12)), J)
    return J


def combo_b_prob(J, line, fav_home):
    """P(T < line AND underdog +1.5 covers) from joint J[t,m]."""
    line = np.asarray(line, float)
    mask_t = T_VALS[None, :] < line[:, None]          # (N,T)
    mt = mask_t[:, :, None]                            # (N,T,1)
    fav_home = np.asarray(fav_home, bool)
    dog_cov_home_fav = (M_VALS <= 1)[None, None, :]   # favourite is home -> dog (away) covers if M<=1
    dog_cov_away_fav = (M_VALS >= -1)[None, None, :]  # favourite is away -> dog (home) covers if M>=-1
    mm = np.where(fav_home[:, None, None], dog_cov_home_fav, dog_cov_away_fav)
    return (J * mt * mm).sum(axis=(1, 2))


# ---------------------------------------------------------------------------
# Star team-goal shared factor: joint (team goals, opp goals) -> win & star
# ---------------------------------------------------------------------------
def shared_combo_from_goals(lam_t, lam_o, eta_base, b_g, p_star_target):
    """Calibrate P(star>=1 | team goals g) to match structural marginal and
    compute P(team win AND star>=1) with OT tie resolution."""
    lam_t = np.asarray(lam_t, float)
    lam_o = np.asarray(lam_o, float)
    eta_base = np.asarray(eta_base, float)
    p_star_target = clamp(p_star_target, 1e-5, 1.0 - 1e-5)
    N = len(lam_t)
    Ph = poisson_pmf_grid(lam_t)
    Pa = poisson_pmf_grid(lam_o)
    # final team-goals marginal G (0..POIS_K+1)
    Gmax = POIS_K + 1
    G = np.arange(Gmax + 1, dtype=float)
    pmf_G = np.zeros((N, Gmax + 1))
    win_mass = {}
    # regular outcomes (g != g')
    for i in range(POIS_K + 1):
        for j in range(POIS_K + 1):
            prod = Ph[:, i] * Pa[:, j]
            if i != j:
                pmf_G[:, i] += prod
            else:
                # tie: half win with final G=i+1, half loss with final G=i
                pmf_G[:, i] += 0.5 * prod
                if i + 1 <= Gmax:
                    pmf_G[:, i + 1] += 0.5 * prod
    s = pmf_G.sum(axis=1, keepdims=True)
    pmf_G = np.where(s > 0, pmf_G / s, pmf_G)
    # bisection intercept shift a so E_G[expit(eta_base + a + b_g*(G-lam_t))] = p_star_target
    lo = np.full(N, -8.0)
    hi = np.full(N, 8.0)
    Gc = G[None, :]
    dt = (Gc - lam_t[:, None])
    for _ in range(32):
        mid = 0.5 * (lo + hi)
        eta = eta_base[:, None] + mid[:, None] + b_g * dt
        pg = expit(np.clip(eta, -30, 30))
        avg = (pmf_G * pg).sum(axis=1)
        too = avg > p_star_target
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
    a = 0.5 * (lo + hi)
    p_star_g = expit(np.clip(eta_base[:, None] + a[:, None] + b_g * dt, -30, 30))  # (N,G)
    # combo = sum regular wins P(i,j)*p_star_g(i) + tie win 0.5*P(i,i)*p_star_g(i+1)
    combo = np.zeros(N)
    for i in range(POIS_K + 1):
        for j in range(POIS_K + 1):
            prod = Ph[:, i] * Pa[:, j]
            if i > j:
                combo += prod * p_star_g[:, i]
            elif i == j:
                combo += 0.5 * prod * p_star_g[:, min(i + 1, Gmax)]
    p_win = ot_win_prob(lam_t, lam_o)
    return np.clip(combo, 1e-6, 1.0 - 1e-6), p_win, p_star_g


# ---------------------------------------------------------------------------
# Regularized Poisson GLM / offset logit wrappers
# ---------------------------------------------------------------------------
def fit_pois_glm(X, y, lam=20.0, iters=28):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    mu[~np.isfinite(mu)] = 0.0
    sd[~np.isfinite(sd) | (sd < 1e-9)] = 1.0
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    Z = np.column_stack([np.ones(len(Z)), Z])
    d = Z.shape[1]
    w = np.zeros(d)
    w[0] = math.log(max(float(np.mean(y)), 0.05))
    reg = np.eye(d) * lam
    reg[0, 0] = 1e-4
    for _ in range(iters):
        eta = np.clip(Z @ w, -6.0, 4.0)
        m = np.exp(eta)
        g = Z.T @ (m - y) + reg @ w
        H = (Z * m[:, None]).T @ Z + reg + 1e-6 * np.eye(d)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        w_new = w - step
        if np.max(np.abs(w_new)) > 30.0:
            w_new = w - 0.25 * step
        w = w_new
        if np.linalg.norm(step) < 1e-6:
            break
    return {"mu": mu, "sd": sd, "w": w}


def pred_pois_glm(model, X):
    X = np.asarray(X, float)
    Z = np.nan_to_num((X - model["mu"]) / model["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    Z = np.column_stack([np.ones(len(Z)), Z])
    return np.exp(np.clip(Z @ model["w"], -6.0, 4.0))


def prep_fill_scale(Xtr, Xte, med=None):
    Xtr = np.asarray(Xtr, float)
    Xte = np.asarray(Xte, float)
    if med is None:
        med = np.nanmedian(Xtr, axis=0)
        med[~np.isfinite(med)] = 0.0
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    return Xtr, Xte, med


# ---------------------------------------------------------------------------
# Feature definitions
# ---------------------------------------------------------------------------
PAIR_FEATS = [
    "gsaa60", "gsax60", "g_sv_reg", "g_q", "start_share", "g_rest", "g_b2b", "backup", "team_b2b",
    "pp_xgf60", "pk_xga60", "pp_hdxgf60", "pk_hdxga60", "pp_goals60", "pk_goals60",
    "pens_prior_pg", "drawn_prior_pg", "g_reb_rate", "g_hd_share", "g_hd_reb_allow",
    "g_reb_ctrl", "g_hd_xg60", "g_reb60", "shots_rate", "shots_allowed", "shooting_pct",
    "save_pct", "pdo", "ppg_for", "ppg_against", "pens_rate", "hits_pg", "blocks_pg",
    "pace_mean", "total_mean", "total_sd", "margin_sd", "close_rate", "ot_rate",
    "rest_days", "b2b", "three_in_four", "drawn_rate", "gf_roll10", "ga_roll10",
    "pull_secs_roll10", "en_ga_roll10", "en_gf_roll10", "sog_f_roll10", "sog_a_roll10",
    "n_prior", "pp_prior_ok", "g_reb_prior_ok",
]

GOAL_BASE_OWN = ["shots_rate", "shooting_pct", "ppg_for", "ppg_against", "pens_rate",
                 "gf_roll10", "ga_roll10", "save_pct", "rest_days", "b2b", "pace_mean"]
GOAL_T2735_OWN = GOAL_BASE_OWN + [
    "pp_xgf60", "pk_xga60", "pp_goals60", "pk_goals60", "drawn_rate", "gsaa60", "gsax60",
    "g_reb_ctrl", "g_reb_rate", "g_hd_reb_allow", "g_hd_xg60", "g_reb60", "backup",
    "g_b2b", "start_share", "g_rest", "team_b2b", "pull_secs_roll10", "en_ga_roll10",
    "en_gf_roll10", "sog_f_roll10", "sog_a_roll10", "pp_prior_ok", "g_reb_prior_ok",
]

STAR_FEATS_BASE = ["prior_pts_eb", "prior_toi_eb", "prior_pp_share_eb",
                   "pp_share_prior_s", "pp_unit_prior_s", "point_rate60_prior_s",
                   "pos_D", "is_home", "log_lam_team", "log_lam_opp"]
STAR_FEATS_T2735U = STAR_FEATS_BASE + [
    "t_pp_xgf60", "o_pk_xga60", "t_pk_xga60", "o_pp_xgf60", "t_pp_goals60", "o_pk_goals60",
    "t_gsaa60", "o_gsaa60", "t_gsax60", "o_gsax60", "t_g_reb_ctrl", "o_g_hd_reb_allow",
    "t_backup", "o_backup", "t_b2b", "o_b2b", "t_pull_secs_roll10", "o_pull_secs_roll10",
    "t_en_ga_roll10", "o_en_ga_roll10", "t_drawn_rate", "t_ppg_for", "o_ppg_against",
    "t_shots_rate", "o_shots_allowed", "t_save_pct", "o_save_pct", "t_pace_mean", "t_rest_days",
    "cr_pp1_x_reb", "cr_star_goalie_gap", "cr_goalie_gap",
]
RESID_A_FEATS = ["prior_pts_eb", "prior_toi_eb", "prior_pp_share_eb",
                 "pp_share_prior_s", "pp_unit_prior_s", "point_rate60_prior_s", "pos_D", "is_home",
                 "t_gsaa60", "o_gsaa60", "t_gsax60", "o_gsax60", "t_g_reb_ctrl", "o_g_hd_reb_allow",
                 "t_backup", "o_backup", "t_g_b2b", "o_g_b2b", "t_pull_secs_roll10", "o_pull_secs_roll10",
                 "t_en_ga_roll10", "o_en_ga_roll10", "t_pp_xgf60", "o_pk_xga60", "t_pk_xga60", "o_pp_xgf60",
                 "t_drawn_rate", "t_pens_rate", "t_ppg_for", "o_ppg_against", "t_shots_rate", "o_shots_allowed",
                 "t_pace_mean", "t_rest_days", "cr_pp1_x_reb", "cr_star_goalie_gap", "cr_goalie_gap"]

RESID_B_FEATS = [
    "t_gsaa60", "o_gsaa60", "t_gsax60", "o_gsax60", "t_g_reb_ctrl", "o_g_hd_reb_allow",
    "t_backup", "o_backup", "t_g_b2b", "o_g_b2b", "t_pull_secs_roll10", "o_pull_secs_roll10",
    "t_en_ga_roll10", "o_en_ga_roll10", "t_pp_xgf60", "o_pk_xga60", "t_pk_xga60", "o_pp_xgf60",
    "t_drawn_rate", "t_pens_rate", "t_ppg_for", "o_ppg_against", "t_shots_rate", "o_shots_allowed",
    "t_save_pct", "o_save_pct", "t_pace_mean", "o_pace_mean", "t_rest_days", "o_rest_days",
    "t_g_hd_reb_allow", "o_g_reb_rate", "line_total_c", "cr_pp_x_opp_reb", "cr_pull_x_close",
    "cr_b2b_x_pace", "cr_gsax_x_pp", "cr_discipline_x_pp", "cr_goalie_gap", "cr_reb_gap",
]

CREATIVE_VARS = [
    ("cr_pp_x_opp_reb", "PP xGF60 x opposing goalie HD rebound-allowance"),
    ("cr_pull_x_close", "opponent empty-net pull timing x team close-game rate"),
    ("cr_b2b_x_pace", "B2B/backup goalie x game pace"),
    ("cr_gsax_x_pp", "goalie prior GSAx/60 x team PP xGF/60"),
    ("cr_discipline_x_pp", "team net discipline (drawn-taken) x PP xGF/60"),
    ("cr_goalie_gap", "own minus opponent goalie GSAA/60"),
    ("cr_reb_gap", "own goalie rebound control minus opp HD rebound allowance"),
    ("cr_en_pace", "own EN goals allowed rolling x pace"),
]


# ---------------------------------------------------------------------------
# Data builders
# ---------------------------------------------------------------------------
def attach_team_roll_stats(g, roll_df, suffix_map):
    out = g.copy()
    for sfx, tc, oc in suffix_map:
        mp = roll_df.rename(columns={"team": tc})
        out = out.merge(mp, on=["gid", tc], how="left", suffixes=("", "_dup"))
    return out


def compute_team_roll_from_tg(tg):
    x = tg.copy()
    x["gid"] = x["gid"].astype(str)
    x["date"] = x["date"].astype(str).str[:10]
    x["team"] = x["team"].map(norm_team)
    x = x.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    cols = ["gf", "ga", "sog_f", "sog_a", "pull_secs", "en_gf", "en_ga"]
    for c in cols:
        x[c] = pd.to_numeric(x.get(c, 0.0), errors="coerce").fillna(0.0)
    grp = x.groupby(["season", "team"], sort=False)
    out = x[["gid", "team"]].copy()
    for c in cols:
        val = grp[c].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
        out[c + "_roll10"] = val.to_numpy(float)
    # prior-season team mean fallback
    prior = x.groupby(["season", "team"])[cols].mean().reset_index()
    prior["season_next"] = prior["season"].map({2023: "2024-25", 2024: "2025-26", 2025: "2026-27"})
    return out.drop_duplicates(["gid", "team"]), prior


def build_player_season_agg(con):
    d = con.execute("""
        SELECT gid, pid, team, opp, date, season, pos_D, y_points, y_goals, y_assists,
               cur_toi, pp_share, pp_unit, point_rate60_prior
        FROM read_parquet('@H@/fs_nhl_dataset.parquet')
        WHERE season IN ('2023-24','2024-25','2025-26')
    """.replace("@H@", HERE)).fetchdf()
    d["date"] = d["date"].astype(str).str[:10]
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    for c in ["y_points", "y_goals", "y_assists", "cur_toi", "pp_share", "pp_unit"]:
        d[c] = pd.to_numeric(d.get(c, 0.0), errors="coerce").fillna(0.0)
    season_agg = d.groupby(["season", "pid"]).agg(
        s_pts=("y_points", "mean"), s_toi=("cur_toi", "mean"),
        s_pp_share=("pp_share", "mean"), s_pp_unit=("pp_unit", "mean"),
        s_toi_sum=("cur_toi", "sum"), s_pts_sum=("y_points", "sum"),
        s_n=("y_points", "size")).reset_index()
    season_agg["s_point_rate60"] = np.where(
        season_agg["s_toi_sum"] > 0, season_agg["s_pts_sum"] / (season_agg["s_toi_sum"] / 60.0), 1.6)
    prev_map = {"2023-24": None, "2024-25": "2023-24", "2025-26": "2024-25", "2026-27": "2025-26"}
    agg_map = {}
    for r in season_agg.itertuples(index=False):
        agg_map[(r.season, r.pid)] = {
            "pts": float(r.s_pts), "toi": float(r.s_toi),
            "pp_share": float(r.s_pp_share), "pp_unit": float(r.s_pp_unit),
            "point_rate60": float(r.s_point_rate60),
        }
    return d, agg_map, prev_map


def prior_season_feats(season, pid, agg_map, prev_map, defaults):
    ps = prev_map.get(str(season))
    if ps is not None and (ps, str(pid)) in agg_map:
        return agg_map[(ps, str(pid))]
    return defaults


def build_hist_games_and_star(con, flags, mp_map, prior, st_map, st_gmean, gr_map, gr_gmean):
    log("building historical NHL games panel (2023-24..2025-26) ...")
    hist = M496.build_hist_games(flags, mp_map, prior)
    hist["gid"] = hist["gid"].astype(str)
    hist["date"] = hist["date"].astype(str).str[:10]
    hist["season"] = hist["season"].astype(str)
    hist["team_h"] = hist["team_h"].map(norm_team)
    hist["team_a"] = hist["team_a"].map(norm_team)
    # Nov 28-29 exclusion
    n_before = len(hist)
    hist = hist[~hist["date"].map(mmdd).isin(BAD_MMDD)].copy()
    log(f"hist games={n_before:,} after Nov28-29 exclusion={len(hist):,}")

    # team rolling stats from team_games.pkl (causal prior 10)
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["season"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    roll_tg, prior_tg = compute_team_roll_from_tg(tg)
    roll_cols = ["gf_roll10", "ga_roll10", "sog_f_roll10", "sog_a_roll10",
                 "pull_secs_roll10", "en_ga_roll10", "en_gf_roll10"]
    for sfx, tc in (("_h", "team_h"), ("_a", "team_a")):
        ren = {"team": tc}
        ren.update({c: c + sfx for c in roll_cols})
        mp = roll_tg.rename(columns=ren)
        drop_cols = [c for c in mp.columns if c in hist.columns and c not in ("gid", tc)]
        mp = mp.drop(columns=drop_cols)
        hist = hist.merge(mp, on=["gid", tc], how="left")
    # fill rolling NaNs with prior season team mean / league mean
    prior_tg_key = {}
    for r in prior_tg.itertuples(index=False):
        prior_tg_key[(r.season_next, r.team)] = r
    for c in ["gf_roll10", "ga_roll10", "sog_f_roll10", "sog_a_roll10", "pull_secs_roll10",
              "en_ga_roll10", "en_gf_roll10"]:
        src = c.replace("_roll10", "")
        league = float(tg[src].astype(float).mean())
        for sfx in ("_h", "_a"):
            vals = []
            for s, tm, cur in zip(hist["season"], hist["team" + sfx], hist[c + sfx]):
                if np.isfinite(cur):
                    vals.append(cur)
                else:
                    pr = prior_tg_key.get((s, tm))
                    vals.append(float(getattr(pr, src)) if pr is not None else league)
            hist[c + sfx] = vals

    # drawn-penalty rolling (team_games opp_pens)
    tg2 = tg.copy()
    tg2["gid"] = tg2["gid"].astype(str)
    tg2["date"] = tg2["date"].astype(str).str[:10]
    tg2["team"] = tg2["team"].map(norm_team)
    tg2["drawn"] = pd.to_numeric(tg2.get("opp_pens", 0.0), errors="coerce").fillna(0.0)
    dr_hist = M638.rolling_drawn(tg2)
    for sfx, tc in (("_h", "team_h"), ("_a", "team_a")):
        mp = dr_hist.rename(columns={"team": tc, "drawn_rate": "drawn_rate" + sfx})
        hist = hist.merge(mp, on=["gid", tc], how="left")

    # prior season ST xG + goalie rebound control
    hist = M638.build_st_prior_and_goalie_features(hist, st_map, st_gmean, gr_map, gr_gmean)

    # fill drawn/pens with prior / 4.0
    for sfx in ("_h", "_a"):
        col = "drawn_rate" + sfx
        fill = pd.to_numeric(hist.get("drawn_prior_pg" + sfx, 4.0), errors="coerce")
        hist[col] = pd.to_numeric(hist.get(col), errors="coerce").fillna(fill).fillna(4.0)
        hist["pens_rate" + sfx] = pd.to_numeric(hist.get("pens_rate" + sfx), errors="coerce").fillna(
            pd.to_numeric(hist.get("pens_prior_pg" + sfx, 4.0), errors="coerce")).fillna(4.0)

    # standard score columns
    hist["home_score"] = pd.to_numeric(hist["gf_h_fin"], errors="coerce")
    hist["away_score"] = pd.to_numeric(hist["ga_h_fin"], errors="coerce")
    hist["total"] = hist["home_score"] + hist["away_score"]
    hist["margin"] = hist["home_score"] - hist["away_score"]

    # ----- star player panel -----
    log("building historical star player prior features + market legs ...")
    d, agg_map, prev_map = build_player_season_agg(con)
    defaults = {"pts": 0.45, "toi": 16.5, "pp_share": 0.27, "pp_unit": 0.27, "point_rate60": 1.6}
    # attach static prior-season features for each row's season
    pri = np.array([prior_season_feats(s, p, agg_map, prev_map, defaults)
                    for s, p in zip(d["season"], d["pid"])], dtype=object)
    d["pp_share_prior_s"] = [x["pp_share"] for x in pri]
    d["pp_unit_prior_s"] = [x["pp_unit"] for x in pri]
    d["point_rate60_prior_s"] = [x["point_rate60"] for x in pri]
    d["static_pts_prior"] = [x["pts"] for x in pri]
    d["static_toi_prior"] = [x["toi"] for x in pri]
    d["static_pp_prior"] = [x["pp_share"] for x in pri]
    # DNP exclude
    d = d[d["cur_toi"] > 0].copy()
    d = d.sort_values(["season", "pid", "date", "gid"]).reset_index(drop=True)
    # causal rolling prior-10 with pseudo-count k=5 toward last season mean
    kstar = 5.0
    for c, prior_col, out_col in [("y_points", "static_pts_prior", "prior_pts_eb"),
                                  ("cur_toi", "static_toi_prior", "prior_toi_eb"),
                                  ("pp_share", "static_pp_prior", "prior_pp_share_eb")]:
        s = d.groupby(["season", "pid"], sort=False)[c].shift(1)
        gb = s.groupby([d["season"], d["pid"]], sort=False)
        cs = gb.rolling(10, min_periods=0).sum().reset_index(level=[0, 1], drop=True)
        cn = gb.rolling(10, min_periods=0).count().reset_index(level=[0, 1], drop=True)
        cs = cs.to_numpy(float)
        cn = cn.to_numpy(float)
        d[out_col] = (cs + kstar * d[prior_col].to_numpy(float)) / (cn + kstar)

    # real-vig player points line 0.5 legs (book_contract only; fair != ask)
    pl = con.execute("""
        SELECT gid, entity, fair, ask, hit, actual, date, season, price_source
        FROM read_parquet('@H@/fs_parlay_legs.parquet')
        WHERE sport='NHL' AND market='player_points' AND upper(side)='YES' AND line=0.5
    """.replace("@H@", HERE)).fetchdf()
    n_legs_all = len(pl)
    pl = pl[(pl["price_source"].astype(str) == "book_contract") &
            (pd.to_numeric(pl["fair"], errors="coerce").between(0.01, 0.99)) &
            (np.abs(pd.to_numeric(pl["fair"], errors="coerce") -
                    pd.to_numeric(pl["ask"], errors="coerce")) > 1e-9)].copy()
    pm = con.execute("""
        SELECT DISTINCT lower(trim(player)) pkey, pid
        FROM read_parquet('@H@/fs_nhl_contracts_features.parquet')
    """.replace("@H@", HERE)).fetchdf()
    pmap = dict(zip(pm["pkey"].astype(str), pm["pid"].astype(str)))
    pl["pid"] = [pmap.get(str(x).lower().strip()) for x in pl["entity"]]
    pl["gid"] = pl["gid"].astype(str)
    pl["date"] = pl["date"].astype(str).str[:10]
    pl["season"] = pl["season"].astype(str)
    pl = pl[pl["pid"].notna()].copy()
    m = pl.merge(d[["gid", "pid", "team", "opp", "date", "season", "pos_D", "y_points", "y_goals",
                    "pp_share_prior_s", "pp_unit_prior_s", "point_rate60_prior_s", "prior_pts_eb",
                    "prior_toi_eb", "prior_pp_share_eb", "cur_toi"]],
                 on=["gid", "pid", "date", "season"], how="inner", suffixes=("", "_d"))
    m["y_star"] = (pd.to_numeric(m["hit"], errors="coerce") > 0.5).astype(int)
    m["y_points_ge1"] = (pd.to_numeric(m["y_points"], errors="coerce") >= 1).astype(int)
    star_agree = float((m["y_star"] == m["y_points_ge1"]).mean()) if len(m) else None
    log(f"hist parlay legs={n_legs_all:,} real-vig kept={len(pl):,} matched={len(m):,} hit_agree={star_agree}")
    m = m[m["cur_toi"] > 0].copy()
    m = m.sort_values(["gid", "team", "prior_pts_eb", "cur_toi"], ascending=[True, True, False, False])
    star = m.groupby(["gid", "team"], sort=False).head(1).copy()
    star["team"] = star["team"].map(norm_team)
    log(f"hist star team-rows={len(star):,} games={star['gid'].nunique()} seasons={star.groupby('season')['gid'].nunique().to_dict()}")

    # team-long frame from hist
    long_hist = make_team_long(hist)
    panel_a = star.merge(long_hist, on=["gid", "team"], how="inner", suffixes=("", "_g"))
    # market/outcome columns from align
    hist_by_gid = hist.set_index("gid")
    panel_a["close_p_ml"] = panel_a["gid"].map(hist_by_gid["close_p_ml"])
    panel_a["close_p_over"] = panel_a["gid"].map(hist_by_gid["close_p_over"])
    panel_a["close_tot"] = panel_a["gid"].map(hist_by_gid["close_tot"])
    panel_a["close_p_pl_fav"] = panel_a["gid"].map(hist_by_gid["close_p_pl_fav"])
    panel_a["p_win_mkt"] = np.where(panel_a["is_home"] == 1, panel_a["close_p_ml"], 1.0 - panel_a["close_p_ml"])
    panel_a["p_star_mkt"] = pd.to_numeric(panel_a["fair"], errors="coerce")
    panel_a["p_B1"] = clamp(panel_a["p_win_mkt"]) * clamp(panel_a["p_star_mkt"])
    panel_a["y"] = ((panel_a["y_win_team"] > 0.5) & (panel_a["y_star"] > 0.5)).astype(int)
    panel_a["date"] = panel_a["date"].astype(str)
    panel_a = panel_a[(panel_a["price_source"].astype(str) == "book_contract") &
                      panel_a["p_star_mkt"].notna() &
                      panel_a["close_p_ml"].notna()].copy()
    panel_a = panel_a[~panel_a["date"].map(mmdd).isin(BAD_MMDD)].copy()
    add_star_creative(panel_a)
    log(f"hist panel_a rows={len(panel_a):,} seasons={panel_a.groupby('season')['gid'].nunique().to_dict()} "
        f"hit={panel_a['y'].mean():.4f} mean_B1={panel_a['p_B1'].mean():.4f}")

    # game panel for family B (half-integer total lines to avoid pushes)
    gB = hist.copy()
    gB = gB[pd.to_numeric(gB["close_p_ml"], errors="coerce").between(0.01, 0.99) &
            pd.to_numeric(gB["close_p_over"], errors="coerce").between(0.01, 0.99) &
            pd.to_numeric(gB["close_p_pl_fav"], errors="coerce").between(0.01, 0.99) &
            pd.to_numeric(gB["close_tot"], errors="coerce").notna() &
            gB["home_score"].notna() & gB["away_score"].notna()].copy()
    n_before_half = len(gB)
    gB = gB[(pd.to_numeric(gB["close_tot"], errors="coerce") % 1.0).abs().sub(0.5).abs() < 1e-6].copy()
    log(f"hist game panel_B valid={n_before_half:,} half-line kept={len(gB):,} "
        f"(integer push lines dropped={n_before_half - len(gB)})")
    gB["fav_home"] = (pd.to_numeric(gB["close_p_ml"], errors="coerce") >= 0.5).astype(int)
    gB["line_total"] = pd.to_numeric(gB["close_tot"], errors="coerce")
    gB["y_under"] = (gB["total"] < gB["line_total"]).astype(int)
    marg = gB["margin"].to_numpy(float)
    fav_home_b = gB["fav_home"].to_numpy(int) == 1
    gB["y_fav_cover"] = np.where(fav_home_b, (marg >= 2).astype(int), (marg <= -2).astype(int))
    gB["y_dog"] = 1 - gB["y_fav_cover"]
    gB["y"] = (gB["y_under"] * gB["y_dog"]).astype(int)
    gB["p_under_mkt"] = 1.0 - pd.to_numeric(gB["close_p_over"], errors="coerce")
    gB["p_dog_mkt"] = 1.0 - pd.to_numeric(gB["close_p_pl_fav"], errors="coerce")
    gB["p_B1"] = clamp(gB["p_under_mkt"]) * clamp(gB["p_dog_mkt"])
    gB["p_home_win_mkt"] = pd.to_numeric(gB["close_p_ml"], errors="coerce")
    gB["p_fav_cover_mkt"] = pd.to_numeric(gB["close_p_pl_fav"], errors="coerce")
    gB["p_over_mkt"] = pd.to_numeric(gB["close_p_over"], errors="coerce")
    gB["line_total_c"] = gB["line_total"] - 6.5
    gB["date"] = gB["date"].astype(str)
    # attach team-long home-row t_/o_ features
    lh = long_hist[long_hist["is_home"] == 1].copy()
    tcols = [c for c in lh.columns if c.startswith("t_") or c.startswith("o_")]
    gB = gB.merge(lh[["gid"] + tcols], on="gid", how="left")
    add_game_creative(gB)
    log(f"hist panel_B rows={len(gB):,} seasons={gB.groupby('season')['gid'].nunique().to_dict()} "
        f"hit={gB['y'].mean():.4f} under={gB['y_under'].mean():.4f} dog={gB['y_dog'].mean():.4f} mean_B1={gB['p_B1'].mean():.4f}")

    data_info = {"n_hist_games": int(len(hist)), "n_hist_star_rows": int(len(panel_a)),
                 "n_hist_games_B": int(len(gB)), "hist_star_rows_by_season": panel_a.groupby("season").size().to_dict(),
                 "hist_star_games_by_season": panel_a.groupby("season")["gid"].nunique().to_dict(),
                 "hist_hit_agree": star_agree, "hist_integer_lines_dropped": int(n_before_half - len(gB))}
    return hist, long_hist, panel_a, gB, data_info


def add_star_creative(f):
    f["cr_pp1_x_reb"] = pd.to_numeric(f.get("pp_share_prior_s"), errors="coerce") * pd.to_numeric(f.get("o_g_hd_reb_allow"), errors="coerce")
    f["cr_star_goalie_gap"] = pd.to_numeric(f.get("prior_pts_eb"), errors="coerce") * (
        pd.to_numeric(f.get("t_gsaa60"), errors="coerce") - pd.to_numeric(f.get("o_gsaa60"), errors="coerce"))
    f["cr_goalie_gap"] = pd.to_numeric(f.get("t_gsaa60"), errors="coerce") - pd.to_numeric(f.get("o_gsaa60"), errors="coerce")
    return f


def add_game_creative(g):
    g["cr_pp_x_opp_reb"] = pd.to_numeric(g.get("t_pp_xgf60"), errors="coerce") * pd.to_numeric(g.get("o_g_hd_reb_allow"), errors="coerce")
    g["cr_pull_x_close"] = pd.to_numeric(g.get("o_pull_secs_roll10"), errors="coerce") * pd.to_numeric(g.get("t_close_rate"), errors="coerce")
    g["cr_b2b_x_pace"] = pd.to_numeric(g.get("t_backup"), errors="coerce") * pd.to_numeric(g.get("t_pace_mean"), errors="coerce")
    g["cr_gsax_x_pp"] = pd.to_numeric(g.get("t_gsax60"), errors="coerce") * pd.to_numeric(g.get("t_pp_xgf60"), errors="coerce")
    g["cr_discipline_x_pp"] = (pd.to_numeric(g.get("t_drawn_rate"), errors="coerce") -
                               pd.to_numeric(g.get("t_pens_rate"), errors="coerce")) * pd.to_numeric(g.get("t_pp_xgf60"), errors="coerce")
    g["cr_goalie_gap"] = pd.to_numeric(g.get("t_gsaa60"), errors="coerce") - pd.to_numeric(g.get("o_gsaa60"), errors="coerce")
    g["cr_reb_gap"] = pd.to_numeric(g.get("t_g_reb_ctrl"), errors="coerce") - pd.to_numeric(g.get("o_g_hd_reb_allow"), errors="coerce")
    g["cr_en_pace"] = pd.to_numeric(g.get("t_en_ga_roll10"), errors="coerce") * pd.to_numeric(g.get("t_pace_mean"), errors="coerce")
    return g


def make_team_long(g):
    """Game-level frame -> team-perspective long frame with t_*/o_* features."""
    g = g.copy()
    g["gid"] = g["gid"].astype(str)
    g["team_h"] = g["team_h"].map(norm_team)
    g["team_a"] = g["team_a"].map(norm_team)
    for c in PAIR_FEATS:
        for sfx in ("_h", "_a"):
            if c + sfx not in g.columns:
                g[c + sfx] = np.nan
    base_cols = ["gid", "date", "season", "team_h", "team_a", "home_score", "away_score",
                 "total", "margin", "start_time_utc"]
    base_cols = [c for c in base_cols if c in g.columns]
    rows = []
    for home_flag, tcol, ocol in [(1, "team_h", "team_a"), (0, "team_a", "team_h")]:
        z = g[base_cols].copy()
        z["team"] = g[tcol]
        z["opp"] = g[ocol]
        z["is_home"] = home_flag
        z["y_goals_team"] = g["home_score"].to_numpy(float) if home_flag == 1 else g["away_score"].to_numpy(float)
        z["opp_goals"] = g["away_score"].to_numpy(float) if home_flag == 1 else g["home_score"].to_numpy(float)
        z["y_win_team"] = (z["y_goals_team"] > z["opp_goals"]).astype(int)
        for c in PAIR_FEATS:
            z["t_" + c] = g[c + ("_h" if tcol == "team_h" else "_a")].to_numpy(float)
            z["o_" + c] = g[c + ("_a" if tcol == "team_h" else "_h")].to_numpy(float)
        rows.append(z)
    long = pd.concat(rows, ignore_index=True)
    return long


# ---------------------------------------------------------------------------
# F3 box parser, quotes, panel builders
# ---------------------------------------------------------------------------
def parse_f3_box_details():
    games = []
    players = []
    goalies = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nhl_box", "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        st = o.get("startTimeUTC")
        h, a = o.get("homeTeam"), o.get("awayTeam")
        if not st or not h or not a or h.get("score") is None or a.get("score") is None:
            continue
        dt = pd.Timestamp(st).tz_convert(ET)
        gid = str(o.get("id"))
        date = dt.strftime("%Y-%m-%d")
        token = dt.strftime("%y%b%d").upper()
        h_ab = norm_team(h.get("abbrev"))
        a_ab = norm_team(a.get("abbrev"))
        hs, as_ = float(h["score"]), float(a["score"])
        pbg = o.get("playerByGameStats") or {}
        team_ga_goalie = {}
        for side_key, team_ab, opp_score in [("homeTeam", h_ab, as_), ("awayTeam", a_ab, hs)]:
            sg = pbg.get(side_key) or {}
            gl = sg.get("goalies", []) or []
            ga_sum = sum(float(x.get("goalsAgainst", 0) or 0) for x in gl)
            team_ga_goalie[team_ab] = ga_sum
            best = None
            for x in gl:
                toi = str(x.get("toi", "0:00"))
                try:
                    mm_, ss_ = toi.split(":")
                    tsec = int(mm_) * 60 + int(ss_)
                except Exception:
                    tsec = 0
                if best is None or tsec > best[0]:
                    best = (tsec, x)
            if best is None:
                starter_pid, starter_toi = "", 0
            else:
                starter_pid = str(best[1].get("playerId"))
                starter_toi = int(best[0])
            # EN goal proxy: team goals allowed minus sum goalie GA (capped >=0)
            en_ga_proxy = max(0.0, opp_score - ga_sum)
            goalies.append({"gid": gid, "date": date, "team": team_ab,
                            "starter_pid": starter_pid, "starter_toi_secs": starter_toi,
                            "goalie_ga_sum": ga_sum, "en_ga_proxy": en_ga_proxy})
            for grp in ("forwards", "defense"):
                for p in sg.get(grp, []) or []:
                    nm = (p.get("name") or {}).get("default", "")
                    toi = str(p.get("toi", "0:00"))
                    try:
                        mm_, ss_ = toi.split(":")
                        tm = int(mm_) + int(ss_) / 60.0
                    except Exception:
                        tm = np.nan
                    players.append({
                        "gid": gid, "date": date, "start": pd.Timestamp(st, tz="UTC"),
                        "team": team_ab, "pid": str(p.get("playerId")), "name": nm,
                        "nkey": nkey_fn(nm), "position": str(p.get("position", "")),
                        "pos_D": 1.0 if str(p.get("position", "")).upper() == "D" else 0.0,
                        "points": float(p.get("points", 0) or 0),
                        "goals": float(p.get("goals", 0) or 0),
                        "assists": float(p.get("assists", 0) or 0),
                        "pp_goals": float(p.get("powerPlayGoals", 0) or 0),
                        "sog": float(p.get("sog", 0) or 0), "toi": tm,
                    })
        games.append({"gid": gid, "date": date, "start_utc": pd.Timestamp(st, tz="UTC"),
                      "token": token, "team_h": h_ab, "team_a": a_ab,
                      "home_score": hs, "away_score": as_, "total": hs + as_, "margin": hs - as_})
    gdf = pd.DataFrame(games)
    pdf = pd.DataFrame(players)
    gof = pd.DataFrame(goalies)
    # own EN gf proxy: team score - opponent goalie GA sum
    # own EN goals proxy via team score minus opponent goalie GA
    gg = gof.merge(gdf[["gid", "team_h", "team_a", "home_score", "away_score"]], on="gid", how="left")
    opp = np.where(gg["team"] == gg["team_h"], gg["team_a"], gg["team_h"])
    opp_ga = [team_ga_goalie.get(o_, 0.0) for o_ in opp]
    own_score = np.where(gg["team"] == gg["team_h"], gg["home_score"], gg["away_score"])
    gg["en_gf_proxy"] = np.maximum(0.0, own_score - np.asarray(opp_ga, float))
    gof = gg.drop(columns=["team_h", "team_a", "home_score", "away_score"])
    return gdf, pdf, gof


def build_f3_games(con, flags, mp_map, prior, st_map, st_gmean, gr_map, gr_gmean, gdf, gof):
    log("building 2026-27 box games + causal team/goalie features ...")
    gm_raw, tg_box = M496.parse_nhl_box()
    g = gm_raw.copy()
    g["gid"] = g["gid"].astype(str)
    g["date"] = g["date"].astype(str).str[:10]
    g["season"] = "2026-27"
    g["team_h"] = g["team_h"].map(norm_team)
    g["team_a"] = g["team_a"].map(norm_team)
    # goalie flags 2026-27 merge
    fl = flags[flags["season"] == "2026-27"].copy()

    def flags_side(sfx):
        cols = ["gameId", "team", "starter", "starter_name", "g_sv_reg", "g_q", "g_shots_prior",
                "g_gsaa_prior", "backup", "start_share", "g_rest", "g_b2b", "team_b2b", "gsaa60"]
        z = fl[cols].copy()
        ren = {c: c + sfx for c in cols if c not in ("gameId", "team")}
        z = z.rename(columns=ren | {"team": "team" + sfx, "gameId": "gid"})
        return z.drop_duplicates(["gid", "team" + sfx])
    g = g.merge(flags_side("_h"), on=["gid", "team_h"], how="left")
    g = g.merge(flags_side("_a"), on=["gid", "team_a"], how="left")
    g["goalie_merge_ok"] = g["starter_h"].notna() & g["starter_a"].notna()
    for sfx in ("_h", "_a"):
        vals = [mp_map.get((prior.get("2026-27"), str(st)), np.nan) for st in g["starter" + sfx].astype(str)]
        g["gsax60" + sfx] = pd.to_numeric(pd.Series(vals, index=g.index), errors="coerce").fillna(0.0)
        g["gsax60_nonzero" + sfx] = (pd.Series(vals, index=g.index).notna()).astype(float)
    fill_defaults = {"g_sv_reg": 0.900, "g_q": 0.0, "backup": 0.0, "start_share": 0.5,
                     "g_rest": 7.0, "g_b2b": 0.0, "team_b2b": 0.0, "gsaa60": 0.0}
    for c, dv in fill_defaults.items():
        for sfx in ("_h", "_a"):
            g[c + sfx] = pd.to_numeric(g[c + sfx], errors="coerce").fillna(dv)

    # drawn + prior ST / rebound features
    tb = tg_box.copy()
    tb["gid"] = tb["gid"].astype(str)
    tb["team"] = tb["team"].map(norm_team)
    tb["opp"] = tb["opp"].map(norm_team)
    tb["season"] = "2026-27"
    tb["date"] = tb["date"].astype(str).str[:10]
    pens_map = {(str(gi), str(t)): float(p) for gi, t, p in
                zip(tb["gid"], tb["team"], pd.to_numeric(tb.get("pens", 0.0), errors="coerce").fillna(0.0))}
    tb["drawn"] = [pens_map.get((str(gi), str(o)), np.nan) for gi, o in zip(tb["gid"], tb["opp"])]
    dr_f3 = M638.rolling_drawn(tb)
    for sfx, tc in (("_h", "team_h"), ("_a", "team_a")):
        mp = dr_f3.rename(columns={"team": tc, "drawn_rate": "drawn_rate" + sfx})
        g = g.merge(mp, on=["gid", tc], how="left")

    g = M638.build_st_prior_and_goalie_features(g, st_map, st_gmean, gr_map, gr_gmean)
    for sfx in ("_h", "_a"):
        col = "drawn_rate" + sfx
        fill = pd.to_numeric(g.get("drawn_prior_pg" + sfx, 4.0), errors="coerce")
        g[col] = pd.to_numeric(g.get(col), errors="coerce").fillna(fill).fillna(4.0)
        g["pens_rate" + sfx] = pd.to_numeric(g.get("pens_rate" + sfx), errors="coerce").fillna(
            pd.to_numeric(g.get("pens_prior_pg" + sfx, 4.0), errors="coerce")).fillna(4.0)

    # box team-game frame for rolling goals / pull / EN
    box_tg = tb[["gid", "team", "opp", "date", "season", "gf", "ga", "sog_f", "sog_a"]].copy()
    box_tg = box_tg.merge(gof[["gid", "team", "starter_toi_secs", "en_ga_proxy", "en_gf_proxy"]],
                          on=["gid", "team"], how="left")
    box_tg["pull_secs_proxy"] = np.maximum(0.0, 3600.0 - np.minimum(pd.to_numeric(box_tg["starter_toi_secs"], errors="coerce").fillna(3600.0), 3600.0))
    for c in ["gf", "ga", "sog_f", "sog_a", "en_ga_proxy", "en_gf_proxy", "pull_secs_proxy"]:
        box_tg[c] = pd.to_numeric(box_tg[c], errors="coerce").fillna(0.0)
    box_tg = box_tg.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    grp = box_tg.groupby(["season", "team"], sort=False)
    roll = box_tg[["gid", "team"]].copy()
    for c, out in [("gf", "gf_roll10"), ("ga", "ga_roll10"), ("sog_f", "sog_f_roll10"),
                   ("sog_a", "sog_a_roll10"), ("pull_secs_proxy", "pull_secs_roll10"),
                   ("en_ga_proxy", "en_ga_roll10"), ("en_gf_proxy", "en_gf_roll10")]:
        roll[out] = grp[c].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).to_numpy(float)
    rcols = [c for c in roll.columns if c not in ("gid", "team")]
    for sfx, tc in (("_h", "team_h"), ("_a", "team_a")):
        ren = {"team": tc}
        ren.update({c: c + sfx for c in rcols})
        mp = roll.rename(columns=ren)
        drop_cols = [c for c in mp.columns if c in g.columns and c not in ("gid", tc)]
        mp = mp.drop(columns=drop_cols)
        g = g.merge(mp, on=["gid", tc], how="left")
    # fill rolling missing with league means (Dec games have prior history; early games mostly not evaluated)
    for c in ["gf_roll10", "ga_roll10", "sog_f_roll10", "sog_a_roll10",
              "pull_secs_roll10", "en_ga_roll10", "en_gf_roll10"]:
        med = float(pd.to_numeric(g[c + "_h"], errors="coerce").median())
        if not np.isfinite(med):
            med = 0.0
        for sfx in ("_h", "_a"):
            g[c + sfx] = pd.to_numeric(g[c + sfx], errors="coerce").fillna(med)
    # standard outcome columns already present? ensure
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["total"] = g["home_score"] + g["away_score"]
    g["margin"] = g["home_score"] - g["away_score"]
    log(f"f3 games={len(g):,} dates={g['date'].min()}..{g['date'].max()} goalie_merge={g['goalie_merge_ok'].mean():.3f}")
    return g


def load_f3_quotes(g_f3):
    log("loading Dec-2026 F3 Kalshi quote_time_log (4 series, spread<=0.05, nearest T60) ...")
    qglob = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
    con = duckdb.connect()
    q = con.execute("""
        WITH base AS (
          SELECT ticker, series, kalshi_title title, yes_sub_title sub, line, game_key gk,
                 team, player, side, bid, ask, snapshot_ts_utc, game_start_utc, minutes_to_tip,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
                 row_number() OVER (PARTITION BY ticker, side
                     ORDER BY abs(minutes_to_tip - 60), minutes_to_tip DESC, snapshot_ts_utc) rn
          FROM read_parquet(QGLOB, union_by_name=true)
          WHERE sport='NHL'
            AND series IN ('KXNHLGAME','KXNHLPTS','KXNHLTOTAL','KXNHLSPREAD')
            AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 400
            AND game_start_utc IS NOT NULL
        ), m AS (
          SELECT ticker, max(series) series, max(title) title, max(sub) sub, max(line) line,
                 max(gk) gk, max(team) team, max(player) player, max(sd) sd,
                 max(minutes_to_tip) mtt,
                 max(CASE WHEN side='yes' THEN bid END) yb,
                 max(CASE WHEN side='yes' THEN ask END) ya,
                 max(CASE WHEN side='no' THEN bid END) nb,
                 max(CASE WHEN side='no' THEN ask END) na
          FROM base WHERE rn=1 GROUP BY ticker
        ) SELECT * FROM m
    """.replace("QGLOB", f"'{qglob}'")).fetchdf()
    for c in ["line", "yb", "ya", "nb", "na", "mtt"]:
        q[c] = pd.to_numeric(q[c], errors="coerce")
    n_raw = len(q)
    q = q[(q["yb"].notna()) & (q["ya"].notna()) & (q["nb"].notna()) & (q["na"].notna()) &
          (q["ya"] - q["yb"] >= -1e-9) & (q["ya"] - q["yb"] <= SPREAD_MAX + 1e-9) &
          (q["na"] - q["nb"] >= -1e-9) & (q["na"] - q["nb"] <= SPREAD_MAX + 1e-9) &
          (q["ya"] > 0) & (q["ya"] < 1) & (q["na"] > 0) & (q["na"] < 1)].copy()
    q["sd"] = q["sd"].astype(str)
    q["mid_yes"] = 0.5 * (q["yb"] + q["ya"])
    q["mid_no"] = 0.5 * (q["nb"] + q["na"])
    # FBQ-638 style devig mid and normalized fair
    q["p_yes_mid"] = np.clip(0.5 * (q["mid_yes"] + (1.0 - q["mid_no"])), 0.01, 0.99)
    q["p_yes_fair"] = np.clip(q["mid_yes"] / np.maximum(q["mid_yes"] + q["mid_no"], 1e-6), 0.01, 0.99)
    # map game_key -> gid using box ET date + team pair
    by_pair = {}
    for r in g_f3.drop_duplicates("gid").itertuples(index=False):
        by_pair[(str(r.date), frozenset({r.team_h, r.team_a}))] = str(r.gid)

    def map_gk(gk):
        code = str(gk).split("|")[-1]
        m = re.match(r"(\d{2}[A-Z]{3}\d{2})([A-Z]+)$", code)
        if not m:
            return None
        try:
            dt = datetime.strptime(m.group(1), "%y%b%d").date()
        except Exception:
            return None
        rest = m.group(2)
        for i in range(2, len(rest) - 1):
            a, b = rest[:i], rest[i:]
            pair = frozenset({norm_team(a), norm_team(b)})
            gid = by_pair.get((str(dt), pair))
            if gid is not None:
                return gid
        return None
    q["gid"] = q["gk"].map(map_gk)
    n_unmatched = int(q["gid"].isna().sum())
    q = q[q["gid"].notna()].copy()
    q["gid"] = q["gid"].astype(str)
    # verify quote sd equals box ET date
    gid_date = g_f3.set_index("gid")["date"].to_dict()
    q["box_date"] = q["gid"].map(gid_date)
    date_mismatch = int((q["sd"] != q["box_date"].astype(str)).sum())
    log(f"f3 quotes raw_filtered={n_raw:,} kept={len(q):,} unmatched_gk={n_unmatched} date_mismatch={date_mismatch} "
        f"series={q['series'].value_counts().to_dict()} dates={q['sd'].nunique()}")
    return q


def build_f3_panels(q, g_f3, long_f3, gdf_players):
    q = q.copy()
    q["team_tick"] = q["ticker"].str.rsplit("-", n=1).str[-1]
    gd = g_f3.set_index("gid")
    out = {}

    # ---- KXNHLGAME (team win) ----
    gq = q[q["series"] == "KXNHLGAME"].copy()
    gq["team"] = gq["team_tick"].map(norm_team)
    gq["y_win"] = [1 if ((r.team == gd.at[r.gid, "team_h"] and gd.at[r.gid, "home_score"] > gd.at[r.gid, "away_score"]) or
                         (r.team == gd.at[r.gid, "team_a"] and gd.at[r.gid, "away_score"] > gd.at[r.gid, "home_score"])) else 0
                   for r in gq.itertuples(index=False)]
    out["game"] = gq
    log(f"F3 KXNHLGAME rows={len(gq)} games={gq['gid'].nunique()} dates={gq['sd'].nunique()}")

    # ---- KXNHLPTS (player points) ----
    pq = q[q["series"] == "KXNHLPTS"].copy()
    pcol = "player" if "player" in pq.columns else None
    if pcol is None or pq["player"].isna().all():
        # fallback: parse name token from ticker (not needed if player column populated)
        pq["player"] = ""
    pq["nkey"] = pq["player"].map(nkey_fn)
    pmap2 = {}
    for r in gdf_players.itertuples(index=False):
        pmap2.setdefault((r.gid, r.nkey), []).append(r)
    pids, teams_box, toi_box, pts_box = [], [], [], []
    for r in pq.itertuples(index=False):
        arr = pmap2.get((r.gid, r.nkey))
        if arr:
            # prefer matching team if quote team known; else first
            cand = arr[0]
            pids.append(cand.pid)
            teams_box.append(cand.team)
            toi_box.append(cand.toi)
            pts_box.append(cand.points)
        else:
            pids.append(None); teams_box.append(None); toi_box.append(np.nan); pts_box.append(np.nan)
    pq["pid"] = pids; pq["team_box"] = teams_box; pq["toi_box"] = toi_box; pq["points_box"] = pts_box
    n_match = int(pq["pid"].notna().sum())
    # outcome validation vs results.jsonl
    res = {}
    dec_rows = 0
    dec_tokens = set()
    with open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker", ""))
            if "-26DEC" in t:
                dec_rows += 1
                parts = t.split("-")
                if len(parts) > 1:
                    dec_tokens.add(parts[1][:7])
            if t.startswith("KXNHLPTS"):
                res[t] = str(o.get("result", "")).lower()
    pq_valid = pq[pq["pid"].notna() & pq["points_box"].notna()].copy()
    pq_valid["y_pts_ge"] = (pd.to_numeric(pq_valid["points_box"], errors="coerce") >
                            pd.to_numeric(pq_valid["line"], errors="coerce")).astype(int)
    ov = pq_valid[pq_valid["ticker"].isin(res)].copy()
    if len(ov):
        ov["y_res"] = (ov["ticker"].map(res) == "yes").astype(int)
        agree = float((ov["y_pts_ge"] == ov["y_res"]).mean())
    else:
        agree = None
    log(f"F3 KXNHLPTS rows={len(pq)} matched_box={n_match} valid={len(pq_valid)} results_overlap={len(ov)} agree={agree} "
        f"results_dec26_rows={dec_rows} dec26_dates={len(dec_tokens)}")
    out["pts"] = pq
    out["pts_valid"] = pq_valid
    out["pts_validation"] = {"quote_rows": int(len(pq)), "matched_box": n_match,
                             "results_overlap": int(len(ov)), "box_vs_results_agree": agree,
                             "results_dec26_rows": int(dec_rows), "results_dec26_dates": int(len(dec_tokens))}
    out["dec_rows"] = dec_rows
    out["dec_tokens"] = len(dec_tokens)

    # ---- total main line per game ----
    tq = q[q["series"] == "KXNHLTOTAL"].copy()
    tq["line"] = pd.to_numeric(tq["line"], errors="coerce")
    tq["y_over"] = (tq["gid"].map(gd["total"]).astype(float) > tq["line"]).astype(int)
    tq["dist"] = (tq["p_yes_mid"] - 0.5).abs()
    tq = tq.sort_values(["gid", "dist", "line"])
    tq_main = tq.groupby("gid", sort=False).head(1).copy()
    tq_main["p_under_mid"] = 1.0 - tq_main["p_yes_mid"]
    tq_main["p_under_fair"] = 1.0 - tq_main["p_yes_fair"]
    tq_main["ask_under"] = tq_main["na"]
    tq_main["y_under"] = 1 - tq_main["y_over"]
    tq_main["line_total"] = tq_main["line"]
    log(f"F3 KXNHLTOTAL tickers={tq['ticker'].nunique()} main-line games={tq_main['gid'].nunique()} "
        f"dates={tq_main['sd'].nunique()} mean_line={tq_main['line_total'].mean():.2f} under_rate={tq_main['y_under'].mean():.3f}")
    out["total"] = tq
    out["total_main"] = tq_main

    # ---- spread: favourite -1.5 -> dog +1.5 via NO side ----
    sq = q[q["series"] == "KXNHLSPREAD"].copy()
    sq["team"] = sq["team_tick"].map(lambda s: norm_team(re.sub(r"\d+$", "", str(s))))
    sq["line"] = pd.to_numeric(sq["line"], errors="coerce")
    marg_map = gd["margin"].to_dict()
    sq["team_margin"] = [marg_map[r.gid] if r.team == gd.at[r.gid, "team_h"] else -marg_map[r.gid]
                         for r in sq.itertuples(index=False)]
    sq["y_spread_yes"] = (sq["team_margin"] > sq["line"]).astype(int)
    tq_main["p_under_mid"] = 1.0 - tq_main["p_yes_mid"]
    tq_main["p_under_fair"] = 1.0 - tq_main["p_yes_fair"]
    tq_main["ask_under"] = tq_main["na"]
    tq_main["y_under"] = 1 - tq_main["y_over"]
    tq_main["line_total"] = tq_main["line"]
    # favourite from KXNHLGAME pregame mids (fallback home if missing)
    gq2 = gq.copy()
    gq2["is_home_tick"] = (gq2["team"] == gq2["gid"].map(gd["team_h"])).astype(int)
    fav_rows = []
    for gid, grp in gq2.groupby("gid"):
        if len(grp) == 0:
            continue
        r = grp.sort_values("p_yes_mid", ascending=False).iloc[0]
        fav_rows.append({"gid": gid, "fav_team": r["team"], "p_home_win_mid": float(grp[grp["is_home_tick"] == 1]["p_yes_mid"].iloc[0]) if (grp["is_home_tick"] == 1).any() else np.nan})
    fav_df = pd.DataFrame(fav_rows)
    sfav = sq.merge(fav_df, on="gid", how="inner")
    sfav = sfav[(sfav["line"] == 1.5) & (sfav["team"] == sfav["fav_team"])].copy()
    sfav["p_fav_cover_mid"] = sfav["p_yes_mid"]
    sfav["p_fav_cover_fair"] = sfav["p_yes_fair"]
    sfav["p_dog_mid"] = 1.0 - sfav["p_yes_mid"]
    sfav["p_dog_fair"] = 1.0 - sfav["p_yes_fair"]
    sfav["ask_dog"] = sfav["na"]
    sfav["y_dog"] = 1 - sfav["y_spread_yes"]
    sfav["fav_home"] = (sfav["fav_team"] == sfav["gid"].map(gd["team_h"])).astype(int)
    log(f"F3 KXNHLSPREAD rows={len(sq)} fav_line1.5 games={len(sfav)} dates={sfav['sd'].nunique()} dog_rate={sfav['y_dog'].mean():.3f}")
    out["spread"] = sq
    out["spread_fav"] = sfav

    # ---- family A panel: team game ticker + star pts 0.5 ticker ----
    # player prior features from box log + 2025-26 season aggregate
    con = duckdb.connect()
    _, agg_map, prev_map = build_player_season_agg(con)
    defaults = {"pts": 0.45, "toi": 16.5, "pp_share": 0.27, "pp_unit": 0.27, "point_rate60": 1.6}
    plog = gdf_players.copy()
    plog["gid"] = plog["gid"].astype(str)
    plog["pid"] = plog["pid"].astype(str)
    plog = plog[pd.to_numeric(plog["toi"], errors="coerce") > 0].copy()
    # static prior of 2025-26 season aggregate
    def pri26(pid):
        v = agg_map.get(("2025-26", str(pid)))
        return v if v is not None else defaults
    plog["pp_share_prior_s"] = [pri26(p)["pp_share"] for p in plog["pid"]]
    plog["pp_unit_prior_s"] = [pri26(p)["pp_unit"] for p in plog["pid"]]
    plog["point_rate60_prior_s"] = [pri26(p)["point_rate60"] for p in plog["pid"]]
    plog["static_pts_prior"] = [pri26(p)["pts"] for p in plog["pid"]]
    plog["static_toi_prior"] = [pri26(p)["toi"] for p in plog["pid"]]
    plog["static_pp_prior"] = [pri26(p)["pp_share"] for p in plog["pid"]]
    # rolling prior 10 per pid with pseudo k=10 toward 2025-26 prior
    plog = plog.sort_values(["pid", "start", "gid"]).reset_index(drop=True)
    kbox = 10.0
    outs = {c: np.zeros(len(plog)) for c in ["prior_pts_eb", "prior_toi_eb", "prior_pp_share_eb"]}
    for pid, idx in plog.groupby("pid", sort=False).indices.items():
        idx = np.asarray(idx)
        pts = plog.loc[idx, "points"].to_numpy(float)
        toi = plog.loc[idx, "toi"].to_numpy(float)
        ppg = plog.loc[idx, "pp_goals"].to_numpy(float)
        pr_pts = float(plog.loc[idx[0], "static_pts_prior"])
        pr_toi = float(plog.loc[idx[0], "static_toi_prior"])
        pr_pp = float(plog.loc[idx[0], "static_pp_prior"])
        for pos, ii in enumerate(idx):
            lo = max(0, pos - 10)
            sl_pts = pts[lo:pos]
            sl_toi = toi[lo:pos]
            sl_pp = ppg[lo:pos]
            outs["prior_pts_eb"][ii] = (sl_pts.sum() + kbox * pr_pts) / (len(sl_pts) + kbox)
            outs["prior_toi_eb"][ii] = (sl_toi.sum() + kbox * pr_toi) / (len(sl_toi) + kbox)
            outs["prior_pp_share_eb"][ii] = (sl_pp.sum() + kbox * pr_pp * 0.15) / (len(sl_pp) + kbox)
    for c, v in outs.items():
        plog[c] = v
    plog["team"] = plog["team"].map(norm_team)
    plog["date"] = plog["date"].astype(str)

    p05 = pq_valid[pq_valid["line"] == 0.5].copy()
    p05 = p05.drop(columns=["team"], errors="ignore")
    # dedup per ticker (already one row per ticker)
    p05 = p05.merge(plog[["gid", "pid", "date", "team", "pos_D", "prior_pts_eb", "prior_toi_eb",
                           "prior_pp_share_eb", "pp_share_prior_s", "pp_unit_prior_s",
                           "point_rate60_prior_s", "points", "toi"]],
                    on=["gid", "pid"], how="left", suffixes=("", "_pl"))
    p05["team_box"] = p05["team"].map(norm_team)
    p05["y_star"] = (pd.to_numeric(p05["points"], errors="coerce") >= 1).astype(int)
    p05 = p05[p05["prior_pts_eb"].notna()].copy()
    p05 = p05.sort_values(["gid", "team_box", "prior_pts_eb", "prior_toi_eb"], ascending=[True, True, False, False])
    f3_star = p05.groupby(["gid", "team_box"], sort=False).head(1).copy()
    f3_star["p_mid_star"] = f3_star["p_yes_mid"]
    f3_star["p_fair_star"] = f3_star["p_yes_fair"]
    f3_star["ask_star"] = f3_star["ya"]
    f3_star["team"] = f3_star["team_box"].map(norm_team)
    log(f"F3 star rows={len(f3_star)} games={f3_star['gid'].nunique()} dates={f3_star['sd'].nunique()} "
        f"star_hit={f3_star['y_star'].mean():.4f}")

    gA = gq2.copy()
    gA["y_win"] = gA["y_win"].astype(int)
    gA["p_mid_win"] = gA["p_yes_mid"]
    gA["p_fair_win"] = gA["p_yes_fair"]
    gA["ask_win"] = gA["ya"]
    f3_a = gA.merge(f3_star, on=["gid", "team"], how="inner", suffixes=("_game", "_star"))
    f3_a["p_mid"] = clamp(f3_a["p_mid_win"]) * clamp(f3_a["p_mid_star"])
    f3_a["p_fair"] = clamp(f3_a["p_fair_win"]) * clamp(f3_a["p_fair_star"])
    f3_a["p_B1_proxy"] = f3_a["p_fair"]
    f3_a["prod_ask"] = np.clip(f3_a["ask_win"].astype(float) * f3_a["ask_star"].astype(float), 1e-5, 0.999)
    f3_a["y_points"] = pd.to_numeric(f3_a.get("points"), errors="coerce")
    f3_a["y"] = (f3_a["y_win"].astype(int) * f3_a["y_star"].astype(int)).astype(int)
    f3_a["date"] = f3_a["gid"].map(gd["date"]).astype(str)
    # merge team-long features for star's team
    lf = long_f3.copy()
    lf["gid"] = lf["gid"].astype(str)
    f3_a = f3_a.merge(lf.drop(columns=[c for c in ["date", "season"] if c in lf.columns]),
                      on=["gid", "team"], how="inner", suffixes=("", "_lf"))
    # make sure date/is_home from lf game
    f3_a["is_home"] = pd.to_numeric(f3_a["is_home"], errors="coerce").fillna(0).astype(int)
    add_star_creative(f3_a)
    log(f"F3 panel_A rows={len(f3_a)} games={f3_a['gid'].nunique()} dates={f3_a['date'].nunique()} "
        f"hit={f3_a['y'].mean():.4f} mean_mid={f3_a['p_mid'].mean():.4f} mean_fair={f3_a['p_fair'].mean():.4f}")
    out["panel_a"] = f3_a
    out["star"] = f3_star
    out["plog"] = plog

    # ---- family B panel: under total + dog +1.5 ----
    f3_b = tq_main.merge(sfav, on="gid", how="inner", suffixes=("_tot", "_spr"))
    # sd dates may collide; use gd
    f3_b["team_h"] = f3_b["gid"].map(gd["team_h"]).map(norm_team)
    f3_b["team_a"] = f3_b["gid"].map(gd["team_a"]).map(norm_team)
    f3_b["date"] = f3_b["gid"].map(gd["date"]).astype(str)
    f3_b["p_mid_under"] = f3_b["p_under_mid"]
    f3_b["p_fair_under"] = f3_b["p_under_fair"]
    f3_b["p_mid_dog"] = f3_b["p_dog_mid"]
    f3_b["p_fair_dog"] = f3_b["p_dog_fair"]
    f3_b["p_mid"] = clamp(f3_b["p_mid_under"]) * clamp(f3_b["p_mid_dog"])
    f3_b["p_fair"] = clamp(f3_b["p_fair_under"]) * clamp(f3_b["p_fair_dog"])
    f3_b["p_B1_proxy"] = f3_b["p_fair"]
    f3_b["prod_ask"] = np.clip(f3_b["ask_under"].astype(float) * f3_b["ask_dog"].astype(float), 1e-5, 0.999)
    f3_b["y"] = (f3_b["y_under"].astype(int) * f3_b["y_dog"].astype(int)).astype(int)
    f3_b["line_total_c"] = pd.to_numeric(f3_b["line_total"], errors="coerce") - 6.5
    # attach game features from f3_g home perspective via t_/o_ from long_f3 home rows
    lfh = long_f3[long_f3["is_home"] == 1].copy()
    tcols = [c for c in lfh.columns if c.startswith("t_") or c.startswith("o_")]
    f3_b = f3_b.merge(lfh[["gid"] + tcols], on="gid", how="left")
    add_game_creative(f3_b)
    log(f"F3 panel_B rows={len(f3_b)} games={f3_b['gid'].nunique()} dates={f3_b['date'].nunique()} "
        f"hit={f3_b['y'].mean():.4f} under={f3_b['y_under'].mean():.4f} dog={f3_b['y_dog'].mean():.4f} "
        f"mean_mid={f3_b['p_mid'].mean():.4f} mean_fair={f3_b['p_fair'].mean():.4f}")
    out["panel_b"] = f3_b
    return out


# ---------------------------------------------------------------------------
# Formal test / ROI helpers
# ---------------------------------------------------------------------------
def add_prob_formal(formal, ev, fold, cell, model, baseline, family_label):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll"]:
        val = ev.get(metric)
        if val is None or not np.isfinite(val):
            continue
        cg = (ev.get("ci_gid") or {}).get(metric, [None, None])
        cd = (ev.get("ci_date") or {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": family_label, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
            "delta": float(val), "ci_gid": [float(cg[0]), float(cg[1])],
            "ci_date": [float(cd[0]), float(cd[1])], "p_raw": ev.get("p_cons", {}).get(metric),
            "brier_model": ev.get("brier_model"), "brier_market": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_market": ev.get("logloss_market"),
        })


def eval_prob_panel(panel, p_model, fold, cell, model, baseline, base_col, formal, family_label, seed):
    if panel is None or len(panel) < MIN_CELL_N:
        return {"n": 0 if panel is None else int(len(panel)), "insufficient": True}
    s = panel
    pm = clamp(p_model)
    pbase = clamp(pd.to_numeric(s[base_col], errors="coerce").to_numpy(float))
    ev = F550.boot_two_metrics(s["y"].to_numpy(float), pm, pbase,
                               s["gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
                               seed=seed, B=B_BOOT)
    ev["n_games"] = int(s["gid"].nunique())
    ev["n_dates"] = int(s["date"].nunique())
    add_prob_formal(formal, ev, fold, cell, model, baseline, family_label)
    return ev


def add_roi_formal(formal, fold, cell, model, arm, df, price_col, cut, y, seed):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    cost = np.clip(df[price_col].to_numpy(float) * float(cut), 1e-5, 0.999)
    fee = F550.taker_fee(cost)
    allin = cost + fee
    yy = np.asarray(y, float)
    profit = yy - allin
    st = F550.boot_roi(profit, allin, df["gid"].astype(str).to_numpy(),
                       df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    st["n_dates"] = int(df["date"].nunique())
    st["n_games"] = int(df["gid"].nunique())
    st["hit_rate"] = float(np.mean(yy))
    st["mean_allin_cost"] = float(np.mean(allin))
    st["mean_fee"] = float(np.mean(fee))
    st["cost"] = float(cut)
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": "F3_ROI", "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": st["n_dates"], "n_games": st["n_games"], "delta": st.get("roi"),
        "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"), "p_raw": st.get("p_le0_cons"),
        "mean_cost": st.get("mean_allin_cost"), "hit_rate": st.get("hit_rate"),
    })
    return st


def eval_f3_roi_arms(panel, p_model, fold, cell, model, formal, cut_emp, seed_base, price_col="prod_ask"):
    """Evaluate all-row and positive-edge taker ROI arms at const & empirical RFQ cuts."""
    out = {}
    s = panel
    y = s["y"].to_numpy(float)
    pm = clamp(p_model)
    for ai, (arm_tag, cut) in enumerate([("RFQ_CONST", RFQ_CUT_CONST), ("RFQ_EMP", float(cut_emp))]):
        # all rows
        st = add_roi_formal(formal, fold, cell, model, arm_tag + "_ALL", s, price_col, cut, y,
                            SEED + 30000 + seed_base + ai * 53)
        out[arm_tag + "_ALL"] = st
        # positive-edge subset: model p > allin entry cost
        cost = np.clip(s[price_col].to_numpy(float) * cut, 1e-5, 0.999)
        allin = cost + F550.taker_fee(cost)
        mask = pm > allin
        sub = s.loc[mask].copy()
        if len(sub) >= MIN_ROI_N:
            st2 = add_roi_formal(formal, fold, cell, model, arm_tag + "_EDGE", sub, price_col, cut,
                                 sub["y"].to_numpy(float), SEED + 31000 + seed_base + ai * 71)
        else:
            st2 = {"n": int(len(sub)), "insufficient": True}
        out[arm_tag + "_EDGE"] = st2
    return out


# ---------------------------------------------------------------------------
# Models: family A (Team ML + Star PTS)
# ---------------------------------------------------------------------------
def fit_goal_model(long_train, feature_list, lam=25.0):
    cols = ["is_home"]
    for f in feature_list:
        cols += ["t_" + f, "o_" + f]
    Xtr = np.column_stack([pd.to_numeric(long_train[c], errors="coerce").to_numpy(float) if c in long_train.columns else np.full(len(long_train), np.nan) for c in cols])
    ytr = pd.to_numeric(long_train["y_goals_team"], errors="coerce").to_numpy(float)
    mdl = fit_pois_glm(Xtr, ytr, lam=lam)
    mdl["cols"] = cols
    return mdl, cols


def predict_goal_long(mdl, long):
    cols = mdl["cols"]
    X = np.column_stack([pd.to_numeric(long[c], errors="coerce").to_numpy(float) if c in long.columns else np.full(len(long), np.nan) for c in cols])
    return pred_pois_glm(mdl, X)


def attach_lams_to_star(star_df, long_df, lam_col_map):
    """lam_col_map: dict gid->{team:lam} or use long set_index."""
    lk = {(str(r.gid), str(r.team)): float(getattr(r, "lam_t"))
          for r in long_df.itertuples(index=False)}
    star_df["lam_team"] = [lk.get((str(g), str(t)), np.nan) for g, t in zip(star_df["gid"], star_df["team"])]
    star_df["lam_opp"] = [lk.get((str(g), str(o)), np.nan) for g, o in zip(star_df["gid"], star_df["opp"])]
    star_df["log_lam_team"] = np.log(np.clip(star_df["lam_team"].to_numpy(float), 0.2, 8.0))
    star_df["log_lam_opp"] = np.log(np.clip(star_df["lam_opp"].to_numpy(float), 0.2, 8.0))
    return star_df


def fit_star_zinb(star_train, feat_list, lam=15.0):
    Xtr = np.column_stack([pd.to_numeric(star_train[c], errors="coerce").to_numpy(float)
                           if c in star_train.columns else np.full(len(star_train), np.nan)
                           for c in feat_list])
    ytr = pd.to_numeric(star_train["y_points"], errors="coerce").to_numpy(float)
    mu_mdl = fit_pois_glm(Xtr, ytr, lam=lam)
    mu_tr = pred_pois_glm(mu_mdl, Xtr)
    r, pi0 = F625.estimate_disp(ytr, mu_tr)
    r = float(np.clip(r, 0.8, 50.0))
    pi0 = float(np.clip(pi0, 0.0, 0.40))
    return {"mu_mdl": mu_mdl, "feat": feat_list, "r": r, "pi0": pi0}


def predict_star_zinb(mdl, star_test):
    Xte = np.column_stack([pd.to_numeric(star_test[c], errors="coerce").to_numpy(float)
                           if c in star_test.columns else np.full(len(star_test), np.nan)
                           for c in mdl["feat"]])
    mu = pred_pois_glm(mdl["mu_mdl"], Xte)
    p = F625.zinb_tail(mu, mdl["r"], mdl["pi0"], 1.0)
    return clamp(mu, 0.02, 8.0), clamp(p)


def fit_shared_goal_slope(star_train, p_star_struct, lam=2.0):
    """Fit P(star>=1 | team goals) logistic offset slope on actual team goals."""
    off = sp_logit(clamp(p_star_struct))
    g_act = pd.to_numeric(star_train["y_goals_team"], errors="coerce").to_numpy(float)
    lam_t = pd.to_numeric(star_train["lam_team"], errors="coerce").to_numpy(float)
    X = (g_act - lam_t).reshape(-1, 1)
    y = pd.to_numeric(star_train["y_star"], errors="coerce").to_numpy(float)
    mdl = M496.fit_offset_logit(X, y, off, lam=lam)
    return mdl


def predict_shared_combo(star_test, p_star_struct, shared_mdl):
    off = sp_logit(clamp(p_star_struct))
    g_act = pd.to_numeric(star_test["y_goals_team"], errors="coerce").to_numpy(float)
    lam_t = pd.to_numeric(star_test["lam_team"], errors="coerce").to_numpy(float)
    w = shared_mdl["w"]
    # linear predictor shift = w0 + w1*(g-lam)
    b0 = float(w[0]); b_g = float(w[1])
    eta_base_plus = np.asarray(off, float) + b0
    return shared_combo_from_goals(lam_t,
                                   pd.to_numeric(star_test["lam_opp"], errors="coerce").to_numpy(float),
                                   eta_base_plus, b_g, p_star_struct)


def run_family_a_fold(train_star, test_star, long_train, long_test, fold, formal, seed_base):
    """Fit all family-A models on train_star, evaluate on test_star; returns dict model->p."""
    out = {}
    # goal model base & t2735u
    gm_base, _ = fit_goal_model(long_train, GOAL_BASE_OWN, lam=25.0)
    gm_t, _ = fit_goal_model(long_train, GOAL_T2735_OWN, lam=35.0)
    lt_train = long_train.copy(); lt_train["lam_t"] = predict_goal_long(gm_base, long_train)
    lt_test = long_test.copy(); lt_test["lam_t"] = predict_goal_long(gm_base, long_test)
    tr_b = train_star.copy(); te_b = test_star.copy()
    tr_b = attach_lams_to_star(tr_b, lt_train, None)
    te_b = attach_lams_to_star(te_b, lt_test, None)
    # t2735u lams
    lt_train_t = long_train.copy(); lt_train_t["lam_t"] = predict_goal_long(gm_t, long_train)
    lt_test_t = long_test.copy(); lt_test_t["lam_t"] = predict_goal_long(gm_t, long_test)
    tr_t = train_star.copy(); te_t = test_star.copy()
    tr_t = attach_lams_to_star(tr_t, lt_train_t, None)
    te_t = attach_lams_to_star(te_t, lt_test_t, None)

    # 1) SK_ZINB_IND: structural base goal + ZINB independent
    zinb_base = fit_star_zinb(tr_b, STAR_FEATS_BASE, lam=12.0)
    mu_te, pstar_te = predict_star_zinb(zinb_base, te_b)
    pwin_te = ot_win_prob(te_b["lam_team"].to_numpy(float), te_b["lam_opp"].to_numpy(float))
    out["SK_ZINB_IND"] = clamp(pwin_te * pstar_te)
    # train ZINB structural p for shared slope
    mu_tr, pstar_tr = predict_star_zinb(zinb_base, tr_b)
    shared_b = fit_shared_goal_slope(tr_b, pstar_tr, lam=2.0)
    # 2) SK_ZINB_SHARED
    p_shared_te, _, _ = predict_shared_combo(te_b, pstar_te, shared_b)
    out["SK_ZINB_SHARED"] = p_shared_te
    # 3) SK_ZINB_T2735U: t2735u goal model + ZINB t2735u features + shared conditional
    zinb_t = fit_star_zinb(tr_t, STAR_FEATS_T2735U, lam=30.0)
    mu_te_t, pstar_te_t = predict_star_zinb(zinb_t, te_t)
    mu_tr_t, pstar_tr_t = predict_star_zinb(zinb_t, tr_t)
    shared_t = fit_shared_goal_slope(tr_t, pstar_tr_t, lam=2.0)
    p_shared_t, _, _ = predict_shared_combo(te_t, pstar_te_t, shared_t)
    out["SK_ZINB_T2735U"] = p_shared_t
    # 4/5) copulas on market marginals (B1 product marginals on F1/F2; Kalshi mid/fair on F3)
    if "p_mid_win" in te_b.columns:
        pA_tr = clamp(tr_b["p_win_mkt"]); pB_tr = clamp(tr_b["p_star_mkt"])
        pA_te = clamp(te_b["p_mid_win"]); pB_te = clamp(te_b["p_mid_star"])
    else:
        pA_tr = clamp(tr_b["p_win_mkt"]); pB_tr = clamp(tr_b["p_star_mkt"])
        pA_te = clamp(te_b["p_win_mkt"]); pB_te = clamp(te_b["p_star_mkt"])
    for kind, tag in [("t4", "SK_ZINB_COP_T4"), ("gauss", "SK_ZINB_COP_GAUSS")]:
        tau, _ = F625.fit_copula_tau(pA_tr, pB_tr, tr_b["y"].to_numpy(float), kind=kind)
        out[tag] = F625.cop_predict(pA_te, pB_te, tau, kind=kind)
    # 6) RESID_T2735U offset logit on B1 product
    off_col = "p_B1_proxy" if "p_B1_proxy" in te_b.columns else "p_B1"
    off_tr = sp_logit(clamp(tr_b[off_col] if off_col in tr_b.columns else tr_b["p_B1"]))
    off_te = sp_logit(clamp(te_b[off_col] if off_col in te_b.columns else te_b["p_B1"]))
    X_tr, X_te, med = prep_fill_scale(
        np.column_stack([pd.to_numeric(tr_b[c], errors="coerce").to_numpy(float) if c in tr_b.columns else np.full(len(tr_b), np.nan) for c in RESID_A_FEATS]),
        np.column_stack([pd.to_numeric(te_b[c], errors="coerce").to_numpy(float) if c in te_b.columns else np.full(len(te_b), np.nan) for c in RESID_A_FEATS]))
    # add interactions computed from raw columns available (cr already in frames)
    res_mdl = M496.fit_offset_logit(X_tr, tr_b["y"].to_numpy(float), off_tr, lam=35.0)
    out["RESID_T2735U"] = M496.predict_offset_logit(res_mdl, X_te, off_te)
    out["_fits"] = {"zinb_r": zinb_base["r"], "zinb_pi0": zinb_base["pi0"],
                    "zinb_t_r": zinb_t["r"], "zinb_t_pi0": zinb_t["pi0"],
                    "tau_t4": None, "phi_or_n": int(len(tr_b))}
    return out


# ---------------------------------------------------------------------------
# Models: family B (Under Total + Underdog +1.5)
# ---------------------------------------------------------------------------
def solve_game_lams_from_choices(games, long_df):
    # helper to add lam_t column from predictions
    pass


def prep_long_with_lams(long, mdl):
    z = long.copy()
    z["lam_t"] = predict_goal_long(mdl, z)
    return z


def game_lams_from_long(games, long_with_lam):
    lk = {(str(r.gid), str(r.team)): float(r.lam_t) for r in long_with_lam.itertuples(index=False)}
    gh = games["team_h"].map(norm_team); ga = games["team_a"].map(norm_team)
    lh = [lk.get((str(g), str(t)), np.nan) for g, t in zip(games["gid"], gh)]
    la = [lk.get((str(g), str(t)), np.nan) for g, t in zip(games["gid"], ga)]
    return np.asarray(lh, float), np.asarray(la, float)


def run_family_b_fold(train_games, test_games, long_train, long_test, fold, formal, seed_base, phi_train):
    """Fit family B models on train_games, evaluate on test_games; returns dict model->p and lams."""
    out = {}
    gm_base, _ = fit_goal_model(long_train, GOAL_BASE_OWN, lam=25.0)
    gm_t, _ = fit_goal_model(long_train, GOAL_T2735_OWN, lam=35.0)
    lt_base = prep_long_with_lams(long_test, gm_base)
    lt_t = prep_long_with_lams(long_test, gm_t)
    lh_b, la_b = game_lams_from_long(test_games, lt_base)
    lh_t, la_t = game_lams_from_long(test_games, lt_t)
    # fallback if NaN
    lh_b = np.where(np.isfinite(lh_b), lh_b, 3.0); la_b = np.where(np.isfinite(la_b), la_b, 3.0)
    lh_t = np.where(np.isfinite(lh_t), lh_t, 3.0); la_t = np.where(np.isfinite(la_t), la_t, 3.0)
    line = pd.to_numeric(test_games["line_total"], errors="coerce").to_numpy(float)
    fav_home = pd.to_numeric(test_games["fav_home"], errors="coerce").fillna(1).to_numpy(int) == 1

    def structural_ipf(lh, la, line, fav_home):
        mpmf = ot_margin_pmf(lh, la)
        mu = np.clip(lh + la, 1.0, 14.0)
        tpmf = total_pmf_underdisp(mu, phi_train)
        J = ipf_joint(tpmf, mpmf)
        return clamp(combo_b_prob(J, line, fav_home)), mpmf, tpmf, J

    p_ind, m_ind, t_ind, J_ind = structural_ipf(lh_b, la_b, line, fav_home)
    out["SK_IND_JOINT"] = p_ind
    p_t, m_t, t_t, J_t = structural_ipf(lh_t, la_t, line, fav_home)
    out["SK_TOTAL_IPF_T2735U"] = p_t
    # market-anchored SK_TOTAL_IPF
    p_home = pd.to_numeric(test_games.get("p_home_win_mkt" if "p_home_win_mkt" in test_games.columns else "p_home_win_anchor"), errors="coerce").to_numpy(float)
    p_fav = pd.to_numeric(test_games.get("p_fav_cover_mkt" if "p_fav_cover_mkt" in test_games.columns else "p_fav_cover_anchor"), errors="coerce").to_numpy(float)
    p_over = pd.to_numeric(test_games.get("p_over_mkt" if "p_over_mkt" in test_games.columns else "p_over_anchor"), errors="coerce").to_numpy(float)
    # For F3 panel: we'll set p_home_win_mkt / p_fav_cover_mkt / p_over_mkt during panel prep below
    lh_a, la_a, anchor_err = solve_skellam_anchors(p_home, p_fav, fav_home)
    mu_a = solve_total_mean(p_over, line, phi_train)
    mpmf_a = ot_margin_pmf(lh_a, la_a)
    tpmf_a = total_pmf_underdisp(mu_a, phi_train)
    J_a = ipf_joint(tpmf_a, mpmf_a)
    out["SK_TOTAL_IPF"] = clamp(combo_b_prob(J_a, line, fav_home))
    out["_anchor_err"] = anchor_err
    out["_implied_lams_anchor"] = (lh_a, la_a, mu_a)
    out["_implied_phi"] = phi_train
    # copulas on market marginals (fit tau on train games)
    pA_tr = 1.0 - clamp(pd.to_numeric(train_games["p_over_mkt"] if "p_over_mkt" in train_games.columns else train_games["close_p_over"], errors="coerce").to_numpy(float))
    pB_tr = 1.0 - clamp(pd.to_numeric(train_games["p_fav_cover_mkt"] if "p_fav_cover_mkt" in train_games.columns else train_games["close_p_pl_fav"], errors="coerce").to_numpy(float))
    y_tr = train_games["y"].to_numpy(float)
    if "p_mid_under" in test_games.columns:
        pA_te = clamp(test_games["p_mid_under"])
        pB_te = clamp(test_games["p_mid_dog"])
    else:
        pA_te = clamp(1.0 - test_games["close_p_over"])
        pB_te = clamp(1.0 - test_games["close_p_pl_fav"])
    for kind, tag in [("t4", "SK_COP_T4"), ("gauss", "SK_COP_GAUSS")]:
        tau, _ = F625.fit_copula_tau(pA_tr, pB_tr, y_tr, kind=kind)
        out[tag] = F625.cop_predict(pA_te, pB_te, tau, kind=kind)
    # residual offset logit on B1 product
    off_col = "p_B1_proxy" if "p_B1_proxy" in test_games.columns else "p_B1"
    off_tr = sp_logit(clamp(train_games["p_B1"]))
    off_te = sp_logit(clamp(test_games[off_col]))
    Xtr_raw = np.column_stack([pd.to_numeric(train_games[c], errors="coerce").to_numpy(float) if c in train_games.columns else np.full(len(train_games), np.nan) for c in RESID_B_FEATS])
    Xte_raw = np.column_stack([pd.to_numeric(test_games[c], errors="coerce").to_numpy(float) if c in test_games.columns else np.full(len(test_games), np.nan) for c in RESID_B_FEATS])
    Xtr, Xte, med = prep_fill_scale(Xtr_raw, Xte_raw)
    res_mdl = M496.fit_offset_logit(Xtr, train_games["y"].to_numpy(float), off_tr, lam=45.0)
    out["RESID_T2735U"] = M496.predict_offset_logit(res_mdl, Xte, off_te)
    return out


# ---------------------------------------------------------------------------
# Shadow maker diagnostic + RFQ audit + frozen evaluator
# ---------------------------------------------------------------------------
def shadow_maker_diagnostic():
    out = {"available": False, "maker_claim": False}
    try:
        sh = pd.read_parquet(SHADOW_SIM)
        std = SIM.standardize_shadow_cache(SHADOW_SIM)
        dates = sorted(sh["slate_date"].astype(str).unique().tolist()) if "slate_date" in sh.columns else []
        out.update({
            "available": True, "shadow_cache_rows": int(len(sh)),
            "shadow_dates": dates, "shadow_n_dates": int(len(dates)),
            "diagnostic_only_lt15_dates": bool(len(dates) < 15),
            "nhl_pts_rows": int((sh["series"].astype(str) == "KXNHLPTS").sum()) if "series" in sh.columns else None,
            "nhl_other_series_rows": int((~sh["series"].astype(str).isin(["KXNHLPTS"])).sum()) if "series" in sh.columns else None,
            "rows_where_ask_crosses_bid_pretip": int(std["ask_crosses_bid_pretip"].sum()) if "ask_crosses_bid_pretip" in std.columns else None,
            "fill_conditional_hit_rate_at_L": float(pd.to_numeric(sh.loc[sh["fill_at_L"].astype(bool), "hit"], errors="coerce").mean()) if "fill_at_L" in sh.columns and sh["fill_at_L"].astype(bool).any() else None,
            "fill_at_L_count": int(sh["fill_at_L"].astype(bool).sum()) if "fill_at_L" in sh.columns else None,
            "fill_at_L_plus_1c_count": int(sh["fill_at_L_plus_1c"].astype(bool).sum()) if "fill_at_L_plus_1c" in sh.columns else None,
            "note": "Maker fill-conditional diagnostic only (<15 ET dates, KXNHLPTS only); no maker ROI/EDGE claim.",
        })
        # E[y | ask_crosses_bid_pretip] using future_min_ask <= bid (strict min ask crossing)
        hit = pd.to_numeric(std["hit"], errors="coerce").fillna(0).to_numpy(float)
        crossed = std["ask_crosses_bid_pretip"].astype(int).to_numpy() == 1
        out["E_y_given_ask_crosses_bid_pretip"] = float(hit[crossed].mean()) if crossed.any() else None
        out["E_y_given_not_cross"] = float(hit[~crossed].mean()) if (~crossed).any() else None
        out["adverse_selection_delta"] = (out["E_y_given_ask_crosses_bid_pretip"] - out["E_y_given_not_cross"]) if (crossed.any() and (~crossed).any()) else None
        out["n_ask_crosses_bid_pretip"] = int(crossed.sum())
    except Exception as e:
        out["error"] = str(e)
    return out


def run_frozen_eval(panel, p_model, variant, cut_emp):
    fsum = {"preds_rows": 0, "variant": variant}
    blind = None
    try:
        if panel is None or len(panel) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
        z = panel.copy().reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": np.clip(z["prod_ask"].to_numpy(float) * float(cut_emp), 1e-5, 0.999),
            "p_model": clamp(p_model, 1e-5, 0.999),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(z["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ660", "--variant-id", variant,
               "--family", "FBQ660_NHL_SKELLAM_ZINB_LIQUID_F3", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "p_value_roi_post_fee_le0_cluster",
                    "brier_model", "brier_market", "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            fsum["roi_post_fee_boot95_cluster"] = met.get("roi_post_fee_boot95_cluster")
            fsum["cluster_col"] = met.get("cluster_col")
            fsum["n_clusters"] = met.get("n_clusters")
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split", "comparisons",
                                               "blocks", "notes"] if k in bj}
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
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if os.path.exists(p):
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    log("loading helper data: goalie flags, moneypuck prior, ST/rebound maps ...")
    flags = M496.build_goalie_flags()
    mp_map, prior = M496.load_gsax_prior()
    st_map, st_my, st_gmean = M638.load_prior_st_team()
    gr_map, gr_my, gr_gmean = M638.load_prior_goalie_reb()

    con = duckdb.connect()
    hist, long_hist, panel_a_hist, panel_b_hist, hist_info = build_hist_games_and_star(
        con, flags, mp_map, prior, st_map, st_gmean, gr_map, gr_gmean)

    log("parsing 2026-27 box details + building F3 game frame ...")
    gdf_players, gdf_goalie_tmp = None, None
    gdf_games, gdf_players, gdf_gof = parse_f3_box_details()
    f3_g = build_f3_games(con, flags, mp_map, prior, st_map, st_gmean, gr_map, gr_gmean, gdf_games, gdf_gof)
    long_f3 = make_team_long(f3_g)
    q = load_f3_quotes(f3_g)
    f3 = build_f3_panels(q, f3_g, long_f3, gdf_players)

    # needed market anchor columns on panel_b for family B F3
    f3_b = f3["panel_b"]
    f3_b["p_home_win_mkt"] = f3_b["p_home_win_mid"]
    f3_b["p_fav_cover_mkt"] = f3_b["p_fav_cover_mid"]
    if "p_yes_mid_tot" in f3_b.columns:
        f3_b["p_mid_over"] = f3_b["p_yes_mid_tot"]
    elif "p_yes_mid" in f3_b.columns:
        f3_b["p_mid_over"] = f3_b["p_yes_mid"]
    else:
        f3_b["p_mid_over"] = 1.0 - f3_b["p_mid_under"]
    f3_b["p_over_mkt"] = f3_b["p_mid_over"]
    f3_a = f3["panel_a"]
    # anchors for F3 panel A copulas / residual use devig fair? We defined p_mid / p_fair.

    # coverage summary
    coverage = {
        "f3_quote_series_rows": q["series"].value_counts().to_dict(),
        "f3_quote_dates": int(q["sd"].nunique()),
        "f3_quote_rows": int(len(q)),
        "f3_panel_a": {"n": int(len(f3_a)), "n_games": int(f3_a["gid"].nunique()),
                       "n_dates": int(f3_a["date"].nunique())},
        "f3_panel_b": {"n": int(len(f3_b)), "n_games": int(f3_b["gid"].nunique()),
                       "n_dates": int(f3_b["date"].nunique())},
        "pts_validation": f3["pts_validation"],
        "full_f3_coverage_gate": bool(q["sd"].nunique() >= MIN_DATES and f3["dec_rows"] >= 23000
                                      and (f3["pts_validation"]["box_vs_results_agree"] or 0) >= 0.99
                                      and f3_a["date"].nunique() >= MIN_DATES
                                      and f3_b["date"].nunique() >= MIN_DATES),
        "nov28_29_excluded": True,
        "et_slate_date_joins": True,
    }
    log(f"coverage: quote_dates={coverage['f3_quote_dates']} panelA={coverage['f3_panel_a']} "
        f"panelB={coverage['f3_panel_b']} gate={coverage['full_f3_coverage_gate']}")

    log("auditing real_kalshi_combos.jsonl RFQ multipliers (read-only) ...")
    rfq = F622.audit_rfq()
    rfq_obj = float(rfq.get("empirical_pair_cut_containment_oo") or RFQ_CUT_CONST)
    rfq_uu = float(rfq.get("empirical_pair_cut_containment_uu") or RFQ_CUT_CONST)
    log(f"RFQ cuts: oo={rfq_obj:.4f} uu={rfq_uu:.4f} const={RFQ_CUT_CONST}")

    formal = []
    study = {"folds": {}, "F3": {}}
    # ---------- F1 / F2 historical ----------
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        tr_seasons, te_seasons = fold["train"], fold["test"]
        tr_a = panel_a_hist[panel_a_hist["season"].isin(tr_seasons)].copy()
        te_a = panel_a_hist[panel_a_hist["season"].isin(te_seasons)].copy()
        tr_b = panel_b_hist[panel_b_hist["season"].isin(tr_seasons)].copy()
        te_b = panel_b_hist[panel_b_hist["season"].isin(te_seasons)].copy()
        long_tr = long_hist[long_hist["season"].isin(tr_seasons)].copy()
        long_te = long_hist[long_hist["season"].isin(te_seasons)].copy()
        # phi on train games
        phi_tr = float(np.clip(tr_b["total"].var() / max(tr_b["total"].mean(), 1e-6), 0.72, 1.12))
        log(f"{fn}: train A={len(tr_a)} B={len(tr_b)} test A={len(te_a)} B={len(te_b)} phi={phi_tr:.3f}")
        # family A
        pa = run_family_a_fold(tr_a, te_a, long_tr, long_te, fn, formal, seed_base=fi * 1000)
        fa = {}
        for model in MODELS_A:
            p = clamp(pa[model])
            ev = eval_prob_panel(te_a, p, fn, CELL_A, model, "B1_MARKET_CLOSE", "p_B1", formal,
                                 f"NHL_A_{fn}", SEED + fi * 5000 + MODELS_A.index(model) * 37)
            fa[model] = {"n": int(len(te_a)), "n_games": int(te_a["gid"].nunique()),
                         "n_dates": int(te_a["date"].nunique()),
                         "hit_rate": float(te_a["y"].mean()),
                         "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                         "brier_model": ev.get("brier_model"), "brier_market": ev.get("brier_market"),
                         "logloss_model": ev.get("logloss_model"), "logloss_market": ev.get("logloss_market"),
                         "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                         "p_cons": ev.get("p_cons"), "mean_model": ev.get("mean_model"),
                         "mean_market": ev.get("mean_market")}
        # family B
        pb = run_family_b_fold(tr_b, te_b, long_tr, long_te, fn, formal, seed_base=fi * 1000 + 500, phi_train=phi_tr)
        fb = {}
        for model in MODELS_B:
            p = clamp(pb[model])
            ev = eval_prob_panel(te_b, p, fn, CELL_B, model, "B1_MARKET_CLOSE", "p_B1", formal,
                                 f"NHL_B_{fn}", SEED + fi * 5000 + 2000 + MODELS_B.index(model) * 37)
            fb[model] = {"n": int(len(te_b)), "n_games": int(te_b["gid"].nunique()),
                         "n_dates": int(te_b["date"].nunique()),
                         "hit_rate": float(te_b["y"].mean()),
                         "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                         "brier_model": ev.get("brier_model"), "brier_market": ev.get("brier_market"),
                         "logloss_model": ev.get("logloss_model"), "logloss_market": ev.get("logloss_market"),
                         "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                         "p_cons": ev.get("p_cons"), "mean_model": ev.get("mean_model"),
                         "mean_market": ev.get("mean_market")}
        study["folds"][fn] = {
            "A": {"n_test": int(len(te_a)), "models": fa, "kalshi_mid_available": False,
                  "kalshi_mid_note": "Historical 2023-25 closes are real-vig sportsbook anchors; no local Kalshi bid/ask mid exists."},
            "B": {"n_test": int(len(te_b)), "models": fb, "phi_train": phi_tr,
                  "anchor_err_mean": float(np.mean(pb["_anchor_err"])) if "_anchor_err" in pb else None,
                  "kalshi_mid_available": False},
        }
        log(f"{fn} A best dBrier={min(v['d_brier'] for v in fa.values()):.5f} "
            f"B best dBrier={min(v['d_brier'] for v in fb.values()):.5f}")

    # ---------- F3 expanding (train all hist) ----------
    log("F3: fitting expanding-window models on 2023-24..2025-26 -> Dec-2026 panels ...")
    tr_a = panel_a_hist.copy(); te_a = f3_a.copy()
    tr_b = panel_b_hist.copy(); te_b = f3_b.copy()
    phi_tr = float(np.clip(tr_b["total"].var() / max(tr_b["total"].mean(), 1e-6), 0.72, 1.12))
    long_tr = long_hist.copy(); long_te = long_f3.copy()
    # align team names and date on F3 panels
    te_a["team"] = te_a["team"].map(norm_team)
    te_a["opp"] = te_a["opp"].map(norm_team)
    long_te["team"] = long_te["team"].map(norm_team)
    long_te["opp"] = long_te["opp"].map(norm_team)
    # family A
    pa = run_family_a_fold(tr_a, te_a, long_tr, long_te, "F3", formal, seed_base=9000)
    f3a = {}
    for mi, model in enumerate(MODELS_A):
        p = clamp(pa[model])
        p_mid = clamp(te_a["p_mid"].to_numpy(float))
        p_fair = clamp(te_a["p_fair"].to_numpy(float))
        ev_mid = eval_prob_panel(te_a, p, "F3", CELL_A, model, "KALSHI_MID", "p_mid", formal,
                                 "NHL_A_F3", SEED + 50000 + mi * 41)
        ev_fair = eval_prob_panel(te_a, p, "F3", CELL_A, model, "KALSHI_DEVIG", "p_fair", formal,
                                  "NHL_A_F3", SEED + 51000 + mi * 41)
        roi = eval_f3_roi_arms(te_a, p, "F3", CELL_A, model, formal, rfq_obj, seed_base=mi * 100)
        f3a[model] = {
            "n": int(len(te_a)), "n_games": int(te_a["gid"].nunique()), "n_dates": int(te_a["date"].nunique()),
            "hit_rate": float(te_a["y"].mean()), "mean_p_mid": float(p_mid.mean()),
            "mean_p_fair": float(p_fair.mean()), "mean_p_model": float(np.mean(p)),
            "mean_prod_ask": float(te_a["prod_ask"].mean()),
            "prob": {"KALSHI_MID": {k: ev_mid.get(k) for k in ["n", "d_brier", "d_ll", "brier_model", "brier_market",
                                                               "logloss_model", "logloss_market", "mean_model", "mean_market"]},
                     "KALSHI_DEVIG": {k: ev_fair.get(k) for k in ["n", "d_brier", "d_ll", "brier_model", "brier_market",
                                                                  "logloss_model", "logloss_market", "mean_model", "mean_market"]}},
            "ci_gid_mid": ev_mid.get("ci_gid"), "ci_date_mid": ev_mid.get("ci_date"),
            "p_cons_mid": ev_mid.get("p_cons"),
            "ci_gid_fair": ev_fair.get("ci_gid"), "ci_date_fair": ev_fair.get("ci_date"),
            "p_cons_fair": ev_fair.get("p_cons"),
            "roi": {arm: {k: (v.get(k) if isinstance(v, dict) else None) for k in
                          ["n", "n_dates", "n_games", "roi", "ci_gid", "ci_date", "p_le0_cons",
                           "mean_allin_cost", "mean_fee", "hit_rate", "insufficient", "cost"]}
                    for arm, v in roi.items()},
        }
        # stash p_model for frozen eval
        te_a["p_" + model] = p
    # family B
    pb = run_family_b_fold(tr_b, te_b, long_tr, long_te, "F3", formal, seed_base=9500, phi_train=phi_tr)
    f3b = {}
    for mi, model in enumerate(MODELS_B):
        p = clamp(pb[model])
        p_mid = clamp(te_b["p_mid"].to_numpy(float))
        p_fair = clamp(te_b["p_fair"].to_numpy(float))
        ev_mid = eval_prob_panel(te_b, p, "F3", CELL_B, model, "KALSHI_MID", "p_mid", formal,
                                 "NHL_B_F3", SEED + 60000 + mi * 41)
        ev_fair = eval_prob_panel(te_b, p, "F3", CELL_B, model, "KALSHI_DEVIG", "p_fair", formal,
                                  "NHL_B_F3", SEED + 61000 + mi * 41)
        roi = eval_f3_roi_arms(te_b, p, "F3", CELL_B, model, formal, rfq_uu, seed_base=3000 + mi * 100)
        f3b[model] = {
            "n": int(len(te_b)), "n_games": int(te_b["gid"].nunique()), "n_dates": int(te_b["date"].nunique()),
            "hit_rate": float(te_b["y"].mean()), "mean_p_mid": float(p_mid.mean()),
            "mean_p_fair": float(p_fair.mean()), "mean_p_model": float(np.mean(p)),
            "mean_prod_ask": float(te_b["prod_ask"].mean()),
            "prob": {"KALSHI_MID": {k: ev_mid.get(k) for k in ["n", "d_brier", "d_ll", "brier_model", "brier_market",
                                                               "logloss_model", "logloss_market", "mean_model", "mean_market"]},
                     "KALSHI_DEVIG": {k: ev_fair.get(k) for k in ["n", "d_brier", "d_ll", "brier_model", "brier_market",
                                                                  "logloss_model", "logloss_market", "mean_model", "mean_market"]}},
            "ci_gid_mid": ev_mid.get("ci_gid"), "ci_date_mid": ev_mid.get("ci_date"),
            "p_cons_mid": ev_mid.get("p_cons"),
            "ci_gid_fair": ev_fair.get("ci_gid"), "ci_date_fair": ev_fair.get("ci_date"),
            "p_cons_fair": ev_fair.get("p_cons"),
            "roi": {arm: {k: (v.get(k) if isinstance(v, dict) else None) for k in
                          ["n", "n_dates", "n_games", "roi", "ci_gid", "ci_date", "p_le0_cons",
                           "mean_allin_cost", "mean_fee", "hit_rate", "insufficient", "cost"]}
                    for arm, v in roi.items()},
        }
        te_b["p_" + model] = p
    study["F3"] = {
        "A": {"n": int(len(te_a)), "n_games": int(te_a["gid"].nunique()), "n_dates": int(te_a["date"].nunique()),
              "hit_rate": float(te_a["y"].mean()), "models": f3a, "rfq_cut_emp": rfq_obj,
              "rfq_cut_const": RFQ_CUT_CONST},
        "B": {"n": int(len(te_b)), "n_games": int(te_b["gid"].nunique()), "n_dates": int(te_b["date"].nunique()),
              "hit_rate": float(te_b["y"].mean()), "models": f3b, "rfq_cut_emp": rfq_uu,
              "rfq_cut_const": RFQ_CUT_CONST, "phi_train": phi_tr,
              "anchor_err_mean": float(np.mean(pb["_anchor_err"])) if "_anchor_err" in pb else None},
    }

    # ---------- creative univariate WF residual logit diagnostics ----------
    log("running creative causal variable univariate WF residual logit diagnostics ...")
    creative_out = {}
    for cell, key, tr_all, te_f3, feature_cols, base_col, formal_cell in [
            (CELL_A, "A", panel_a_hist, te_a, None, "p_B1", "A"),
            (CELL_B, "B", panel_b_hist, te_b, None, "p_B1", "B")]:
        for var, desc in CREATIVE_VARS:
            if var not in tr_all.columns or var not in te_f3.columns:
                continue
            rec = {"cell": cell, "variable": var, "description": desc}
            for fi, fold in enumerate(FOLDS):
                fn = fold["name"]
                tr = tr_all[tr_all["season"].isin(fold["train"])].copy()
                te = tr_all[tr_all["season"].isin(fold["test"])].copy()
                if len(tr) < 30 or len(te) < 30:
                    continue
                Xtr = pd.to_numeric(tr[var], errors="coerce").to_numpy(float).reshape(-1, 1)
                Xte = pd.to_numeric(te[var], errors="coerce").to_numpy(float).reshape(-1, 1)
                Xtr, Xte, _ = prep_fill_scale(Xtr, Xte)
                off_tr = sp_logit(clamp(tr[base_col]))
                off_te = sp_logit(clamp(te[base_col]))
                mdl = M496.fit_offset_logit(Xtr, tr["y"].to_numpy(float), off_tr, lam=20.0)
                p = M496.predict_offset_logit(mdl, Xte, off_te)
                ev = eval_prob_panel(te, p, fn, cell + "|creative:" + var, "CREATIVE_" + var,
                                     "B1_MARKET_CLOSE", base_col, [], f"NHL_CREATIVE_{key}",
                                     SEED + 70000 + fi * 400 + CREATIVE_VARS.index((var, desc)) * 11)
                rec[fn] = {"n": int(len(te)), "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                           "ci_gid_brier": (ev.get("ci_gid") or {}).get("d_brier"),
                           "weight": float(mdl["w"][-1]) if mdl is not None else None}
            # F3 fit on all hist
            Xtr = pd.to_numeric(tr_all[var], errors="coerce").to_numpy(float).reshape(-1, 1)
            Xte = pd.to_numeric(te_f3[var], errors="coerce").to_numpy(float).reshape(-1, 1)
            Xtr, Xte, _ = prep_fill_scale(Xtr, Xte)
            off_tr = sp_logit(clamp(tr_all[base_col]))
            off_te = sp_logit(clamp(te_f3["p_B1_proxy" if "p_B1_proxy" in te_f3.columns else base_col]))
            mdl = M496.fit_offset_logit(Xtr, tr_all["y"].to_numpy(float), off_tr, lam=20.0)
            p = M496.predict_offset_logit(mdl, Xte, off_te)
            ev = eval_prob_panel(te_f3, p, "F3", cell + "|creative:" + var, "CREATIVE_" + var,
                                 "KALSHI_DEVIG", "p_fair", [], f"NHL_CREATIVE_{key}",
                                 SEED + 72000 + CREATIVE_VARS.index((var, desc)) * 11)
            rec["F3"] = {"n": int(len(te_f3)), "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                         "ci_gid_brier": (ev.get("ci_gid") or {}).get("d_brier"),
                         "weight": float(mdl["w"][-1]) if mdl is not None else None}
            creative_out[f"{cell}|{var}"] = rec

    # ---------- multiplicity across formal tests ----------
    pvals = [r.get("p_raw") for r in formal]
    q_bh = F550.bh_adjust(pvals)
    q_holm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, q_bh, q_holm):
        r["q_bh"] = float(qb) if qb is not None and np.isfinite(qb) else None
        r["q_holm"] = float(qh) if qh is not None and np.isfinite(qh) else None
    formal_summary = {
        "n_tests": int(len(formal)),
        "n_prob_tests": int(sum(1 for r in formal if r.get("metric") in ("d_brier", "d_ll"))),
        "n_roi_tests": int(sum(1 for r in formal if r.get("metric") == "roi")),
        "n_sig_any": int(sum(1 for r in formal if (r.get("q_bh") or 1.0) <= 0.05)),
        "bh_le_005": int(sum(1 for r in formal if (r.get("q_bh") or 1.0) <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if (r.get("q_holm") or 1.0) <= 0.05)),
        "n_prob_pass": int(sum(1 for r in formal if prob_pass(r))),
        "n_roi_pass": int(sum(1 for r in formal if roi_pass(r))),
    }

    # ---------- shadow maker diagnostic ----------
    shadow = shadow_maker_diagnostic()

    # ---------- frozen evaluator on primary F3 panel ----------
    # primary cell = A_TEAMWIN_STAR_YES, model = SK_ZINB_T2735U (hypothesis primary t2735u joint model)
    prim_panel = te_a
    pcol = "p_SK_ZINB_T2735U"
    prim_variant = "FBQ660_F3_A_TEAMWIN_STAR_YES_SK_ZINB_T2735U"
    if pcol not in prim_panel.columns:
        pcol = "p_SK_ZINB_SHARED"
        prim_variant = "FBQ660_F3_A_TEAMWIN_STAR_YES_SK_ZINB_SHARED"
    frozen_sum, blind_sum = run_frozen_eval(prim_panel, prim_panel[pcol].to_numpy(float), prim_variant, rfq_obj)

    # ---------- gates ----------
    def model_prob_pass(fold, cell, model, baseline):
        rs = [r for r in formal if r["fold"] == fold and r["cell"] == cell and r["model"] == model
              and r.get("baseline") == baseline and r.get("metric") in ("d_brier", "d_ll")]
        if not rs:
            return False
        pass_b = any(prob_pass(r) for r in rs if r["metric"] == "d_brier")
        pass_l = any(prob_pass(r) for r in rs if r["metric"] == "d_ll")
        return bool(pass_b and pass_l)

    def model_roi_pass(cell, model, arms):
        rs = [r for r in formal if r["fold"] == "F3" and r["cell"] == cell and r["model"] == model
              and r.get("metric") == "roi" and r.get("arm") in arms]
        return any(roi_pass(r) for r in rs)

    cell_gates = {}
    for cell, models, exp_cut in [(CELL_A, MODELS_A, rfq_obj), (CELL_B, MODELS_B, rfq_uu)]:
        mg = {}
        for model in models:
            f1 = model_prob_pass("F1", cell, model, "B1_MARKET_CLOSE")
            f2 = model_prob_pass("F2", cell, model, "B1_MARKET_CLOSE")
            f3_mid = model_prob_pass("F3", cell, model, "KALSHI_MID")
            f3_dev = model_prob_pass("F3", cell, model, "KALSHI_DEVIG")
            roi_emp = model_roi_pass(cell, model, ["RFQ_EMP_ALL", "RFQ_EMP_EDGE"])
            roi_const = model_roi_pass(cell, model, ["RFQ_CONST_ALL", "RFQ_CONST_EDGE"])
            roi_edge_emp = model_roi_pass(cell, model, ["RFQ_EMP_EDGE"])
            mg[model] = {
                "F1_B1_prob_pass": bool(f1), "F2_B1_prob_pass": bool(f2),
                "F3_KALSHI_MID_prob_pass": bool(f3_mid), "F3_KALSHI_DEVIG_prob_pass": bool(f3_dev),
                "F3_emp_RFQ_ROI_pass": bool(roi_emp), "F3_const_RFQ_ROI_pass": bool(roi_const),
                "F3_emp_RFQ_EDGE_ROI_pass": bool(roi_edge_emp),
                "dual_baseline_complete": False,
                "dual_baseline_note": "F1/F2 historical Kalshi mid unavailable locally; strict BOTH-baseline F1/F2 gate cannot certify EDGE/DEPLOYABLE_FIX.",
                "deployable_prob_pass_conditional": bool(f1 and f2 and f3_mid and f3_dev),
                "deployable_prob_pass_strict": bool(f1 and f2 and f3_mid and f3_dev and False),
                "edge_pass_conditional": bool(f1 and f2 and f3_mid and f3_dev and roi_emp),
                "edge_pass_strict": False,
            }
        cell_gates[cell] = mg
    edge_hits = [f"{cell}|{model}" for cell in cell_gates for model, g in cell_gates[cell].items()
                 if g["edge_pass_strict"]]
    deploy_hits = [f"{cell}|{model}" for cell in cell_gates for model, g in cell_gates[cell].items()
                   if g["deployable_prob_pass_strict"]]
    conditional_edge = [f"{cell}|{model}" for cell in cell_gates for model, g in cell_gates[cell].items()
                        if g["edge_pass_conditional"]]
    conditional_deploy = [f"{cell}|{model}" for cell in cell_gates for model, g in cell_gates[cell].items()
                          if g["deployable_prob_pass_conditional"]]
    coverage_gate = bool(coverage["full_f3_coverage_gate"])
    EDGE = bool(coverage_gate and len(edge_hits) > 0)
    DEPLOYABLE_FIX = bool(coverage_gate and (not EDGE) and len(deploy_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE_FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = {
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "conditional_edge_hits_if_f1f2_kalshi_mid_relaxed": conditional_edge,
        "conditional_deployable_hits_if_f1f2_kalshi_mid_relaxed": conditional_deploy,
        "cell_gates": cell_gates,
        "f3_roi_pass_ids": [r["id"] for r in formal if r["fold"] == "F3" and r["metric"] == "roi" and roi_pass(r)],
        "f3_prob_pass_ids": [r["id"] for r in formal if r["fold"] == "F3" and r["metric"] in ("d_brier", "d_ll") and prob_pass(r)],
        "hist_b1_prob_pass_ids": [r["id"] for r in formal if r["fold"] in ("F1", "F2") and prob_pass(r)],
        "note": ("Strict EDGE/DEPLOYABLE_FIX cannot certify because historical F1/F2 have no local "
                 "Kalshi bid/ask mid (only real-vig B1 close); F3 real-ask panels have 16 ET dates. "
                 "Conditional pass lists require F1/F2 beat B1 + F3 beat Kalshi mid/devig (+ROI for EDGE)."),
    }

    results = {
        "study": STUDY, "generated": datetime.now(ET).isoformat(timespec="seconds"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": verdict, "gates": gates,
        "data_coverage": coverage,
        "historical_info": hist_info,
        "study": study,
        "formal_summary": formal_summary,
        "formal_tests": formal,
        "creative_tests": creative_out,
        "rfq_audit": {"empirical_pair_cut_containment_oo": rfq_obj,
                      "empirical_pair_cut_containment_uu": rfq_uu,
                      "constant_canonical_cut": RFQ_CUT_CONST,
                      "audit_note": rfq.get("audit_note"),
                      "banned_translated_main_fair_rows_used": 0},
        "shadow_maker_diagnostic": shadow,
        "frozen_evaluator": frozen_sum,
        "blind_recompute": blind_sum,
        "t2735u_features_tested": [v for v, _ in CREATIVE_VARS] + [
            "PP1 share (pp_share_prior_s, pp_unit_prior_s, prior_pp_share_eb)",
            "goalie GSAA/60 (gsaa60), prior moneypuck GSAx/60 (gsax60)",
            "goalie rebound control (g_reb_ctrl, g_reb_rate, g_hd_reb_allow, g_hd_xg60, g_reb60)",
            "B2B backup-goalie starts (backup, g_b2b, team_b2b, g_rest, start_share)",
            "empty-net pull timing proxy (pull_secs_roll10, en_ga_roll10, en_gf_roll10)",
        ],
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "realvig_f1_f2_anchor": "games_analysis.pkl close_p_ml/close_p_over/close_p_tot/close_p_pl_fav + real-vig book_contract player points",
            "f3_real_asks": "quote_time_log KXNHLGAME/KXNHLPTS/KXNHLTOTAL/KXNHLSPREAD spread<=0.05 both sides, nearest T60",
            "exact_ceil_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "f3_mid_baseline": "Kalshi de-vig mid average(YES mid, 1-NO mid); devig normalized mid also reported",
            "et_slate_date_joins": True, "nov28_29_excluded": True,
            "maker_fill_simulator_run": True, "maker_claim": False,
            "sqlite_opened_for_write": False, "live_wiring": False,
            "temp_prediction_dumps_deleted": True,
            "full_f3_coverage_gate": coverage_gate,
        },
        "limitations": [
            "Historical F1/F2 panels have real-vig B1_market_close anchors only; no Kalshi bid/ask mid exists locally for 2023-25, so strict dual-baseline (B1 AND Kalshi mid) cannot pass on F1/F2.",
            "Historical total lines include integer lines (6.0/7.0) with pushes; family B restricts to half-integer lines (dropped 487 games) to keep outcomes binary and comparable to F3 x.5 lines.",
            "Historical star sample is limited to games with real-vig book_contract player_points line 0.5 rows (293 games, 586 team-rows; F1 test n=192, F2 test n=184).",
            "F3 Kalshi quote panel has 16 ET dates (2026-12-03..2026-12-22), 117 games, 4 liquid series; results.jsonl locally contains settled KXNHLPTS tickers only (2,149 rows across 14 event dates) plus 30,802 total Dec-2026 rows; box scores are primary outcomes and KXNHLPTS box-vs-results validation is reported.",
            "Shadow maker cache has fewer than 15 ET dates (10) and only KXNHLPTS rows; maker diagnostic only, no maker ROI/EDGE claim.",
            "Post-Oct-20 2026-27 empty-net pull timing and goals features are box-derived proxies (goalie TOI and team score minus goalie GA), not shift-level PBP pull events.",
        ],
    }

    with open(OUT_JSON, "w") as fh:
        json.dump(json_clean(results), fh, indent=2, default=str)
    write_report(results)
    append_master(results)
    log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"tests={formal_summary['n_tests']} sig={formal_summary['n_sig_any']} "
        f"edge_cond={len(conditional_edge)} deploy_cond={len(conditional_deploy)}")
    print(json.dumps({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "formal": formal_summary,
        "conditional_edge_hits": conditional_edge,
        "conditional_deployable_hits": conditional_deploy,
        "f3_roi_pass_ids": gates["f3_roi_pass_ids"][:20],
        "f3_prob_pass_ids": gates["f3_prob_pass_ids"][:20],
        "hist_b1_prob_pass_ids": gates["hist_b1_prob_pass_ids"][:20],
        "frozen_eval": frozen_sum, "blind_recompute": blind_sum,
        "coverage_gate": coverage_gate,
    }, indent=1, default=str))


def prob_pass(r):
    if r.get("metric") not in ("d_brier", "d_ll"):
        return False
    if r.get("delta") is None or not (r["delta"] < 0):
        return False
    cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
    return (cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
            r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)


def roi_pass(r):
    if r.get("metric") != "roi":
        return False
    if r.get("delta") is None or not (r["delta"] > 0):
        return False
    cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
    return (cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
            r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_ROI_N and
            r.get("n_dates", 0) >= MIN_DATES)


# ---------------------------------------------------------------------------
# Report + MASTER_FINDINGS
# ---------------------------------------------------------------------------
def fmt(v, nd=4, pct=False):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "n/a"
    if pct:
        return f"{100.0 * v:.2f}%"
    return f"{v:.{nd}f}"


def fmt_ci(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    if pct:
        return f"[{100.0 * ci[0]:.2f}%, {100.0 * ci[1]:.2f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_report(res):
    L = []
    g = res["gates"]; cov = res["data_coverage"]; st = res["study"]
    L.append("# FBQ-660 — FBQ-625 Child #4: NHL Exact Skellam + ZINB Joint Pricing on Liquid F3 Series")
    L.append("")
    L.append(f"**Study:** {res['study']}  |  **Generated:** {res['generated']}  |  "
             f"**Seed:** {res['seed']}  |  **Bootstrap B:** {res['bootstrap_B']}")
    L.append("")
    L.append(f"**Verdict:** `{g['verdict']}` (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, "
             f"coverage_gate={g['coverage_gate']})")
    L.append("")
    L.append("## Executive summary")
    L.append(f"- Hypotheses: (A) `Team_ML YES + Star_PTS YES` shared team-goal factor; "
             f"(B) `Under_Total + Underdog_+1.5` low-event variance compression (exact OT-resolved "
             f"Skellam margin + underdispersed total via parity IPF).")
    fs = res["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']} (prob={fs['n_prob_tests']}, ROI={fs['n_roi_tests']}), "
             f"BH<=0.05={fs['bh_le_005']}, Holm<=0.05={fs['holm_le_005']}, "
             f"prob pass={fs['n_prob_pass']}, ROI pass={fs['n_roi_pass']}; B=2000 gid & ET-date clustered bootstrap.")
    L.append(f"- F3 coverage: quote panel {cov['f3_quote_rows']:,} legs / {cov['f3_quote_dates']} ET dates; "
             f"panel A n={cov['f3_panel_a']['n']} ({cov['f3_panel_a']['n_dates']} dates, "
             f"{cov['f3_panel_a']['n_games']} games); panel B n={cov['f3_panel_b']['n']} "
             f"({cov['f3_panel_b']['n_dates']} dates, {cov['f3_panel_b']['n_games']} games); "
             f"full_f3_coverage_gate={cov['full_f3_coverage_gate']}.")
    L.append(f"- Strict dual-baseline: F1/F2 historical Kalshi mid is unavailable locally "
             f"(real-vig B1 close only), so EDGE/DEPLOYABLE_FIX cannot be certified; "
             f"conditional hits if F1/F2 Kalshi-mid requirement is relaxed: "
             f"edge={len(g['conditional_edge_hits_if_f1f2_kalshi_mid_relaxed'])}, "
             f"deployable={len(g['conditional_deployable_hits_if_f1f2_kalshi_mid_relaxed'])}.")
    L.append("")
    L.append("## Data & fixed expanding WF split")
    L.append(f"- Historical games (2023-24..2025-26, real-vig games_analysis close anchors): "
             f"{res['historical_info']['n_hist_games']:,} games before/after Nov 28-29 exclusion; "
             f"family B half-line games={res['historical_info']['n_hist_games_B']:,} "
             f"(integer push lines dropped={res['historical_info']['hist_integer_lines_dropped']}).")
    L.append(f"- Historical star rows (real-vig book_contract player_points line 0.5): "
             f"{res['historical_info']['n_hist_star_rows']} team-rows; seasons={res['historical_info']['hist_star_rows_by_season']}; "
             f"box/hit agreement={fmt(res['historical_info']['hist_hit_agree'], 4)}.")
    L.append(f"- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; "
             f"F3: train 2023-24..2025-26 -> test Dec-2026 real Kalshi asks (16 ET dates, zero gid overlap).")
    L.append(f"- F3 quote series rows: {cov['f3_quote_series_rows']}; "
             f"KXNHLPTS box-vs-results validation: overlap={cov['pts_validation']['results_overlap']}, "
             f"agree={fmt(cov['pts_validation']['box_vs_results_agree'], 4)}; "
             f"Dec-2026 results.jsonl rows={cov['pts_validation']['results_dec26_rows']:,} "
             f"across {cov['pts_validation']['results_dec26_dates']} event dates.")
    L.append("")
    L.append("## F1/F2 OOS probability tests vs B1_market_close (real-vig book close)")
    L.append("| fold | cell | model | n | hit | mean_B1 | mean_model | dBrier | CI_gid dBrier | dLL | CI_gid dLL | q_BH | pass |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    by_id = {r["id"]: r for r in res["formal_tests"]}
    for fn in ("F1", "F2"):
        for cell, key in ((CELL_A, "A"), (CELL_B, "B")):
            for model, v in st["folds"][fn][key]["models"].items():
                rb = by_id.get(f"{fn}|{cell}|{model}|vs_B1_MARKET_CLOSE|d_brier", {})
                rl = by_id.get(f"{fn}|{cell}|{model}|vs_B1_MARKET_CLOSE|d_ll", {})
                ok = prob_pass(rb) and prob_pass(rl)
                L.append(f"| {fn} | {cell} | {model} | {v.get('n')} | {fmt(v.get('hit_rate') or st['folds'][fn][key]['models'][model].get('hit_rate'), 3)} | "
                         f"{fmt(v.get('mean_market'), 3)} | {fmt(v.get('mean_model'), 3)} | "
                         f"{fmt(v.get('d_brier'), 5)} | {fmt_ci((v.get('ci_gid') or {}).get('d_brier'))} | "
                         f"{fmt(v.get('d_ll'), 5)} | {fmt_ci((v.get('ci_gid') or {}).get('d_ll'))} | "
                         f"{fmt(rb.get('q_bh'), 3)} | {ok} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi asks: probability vs Kalshi mid and devig")
    L.append("| cell | model | n | dates | hit | mean_mid | mean_model | dBrier vs mid | CI_gid | dLL vs mid | dBrier vs devig | dLL vs devig |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cell, key, models in ((CELL_A, "A", MODELS_A), (CELL_B, "B", MODELS_B)):
        rec = st["F3"][key]
        for model in models:
            v = rec["models"][model]
            pm = v["prob"]["KALSHI_MID"]; pd_ = v["prob"]["KALSHI_DEVIG"]
            L.append(f"| {cell} | {model} | {v['n']} | {v['n_dates']} | {fmt(v['hit_rate'], 3)} | "
                     f"{fmt(v['mean_p_mid'], 3)} | {fmt(v['mean_p_model'], 3)} | "
                     f"{fmt(pm.get('d_brier'), 5)} | {fmt_ci((v.get('ci_gid_mid') or {}).get('d_brier'))} | "
                     f"{fmt(pm.get('d_ll'), 5)} | {fmt(pd_.get('d_brier'), 5)} | {fmt(pd_.get('d_ll'), 5)} |")
    L.append("")
    L.append("## F3 real-ask taker ROI arms (exact ceil taker fees, H29 1.0854 + empirical RFQ cut)")
    L.append("| cell | model | arm | cut | n | dates | ROI | CI_gid | CI_date | hit | q_BH | pass |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cell, key, models in ((CELL_A, "A", MODELS_A), (CELL_B, "B", MODELS_B)):
        rec = st["F3"][key]
        for model in models:
            for arm, v in rec["models"][model]["roi"].items():
                r = by_id.get(f"F3|{cell}|{model}|{arm}|roi", {})
                cut_show = v.get("cost") if v.get("cost") is not None else (rec.get("rfq_cut_emp") if "EMP" in arm else RFQ_CUT_CONST)
                L.append(f"| {cell} | {model} | {arm} | {fmt(cut_show, 4)} | "
                         f"{v.get('n')} | {v.get('n_dates')} | {fmt(v.get('roi'), 4, True)} | "
                         f"{fmt_ci(v.get('ci_gid'), 4, True)} | {fmt_ci(v.get('ci_date'), 4, True)} | "
                         f"{fmt(v.get('hit_rate'), 3)} | {fmt(r.get('q_bh'), 3)} | {roi_pass(r)} |")
    L.append("")
    L.append("## Creative causal t2735u variables (univariate WF residual logit vs B1; diagnostics)")
    L.append("| cell | variable | description | F1 dBrier | F2 dBrier | F2 CI_gid | F3 dBrier |")
    L.append("|---|---|---|---|---|---|---|")
    for k, v in res.get("creative_tests", {}).items():
        f1 = v.get("F1") or {}; f2 = v.get("F2") or {}; f3 = v.get("F3") or {}
        L.append(f"| {v.get('cell')} | {v.get('variable')} | {v.get('description')} | "
                 f"{fmt(f1.get('d_brier'), 5)} | {fmt(f2.get('d_brier'), 5)} | "
                 f"{fmt_ci(f2.get('ci_gid_brier'))} | {fmt(f3.get('d_brier'), 5)} |")
    L.append("")
    L.append("## Gate checks per model (strict dual-baseline vs conditional)")
    L.append("| cell | model | F1 B1 | F2 B1 | F3 mid | F3 devig | F3 emp ROI | F3 const ROI | F3 emp EDGE ROI | deploy_cond | edge_cond | strict EDGE |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    cg_data = res["gates"].get("cell_gates", {})
    for cell, mg in cg_data.items():
        for model, gg in mg.items():
            L.append(f"| {cell} | {model} | {gg['F1_B1_prob_pass']} | {gg['F2_B1_prob_pass']} | "
                     f"{gg['F3_KALSHI_MID_prob_pass']} | {gg['F3_KALSHI_DEVIG_prob_pass']} | "
                     f"{gg['F3_emp_RFQ_ROI_pass']} | {gg['F3_const_RFQ_ROI_pass']} | "
                     f"{gg['F3_emp_RFQ_EDGE_ROI_pass']} | {gg['deployable_prob_pass_conditional']} | "
                     f"{gg['edge_pass_conditional']} | {gg['edge_pass_strict']} |")
    L.append("")
    L.append("## Frozen evaluator / blind recompute / maker diagnostic")
    L.append(json.dumps({"frozen_evaluator": res.get("frozen_evaluator"),
                         "blind_recompute": res.get("blind_recompute")}, indent=1, default=str))
    L.append("Shadow maker diagnostic (diagnostic only, no maker ROI claim): " +
             json.dumps(res.get("shadow_maker_diagnostic"), default=str))
    L.append("")
    L.append("## Guardrails")
    L.append("- Research only; no SQLite writes; no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`.")
    L.append("- CoS-064: translated_main_fair rows used=0; historical real-vig book_contract / book close only; "
             "F3 real Kalshi asks spread<=0.05 both sides; exact ceil taker fees; ET slate_date joins; "
             "Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate reported.")
    L.append("- Maker ROI/EDGE not claimed; maker_fill_simulator run as diagnostic only (dates<15). "
             "Temp prediction dumps deleted after frozen evaluator/blind recompute.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{STEM}.py`")
    L.append(f"- Metrics JSON: `{STEM}.json`")
    L.append(f"- Report MD: `{STEM}.md`")
    L.append("")
    open(OUT_MD, "w").write("\n".join(L))
    log(f"wrote {os.path.basename(OUT_MD)}")


def append_master(res):
    g = res["gates"]; cov = res["data_coverage"]; fs = res["formal_summary"]
    best_a = None; best_b = None
    for cell, key, models in ((CELL_A, "A", MODELS_A), (CELL_B, "B", MODELS_B)):
        rec = res["study"]["F3"][key]["models"]
        best = min(models, key=lambda m: rec[m]["prob"]["KALSHI_MID"].get("d_brier") if rec[m]["prob"]["KALSHI_MID"].get("d_brier") is not None else 9)
        if key == "A":
            best_a = (best, rec[best]["prob"]["KALSHI_MID"].get("d_brier"))
        else:
            best_b = (best, rec[best]["prob"]["KALSHI_MID"].get("d_brier"))
    line1 = (f"- **FBQ-660 (FBQ-625 Child #4, NHL Skellam+ZINB liquid F3)**: "
             f"verdict={g['verdict']} (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
             f"coverage_gate={g['coverage_gate']}; F3 quote_dates={cov['f3_quote_dates']}, "
             f"panelA n={cov['f3_panel_a']['n']}, panelB n={cov['f3_panel_b']['n']}). "
             f"Formal tests={fs['n_tests']} (prob={fs['n_prob_tests']}, ROI={fs['n_roi_tests']}), "
             f"BH<=0.05={fs['bh_le_005']}, Holm<=0.05={fs['holm_le_005']}; "
             f"F1/F2 Kalshi mid unavailable locally so strict dual-baseline cannot certify; "
             f"conditional edge hits={len(g['conditional_edge_hits_if_f1f2_kalshi_mid_relaxed'])}, "
             f"deployable hits={len(g['conditional_deployable_hits_if_f1f2_kalshi_mid_relaxed'])}.")
    line2 = (f"- F3 best vs Kalshi mid: A={best_a[0]} dBrier={fmt(best_a[1],5)}; "
             f"B={best_b[0]} dBrier={fmt(best_b[1],5)}; "
             f"F3 ROI pass ids={len(g['f3_roi_pass_ids'])}; F3 prob pass ids={len(g['f3_prob_pass_ids'])}; "
             f"hist B1 prob pass ids={len(g['hist_b1_prob_pass_ids'])}.")
    line3 = (f"- T2735u causal inputs & creative variables tested: PP1 share, goalie GSAA/60 + Moneypuck GSAx, "
             f"goalie HD rebound control, B2B/backup goalie, empty-net pull timing/goals proxies, plus "
             f"{len(res['creative_tests'])} univariate creative residual-logit WF diagnostics.")
    line4 = (f"- Frozen evaluator + blind recompute: variant={res['frozen_evaluator'].get('variant')} "
             f"(rows={res['frozen_evaluator'].get('preds_rows')}, blind={((res.get('blind_recompute') or {}).get('result'))}); "
             f"shadow maker diagnostic only (no maker ROI claim; shadow dates<15); temp prediction dumps deleted.")
    line5 = (f"- Guardrails: translated_main_fair used=0; real-vig B1 close/book_contract only; F3 real Kalshi asks "
             f"spread<=0.05 exact ceil taker fees; H29 cut 1.0854 + empirical RFQ cuts; ET slate_date joins; "
             f"Nov 28-29/DNP excluded; no SQLite writes/bets/APIs/secrets/git push; artifacts `{STEM}.py/.md/.json`.")
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n" + "\n".join([line1, line2, line3, line4, line5]) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
