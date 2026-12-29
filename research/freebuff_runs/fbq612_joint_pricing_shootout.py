#!/usr/bin/env python3
"""FBQ-612: P0 CoS-085C #3 — Joint Multi-Leg Pricing Shootout.

Compares three joint multi-leg pricing engines + top-2 ensemble for NBA
same-game / cross-game 2/3/4/6-leg parlays, all anchored to the exact same
pre-tip B1_market_close / Kalshi mid marginals:
  (1) PBP_MC     : 50,000-draw Q1-Q4 NBA game-script Monte Carlo
                   (pace/usage, foul trouble, blowout pulls, negative-binomial)
  (2) ANALOG_BOOT: DuckDB empirical analog-game script resampling matched on
                   pregame spread, total, pace, physicality (role-rank mapped
                   real historical game scripts; preserves teammate/opponent
                   covariance; rank-uniform anchored to target marginals)
  (3) COPULA     : Survival-Clayton + Student-t lower-tail copulas fitted on
                   training-fold pairs (average probability of the two
                   lower-tail copula families)
  (4) ENSEMBLE_TOP2: equal-weight average of the top-2 engines selected on the
                   fold training seasons only (train-fold log-loss).

Research only. Zero live wiring, zero bets/API calls, zero credential reads,
zero SQLite opened/written (derived parquet/json/pickle + read-only DuckDB scan
of quote_time_log/results.jsonl). New files only in research/freebuff_runs/.

Benchmarks: OOS F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26),
F3 (Dec-2026 real Kalshi asks, 15+ ET slate dates) vs independent/B1/Kalshi
mid marginals on joint Brier/log-loss, 80-94c YES simultaneous co-bust ECE,
wall-clock slate runtime, and net-of-fee + H29 RFQ real-ask ROI with B=2000
game- and ET-date-clustered bootstrap CIs and BH/Holm multiplicity.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import resource
import subprocess
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit, ndtr, ndtri, stdtr
from scipy.stats import t as student_t, chi2 as chi2_dist

warnings.filterwarnings("ignore")
T0 = time.time()
STUDY = "FBQ-612"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq612_cos085c_joint_sim_vs_analog_bootstrap_vs_tail_copula_shootout"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
TMP_PREDS = HERE / "_fbq612_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq612_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq612_tmp_claim.json"

TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854  # H29 / SLQ-028 median RFQ cost cut per extra leg
NOV_EXCL = {"11-28", "11-29"}
B_BOOT = 2000
SEED = 612001
N_DRAWS = 50000
N_COPULA_DRAWS = 20000
K_ANALOG = 200
MIN_CELL_N = 20
MIN_ROI_N = 20
MAX_GAMES = int(os.environ.get("FBQ612_MAX_GAMES", "0"))
SMOKE = MAX_GAMES > 0
if SMOKE:
    OUT_JSON = HERE / f"_{STEM}_smoke.json"
    OUT_MD = HERE / f"_{STEM}_smoke.md"
C_MODEL = 2.0
ET = ZoneInfo("America/New_York")
NBA_SERIES = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
P_MARKETS = ["pts", "reb", "ast", "tpm"]
MARKET_IDX = {m: i for i, m in enumerate(P_MARKETS)}
PRIOR_COL = {"pts": "p_pts", "reb": "p_reb", "ast": "p_ast", "tpm": "p_tpm"}
NB_K = {"pts": 8.0, "reb": 6.0, "ast": 5.0, "tpm": 5.0}
ENGINES = ["PBP_MC", "ANALOG_BOOT", "COPULA", "ENSEMBLE_TOP2"]
CELLS = ["SG2", "SG3", "SG4", "SG6", "XG2", "XG3", "XG4", "XG6", "ALL_SG", "ALL_XG"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"name": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
DESC_COLS = ["spread_abs", "total_proxy", "pace", "phys"]


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("fbq550", F550_PATH)
log("F550 helpers imported")


# ---------------------------------------------------------------------------
# Core helpers
# ---------------------------------------------------------------------------
def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not np.isfinite(v)) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    return o


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def logistic(z):
    z = np.clip(np.asarray(z, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def rank_uniform_jitter(vals, rng):
    """Randomised rank-uniform PIT for discrete values (exact uniform marginal)."""
    v = np.asarray(vals)
    s = np.sort(v)
    left = np.searchsorted(s, v, side="left")
    right = np.searchsorted(s, v, side="right")
    u = (left + rng.random(len(v)) * (right - left)) / float(len(v))
    return np.clip(u, 1e-9, 1.0 - 1e-9)


def rank_uniform_weighted(vals_K, w_K, idx_D, rng):
    """Randomised weighted empirical PIT for a discrete support of K scripts."""
    uniq, inv = np.unique(np.asarray(vals_K), return_inverse=True)
    mass = np.bincount(inv, weights=np.asarray(w_K, float), minlength=len(uniq))
    s = mass.sum()
    if not np.isfinite(s) or s <= 0:
        return rng.random(len(idx_D))
    mass = mass / s
    low = np.cumsum(mass) - mass
    ii = inv[np.asarray(idx_D, int)]
    u = low[ii] + rng.random(len(idx_D)) * mass[ii]
    return np.clip(u, 1e-9, 1.0 - 1e-9)


def ece10(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    if len(y) == 0:
        return None
    idx = np.clip(np.floor(p * 10).astype(int), 0, 9)
    e = 0.0
    for b in range(10):
        m = idx == b
        if m.sum():
            e += (m.sum() / len(y)) * abs(float(np.mean(y[m]) - np.mean(p[m])))
    return float(e)


def boot_ece_diff(y, p_mod, p_base, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1.0 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1.0 - 1e-6)
    out = {"delta": float(ece10(y, pm) - ece10(y, pb))}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = F550._cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = F550._boot_idx(C, B, rng)
        draws = np.empty(B)
        for b in range(B):
            sel = idx[b]
            mask = np.isin(codes, sel)
            if mask.sum() == 0:
                draws[b] = np.nan
                continue
            draws[b] = ece10(y[mask], pm[mask]) - ece10(y[mask], pb[mask])
        v = draws[np.isfinite(draws)]
        if len(v) < 10:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        out[f"ci_{tag}"] = F550._ci95(v)
        out[f"p_{tag}"] = float((np.sum(v >= 0.0) + 1.0) / (len(v) + 1.0))
    vals = [x for x in [out.get("p_gid"), out.get("p_date")] if x is not None]
    out["p_cons"] = float(max(vals)) if vals else None
    return out


def oe_miss2(ps):
    """P(>=2 misses) under independent Bernoulli hits with probabilities ps."""
    ps = np.clip(np.asarray(ps, float), 1e-9, 1.0 - 1e-9)
    n = len(ps)
    if n < 2:
        return 0.0
    prod_all = float(np.prod(ps))
    p_one = 0.0
    for i in range(n):
        others = np.prod(np.delete(ps, i)) if n > 1 else 1.0
        p_one += (1.0 - ps[i]) * float(others)
    return float(np.clip(1.0 - prod_all - p_one, 0.0, 1.0))


def add_prob_formal(formal, ev, fold, cell, model, family_label, baseline="B1"):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll", "d_ece"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = ev.get("ci_gid", {}).get(metric, [None, None])
        cd = ev.get("ci_date", {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": family_label, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "delta": float(ev[metric]), "ci_gid": cg, "ci_date": cd,
            "p_raw": (ev.get("p_cons") or {}).get(metric),
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "ece_model": ev.get("ece_model"), "ece_base": ev.get("ece_market"),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
        })


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost)) if len(cost) else None
    st["hit_rate"] = float(np.mean(pd.to_numeric(df["y"], errors="coerce"))) if "y" in df.columns else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": p_raw, "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
    })
    return st


# ---------------------------------------------------------------------------
# Data loading (features, historical legs, F3 legs, 80-94c tail legs)
# ---------------------------------------------------------------------------
def build_nba_data():
    pg_all, tg_all, pg_raw = F550.load_combined_box()
    feat, team_df = F550.build_features(pg_all, tg_all)
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    pst = pd.DataFrame({"pid": pg["pid"], "gid": pg["gid"]})
    for c in ["pts", "reb", "ast", "tpm", "min", "pf", "starter"]:
        s = pd.to_numeric(pg[c], errors="coerce")
        gs = s.groupby(pg["pid"], sort=False)
        pst[f"p_{c}"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
        if c in ("pts", "reb", "ast", "tpm", "min"):
            pst[f"p_{c}_sd"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).std()).to_numpy()
    pst["p_n_prior"] = pd.to_numeric(pg["pts"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).expanding().count()).to_numpy()
    pmin_prior = pd.to_numeric(pst["p_min"], errors="coerce").clip(lower=1.0)
    pst["p_pf36"] = (pd.to_numeric(pst["p_pf"], errors="coerce") / pmin_prior * 36.0).clip(0.5, 7.5)
    pst["p_starter"] = pd.to_numeric(pst["p_starter"], errors="coerce")
    # team rolling priors
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    opp = tg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    for c in ["pace_est", "pts", "opp_pts", "reb", "ast", "tpm", "fgm", "ftm", "fga", "tpa"]:
        s = pd.to_numeric(tg[c], errors="coerce")
        tg[f"tm_{c}10"] = s.groupby(tg["team"], sort=False).transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
    tcols = ["gid", "team", "tm_pace_est10", "tm_pts10", "tm_opp_pts10", "tm_reb10",
             "tm_ast10", "tm_tpm10", "tm_fgm10", "tm_ftm10", "tm_fga10", "tm_tpa10"]
    tt = tg[tcols].copy()
    tt.columns = ["gid", "team", "own_pace", "own_pts", "own_opp_pts", "own_reb",
                  "own_ast", "own_tpm", "own_fgm", "own_ftm", "own_fga", "own_tpa"]
    nf = feat.copy()
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    nf = nf.merge(pst, on=["gid", "pid"], how="left")
    nf = nf.merge(tt, on=["gid", "team"], how="left")
    opp_tt = tt.rename(columns={
        "team": "opp", "own_pace": "opp_pace", "own_pts": "opp_pts", "own_opp_pts": "opp_opp_pts",
        "own_reb": "opp_reb", "own_ast": "opp_ast", "own_tpm": "opp_tpm",
        "own_fgm": "opp_fgm", "own_ftm": "opp_ftm", "own_fga": "opp_fga", "own_tpa": "opp_tpa",
    })
    nf = nf.merge(opp_tt, on=["gid", "opp"], how="left")
    keep = ["gid", "date_et", "season", "team", "opp", "pid", "posg", "played", "starter",
            "p_min", "p_pts", "p_reb", "p_ast", "p_tpm", "p_pts_sd", "p_reb_sd", "p_ast_sd",
            "p_tpm_sd", "p_n_prior", "p_pf36", "p_starter",
            "own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast",
            "own_tpm", "opp_pace", "opp_pts", "opp_opp_pts"]
    nf = nf[keep].copy()
    nf["date_et"] = nf["date_et"].astype(str)
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    nf = nf[(nf["played"].fillna(0).astype(float) == 1) &
            (pd.to_numeric(nf["p_n_prior"], errors="coerce") >= 3)].copy()
    for c in ["p_min", "p_pts", "p_reb", "p_ast", "p_tpm", "p_pf36", "p_starter",
              "own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast", "own_tpm",
              "opp_pace", "opp_pts", "opp_opp_pts"]:
        nf[c] = pd.to_numeric(nf[c], errors="coerce")
    nf["p_pf36"] = nf["p_pf36"].fillna(3.5)
    nf["p_starter"] = nf["p_starter"].fillna(0.5)
    nf = nf.dropna(subset=["p_min", "p_pts", "p_reb", "p_ast", "p_tpm",
                           "own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast",
                           "own_tpm", "opp_pace", "opp_pts", "opp_opp_pts"]).copy()

    # team/coach-specific blowout pull coefficients (empirical 2023-26 boxes)
    pgm = pg.copy()
    tgm = tg_all.copy()
    tgm["gid"] = tgm["gid"].astype(str)
    tgm["pts"] = pd.to_numeric(tgm["pts"], errors="coerce")
    own = tgm[["gid", "team", "pts"]].rename(columns={"pts": "tm_pts"})
    oppm = tgm[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    pgm = pgm.merge(own, on=["gid", "team"], how="left").merge(oppm, on=["gid", "opp"], how="left")
    pgm["margin"] = pd.to_numeric(pgm["tm_pts"], errors="coerce") - pd.to_numeric(pgm["opp_pts"], errors="coerce")
    pgm["min"] = pd.to_numeric(pgm["min"], errors="coerce")
    pgm["starter"] = pd.to_numeric(pgm["starter"], errors="coerce").fillna(0)
    pmin_s = pd.to_numeric(pst["p_min"], errors="coerce")
    pm_map = pd.DataFrame({"gid": pst["gid"], "pid": pst["pid"], "p_min": pmin_s.values})
    pgm = pgm.merge(pm_map, on=["gid", "pid"], how="left")
    hist = pgm[pgm["season"].isin(ALL_HIST)].copy()
    hist["delta_min"] = pd.to_numeric(hist["p_min"], errors="coerce") - hist["min"]
    hist = hist.dropna(subset=["delta_min", "margin"])
    st = hist[(hist["starter"] >= 1) & (hist["p_min"] >= 22)]
    blow = st[st["margin"].abs() >= 15]["delta_min"].mean()
    close = st[st["margin"].abs() <= 7]["delta_min"].mean()
    league_pull = float(max((blow if np.isfinite(blow) else 0) - (close if np.isfinite(close) else 0), 0.5))
    pull_coef = {}
    for t, grp in st.groupby("team"):
        b = grp[grp["margin"].abs() >= 15]["delta_min"].mean()
        c = grp[grp["margin"].abs() <= 7]["delta_min"].mean()
        d = (b if np.isfinite(b) else league_pull) - (c if np.isfinite(c) else 0.0)
        pull_coef[str(t)] = float(np.clip(1.0 + (d - league_pull) / 10.0, 0.5, 1.8))
    q_audit = {}
    try:
        pt = pd.read_pickle(ROOT / "data" / "nba_factors" / "pbp_team.pkl")
        q_audit = {
            "rows": int(len(pt)), "games": int(pt["gid"].nunique()),
            "q3_margin_sd": float(pd.to_numeric(pt["margin_q3"], errors="coerce").std()),
            "q3_abs_margin_mean": float(pd.to_numeric(pt["margin_q3"], errors="coerce").abs().mean()),
            "garbage_secs_mean": float(pd.to_numeric(pt["garbage_secs"], errors="coerce").mean()),
            "garbage_secs_gt0_rate": float((pd.to_numeric(pt["garbage_secs"], errors="coerce") > 0).mean()),
        }
    except Exception as e:
        q_audit = {"error": str(e)}
    pull_audit = {"league_starter_blowout_minutes_lost": league_pull,
                  "teams": len(pull_coef),
                  "coef_min": float(min(pull_coef.values())) if pull_coef else None,
                  "coef_max": float(max(pull_coef.values())) if pull_coef else None,
                  "coef_sd": float(np.std(list(pull_coef.values()))) if pull_coef else None}
    log(f"NBA features built: rows={len(nf):,}, games={nf['gid'].nunique():,}, "
        f"dates={nf['date_et'].nunique():,}; pull_audit={pull_audit}")
    feat_audit = {"q3_pbp": q_audit, "pull": pull_audit}
    return nf, pg_all, tg_all, team_df, pg_raw, pull_coef, feat_audit


def load_nba_hist_legs(nf):
    legs = pd.read_parquet(LEGS_PATH)
    banned = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")]
    cons = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")].copy()
    cons["side_u"] = cons["side"].astype(str).str.upper()
    fair_eq_ask = float((pd.to_numeric(cons["fair"], errors="coerce") ==
                         pd.to_numeric(cons["ask"], errors="coerce")).mean())
    cons = cons[cons["side_u"] == "YES"].copy()
    cons["market"] = cons["market"].astype(str).str.lower()
    mapd = {"pts": "player_points", "reb": "player_rebounds",
            "ast": "player_assists", "tpm": "player_threes"}
    cons["bm"] = cons["market"].map(mapd)
    base = pd.read_parquet(BASE_PATH)
    bb = base[["gid", "player", "market", "line", "pid", "nv_over", "over", "team", "opp",
               "date_et", "season"]].rename(columns={
        "player": "entity", "market": "bm", "team": "base_team", "opp": "base_opp",
        "date_et": "base_date", "season": "base_season", "over": "base_over"})
    mm = cons.merge(bb, on=["gid", "entity", "bm", "line"], how="left")
    audit = {
        "nba_translated_main_fair_banned_rows": int(len(banned)),
        "banned_fair_eq_ask_rate": float((pd.to_numeric(banned["fair"], errors="coerce") ==
                                          pd.to_numeric(banned["ask"], errors="coerce")).mean()) if len(banned) else None,
        "consensus_main_rows": int(len(cons)),
        "consensus_main_fair_eq_ask_rate": fair_eq_ask,
        "consensus_yes_joined_base": int(mm["pid"].notna().sum()),
        "fair_vs_nv_over_maxdiff": float((pd.to_numeric(mm["fair"], errors="coerce") -
                                           pd.to_numeric(mm["nv_over"], errors="coerce")).abs().max()),
        "hit_vs_base_over_match": float((mm["hit"].astype(float) == mm["base_over"].astype(float)).mean()),
    }
    h = pd.DataFrame({
        "gid": mm["gid"].astype(str), "date": mm["date"].astype(str),
        "season": mm["season"].astype(str), "pid": mm["pid"].astype(str),
        "player": mm["entity"].astype(str), "team": mm["base_team"].astype(str),
        "opp": mm["base_opp"].astype(str), "market": mm["market"].astype(str),
        "line": pd.to_numeric(mm["line"], errors="coerce"),
        "p_mkt": pd.to_numeric(mm["fair"], errors="coerce"),
        "y": pd.to_numeric(mm["hit"], errors="coerce"),
    })
    h = h[h["gid"].notna() & h["pid"].notna()].copy()
    h = h[h["season"].isin(ALL_HIST)].copy()
    h = h[~h["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    h = h.dropna(subset=["line", "p_mkt", "y"]).copy()
    pr = nf[["gid", "pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min", "posg"]]
    h = h.merge(pr, on=["gid", "pid"], how="left")
    n0 = len(h)
    h = h.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).reset_index(drop=True)
    h["prior_p"] = [float(r[PRIOR_COL[str(r["market"])]]) for _, r in h.iterrows()]
    h["ticker"] = ""
    h["series"] = ""
    h["ask"] = np.nan
    h["bid"] = np.nan
    h["quote_team"] = h["team"]
    audit["legs_raw"] = int(n0)
    audit["legs_featured"] = int(len(h))
    audit["legs_dropped_no_prior"] = int(n0 - len(h))
    audit["by_season"] = {str(k): int(v) for k, v in h.groupby("season").size().items()}
    audit["dates"] = int(h["date"].nunique())
    audit["games"] = int(h["gid"].nunique())
    log(f"NBA hist consensus_main YES legs: featured={len(h):,}, games={h['gid'].nunique():,}, "
        f"dates={h['date'].nunique()}")
    return h, audit


def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "other": 0}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                counts[rr] += 1
                res[str(r["ticker"])] = 1 if rr == "yes" else 0
            else:
                counts["other"] += 1
    return res, counts


def load_nba_f3_legs(nf, pg_raw):
    res, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res.keys()), "y": list(res.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    snaps = sorted(glob.glob(QUOTE_GLOB))
    total_rows = int(con.sql(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchall()[0][0])
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") & (valid_sides["date"] <= "2026-12-31") &
                            ~valid_sides["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND q.side = 'yes' AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    con.close()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["mid"] = 0.5 * (pd.to_numeric(entry["bid"], errors="coerce") + pd.to_numeric(entry["ask"], errors="coerce"))
    entry["d50"] = (entry["mid"] - 0.5).abs()
    entry = entry.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    entry["rk"] = entry.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    main = entry[entry["rk"] == 1].copy()
    pg = pg_raw.copy()
    pg["nn"] = pg["name"].fillna("").map(F550.norm_name)
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    by_gid, by_date = {}, {}
    for r in pg.itertuples(index=False):
        by_gid.setdefault((str(r.gid), str(r.nn)), r)
        by_date.setdefault((str(r.date_et), str(r.nn)), r)
    main["nn"] = main["player"].fillna("").map(F550.norm_name)
    rows = []
    n_unmatched, n_dnp = 0, 0
    for r in main.itertuples(index=False):
        br = by_gid.get((str(r.game_id), str(r.nn))) or by_date.get((str(r.date), str(r.nn)))
        if br is None:
            n_unmatched += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series),
            "market": NBA_SERIES.get(str(r.series), ""),
            "line": float(r.line), "player": str(r.player), "quote_team": str(r.team),
            "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp), "posg": str(getattr(br, "posg", "")),
            "p_mkt": float(r.mid), "ask": float(r.ask), "bid": float(r.bid),
            "y": float(r.y),
        })
    legs = pd.DataFrame(rows)
    if len(legs):
        pr = nf[["gid", "pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]]
        legs = legs.merge(pr, on=["gid", "pid"], how="left")
        legs = legs.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).reset_index(drop=True)
        legs["season"] = "2026-27"
        legs["prior_p"] = [float(r[PRIOR_COL[str(r["market"])]]) for _, r in legs.iterrows()]
    cov = {
        "quote_files": int(len(snaps)), "quote_total_rows": int(total_rows),
        "results_counts": res_counts, "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)), "entry_tickers": int(entry["ticker"].nunique()),
        "main_line_tickers": int(len(main)),
        "main_line_unmatched_box": int(n_unmatched),
        "main_line_dnp_excluded": int(n_dnp),
        "f3_legs": int(len(legs)),
        "f3_legs_dates": int(legs["date"].nunique()) if len(legs) else 0,
        "f3_legs_games": int(legs["gid"].nunique()) if len(legs) else 0,
        "f3_legs_date_min": str(legs["date"].min()) if len(legs) else None,
        "f3_legs_date_max": str(legs["date"].max()) if len(legs) else None,
        "f3_by_market": {str(k): int(v) for k, v in legs["market"].value_counts().items()} if len(legs) else {},
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and
                                       valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(legs["date"].nunique() >= 15) if len(legs) else False,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    log(f"NBA F3 real-ask main legs={len(legs):,} over {cov['f3_legs_dates']} ET dates/"
        f"{cov['f3_legs_games']} games; global Dec dates={cov['settled_et_dates_dec']}, "
        f"valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; full_gate={cov['full_f3_coverage_gate']}")
    return legs, cov


def load_hist_alt_tail(nf):
    """Historical 80-94c YES alt-ladder legs derived from real-vig main nv_over."""
    con = duckdb.connect()
    parts = []
    for k in range(1, 7):
        parts.append(
            f"SELECT gid,date_et,season,pid,player,team,opp,stat AS market,"
            f"alt_line_yes_{k} AS line,p_implied_yes_{k} AS p_mkt,hit_yes_{k} AS y "
            f"FROM read_parquet('{BASE_PATH}') "
            f"WHERE alt_line_yes_{k} >= 0.5 AND p_implied_yes_{k} BETWEEN 0.80 AND 0.94 "
            f"AND hit_yes_{k} IS NOT NULL")
    q = " UNION ALL ".join(parts)
    df = con.sql(f"SELECT * FROM ({q}) WHERE season IN ('2023-24','2024-25','2025-26')").fetchdf()
    con.close()
    df["date_et"] = df["date_et"].astype(str)
    df = df[~df["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    n0 = len(df)
    pr = nf[["gid", "pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]]
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df = df.merge(pr, on=["gid", "pid"], how="inner")
    df = df.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).copy()
    df["date"] = df["date_et"]
    df["team"] = df["team"].astype(str)
    df["opp"] = df["opp"].astype(str)
    df["prior_p"] = [float(r[PRIOR_COL[str(r["market"])]]) for _, r in df.iterrows()]
    df["p_mkt"] = pd.to_numeric(df["p_mkt"], errors="coerce")
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df["d87"] = (df["p_mkt"] - 0.87).abs()
    sel = df.sort_values(["gid", "pid", "d87"]).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    sel["ticker"] = ""
    sel["series"] = ""
    sel["ask"] = np.nan
    sel["bid"] = np.nan
    sel["quote_team"] = sel["team"]
    audit = {
        "alt_rows_8094": int(n0), "matched_prior_rows": int(len(df)),
        "selected_legs": int(len(sel)), "games": int(sel["gid"].nunique()) if len(sel) else 0,
        "dates": int(sel["date"].nunique()) if len(sel) else 0,
        "legs_per_game": float(len(sel) / max(sel["gid"].nunique(), 1)) if len(sel) else 0,
        "note": "derived alt-ladder probabilities from real-vig main nv_over; "
                "tail calibration diagnostic only, never used for ROI claims",
    }
    log(f"Hist alt 80-94c tail legs: selected={len(sel):,} over {audit['games']} games/"
        f"{audit['dates']} dates (from {n0:,} raw alt rows)")
    return sel, audit


def load_f3_tail(nf, pg_raw):
    """F3 Dec-2026 real Kalshi 80-94c YES alt legs, nearest T-60m, ET slate, DNP excl."""
    res, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res.keys()), "y": list(res.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    ent = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND q.side = 'yes' AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
              AND ((q.bid + q.ask) / 2.0) >= 0.80 AND ((q.bid + q.ask) / 2.0) <= 0.94
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    con.close()
    ent["date"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[(ent["date"] >= "2026-12-01") & (ent["date"] <= "2026-12-31") &
              ~ent["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    ent["mid"] = 0.5 * (pd.to_numeric(ent["bid"], errors="coerce") + pd.to_numeric(ent["ask"], errors="coerce"))
    pg = pg_raw.copy()
    pg["nn"] = pg["name"].fillna("").map(F550.norm_name)
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    by_gid, by_date = {}, {}
    for r in pg.itertuples(index=False):
        by_gid.setdefault((str(r.gid), str(r.nn)), r)
        by_date.setdefault((str(r.date_et), str(r.nn)), r)
    ent["nn"] = ent["player"].fillna("").map(F550.norm_name)
    rows = []
    n_unmatched, n_dnp = 0, 0
    for r in ent.itertuples(index=False):
        br = by_gid.get((str(r.game_id), str(r.nn))) or by_date.get((str(r.date), str(r.nn)))
        if br is None:
            n_unmatched += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series),
            "market": NBA_SERIES.get(str(r.series), ""),
            "line": float(r.line), "player": str(r.player), "quote_team": str(r.team),
            "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp), "posg": str(getattr(br, "posg", "")),
            "p_mkt": float(r.mid), "ask": float(r.ask), "bid": float(r.bid),
            "y": float(r.y),
        })
    sel = pd.DataFrame(rows)
    if len(sel):
        pr = nf[["gid", "pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]]
        sel = sel.merge(pr, on=["gid", "pid"], how="inner")
        sel = sel.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).copy()
        sel["season"] = "2026-27"
        sel["prior_p"] = [float(r[PRIOR_COL[str(r["market"])]]) for _, r in sel.iterrows()]
        sel["d87"] = (sel["p_mkt"] - 0.87).abs()
        sel = sel.sort_values(["gid", "pid", "d87"]).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    audit = {
        "raw_80_94_legs": int(len(ent)), "selected_legs": int(len(sel)),
        "games": int(sel["gid"].nunique()) if len(sel) else 0,
        "dates": int(sel["date"].nunique()) if len(sel) else 0,
        "unmatched_box": int(n_unmatched), "dnp_excluded": int(n_dnp),
        "legs_per_game": float(len(sel) / max(sel["gid"].nunique(), 1)) if len(sel) else 0,
    }
    log(f"F3 real-ask 80-94c tail legs: raw={len(ent):,}, selected={len(sel):,} over "
        f"{audit['games']} games/{audit['dates']} dates")
    return sel, audit


# ---------------------------------------------------------------------------
# PBP 50k-draw game-script simulator (ported from FBQ-610 infrastructure)
# ---------------------------------------------------------------------------
def sim_game_counts(roster, lg, D, seed, pull_coef):
    rng = np.random.default_rng(int(seed) % (2**32 - 1))
    teams = list(dict.fromkeys(roster["team"].astype(str).tolist()))
    if len(teams) < 2:
        return None, None
    r_idx = roster.drop_duplicates("pid").set_index("pid")
    tp = {}
    for t in teams:
        row = roster[roster["team"].astype(str) == t].iloc[0]
        tp[t] = {k: float(row[k]) for k in
                 ["own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast", "own_tpm"]}
    tA, tB = teams[0], teams[1]
    pace_g = np.exp(rng.normal(0.0, 0.055, D))
    q_common = rng.normal(0.0, 3.0, (D, 4))
    scores = {}
    for t in teams:
        other = [u for u in teams if u != t][0]
        mu = float(np.clip(0.65 * tp[t]["own_pts"] + 0.35 * tp[other]["own_opp_pts"], 72.0, 135.0))
        eta = np.exp(rng.normal(0.0, 0.03, D))
        indiv = rng.normal(0.0, 5.5, (D, 4))
        q = np.round(np.clip(0.25 * mu * pace_g[:, None] * eta[:, None] + q_common + indiv, 5.0, None))
        scores[t] = q
    diff_q = scores[tA] - scores[tB]
    margin_path = np.cumsum(diff_q, axis=1)
    m4 = margin_path[:, 3]
    tie_idx = np.where(m4 == 0)[0]
    if len(tie_idx):
        ot_diff = np.zeros(len(tie_idx))
        for _ in range(4):
            active = ot_diff == 0
            if not active.any():
                break
            a = np.round(np.clip(rng.normal(11.0, 4.5, int(active.sum())), 0.0, None))
            b = np.round(np.clip(rng.normal(11.0, 4.5, int(active.sum())), 0.0, None))
            ot_diff[active] = a - b
        scores[tA][tie_idx, 3] += np.maximum(ot_diff, 0.0)
        scores[tB][tie_idx, 3] += np.maximum(-ot_diff, 0.0)
        margin_path[tie_idx, 3] += ot_diff
    ptsA = scores[tA].sum(axis=1)
    ptsB = scores[tB].sum(axis=1)
    Tteam = {}
    for t, pts in [(tA, ptsA), (tB, ptsB)]:
        other = [u for u in teams if u != t][0]
        mu = max(0.65 * tp[t]["own_pts"] + 0.35 * tp[other]["own_opp_pts"], 1.0)
        sc = np.clip(pace_g * np.sqrt(np.clip(pts / mu, 0.5, 2.0)), 0.75, 1.35)
        Tteam[t] = {
            "pts": pts.astype(float),
            "reb": rng.poisson(np.clip(tp[t]["own_reb"] * sc, 5.0, 95.0)).astype(float),
            "ast": rng.poisson(np.clip(tp[t]["own_ast"] * sc, 1.0, 60.0)).astype(float),
            "tpm": rng.poisson(np.clip(tp[t]["own_tpm"] * sc, 0.2, 45.0)).astype(float),
        }
    lg2 = lg.drop_duplicates(["pid", "market"]).copy()
    pids = lg2["pid"].astype(str).unique()
    avail = {}
    for pid in pids:
        if pid not in r_idx.index:
            continue
        row = r_idx.loc[pid]
        t = str(row["team"])
        sign = 1.0 if t == tA else -1.0
        pmin = float(row["p_min"]) if np.isfinite(row["p_min"]) else 28.0
        ppf36 = float(row["p_pf36"]) if np.isfinite(row.get("p_pf36", np.nan)) else 3.5
        lamf = float(np.clip(ppf36 / 36.0 * (pmin * 0.8 / 4.0), 0.02, 2.2))
        fq = rng.poisson(lamf, size=(D, 3))
        f1 = fq[:, 0]
        f12 = fq[:, 0] + fq[:, 1]
        f123 = f12 + fq[:, 2]
        foul_loss = np.clip(0.12 * (f1 >= 2) + 0.15 * (f12 >= 3) +
                            0.18 * (f123 >= 4) + 0.10 * (f123 >= 5), 0.0, 0.5)
        m3 = sign * margin_path[:, 2]
        m4s = sign * margin_path[:, 3]
        sev = np.clip(0.55 * np.maximum(0.0, (m3 - 10.0) / 12.0) +
                      0.45 * np.maximum(0.0, (m4s - 14.0) / 14.0), 0.0, 1.6)
        ps = float(row.get("p_starter", 0.5))
        starter = bool(np.isfinite(ps) and ps >= 0.6)
        star = pmin >= 32.0
        pc = float(pull_coef.get(t, 1.0))
        pull_loss = np.clip(pc * sev * (0.55 if star else 0.38 if starter else 0.22), 0.0, 0.75)
        av = np.clip(1.0 - foul_loss - pull_loss, 0.15, 1.0)
        z = rng.normal(0.0, 1.0, D)
        usage_lat = np.exp(0.22 * z - 0.5 * 0.22 * 0.22)
        avail[pid] = (t, av, usage_lat)
    sim = {}
    for t in teams:
        for m in P_MARKETS:
            sub = lg2[(lg2["team"].astype(str) == t) & (lg2["market"].astype(str) == m)]
            if len(sub) == 0:
                continue
            sub = sub[sub["pid"].astype(str).isin(avail)]
            if len(sub) == 0:
                continue
            tp_m = max(tp[t][{"pts": "own_pts", "reb": "own_reb",
                              "ast": "own_ast", "tpm": "own_tpm"}[m]], 1e-6)
            wsum = np.zeros(D)
            meta = []
            base_s = []
            for r in sub.itertuples(index=False):
                pid = str(r.pid)
                _, av, ul = avail[pid]
                row = r_idx.loc[pid]
                base = float(row[PRIOR_COL[m]])
                if not np.isfinite(base):
                    base = 0.0
                base = float(np.clip(base, 0.05, None))
                bs = float(np.clip(base / tp_m, 1e-4, 0.6))
                w = bs * av * ul
                meta.append((pid, w))
                wsum += w
                base_s.append(bs)
            residual = max(0.06, 1.0 - float(np.sum(base_s)))
            denom = wsum + residual
            Tarr = Tteam[t][m]
            k = NB_K[m]
            for pid, w in meta:
                lam = np.clip(Tarr * (w / denom), 1e-6, 250.0)
                pnb = k / (k + lam)
                sim[(pid, m)] = rng.negative_binomial(k, pnb)
    info = {
        "margin_q3_sd": float(np.std(margin_path[:, 2])),
        "abs_margin_q3_mean": float(np.mean(np.abs(margin_path[:, 2]))),
        "abs_margin_final_mean": float(np.mean(np.abs(margin_path[:, 3]))),
        "tie_rate": float(len(tie_idx) / D),
        "pts_total_mean": float(np.mean(ptsA + ptsB)),
    }
    return sim, info


# ---------------------------------------------------------------------------
# Game descriptors + DuckDB empirical analog-game script panel
# ---------------------------------------------------------------------------
def build_game_desc(nf, team_df):
    rows = nf.groupby(["gid", "team"], as_index=False).first()[
        ["gid", "date_et", "season", "team", "opp", "own_pace", "own_pts", "own_opp_pts"]].copy()
    tdf = team_df[["gid", "team", "team_pace10", "team_fta_rate10", "def_fta_rate10",
                   "def_blk_rate10"]].copy()
    tdf["gid"] = tdf["gid"].astype(str)
    rows["gid"] = rows["gid"].astype(str)
    rows["team"] = rows["team"].astype(str)
    tdf["team"] = tdf["team"].astype(str)
    rows = rows.merge(tdf, on=["gid", "team"], how="left")
    recs = []
    for gid, g in rows.groupby("gid", sort=False):
        if len(g) != 2:
            continue
        g = g.sort_values("team").reset_index(drop=True)
        a, b = g.iloc[0], g.iloc[1]
        exp_a = 0.65 * float(a["own_pts"]) + 0.35 * float(b["own_opp_pts"])
        exp_b = 0.65 * float(b["own_pts"]) + 0.35 * float(a["own_opp_pts"])
        pace = 0.5 * (float(a["own_pace"]) + float(b["own_pace"]))
        phys_vals = []
        for r in (a, b):
            vals = [r.get("team_fta_rate10"), r.get("def_fta_rate10"), r.get("def_blk_rate10")]
            vals = [float(v) for v in vals if np.isfinite(pd.to_numeric(v, errors="coerce"))]
            if vals:
                phys_vals.append(float(np.mean(vals)))
        recs.append({
            "gid": str(gid), "date_et": str(a["date_et"]), "season": str(a["season"]),
            "teamA": str(a["team"]), "teamB": str(b["team"]),
            "spread_abs": float(abs(exp_a - exp_b)),
            "total_proxy": float(exp_a + exp_b),
            "pace": float(pace),
            "phys": float(np.mean(phys_vals)) if phys_vals else np.nan,
        })
    desc = pd.DataFrame(recs).set_index("gid")
    # global medians fill
    for c in DESC_COLS:
        med = float(pd.to_numeric(desc[c], errors="coerce").median())
        desc[c] = pd.to_numeric(desc[c], errors="coerce").fillna(med)
    log(f"Game descriptors built: games={len(desc):,}, seasons={desc['season'].value_counts().to_dict()}")
    return desc


def build_analog_roster(pg_all, desc):
    """DuckDB SQL: rank real historical game-script players by causal prior usage."""
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["team"] = pg["team"].astype(str)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    for c in ["pts", "reb", "ast", "tpm"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg["min"] = pd.to_numeric(pg["min"], errors="coerce").fillna(0.0)
    pg["played"] = pd.to_numeric(pg["played"], errors="coerce").fillna(0.0)
    gp = pg.groupby("pid", sort=False)
    prior = pd.DataFrame({"gid": pg["gid"], "pid": pg["pid"]})
    for c in ["pts", "reb", "ast", "tpm"]:
        prior[f"pr_{c}"] = pg[c].groupby(pg["pid"], sort=False).transform(
            lambda x: x.shift(1).rolling(10, min_periods=1).mean()).to_numpy()
    prior["pr_n"] = pg["pts"].groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).expanding().count()).to_numpy()
    prior = prior.groupby(["gid", "pid"], as_index=False).first()
    pg = pg.merge(prior, on=["gid", "pid"], how="left")
    pg["prior_score"] = (pg["pr_pts"].fillna(pg["pts"]) +
                         0.5 * pg["pr_reb"].fillna(pg["reb"]) +
                         0.5 * pg["pr_ast"].fillna(pg["ast"]) +
                         pg["pr_tpm"].fillna(pg["tpm"]))
    # team side ordering by sorted team abbreviation per game
    gteams = pg.groupby("gid")["team"].unique().apply(lambda x: sorted(x))
    t0map = {g: (ts[0] if len(ts) else "") for g, ts in gteams.items()}
    pg["side"] = np.where(pg["team"].astype(str) == pg["gid"].map(t0map).astype(str), 0, 1)
    pg = pg[(pg["played"] == 1) & (pg["min"] > 0)].copy()
    pg = pg[["gid", "date_et", "season", "team", "pid", "side", "pts", "reb", "ast", "tpm",
             "prior_score"]].copy()
    con = duckdb.connect()
    con.register("pg", pg)
    ranked = con.sql("""
        SELECT gid, team, pid, side, pts, reb, ast, tpm,
               ROW_NUMBER() OVER (PARTITION BY gid, side ORDER BY prior_score DESC, pid) - 1 AS rk
        FROM pg
    """).fetchdf()
    con.close()
    gids = sorted(ranked["gid"].unique().tolist())
    gidx = {g: i for i, g in enumerate(gids)}
    maxr = int(ranked["rk"].max()) + 1 if len(ranked) else 1
    arr = np.zeros((len(gids), 2, maxr, 4), dtype=np.float32)
    rlen = np.zeros((len(gids), 2), dtype=np.int32)
    for r in ranked.itertuples(index=False):
        gi = gidx.get(str(r.gid))
        if gi is None:
            continue
        s = int(r.side)
        rk = int(r.rk)
        arr[gi, s, rk, :] = [float(r.pts), float(r.reb), float(r.ast), float(r.tpm)]
        rlen[gi, s] = max(rlen[gi, s], rk + 1)
    log(f"Analog script panel: games={len(gids):,}, max_roster={maxr}, rows={len(ranked):,}")
    return {"gids": gids, "gidx": gidx, "arr": arr, "rlen": rlen, "maxr": maxr}


def duckdb_knn(target_gids, pool_gids, desc, K=K_ANALOG, weights=None,
               exclude_same_date=False):
    """DuckDB CROSS JOIN top-K nearest game analog match on descriptors."""
    weights = weights or [1.0, 1.0, 1.0, 0.6]
    t = desc.loc[[g for g in target_gids if g in desc.index], DESC_COLS].copy()
    p = desc.loc[[g for g in pool_gids if g in desc.index], DESC_COLS].copy()
    if len(t) == 0 or len(p) == 0:
        return {}
    mu = p.mean(axis=0)
    sd = p.std(axis=0).replace(0, 1.0).fillna(1.0)
    for c in DESC_COLS:
        t["z_" + c] = (t[c] - mu[c]) / sd[c]
        p["z_" + c] = (p[c] - mu[c]) / sd[c]
    t["gid"] = t.index.astype(str)
    p["gid"] = p.index.astype(str)
    t["date_et"] = desc.loc[t.index, "date_et"].astype(str).values
    p["date_et"] = desc.loc[p.index, "date_et"].astype(str).values
    con = duckdb.connect()
    con.register("td", t[["gid", "date_et"] + ["z_" + c for c in DESC_COLS]].reset_index(drop=True))
    con.register("pd", p[["gid", "date_et"] + ["z_" + c for c in DESC_COLS]].reset_index(drop=True))
    w0, w1, w2, w3 = weights
    date_cond = "AND NOT (p.date_et = t.date_et)" if exclude_same_date else ""
    q = f"""
        SELECT tgid, agid, dist, rn FROM (
            SELECT t.gid AS tgid, p.gid AS agid,
                   sqrt({w0}*(t.z_spread_abs-p.z_spread_abs)^2 +
                        {w1}*(t.z_total_proxy-p.z_total_proxy)^2 +
                        {w2}*(t.z_pace-p.z_pace)^2 +
                        {w3}*(t.z_phys-p.z_phys)^2) AS dist,
                   ROW_NUMBER() OVER (PARTITION BY t.gid ORDER BY dist ASC, p.gid) AS rn
            FROM td t JOIN pd p ON p.gid <> t.gid
            {date_cond}
        ) WHERE rn <= {int(K)}
    """
    res = con.sql(q).fetchdf()
    con.close()
    out = {}
    for tgid, g in res.groupby("tgid", sort=False):
        g = g.sort_values("rn")
        out[str(tgid)] = (g["agid"].astype(str).to_numpy(), g["dist"].astype(float).to_numpy())
    return out


# ---------------------------------------------------------------------------
# Deterministic combo builder (2/3/4/6-leg same-game & cross-game)
# ---------------------------------------------------------------------------
def build_dataset_tables(legs_main, legs_tail, is_f3):
    """Return master leg table, SG/XG combo specs, tail-row specs."""
    main = legs_main.copy().reset_index(drop=True)
    main["main_flag"] = 1
    main["tail_flag"] = 0
    tail = legs_tail.copy().reset_index(drop=True)
    tail["main_flag"] = 0
    tail["tail_flag"] = 1
    for col in ["ticker", "series", "ask", "bid", "quote_team", "posg"]:
        if col not in main.columns:
            main[col] = np.nan if col in ("ask", "bid") else ""
        if col not in tail.columns:
            tail[col] = np.nan if col in ("ask", "bid") else ""
    # master legs keyed by global leg_id
    cols = ["gid", "date", "season", "pid", "player", "team", "opp", "market", "line",
            "p_mkt", "y", "prior_p", "ask", "bid", "ticker", "series", "quote_team",
            "posg", "main_flag", "tail_flag"]
    all_legs = pd.concat([main[cols], tail[cols]], ignore_index=True)
    all_legs["leg_id"] = np.arange(len(all_legs), dtype=int)
    all_legs["key"] = all_legs["pid"].astype(str) + "|" + all_legs["market"].astype(str)
    # main legs for combo selection
    m = all_legs[all_legs["main_flag"] == 1].reset_index(drop=True)
    combo_rows = []
    dup_tuples = set()
    _y_arr = pd.to_numeric(all_legs["y"], errors="coerce").fillna(0).to_numpy(float)
    _p_arr = pd.to_numeric(all_legs["p_mkt"], errors="coerce").fillna(0.5).to_numpy(float)
    _ask_arr = pd.to_numeric(all_legs.get("ask", pd.Series(np.nan, index=all_legs.index)),
                             errors="coerce").to_numpy(float)

    def add_combo(kind, k, gid_cluster, date, season, leg_ids, variant):
        key_t = (kind, k, gid_cluster if kind == "SG" else date, tuple(sorted(int(x) for x in leg_ids)))
        if key_t in dup_tuples:
            return
        dup_tuples.add(key_t)
        ids = np.asarray(leg_ids, dtype=int)
        y = int((_y_arr[ids] > 0.5).all())
        p_prod = float(np.prod(np.clip(_p_arr[ids], 1e-6, 1 - 1e-6)))
        rec = {
            "combo_id": len(combo_rows), "kind": kind, "k": k,
            "cell": f"{kind}{k}", "variant": variant,
            "gid": str(gid_cluster), "date": str(date), "season": str(season),
            "leg_ids": [int(x) for x in leg_ids], "n_legs": int(k),
            "y": float(y), "p_anchor_prod": p_prod, "p_B1": p_prod, "p_indep": p_prod,
        }
        if is_f3:
            asks = _ask_arr[ids]
            rec["asks"] = [float(x) for x in asks]
            rec["ask_prod"] = float(np.prod(np.clip(asks, 1e-6, 1.0)))
        combo_rows.append(rec)

    # same-game combos per gid
    for gid, g in m.groupby("gid", sort=False):
        g = g.drop_duplicates(["pid", "market"]).reset_index(drop=True)
        if len(g) < 2:
            continue
        leg_ids_g = g["leg_id"].to_numpy()
        p_m = g["p_mkt"].astype(float).to_numpy()
        pri = g["prior_p"].astype(float).to_numpy()
        season = str(g["season"].iloc[0]); date = str(g["date"].iloc[0])
        for k in [2, 3, 4, 6]:
            if len(g) < k:
                continue
            for vname, arr in [("MKT", p_m), ("PRI", pri)]:
                order = np.argsort(-arr, kind="stable")[:k]
                add_combo("SG", k, gid, date, season,
                          [int(leg_ids_g[i]) for i in order], vname)

    # cross-game combos per ET date (one leg per distinct game)
    for date, g in m.groupby("date", sort=False):
        games = []
        for gid, gg in g.groupby("gid", sort=False):
            gg = gg.drop_duplicates(["pid", "market"])
            if len(gg) == 0:
                continue
            best_m = gg.loc[gg["p_mkt"].astype(float).idxmax()]
            best_p = gg.loc[gg["prior_p"].astype(float).idxmax()]
            games.append((str(gid), int(best_m["leg_id"]), int(best_p["leg_id"]),
                          float(best_m["p_mkt"]), float(best_p["prior_p"]), str(gg["season"].iloc[0])))
        if len(games) < 2:
            continue
        for k in [2, 3, 4, 6]:
            if len(games) < k:
                continue
            for vname, idx_pick in [("MKT", 1), ("PRI", 2)]:
                gs = sorted(games, key=lambda x: -x[3 if vname == "MKT" else 4])
                max_off = min(3, max(0, len(gs) - k + 1))
                for off in range(max_off):
                    pick = gs[off:off + k]
                    if len(pick) < k:
                        continue
                    season = pick[0][5]
                    add_combo("XG", k, "|".join(sorted(x[0] for x in pick)),
                              date, season, [x[idx_pick] for x in pick], vname)

    combos = pd.DataFrame(combo_rows)
    if len(combos):
        combos["type"] = combos["kind"]
        combos["cluster_gid"] = np.where(combos["kind"] == "SG", combos["gid"],
                                         combos["gid"].astype(str).str.split("|").str[0])
    else:
        combos = pd.DataFrame(columns=["combo_id", "kind", "k", "cell", "variant", "gid",
                                       "date", "season", "leg_ids", "n_legs", "y",
                                       "p_anchor_prod", "p_B1", "p_indep", "type", "cluster_gid"])

    # local leg order per gid for simulation (main + tail)
    legs_by_gid = {}
    local_map = {}
    for gid, g in all_legs.groupby("gid", sort=False):
        g = g.reset_index(drop=True)
        legs_by_gid[str(gid)] = g
        local_map[str(gid)] = {int(lid): i for i, lid in enumerate(g["leg_id"].to_numpy())}

    # map SG combo -> local indices per gid
    sg_combos_by_gid = {}
    if len(combos):
        for ci, row in combos[combos["kind"] == "SG"].iterrows():
            gid = str(row["gid"])
            loc = [local_map[gid][int(lid)] for lid in row["leg_ids"]]
            sg_combos_by_gid.setdefault(gid, []).append((int(ci), loc))

    # tail rows: one per gid with >=2 tail legs
    tail_rows = []
    tails_by_gid = {}
    for gid, g in all_legs[all_legs["tail_flag"] == 1].groupby("gid", sort=False):
        g = g.reset_index(drop=True)
        if len(g) < 2:
            continue
        ps = g["p_mkt"].astype(float).to_numpy()
        y_miss = int((g["y"].astype(float).to_numpy() < 0.5).sum())
        loc = [local_map[str(gid)][int(lid)] for lid in g["leg_id"].to_numpy()]
        p_base = oe_miss2(ps)
        rec = {
            "tail_id": len(tail_rows), "cell": "TAIL_COBUST", "gid": str(gid),
            "cluster_gid": str(gid), "date": str(g["date"].iloc[0]),
            "season": str(g["season"].iloc[0]), "n_legs": int(len(g)),
            "y": float(y_miss >= 2), "p_B1": p_base, "p_indep": p_base,
            "leg_ids": [int(x) for x in g["leg_id"].to_numpy()],
        }
        tail_rows.append(rec)
        tails_by_gid[str(gid)] = (len(tail_rows) - 1, loc)
    tails = pd.DataFrame(tail_rows)
    if not len(tails):
        tails = pd.DataFrame(columns=["tail_id", "cell", "gid", "cluster_gid", "date",
                                      "season", "n_legs", "y", "p_B1", "p_indep", "leg_ids"])
    log(f"Dataset {'F3' if is_f3 else 'HIST'}: legs={len(all_legs):,} (main={len(main):,}, "
        f"tail={len(tail):,}), combos={len(combos):,}, tail_rows={len(tails):,}")
    if len(combos):
        log(f"  combo cells: {combos['cell'].value_counts().to_dict()}")
    return {
        "all_legs": all_legs, "combos": combos, "tails": tails,
        "legs_by_gid": legs_by_gid, "sg_combos_by_gid": sg_combos_by_gid,
        "tails_by_gid": tails_by_gid, "local_map": local_map,
    }


# ---------------------------------------------------------------------------
# Survival-Clayton / Student-t lower-tail copulas
# ---------------------------------------------------------------------------
GL_X, GL_W = np.polynomial.legendre.leggauss(8)
CH_Q = (np.arange(6) + 0.5) / 6.0


def phi2_vec(a, b, rho):
    a = np.asarray(a, float); b = np.asarray(b, float)
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    s = 0.5 * rho * (GL_X + 1.0)
    w = 0.5 * rho * GL_W
    aa = a[:, None]; bb = b[:, None]
    dens = np.exp(-(aa * aa - 2.0 * s[None, :] * aa * bb + bb * bb) /
                  (2.0 * (1.0 - s[None, :] ** 2)))
    dens = dens / (2.0 * np.pi * np.sqrt(1.0 - s[None, :] ** 2))
    return ndtr(a) * ndtr(b) + dens @ w


def t_copula_cdf_pairs(q1, q2, rho, nu, x=None, y=None):
    if x is None:
        x = student_t.ppf(np.clip(q1, 1e-7, 1 - 1e-7), nu)
    if y is None:
        y = student_t.ppf(np.clip(q2, 1e-7, 1 - 1e-7), nu)
    sks = np.sqrt(chi2_dist.ppf(CH_Q, nu) / nu)
    c = np.zeros_like(x, dtype=float)
    for sk in sks:
        c += phi2_vec(x * sk, y * sk, rho)
    c = c / len(sks)
    return np.clip(c, 0.0, np.minimum(q1, q2))


def pair_loglik_from_c(C, p1, p2, y1, y2):
    q1 = 1.0 - p1
    q2 = 1.0 - p2
    p11 = np.clip(1.0 - q1 - q2 + C, 1e-7, 1.0)
    lo = np.maximum(p1 + p2 - 1.0, 0.0) + 1e-7
    hi = np.minimum(p1, p2) - 1e-7
    p11 = np.clip(p11, lo, hi)
    p10 = np.clip(p1 - p11, 1e-7, 1.0)
    p01 = np.clip(p2 - p11, 1e-7, 1.0)
    p00 = np.clip(1.0 - p1 - p2 + p11, 1e-7, 1.0)
    ll = (y1 * y2 * np.log(p11) + y1 * (1.0 - y2) * np.log(p10) +
          (1.0 - y1) * y2 * np.log(p01) + (1.0 - y1) * (1.0 - y2) * np.log(p00))
    return float(np.sum(ll))


def fit_clayton_pairs(p1, p2, y1, y2):
    if len(p1) < 50:
        return 1e-4
    q1 = np.clip(1.0 - p1, 1e-5, 1 - 1e-5)
    q2 = np.clip(1.0 - p2, 1e-5, 1 - 1e-5)

    def nll(theta):
        C = np.power(np.maximum(q1 ** (-theta) + q2 ** (-theta) - 1.0, 1e-12), -1.0 / theta)
        return -pair_loglik_from_c(C, p1, p2, y1, y2)

    try:
        r = minimize_scalar(nll, bounds=(1e-4, 15.0), method="bounded", options={"xatol": 1e-3})
        return float(r.x)
    except Exception:
        return 1e-4


def fit_t_pairs(p1, p2, y1, y2):
    if len(p1) < 50:
        return (0.0, 8.0)
    q1 = np.clip(1.0 - p1, 1e-5, 1 - 1e-5)
    q2 = np.clip(1.0 - p2, 1e-5, 1 - 1e-5)
    best_ll = -1e99
    best = (0.0, 8.0)
    for nu in (3.0, 5.0, 8.0, 15.0):
        x = student_t.ppf(q1, nu)
        y = student_t.ppf(q2, nu)
        for rho in np.linspace(-0.32, 0.88, 16):
            C = t_copula_cdf_pairs(q1, q2, float(rho), nu, x=x, y=y)
            ll = pair_loglik_from_c(C, p1, p2, y1, y2)
            if ll > best_ll:
                best_ll = ll
                best = (float(rho), float(nu))
    return best


def make_pair_dataset(legs_main, train_seasons, relation, seed=612777):
    rng = np.random.default_rng(seed)
    lg = legs_main[legs_main["season"].astype(str).isin(train_seasons)].copy()
    p1s, p2s, y1s, y2s = [], [], [], []
    if relation == "same":
        for gid, g in lg.groupby("gid", sort=False):
            g = g.drop_duplicates(["pid", "market"])
            n = len(g)
            if n < 2:
                continue
            p = np.clip(g["p_mkt"].astype(float).to_numpy(), 1e-4, 1 - 1e-4)
            y = g["y"].astype(float).to_numpy()
            maxp = min(20, n * (n - 1) // 2)
            for _ in range(maxp):
                i, j = rng.choice(n, size=2, replace=False)
                p1s.append(p[i]); p2s.append(p[j]); y1s.append(y[i]); y2s.append(y[j])
    else:
        for date, g in lg.groupby("date", sort=False):
            g = g.drop_duplicates(["gid", "pid", "market"])
            if g["gid"].nunique() < 2 or len(g) < 2:
                continue
            p = np.clip(g["p_mkt"].astype(float).to_numpy(), 1e-4, 1 - 1e-4)
            y = g["y"].astype(float).to_numpy()
            gids = g["gid"].astype(str).to_numpy()
            n = len(g)
            tries = 0
            got = 0
            while got < 120 and tries < 600:
                tries += 1
                i, j = rng.choice(n, size=2, replace=False)
                if gids[i] == gids[j]:
                    continue
                p1s.append(p[i]); p2s.append(p[j]); y1s.append(y[i]); y2s.append(y[j])
                got += 1
    p1 = np.asarray(p1s, float); p2 = np.asarray(p2s, float)
    y1 = np.asarray(y1s, float); y2 = np.asarray(y2s, float)
    if len(p1) > 6000:
        idx = rng.choice(len(p1), size=6000, replace=False)
        p1, p2, y1, y2 = p1[idx], p2[idx], y1[idx], y2[idx]
    return p1, p2, y1, y2


def fit_copula_params(legs_main, fold):
    out = {}
    for rel in ("same", "cross"):
        p1, p2, y1, y2 = make_pair_dataset(legs_main, fold["train"], rel,
                                           seed=SEED + (11 if rel == "same" else 29) +
                                                (0 if fold["name"] == "F1" else 100 if fold["name"] == "F2" else 200))
        theta = fit_clayton_pairs(p1, p2, y1, y2)
        rho, nu = fit_t_pairs(p1, p2, y1, y2)
        out[rel] = {"clayton": float(theta), "t": [float(rho), float(nu)],
                    "n_pairs": int(len(p1))}
    log(f"Copula params {fold['name']}: same={out['same']} cross={out['cross']}")
    return out


def copula_u_matrix(nkeys, engine, params, D, rng):
    if engine == "clayton":
        theta = max(float(params["clayton"]), 1e-4)
        if theta < 1e-3:
            return rng.random((D, nkeys))
        V = rng.gamma(1.0 / theta, 1.0, size=D)
        E = rng.exponential(1.0, size=(D, nkeys))
        U = np.power(1.0 + E / V[:, None], -1.0 / theta)
        return np.clip(U, 1e-9, 1.0 - 1e-9)
    rho, nu = params["t"]
    rho = float(np.clip(rho, -0.95, 0.95))
    nu = float(max(nu, 2.5))
    if abs(rho) < 1e-3:
        Z = rng.normal(0.0, 1.0, size=(D, nkeys))
    else:
        Z = (np.sqrt(max(rho, 0.0)) if rho >= 0 else -np.sqrt(-rho)) * rng.normal(0.0, 1.0, size=(D, 1))
        Z = Z + np.sqrt(1.0 - abs(rho)) * rng.normal(0.0, 1.0, size=(D, nkeys))
    S = rng.chisquare(nu, size=D) / nu
    T = Z / np.sqrt(S[:, None])
    U = stdtr(nu, T)
    return np.clip(U, 1e-9, 1.0 - 1e-9)


def copula_cross_prob(p_list, engine, params, D=6000, seed=0):
    p = np.clip(np.asarray(p_list, float), 1e-6, 1.0 - 1e-6)
    if engine == "clayton":
        if float(params["clayton"]) < 1e-2:
            return float(np.prod(p))
        U = copula_u_matrix(len(p), "clayton", params, D, np.random.default_rng(seed))
    else:
        rho = float(params["t"][0])
        if abs(rho) < 1e-2:
            return float(np.prod(p))
        U = copula_u_matrix(len(p), "t", params, D, np.random.default_rng(seed))
    hits = U >= (1.0 - p)[None, :]
    return float(hits.all(axis=1).mean())


# ---------------------------------------------------------------------------
# Engine simulation passes (store predictions in per-column arrays)
# ---------------------------------------------------------------------------
def bits_from_key_u(legs_g, key_u, D):
    p = pd.to_numeric(legs_g["p_mkt"], errors="coerce").to_numpy(float)
    keys = legs_g["key"].astype(str).tolist()
    bits = np.zeros((D, len(legs_g)), dtype=bool)
    for i, k in enumerate(keys):
        u = key_u.get(k)
        if u is None:
            continue
        bits[:, i] = u >= (1.0 - p[i])
    return bits


def eval_bits_game(bits, combos_local, tail_local):
    cp = []
    for ci, loc in combos_local:
        if any(i >= bits.shape[1] for i in loc):
            continue
        cp.append((ci, float(bits[:, loc].all(axis=1).mean())))
    tp = None
    if tail_local is not None:
        tid, loc = tail_local
        if not any(i >= bits.shape[1] for i in loc):
            miss = (~bits[:, loc]).sum(axis=1)
            tp = (tid, float((miss >= 2).mean()))
    return cp, tp


def run_pbp_pass(ds, nf, pull_coef, combo_pred, tail_pred, col="p_pbp"):
    gids = sorted(set(ds["sg_combos_by_gid"].keys()) | set(ds["tails_by_gid"].keys()))
    if MAX_GAMES > 0:
        gids = gids[:MAX_GAMES]
    audit = []
    t_sec = 0.0
    n_done = 0
    for gi, gid in enumerate(gids):
        t0 = time.perf_counter()
        legs_g = ds["legs_by_gid"].get(gid)
        if legs_g is None:
            continue
        roster = nf[nf["gid"].astype(str) == str(gid)]
        if roster["team"].nunique() < 2:
            continue
        rpids = set(roster["pid"].astype(str))
        uniq = legs_g.drop_duplicates(["pid", "market"])[["pid", "team", "market"]].copy()
        uniq["pid"] = uniq["pid"].astype(str)
        uniq = uniq[uniq["pid"].isin(rpids)].reset_index(drop=True)
        if len(uniq) == 0:
            continue
        seed = SEED + 1000 + gi * 19
        sim, info = sim_game_counts(roster, uniq, N_DRAWS, seed, pull_coef)
        if sim is None:
            continue
        if gi < 25 and info is not None:
            audit.append(info)
        rng = np.random.default_rng(seed + 7)
        key_u = {}
        for k in legs_g["key"].astype(str).unique():
            pid, m = k.split("|", 1)
            cnt = sim.get((pid, m))
            if cnt is None:
                cnt = np.zeros(N_DRAWS)
            key_u[k] = rank_uniform_jitter(cnt, rng)
        bits = bits_from_key_u(legs_g, key_u, N_DRAWS)
        cp, tp = eval_bits_game(bits, ds["sg_combos_by_gid"].get(gid, []),
                                ds["tails_by_gid"].get(gid))
        for ci, p in cp:
            combo_pred[col][ci] = p
        if tp is not None:
            tail_pred[col][tp[0]] = tp[1]
        t_sec += time.perf_counter() - t0
        n_done += 1
        if (gi + 1) % 100 == 0:
            log(f"  PBP_MC {col}: {gi+1}/{len(gids)} games, {t_sec:.1f}s, "
                f"{1000*t_sec/max(n_done,1):.0f} ms/game")
    timing = {"games": n_done, "total_sec": float(t_sec),
              "per_game_ms": float(1000.0 * t_sec / max(n_done, 1)),
              "audit_mean": ({k: round(float(np.mean([s[k] for s in audit])), 3) for k in audit[0]})
              if audit else {}}
    log(f"PBP_MC pass {col}: games={n_done:,}, total={t_sec:.1f}s, "
        f"per_game={1000*t_sec/max(n_done,1):.0f}ms, audit={timing['audit_mean']}")
    return timing


def run_analog_pass(ds, nf, desc, analog, target_gids, pool_seasons, exclude_same_date,
                    combo_pred, tail_pred, col, timing_meta=None):
    pool_gids = desc.index[desc["season"].isin(pool_seasons)].tolist()
    target_gids = sorted([str(g) for g in target_gids if str(g) in desc.index and str(g) in analog["gidx"]])
    if MAX_GAMES > 0:
        target_gids = target_gids[:MAX_GAMES]
    t_match0 = time.perf_counter()
    knn = duckdb_knn(target_gids, pool_gids, desc, K=K_ANALOG, exclude_same_date=exclude_same_date)
    t_match = time.perf_counter() - t_match0
    t_sec = 0.0
    n_done = 0
    n_missing_rank = 0
    for gi, gid in enumerate(target_gids):
        if gid not in knn:
            continue
        t0 = time.perf_counter()
        legs_g = ds["legs_by_gid"].get(gid)
        if legs_g is None:
            continue
        roster = nf[nf["gid"].astype(str) == gid]
        if roster["team"].nunique() < 2:
            continue
        teams = sorted(roster["team"].astype(str).unique().tolist())
        rank_map = {}
        for t, gg in roster.groupby("team", sort=False):
            gg = gg.copy()
            gg["_score"] = (pd.to_numeric(gg["p_pts"], errors="coerce").fillna(0) +
                            0.5 * pd.to_numeric(gg["p_reb"], errors="coerce").fillna(0) +
                            0.5 * pd.to_numeric(gg["p_ast"], errors="coerce").fillna(0) +
                            pd.to_numeric(gg["p_tpm"], errors="coerce").fillna(0))
            gg = gg.sort_values(["_score", "pid"], ascending=[False, True]).reset_index(drop=True)
            rank_map[str(t)] = {str(r.pid): int(rk) for rk, r in gg.iterrows()}
        agids, dists = knn[gid]
        K = len(agids)
        if K == 0:
            continue
        agidx = np.array([analog["gidx"][str(g)] for g in agids], dtype=int)
        w = 1.0 / (dists + 0.05)
        w = w / w.sum()
        rng = np.random.default_rng(SEED + 200000 + gi * 23 + (0 if exclude_same_date else 17))
        idx_D = rng.choice(K, size=N_DRAWS, replace=True, p=w)
        key_meta = {}
        for r in legs_g.itertuples(index=False):
            k = str(r.key)
            if k in key_meta:
                continue
            team = str(r.team)
            pid = str(r.pid)
            if team not in teams or pid not in rank_map.get(team, {}):
                n_missing_rank += 1
                continue
            side = 0 if team == teams[0] else 1
            rk = rank_map[team][pid]
            m_idx = MARKET_IDX.get(str(r.market))
            if m_idx is None:
                continue
            key_meta[k] = (side, rk, m_idx)
        key_u = {}
        for k, (side, rk, m_idx) in key_meta.items():
            rlen = analog["rlen"][agidx, side]
            rclip = np.maximum(np.minimum(rk, rlen - 1), 0)
            vals_K = analog["arr"][agidx, side, rclip, m_idx].astype(float)
            key_u[k] = rank_uniform_weighted(vals_K, w, idx_D, rng)
        bits = bits_from_key_u(legs_g, key_u, N_DRAWS)
        cp, tp = eval_bits_game(bits, ds["sg_combos_by_gid"].get(gid, []),
                                ds["tails_by_gid"].get(gid))
        for ci, p in cp:
            combo_pred[col][ci] = p
        if tp is not None:
            tail_pred[col][tp[0]] = tp[1]
        t_sec += time.perf_counter() - t0
        n_done += 1
        if (gi + 1) % 100 == 0:
            log(f"  ANALOG {col}: {gi+1}/{len(target_gids)} games, {t_sec:.1f}s, "
                f"{1000*t_sec/max(n_done,1):.0f} ms/game")
    timing = {"games": n_done, "total_sec": float(t_sec),
              "per_game_ms": float(1000.0 * t_sec / max(n_done, 1)),
              "match_sec": float(t_match), "pool_games": int(len(pool_gids)),
              "missing_rank": int(n_missing_rank)}
    log(f"ANALOG pass {col}: games={n_done:,}, pool={len(pool_gids):,}, match={t_match:.1f}s, "
        f"total={t_sec:.1f}s, per_game={1000*t_sec/max(n_done,1):.0f}ms, missing_rank={n_missing_rank}")
    return timing


def run_copula_pass(ds, nf, target_gids, params, combo_pred, tail_pred, prefix):
    """Simulate a fold's copula (Clayton + Student-t) on target games."""
    target_gids = sorted([str(g) for g in target_gids])
    if MAX_GAMES > 0:
        target_gids = target_gids[:MAX_GAMES]
    t_sec = 0.0
    n_done = 0
    for gi, gid in enumerate(target_gids):
        t0 = time.perf_counter()
        gid = str(gid)
        legs_g = ds["legs_by_gid"].get(gid)
        if legs_g is None:
            continue
        keys = legs_g["key"].astype(str).unique().tolist()
        nkeys = len(keys)
        if nkeys == 0:
            continue
        kpos = {k: i for i, k in enumerate(keys)}
        combos_local = ds["sg_combos_by_gid"].get(gid, [])
        tail_local = ds["tails_by_gid"].get(gid)
        sub_probs = {}
        for sub, eng in (("clayton", "clayton"), ("t", "t")):
            rng = np.random.default_rng(SEED + 400000 + gi * 31 + (1 if sub == "t" else 0) +
                                        (0 if prefix.endswith("train") else 50000))
            U = copula_u_matrix(nkeys, eng, params["same"], N_COPULA_DRAWS, rng)
            # bits per leg from shared key uniforms (vectorized)
            p_leg = pd.to_numeric(legs_g["p_mkt"], errors="coerce").to_numpy(float)
            leg_key_idx = np.array([kpos[k] for k in legs_g["key"].astype(str).tolist()], dtype=int)
            bits = U[:, leg_key_idx] >= (1.0 - p_leg)[None, :]
            cp, tp = eval_bits_game(bits, combos_local, tail_local)
            sub_probs[sub] = (cp, tp)
        # map all SG combo indices for this game and average
        idxs = [ci for ci, _ in combos_local]
        for ci in idxs:
            p_cl = next((p for j, p in sub_probs["clayton"][0] if j == ci), np.nan)
            p_t = next((p for j, p in sub_probs["t"][0] if j == ci), np.nan)
            combo_pred[f"{prefix}_clayton"][ci] = p_cl
            combo_pred[f"{prefix}_t"][ci] = p_t
            combo_pred[prefix][ci] = float(np.nanmean([p_cl, p_t]))
        if tail_local is not None:
            tid = tail_local[0]
            p_cl = sub_probs["clayton"][1][1] if sub_probs["clayton"][1] is not None else np.nan
            p_t = sub_probs["t"][1][1] if sub_probs["t"][1] is not None else np.nan
            tail_pred[f"{prefix}_clayton"][tid] = p_cl
            tail_pred[f"{prefix}_t"][tid] = p_t
            tail_pred[prefix][tid] = float(np.nanmean([p_cl, p_t]))
        t_sec += time.perf_counter() - t0
        n_done += 1
        if (gi + 1) % 100 == 0:
            log(f"  COPULA {prefix}: {gi+1}/{len(target_gids)} games, {t_sec:.1f}s, "
                f"{1000*t_sec/max(n_done,1):.0f} ms/game")
    timing = {"games": n_done, "total_sec": float(t_sec),
              "per_game_ms": float(1000.0 * t_sec / max(n_done, 1))}
    log(f"COPULA pass {prefix}: games={n_done:,}, total={t_sec:.1f}s, "
        f"per_game={1000*t_sec/max(n_done,1):.0f}ms")
    return timing


# ---------------------------------------------------------------------------
# Cross-game copula predictions + ensemble selection
# ---------------------------------------------------------------------------
def add_cross_copula_predictions(ds, fold_name, params, pred_dict, col, season_filter=None):
    df = ds["combos"]
    if len(df) == 0:
        pred_dict[col] = np.full(0, np.nan)
        return
    arr = np.full(len(df), np.nan)
    cross = params["cross"]
    use_cl = float(cross["clayton"]) >= 1e-2
    use_t = abs(float(cross["t"][0])) >= 1e-2
    mask = (df["kind"] == "XG")
    if season_filter is not None:
        mask = mask & (df["season"].astype(str) == str(season_filter))
    rows = df[mask]
    all_legs = ds["all_legs"]
    for ci, r in rows.iterrows():
        if not use_cl and not use_t:
            arr[ci] = float(r["p_anchor_prod"])
            continue
        ps = all_legs.loc[[int(x) for x in r["leg_ids"]], "p_mkt"].astype(float).to_numpy()
        p_cl = copula_cross_prob(ps, "clayton", cross, D=6000, seed=SEED + ci * 3) if use_cl else float(np.prod(ps))
        p_t = copula_cross_prob(ps, "t", cross, D=6000, seed=SEED + ci * 3 + 1) if use_t else float(np.prod(ps))
        arr[ci] = float(0.5 * (p_cl + p_t))
    pred_dict[col] = arr
    log(f"Cross-game copula {col}: n_xg={len(rows):,}, use_clayton={use_cl}, use_t={use_t}")


def select_ensemble(hist_combos, fold, copula_col):
    fn = fold["name"]
    tr = hist_combos[(hist_combos["kind"] == "SG") &
                     (hist_combos["season"].astype(str).isin(fold["train"]))].copy()
    engine_cols = {
        "PBP_MC": pd.to_numeric(tr.get("p_pbp"), errors="coerce"),
        "ANALOG_BOOT": pd.to_numeric(tr.get("p_analog"), errors="coerce"),
        "COPULA": pd.to_numeric(tr.get(copula_col), errors="coerce"),
    }
    y = pd.to_numeric(tr["y"], errors="coerce")
    common = y.notna()
    for name, p in engine_cols.items():
        common = common & p.notna()
    lls = {}
    n_eval = 0
    if common.sum() >= 10:
        yy = y[common].to_numpy(float)
        n_eval = int(common.sum())
        for name, p in engine_cols.items():
            pp = np.clip(p[common].to_numpy(float), 1e-6, 1 - 1e-6)
            lls[name] = float(-np.mean(yy * np.log(pp) + (1 - yy) * np.log(1 - pp)))
    else:
        for name, p in engine_cols.items():
            ok = y.notna() & p.notna()
            if ok.sum() >= 10:
                pp = np.clip(p[ok].to_numpy(float), 1e-6, 1 - 1e-6)
                yy = y[ok].to_numpy(float)
                lls[name] = float(-np.mean(yy * np.log(pp) + (1 - yy) * np.log(1 - pp)))
    order = sorted(lls.items(), key=lambda kv: kv[1])
    top2 = [k for k, _ in order[:2]]
    if len(top2) < 2:
        top2 = ["PBP_MC", "ANALOG_BOOT"]
    log(f"Ensemble selection {fn}: train_n={len(tr):,}, eval_n={n_eval:,}, "
        f"train_logloss={order}, top2={top2}")
    return {"top2": top2, "train_logloss": lls, "train_n": int(len(tr)), "eval_n": n_eval}


def build_evdf(hist_combo, f3_combo, fold, sel, cross_col):
    fn = fold["name"]
    parts = []
    h = hist_combo[hist_combo["season"].astype(str) == fold["test"]].copy()
    if len(h):
        h["p_copula_test"] = h[f"p_copula_{fn}_test"]
        h["p_xcopula_test"] = h.get(cross_col, np.nan)
        parts.append(h)
    if fn == "F3" and len(f3_combo):
        f = f3_combo.copy()
        f["p_copula_test"] = f["p_copula_F3_test"]
        f["p_xcopula_test"] = f.get(cross_col, np.nan)
        parts.append(f)
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True)
    df["p_PBP_MC"] = pd.to_numeric(df["p_pbp"], errors="coerce")
    df["p_ANALOG_BOOT"] = pd.to_numeric(df["p_analog"], errors="coerce")
    cop = np.where(df["kind"] == "XG",
                   pd.to_numeric(df["p_xcopula_test"], errors="coerce"),
                   pd.to_numeric(df["p_copula_test"], errors="coerce"))
    # fallback to product if cross copula not available for a row
    cop = np.where(np.isfinite(cop), cop, df["p_anchor_prod"].to_numpy(float))
    df["p_COPULA"] = cop
    e1 = "p_" + sel["top2"][0]
    e2 = "p_" + sel["top2"][1]
    df["p_ENSEMBLE_TOP2"] = 0.5 * (df[e1].to_numpy(float) + df[e2].to_numpy(float))
    # diagnostic copula submodels (SG only; XG fallback product)
    c_cl = np.where(df["kind"] == "XG", df["p_anchor_prod"],
                    pd.to_numeric(df.get(f"p_copula_{fn}_test_clayton"), errors="coerce"))
    c_t = np.where(df["kind"] == "XG", df["p_anchor_prod"],
                   pd.to_numeric(df.get(f"p_copula_{fn}_test_t"), errors="coerce"))
    df["p_CLAYTON_DIAG"] = c_cl
    df["p_T_COPULA_DIAG"] = c_t
    df["cluster_gid"] = df["cluster_gid"].astype(str)
    df["date"] = df["date"].astype(str)
    return df


def build_tail_evdf(hist_tail, f3_tail, fold, sel):
    fn = fold["name"]
    parts = []
    h = hist_tail[hist_tail["season"].astype(str) == fold["test"]].copy()
    if len(h):
        h["p_copula_test"] = h[f"p_copula_{fn}_test"]
        parts.append(h)
    if fn == "F3" and len(f3_tail):
        f = f3_tail.copy()
        f["p_copula_test"] = f["p_copula_F3_test"]
        parts.append(f)
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True)
    df["p_PBP_MC"] = pd.to_numeric(df["p_pbp"], errors="coerce")
    df["p_ANALOG_BOOT"] = pd.to_numeric(df["p_analog"], errors="coerce")
    df["p_COPULA"] = pd.to_numeric(df["p_copula_test"], errors="coerce")
    e1 = "p_" + sel["top2"][0]
    e2 = "p_" + sel["top2"][1]
    df["p_ENSEMBLE_TOP2"] = 0.5 * (df[e1].to_numpy(float) + df[e2].to_numpy(float))
    df["cluster_gid"] = df["cluster_gid"].astype(str)
    df["date"] = df["date"].astype(str)
    return df


def eval_joint_cells(evdf, fold, formal):
    out = {}
    models = ENGINES + ["CLAYTON_DIAG", "T_COPULA_DIAG"]
    for cell in CELLS:
        if cell == "ALL_SG":
            sc = evdf[evdf["kind"] == "SG"]
        elif cell == "ALL_XG":
            sc = evdf[evdf["kind"] == "XG"]
        else:
            sc = evdf[evdf["cell"] == cell]
        out[cell] = {}
        for model in models:
            col = "p_" + model
            if col not in sc.columns:
                continue
            s = sc.copy()
            s["_pm"] = pd.to_numeric(s[col], errors="coerce")
            s["_y"] = pd.to_numeric(s["y"], errors="coerce")
            s["_pb"] = pd.to_numeric(s["p_B1"], errors="coerce")
            s = s.dropna(subset=["_pm", "_y", "_pb"])
            if len(s) < MIN_CELL_N:
                out[cell][model] = {"n": int(len(s)), "insufficient": True}
                continue
            ev = F550.boot_two_metrics(
                s["_y"].to_numpy(float), s["_pm"].to_numpy(float), s["_pb"].to_numpy(float),
                s["cluster_gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
                seed=SEED + (1000 if fold == "F1" else 3000 if fold == "F2" else 5000) +
                     CELLS.index(cell) * 100 + ENGINES.index(model) * 7 if model in ENGINES else 999,
                B=B_BOOT)
            ev["n_games"] = int(s["cluster_gid"].nunique())
            ev["n_dates"] = int(s["date"].nunique())
            if model in ENGINES:
                add_prob_formal(formal, ev, fold, cell, model, "JOINT", "B1")
                add_prob_formal(formal, ev, fold, cell, model, "JOINT", "INDEP")
            out[cell][model] = ev
    return out


def eval_tail_cells(tdf, fold, formal):
    out = {}
    for model in ENGINES + ["CLAYTON_DIAG", "T_COPULA_DIAG"]:
        col = "p_" + model
        if col not in tdf.columns:
            continue
        s = tdf.copy()
        s["_pm"] = pd.to_numeric(s[col], errors="coerce")
        s["_y"] = pd.to_numeric(s["y"], errors="coerce")
        s["_pb"] = pd.to_numeric(s["p_B1"], errors="coerce")
        s = s.dropna(subset=["_pm", "_y", "_pb"])
        if len(s) < MIN_CELL_N:
            out[model] = {"n": int(len(s)), "insufficient": True}
            continue
        ev = F550.boot_two_metrics(
            s["_y"].to_numpy(float), s["_pm"].to_numpy(float), s["_pb"].to_numpy(float),
            s["cluster_gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
            seed=SEED + (6000 if fold == "F1" else 6500 if fold == "F2" else 7000) +
                 ENGINES.index(model) * 13 if model in ENGINES else 777,
            B=B_BOOT)
        eb = boot_ece_diff(
            s["_y"].to_numpy(float), s["_pm"].to_numpy(float), s["_pb"].to_numpy(float),
            s["cluster_gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
            seed=SEED + 7500 + ENGINES.index(model) * 17 if model in ENGINES else 888,
            B=B_BOOT)
        ev["ece_model"] = ece10(s["_y"].to_numpy(float), s["_pm"].to_numpy(float))
        ev["ece_market"] = ece10(s["_y"].to_numpy(float), s["_pb"].to_numpy(float))
        ev["d_ece"] = eb["delta"]
        for key in ("ci_gid", "ci_date", "p_gid", "p_date", "p_cons"):
            ev.setdefault(key, {})
            if key.startswith("ci"):
                ev[key]["d_ece"] = eb.get(key)
            else:
                ev[key]["d_ece"] = eb.get(key)
        ev["n_games"] = int(s["cluster_gid"].nunique())
        ev["n_dates"] = int(s["date"].nunique())
        if model in ENGINES:
            add_prob_formal(formal, ev, fold, "TAIL_COBUST", model, "TAIL", "B1")
            add_prob_formal(formal, ev, fold, "TAIL_COBUST", model, "TAIL", "INDEP")
        out[model] = ev
    return out


def eval_f3_roi(f3_combo, formal, engine_cols):
    out = {}
    if len(f3_combo) == 0:
        return out
    df = f3_combo.copy()
    df["combo_ask"] = np.clip(
        pd.to_numeric(df["ask_prod"], errors="coerce").to_numpy(float) *
        (RFQ_CUT ** (pd.to_numeric(df["n_legs"], errors="coerce").to_numpy(float) - 1.0)),
        0.01, 0.98)
    df["cost"] = df["combo_ask"] + taker_fee(df["combo_ask"].to_numpy(float))
    df["profit"] = pd.to_numeric(df["y"], errors="coerce").to_numpy(float) - df["cost"].to_numpy(float)
    out["_meta"] = {"n": int(len(df)), "n_dates": int(df["date"].nunique()),
                    "n_games": int(df["gid"].nunique()),
                    "mean_cost": float(df["cost"].mean())}
    for model in ENGINES:
        pcol = engine_cols.get(model)
        if pcol is None or pcol not in df.columns:
            continue
        df["_pm"] = pd.to_numeric(df[pcol], errors="coerce")
        for cell in CELLS:
            if cell == "ALL_SG":
                sub = df[df["kind"] == "SG"].copy()
            elif cell == "ALL_XG":
                sub = df[df["kind"] == "XG"].copy()
            else:
                sub = df[df["cell"] == cell].copy()
            sub = sub.dropna(subset=["_pm", "y", "cost"])
            if len(sub) < MIN_ROI_N:
                out.setdefault(model, {})[cell] = {"n": int(len(sub)), "insufficient": True}
                continue
            st_all = add_roi_formal(formal, "F3", cell, model, "RFQ_ALL", sub,
                                    sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                                    seed=SEED + 8000 + CELLS.index(cell) * 11 + ENGINES.index(model),
                                    family="F3_ROI")
            edge = sub[sub["_pm"] > sub["cost"]].copy()
            if len(edge) >= MIN_ROI_N:
                st_edge = add_roi_formal(formal, "F3", cell, model, "RFQ_MODEL_EDGE", edge,
                                         edge["profit"].to_numpy(float), edge["cost"].to_numpy(float),
                                         seed=SEED + 8500 + CELLS.index(cell) * 11 + ENGINES.index(model),
                                         family="F3_ROI")
            else:
                st_edge = {"n": int(len(edge)), "insufficient": True}
            out.setdefault(model, {})[cell] = {
                "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                "mean_cost": float(sub["cost"].mean()),
                "mean_model_p": float(sub["_pm"].mean()),
                "realized_joint_hit": float(pd.to_numeric(sub["y"], errors="coerce").mean()),
                "RFQ_ALL": st_all, "RFQ_MODEL_EDGE": st_edge,
            }
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 panel
# ---------------------------------------------------------------------------
def run_frozen_eval(df, p_model, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind_summary = None
    try:
        if df is None or p_model is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        z = df.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["combo_ask"], errors="coerce").to_numpy(float),
            "p_model": np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        variant = "FBQ612_PRIMARY_F3_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ612_JOINT_SHOOTOUT", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split", "comparisons",
                                  "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def run_shadow_diag():
    try:
        MS = load_mod("maker_fill_simulator", MAKER_SIM)
        sh_all = MS.standardize_shadow_cache(str(SHADOW_SIM))
        raw_rows = int(len(sh_all))
        sh = sh_all.copy()
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh["gid"] = sh["gid"].astype(str)
        sh["side_l"] = sh["side"].astype(str).str.lower()
        for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
            sh[c] = pd.to_numeric(sh[c], errors="coerce")
        sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])) &
                (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
                (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
        base = sh[sh["side_l"] == "yes"].copy()
        if "model_p" not in base.columns or base["model_p"].isna().all():
            base["model_p"] = 0.5 * (base["bid"] + base["ask"])
        dates = sorted(base["slate_date"].dropna().unique().tolist())
        out_cells = {}
        for name, sub in [("SH_ALL_NBA_PROPS_YES", base),
                          ("SH_PTS_YES", base[base["series"] == "KXNBAPTS"]),
                          ("SH_REB_YES", base[base["series"] == "KXNBAREB"]),
                          ("SH_AST_YES", base[base["series"] == "KXNBAAST"]),
                          ("SH_3PT_YES", base[base["series"] == "KXNBA3PT"])]:
            if len(sub) < 5:
                out_cells[name] = {"n": int(len(sub)), "insufficient": True}
                continue
            co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                  "n_dates": int(sub["slate_date"].nunique())}
            try:
                st = MS.cell_stats(sub, "L_bid", "fill_bid", B=min(B_BOOT, 1000),
                                   seed=SEED + 8800, rate=MAKER, include_date=True)
                if st is not None:
                    pt = st["point"]
                    co["bid"] = {k: pt.get(k) for k in
                                 ["n", "n_fill", "fill_rate", "y_all", "y_fill",
                                  "adverse_vs_all", "roi_fill_ceil", "roi_fill_ceil_07",
                                  "tail_bust_rate", "n_dates", "n_games"]}
            except Exception as e:
                co["error"] = str(e)
            out_cells[name] = co
        log(f"Shadow maker diagnostic: cache_rows={raw_rows:,}, filtered NBA rows={len(sh):,}, "
            f"yes={len(base):,}, dates={len(dates)} (<15 diagnostic only)")
        return {"shadow_cache_rows": raw_rows, "shadow_filtered_rows": int(len(sh)),
                "shadow_nba_rows": int(len(sh)), "shadow_yes_rows": int(len(base)),
                "shadow_dates": dates, "cells": out_cells,
                "note": "maker fill-conditional diagnostic only (shadow_sim.parquet); "
                        "0 maker ROI/EDGE claim is made in this study"}
    except Exception as e:
        return {"error": str(e)}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def init_pred(n):
    d = {}
    base = ["p_pbp", "p_analog", "p_analog_loo23", "p_analog_f1", "p_analog_f2", "p_analog_f3"]
    for c in base:
        d[c] = np.full(n, np.nan)
    for f in FOLDS:
        fn = f["name"]
        for kind in ("train", "test"):
            d[f"p_copula_{fn}_{kind}"] = np.full(n, np.nan)
            d[f"p_copula_{fn}_{kind}_clayton"] = np.full(n, np.nan)
            d[f"p_copula_{fn}_{kind}_t"] = np.full(n, np.nan)
        d[f"p_xcopula_{fn}_test"] = np.full(n, np.nan)
    return d


def attach_pred(df, pred):
    for c, arr in pred.items():
        if len(arr) != len(df):
            continue
        df[c] = arr


def main():
    results = {
        "study": STUDY, "generated_at": datetime.utcnow().isoformat() + "Z",
        "objective": "Joint multi-leg NBA pricing shootout: 50k-draw PBP Monte Carlo vs "
                     "DuckDB empirical analog-game bootstrap vs Survival-Clayton/Student-t "
                     "lower-tail copulas + top-2 ensemble, all anchored to the same pre-tip "
                     "B1_market_close / Kalshi mid marginals.",
        "config": {
            "n_draws_pbp": N_DRAWS, "n_draws_copula": N_COPULA_DRAWS,
            "bootstrap_B": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "rfq_markup_per_extra_leg": RFQ_CUT,
            "analog_k": K_ANALOG, "min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
            "nov_excl": sorted(NOV_EXCL), "engines": ENGINES, "cells": CELLS,
            "smoke_max_games": MAX_GAMES if SMOKE else 0,
            "simulators": {
                "PBP_MC": "50k draws/game Q1-Q4+OT quarter score paths, team pace/points/reb/ast/tpm "
                          "totals, per-player shared usage, Q1-Q3 foul trouble, team/coach blowout "
                          "starter-pull loss, residual bench share, negative-binomial stat counts; "
                          "rank-uniform anchored to pre-tip marginals.",
                "ANALOG_BOOT": "DuckDB empirical analog-game script resampling: real historical box "
                               "game scripts matched on pregame spread, total, pace, physicality "
                               "(top-200 KNN, inverse-distance weights), role-rank mapped to target "
                               "roster, weighted empirical PIT anchored to target marginals.",
                "COPULA": "Survival-Clayton + Student-t lower-tail copulas fitted on train-fold "
                          "pairs (same-game and cross-game), equal-average probability; exact "
                          "marginal anchoring via shared key uniforms.",
                "ENSEMBLE_TOP2": "Equal-weight average of top-2 engines selected on fold train "
                                 "seasons by joint log-loss; no test data used for selection.",
            },
            "baseline_note": "All engines share the exact same pre-tip B1_market_close (historical "
                             "real-vig consensus_main fair) / Kalshi mid (F3) marginals; the "
                             "independent-marginal baseline and B1/Kalshi-mid joint baseline both "
                             "equal the product of those marginals and are reported as B1 & INDEP.",
        },
    }

    nf, pg_all, tg_all, team_df, pg_raw, pull_coef, feat_audit = build_nba_data()
    hist_legs, hist_audit = load_nba_hist_legs(nf)
    f3_legs, f3_cov = load_nba_f3_legs(nf, pg_raw)
    hist_tail_legs, hist_tail_audit = load_hist_alt_tail(nf)
    f3_tail_legs, f3_tail_audit = load_f3_tail(nf, pg_raw)
    results["coverage"] = f3_cov
    results["historical_audit"] = {"nba": hist_audit, "tail": hist_tail_audit}
    results["f3_tail_audit"] = f3_tail_audit
    results["feature_audit"] = feat_audit
    results["pull_coef_teams"] = pull_coef
    results["coverage_gate"] = bool(f3_cov.get("full_f3_coverage_gate", False))

    # descriptors + analog panel
    desc = build_game_desc(nf, team_df)
    analog = build_analog_roster(pg_all, desc)

    # build tables
    hist_ds = build_dataset_tables(hist_legs, hist_tail_legs, is_f3=False)
    f3_ds = build_dataset_tables(f3_legs, f3_tail_legs, is_f3=True)
    results["dataset_counts"] = {
        "hist": {"legs": int(len(hist_ds["all_legs"])), "combos": int(len(hist_ds["combos"])),
                 "tails": int(len(hist_ds["tails"]))},
        "f3": {"legs": int(len(f3_ds["all_legs"])), "combos": int(len(f3_ds["combos"])),
               "tails": int(len(f3_ds["tails"]))},
    }

    h_combo = hist_ds["combos"].copy()
    h_tail = hist_ds["tails"].copy()
    f_combo = f3_ds["combos"].copy()
    f_tail = f3_ds["tails"].copy()
    h_cp, h_tp = init_pred(len(h_combo)), init_pred(len(h_tail))
    f_cp, f_tp = init_pred(len(f_combo)), init_pred(len(f_tail))

    # ---------------- PBP_MC 50k pass ----------------
    timing = {"PBP_MC": {}, "ANALOG_BOOT": {}, "COPULA": {}, "fit": {}}
    t0 = time.perf_counter()
    timing["PBP_MC"]["hist"] = run_pbp_pass(hist_ds, nf, pull_coef, h_cp, h_tp, "p_pbp")
    timing["PBP_MC"]["f3"] = run_pbp_pass(f3_ds, nf, pull_coef, f_cp, f_tp, "p_pbp")
    timing["PBP_MC"]["total_sec"] = float(time.perf_counter() - t0)
    log(f"PBP_MC total pass time={timing['PBP_MC']['total_sec']:.1f}s")

    # ---------------- ANALOG_BOOT passes (fold-causal pools) ----------------
    active_h = set(hist_ds["sg_combos_by_gid"].keys()) | set(hist_ds["tails_by_gid"].keys())
    active_f = set(f3_ds["sg_combos_by_gid"].keys()) | set(f3_ds["tails_by_gid"].keys())
    t0 = time.perf_counter()
    for col, seasons, pool, excl in [
        ("p_analog_loo23", ["2023-24"], ["2023-24"], True),
        ("p_analog_f1", ["2024-25"], ["2023-24"], False),
        ("p_analog_f2", ["2025-26"], ["2023-24", "2024-25"], False),
    ]:
        tg = [g for g in active_h if g in desc.index and str(desc.loc[g, "season"]) in seasons]
        timing["ANALOG_BOOT"][col] = run_analog_pass(
            hist_ds, nf, desc, analog, tg, pool, excl, h_cp, h_tp, col)
    tg_f3 = [g for g in active_f if g in desc.index]
    timing["ANALOG_BOOT"]["p_analog_f3"] = run_analog_pass(
        f3_ds, nf, desc, analog, tg_f3, ALL_HIST, False, f_cp, f_tp, "p_analog_f3")
    timing["ANALOG_BOOT"]["total_sec"] = float(time.perf_counter() - t0)

    # ---------------- Copula params + passes ----------------
    t0 = time.perf_counter()
    copula_params = {}
    for fold in FOLDS:
        copula_params[fold["name"]] = fit_copula_params(hist_ds["all_legs"], fold)
    timing["COPULA"]["fit_sec"] = float(time.perf_counter() - t0)
    results["copula_params"] = copula_params
    # attach sub-model keys? run_copula_pass writes prefix + _clayton/_t
    for fold in FOLDS:
        fn = fold["name"]
        params = copula_params[fn]
        if fn == "F1":
            train_gids = [g for g in active_h if g in desc.index and
                          str(desc.loc[g, "season"]) in fold["train"]]
            timing["COPULA"][f"{fn}_train"] = run_copula_pass(
                hist_ds, nf, train_gids, params, h_cp, h_tp, f"p_copula_{fn}_train")
        if fn == "F3":
            test_gids = [g for g in active_f if g in desc.index]
            timing["COPULA"][f"{fn}_test"] = run_copula_pass(
                f3_ds, nf, test_gids, params, f_cp, f_tp, f"p_copula_{fn}_test")
        else:
            test_gids = [g for g in active_h if g in desc.index and
                         str(desc.loc[g, "season"]) == fold["test"]]
            timing["COPULA"][f"{fn}_test"] = run_copula_pass(
                hist_ds, nf, test_gids, params, h_cp, h_tp, f"p_copula_{fn}_test")

    # ---------------- Cross-game copula test predictions ----------------
    for fold in FOLDS:
        fn = fold["name"]
        params = copula_params[fn]
        if fn == "F3":
            add_cross_copula_predictions(f3_ds, fn, params, f_cp, f"p_xcopula_{fn}_test",
                                          season_filter=None)
        else:
            add_cross_copula_predictions(hist_ds, fn, params, h_cp, f"p_xcopula_{fn}_test",
                                          season_filter=fold["test"])

    # ---------------- attach predictions ----------------
    attach_pred(h_combo, h_cp); attach_pred(h_tail, h_tp)
    attach_pred(f_combo, f_cp); attach_pred(f_tail, f_tp)

    # unified analog column by season
    amap = {"2023-24": "p_analog_loo23", "2024-25": "p_analog_f1",
            "2025-26": "p_analog_f2", "2026-27": "p_analog_f3"}
    for df in (h_combo, h_tail):
        df["p_analog"] = [df.at[i, "p_analog"] if pd.notna(df.at[i, "p_analog"]) else
                          df.at[i, amap.get(str(df.at[i, "season"]), "p_analog")]
                          for i in df.index]
    for df in (f_combo, f_tail):
        df["p_analog"] = df["p_analog_f3"]
    # causal historical copula predictions for train-fold ensemble selection:
    # 2023-24 uses F1-train params, 2024-25 uses F1-test params (fit on 2023-24),
    # 2025-26 uses F2-test params (fit on 2023-24..2024-25).
    cmap = {"2023-24": "p_copula_F1_train", "2024-25": "p_copula_F1_test",
            "2025-26": "p_copula_F2_test"}
    for df in (h_combo, h_tail):
        df["p_copula_hist_oos"] = [df.at[i, cmap[str(df.at[i, "season"])]]
                                    if str(df.at[i, "season"]) in cmap else np.nan
                                    for i in df.index]

    # ---------------- ensemble selection (train only) ----------------
    sel = {}
    for fold in FOLDS:
        fn = fold["name"]
        sel[fn] = select_ensemble(h_combo, fold, "p_copula_hist_oos")
    results["ensemble_selection"] = sel

    # ---------------- evaluate F1/F2/F3 joints + tails ----------------
    formal = []
    fold_joint = {}
    fold_tail = {}
    evdfs = {}
    for fold in FOLDS:
        fn = fold["name"]
        evdf = build_evdf(h_combo, f_combo, fold, sel[fn], f"p_xcopula_{fn}_test")
        tdf = build_tail_evdf(h_tail, f_tail, fold, sel[fn])
        if len(evdf):
            fold_joint[fn] = eval_joint_cells(evdf, fn, formal)
        else:
            fold_joint[fn] = {}
        if len(tdf):
            fold_tail[fn] = eval_tail_cells(tdf, fn, formal)
        else:
            fold_tail[fn] = {}
        evdfs[fn] = evdf
        log(f"Evaluated fold {fn}: joint_rows={len(evdf):,}, tail_rows={len(tdf):,}")
    results["folds_joint"] = fold_joint
    results["folds_tail"] = fold_tail

    # ---------------- F3 ROI ----------------
    f3_ev = evdfs.get("F3", pd.DataFrame())
    f3_roi = eval_f3_roi(f3_ev, formal,
                         {"PBP_MC": "p_PBP_MC", "ANALOG_BOOT": "p_ANALOG_BOOT",
                          "COPULA": "p_COPULA", "ENSEMBLE_TOP2": "p_ENSEMBLE_TOP2"})
    results["f3_roi"] = f3_roi

    # ---------------- multiplicity ----------------
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if not np.isfinite(qh) else float(qh)
    results["formal_tests"] = formal
    results["n_formal_tests"] = len(formal)
    results["multiplicity"] = {
        "n_tests": len(formal),
        "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
    }

    # ---------------- winner + gates ----------------
    def pooled_logloss(fold_names):
        scores = {}
        for model in ENGINES:
            ys, ps = [], []
            for fn in fold_names:
                d = evdfs.get(fn)
                if d is None or len(d) == 0:
                    continue
                s = d[d["kind"] == "SG"].copy()
                s["_pm"] = pd.to_numeric(s["p_" + model], errors="coerce")
                s["_y"] = pd.to_numeric(s["y"], errors="coerce")
                s = s.dropna(subset=["_pm", "_y"])
                if len(s):
                    ys.append(s["_y"].to_numpy(float))
                    ps.append(np.clip(s["_pm"].to_numpy(float), 1e-6, 1 - 1e-6))
            if ys:
                y = np.concatenate(ys); p = np.concatenate(ps)
                scores[model] = {"n": int(len(y)),
                                 "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
                                 "brier": float(np.mean((p - y) ** 2))}
            else:
                scores[model] = {"n": 0, "logloss": None, "brier": None}
        return scores

    winner_scores = pooled_logloss(["F1", "F2"])
    valid_w = [(v["logloss"], k) for k, v in winner_scores.items() if v["logloss"] is not None]
    winner = min(valid_w)[1] if valid_w else "ENSEMBLE_TOP2"
    results["winner_selection"] = {"winner": winner, "pooled_f1_f2_sg": winner_scores}
    results["winner"] = winner

    def find_formal(fold, cell, model, baseline, metric, arm=None):
        for r in formal:
            if r.get("fold") != fold or r.get("cell") != cell or r.get("model") != model:
                continue
            if r.get("baseline") != baseline or r.get("metric") != metric:
                continue
            if arm is not None and r.get("arm") != arm:
                continue
            return r
        return None

    def prob_pass(r):
        if r is None or r.get("metric") not in ("d_brier", "d_ll", "d_ece"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        if cg[1] is None or cd[1] is None:
            return False
        return bool(cg[1] < 0 and cd[1] < 0 and r.get("q_bh") is not None and r["q_bh"] <= 0.05)

    def roi_pass(r, need_dates=False):
        if r is None or r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        if cg[0] is None or cd[0] is None:
            return False
        ok = bool(cg[0] > 0 and cd[0] > 0 and r.get("q_bh") is not None and r["q_bh"] <= 0.05)
        if need_dates:
            ok = ok and int(r.get("n_dates") or 0) >= 15
        return ok

    def joint_fold_pass(fold, model, cell="ALL_SG"):
        return all(prob_pass(find_formal(fold, cell, model, base, m))
                   for base in ("B1", "INDEP") for m in ("d_brier", "d_ll"))

    def joint_cell_passes(fold, model, cell):
        return {met: {base: prob_pass(find_formal(fold, cell, model, base, met))
                      for base in ("B1", "INDEP")} for met in ("d_brier", "d_ll")}

    def tail_fold_pass(fold, model):
        return all(prob_pass(find_formal(fold, "TAIL_COBUST", model, base, m))
                   for base in ("B1", "INDEP") for m in ("d_brier", "d_ll", "d_ece"))

    jp = {fn: joint_fold_pass(fn, winner) for fn in ("F1", "F2", "F3")}
    tp = {fn: tail_fold_pass(fn, winner) for fn in ("F1", "F2", "F3")}
    roi_hits = []
    for r in formal:
        if r.get("fold") != "F3" or r.get("model") != winner or r.get("metric") != "roi":
            continue
        if r.get("arm") != "RFQ_MODEL_EDGE":
            continue
        if roi_pass(r, need_dates=True):
            roi_hits.append(r.get("cell"))
    cover = bool(results["coverage_gate"])
    EDGE = bool(cover and jp["F1"] and jp["F2"] and jp["F3"] and roi_hits)
    DEPLOYABLE_FIX = bool(cover and jp["F1"] and jp["F2"] and jp["F3"] and
                          tp["F1"] and tp["F2"] and tp["F3"])
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gate_detail = {}
    for m in ENGINES:
        gate_detail[m] = {
            "joint_pooled_f1_f2_sg": winner_scores.get(m),
            "joint_pass": {fn: joint_fold_pass(fn, m) for fn in ("F1", "F2", "F3")},
            "tail_pass": {fn: tail_fold_pass(fn, m) for fn in ("F1", "F2", "F3")},
            "cell_pass": {fn: {c: joint_cell_passes(fn, m, c) for c in ("SG2", "SG3", "SG4", "SG6", "ALL_SG")}
                          for fn in ("F1", "F2", "F3")},
            "roi_pass_cells": sorted({r.get("cell") for r in formal
                                      if r.get("fold") == "F3" and r.get("model") == m and
                                      r.get("metric") == "roi" and r.get("arm") == "RFQ_MODEL_EDGE" and
                                      roi_pass(r, need_dates=True)}),
        }
    results["gates"] = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "winner": winner, "coverage_gate": cover,
        "winner_joint_pass_F1_F2_F3": jp,
        "winner_tail_pass_F1_F2_F3": tp,
        "winner_roi_pass_cells_F3": sorted(set(roi_hits)),
        "per_model": gate_detail,
        "rule": "EDGE = winner beats BOTH independent marginals AND B1_market_close/Kalshi mid "
                "on F1,F2,F3 OOS ALL_SG joint Brier+log-loss (gid/date clustered CI<0, BH q<=0.05) "
                "+ positive net-of-fee H29 RFQ real-ask ROI on 15+ ET-date F3 (clustered CI>0, "
                "BH q<=0.05). DEPLOYABLE FIX = both-baseline joint + 80-94c co-bust tail "
                "calibration (Brier/log-loss/ECE) pass across F1,F2,F3.",
    }
    results["verdict"] = verdict
    results["bootstrap_B"] = B_BOOT

    # ---------------- frozen evaluator on winner's F3 ALL_SG panel ----------------
    if SMOKE:
        fe, blind = {"smoke_skip": True}, {"result": "SMOKE_SKIP"}
    else:
        pcol = "p_" + winner
        prim = evdfs.get("F3", pd.DataFrame()).copy()
        if len(prim):
            prim = prim[prim["kind"] == "SG"].copy()
            prim["_pm"] = pd.to_numeric(prim[pcol], errors="coerce")
            prim["_y"] = pd.to_numeric(prim["y"], errors="coerce")
            prim = prim.dropna(subset=["_pm", "_y"])
            prim["combo_ask"] = np.clip(
                pd.to_numeric(prim["ask_prod"], errors="coerce").to_numpy(float) *
                (RFQ_CUT ** (pd.to_numeric(prim["n_legs"], errors="coerce").to_numpy(float) - 1.0)),
                0.01, 0.98)
            fe, blind = run_frozen_eval(
                prim, prim["_pm"].to_numpy(float),
                f"F3_REAL_ASK_ALL_SG:{winner}")
        else:
            fe, blind = {"error": "no_f3_sg_rows"}, None
    results["frozen_evaluator"] = fe
    results["blind_recompute"] = blind

    if SMOKE:
        results["shadow_maker"] = {"smoke_skip": True}
    else:
        results["shadow_maker"] = run_shadow_diag()

    # timing summary
    f3_games = max(int(f3_cov.get("f3_legs_games", 0)), 1)
    f3_dates = max(int(f3_cov.get("f3_legs_dates", 0)), 1)
    games_per_slate = f3_games / f3_dates
    timing_summary = {
        "PBP_MC": {
            "hist_per_game_ms": timing["PBP_MC"]["hist"]["per_game_ms"],
            "f3_per_game_ms": timing["PBP_MC"]["f3"]["per_game_ms"],
            "total_sec": timing["PBP_MC"]["total_sec"],
            "f3_slate_sec_avg": timing["PBP_MC"]["f3"]["per_game_ms"] * games_per_slate / 1000.0,
        },
        "ANALOG_BOOT": {
            "avg_per_game_ms": float(np.mean([v["per_game_ms"] for k, v in timing["ANALOG_BOOT"].items()
                                              if isinstance(v, dict) and "per_game_ms" in v])),
            "f3_per_game_ms": timing["ANALOG_BOOT"]["p_analog_f3"]["per_game_ms"],
            "match_sec_f3": timing["ANALOG_BOOT"]["p_analog_f3"]["match_sec"],
            "total_sec": timing["ANALOG_BOOT"]["total_sec"],
            "f3_slate_sec_avg": timing["ANALOG_BOOT"]["p_analog_f3"]["per_game_ms"] * games_per_slate / 1000.0,
        },
        "COPULA": {
            "avg_per_game_ms": float(np.mean([v["per_game_ms"] for k, v in timing["COPULA"].items()
                                              if isinstance(v, dict) and "per_game_ms" in v])),
            "f3_per_game_ms": timing["COPULA"]["F3_test"]["per_game_ms"],
            "fit_sec": timing["COPULA"]["fit_sec"],
            "f3_slate_sec_avg": timing["COPULA"]["F3_test"]["per_game_ms"] * games_per_slate / 1000.0,
        },
        "f3_games_per_et_date": float(games_per_slate),
        "ensemble_top2": {},
    }
    for fn in ("F1", "F2", "F3"):
        top2 = sel[fn]["top2"]
        vals = []
        for eng in top2:
            if eng == "PBP_MC":
                vals.append(timing_summary["PBP_MC"]["f3_per_game_ms"])
            elif eng == "ANALOG_BOOT":
                vals.append(timing_summary["ANALOG_BOOT"]["f3_per_game_ms"])
            elif eng == "COPULA":
                vals.append(timing_summary["COPULA"]["f3_per_game_ms"])
        timing_summary["ensemble_top2"][fn] = {"top2": top2,
                                               "f3_per_game_ms": float(np.mean(vals)) if vals else None}
    results["timing"] = {"raw": timing, "summary": timing_summary}

    # ---------------- write JSON ----------------
    js = safe_json(results)
    with open(OUT_JSON, "w") as fh:
        json.dump(js, fh, indent=2)
    log(f"JSON written: {OUT_JSON.name} ({OUT_JSON.stat().st_size/1024:.1f} KB)")

    # ---------------- Markdown report ----------------
    def fmt(x, d=4):
        return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"

    def pct(x, d=2):
        return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{100*x:.{d}f}%"

    def ci_str(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return f"[{ci[0]:.4f}, {ci[1]:.4f}]"

    A = []
    A.append("# FBQ-612: Joint Multi-Leg NBA Pricing Shootout — 50k PBP Monte Carlo vs "
             "DuckDB Analog-Game Bootstrap vs Survival-Clayton/Student-t Lower-Tail Copulas")
    A.append("")
    A.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
             f"winner={winner}; formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}, B={B_BOOT} gid/ET-date clustered.")
    A.append("")
    A.append("## Method & Fixed Split")
    A.append("- **Expanding WF:** F1 `2023-24 -> 2024-25`, F2 `2023-24..2024-25 -> 2025-26`, "
             "F3 full Dec-2026 real Kalshi asks over 15+ ET slate dates; zero gid overlap; Nov 28-29 excluded.")
    A.append("- **Shared pre-tip marginals:** every engine is anchored to the exact same "
             "B1_market_close (real-vig `consensus_main` fair) / Kalshi mid (F3) marginals. "
             "Because marginals are identical, the independent-marginal baseline and "
             "B1/Kalshi-mid baseline both equal the product of those marginals (reported as B1 & INDEP).")
    A.append("- **PBP_MC:** 50,000-draw Q1-Q4 + OT game-script simulator (team pace/points/reb/ast/tpm, "
             "per-player shared usage, Q1-Q3 foul trouble, blowout starter-pull coefficients, residual "
             "bench share, negative-binomial counts), randomized rank-uniform anchored.")
    A.append("- **ANALOG_BOOT:** DuckDB empirical analog-game script resampling of real historical box "
             "game scripts matched on pregame spread, total, pace, physicality (top-200 KNN, inverse-distance "
             "weights), role-rank mapped to target rosters, weighted empirical PIT anchored to marginals.")
    A.append("- **COPULA:** Survival-Clayton + Student-t lower-tail copulas fitted on train-fold pairs "
             "(same-game and cross-game), equal-average probability; cross-game copula fitted separately.")
    A.append("- **ENSEMBLE_TOP2:** equal-weight average of the top-2 engines by fold-train joint log-loss "
             "(train seasons only).")
    A.append("")
    A.append("## Coverage & Guardrails")
    A.append(f"- Global Dec-2026 quote_time_log + results.jsonl settled ET dates="
             f"{f3_cov['settled_et_dates_dec']}, valid settled ticker-sides="
             f"{f3_cov['settled_valid_ticker_sides_dec']:,}; full F3 coverage gate={results['coverage_gate']}.")
    A.append(f"- NBA historical real-vig consensus_main YES legs={hist_audit['legs_featured']:,} "
             f"({hist_audit['dates']} ET dates, {hist_audit['games']:,} games); banned translated_main_fair "
             f"rows={hist_audit['nba_translated_main_fair_banned_rows']:,}, fair==ask rate="
             f"{fmt(hist_audit['consensus_main_fair_eq_ask_rate'],6)}; used translated_main_fair=0.")
    A.append(f"- NBA F3 real-ask main legs={f3_cov['f3_legs']:,} over {f3_cov['f3_legs_dates']} ET dates / "
             f"{f3_cov['f3_legs_games']} games (DNP excluded={f3_cov['main_line_dnp_excluded']}, "
             f"unmatched={f3_cov['main_line_unmatched_box']}).")
    A.append(f"- 80-94c tail legs: historical alt-ladder derived selected={hist_tail_audit['selected_legs']:,} "
             f"over {hist_tail_audit['games']} games/{hist_tail_audit['dates']} dates; F3 real Kalshi "
             f"all-line selected={f3_tail_audit['selected_legs']:,} over {f3_tail_audit['games']} games/"
             f"{f3_tail_audit['dates']} dates. Hist tail only diagnostic (no ROI claim).")
    A.append(f"- Datasets: {results['dataset_counts']}.")
    A.append("")
    A.append("## Engine Runtime (local Python/NumPy/DuckDB)")
    A.append("| Engine | F3 ms/game | Avg ms/game | Fit/build sec | F3 slate sec (avg games/date) |")
    A.append("|---|---:|---:|---:|---:|")
    A.append(f"| PBP_MC (50k) | {fmt(timing_summary['PBP_MC']['f3_per_game_ms'],1)} | "
             f"{fmt(timing_summary['PBP_MC']['f3_per_game_ms'],1)} | 0.0 | "
             f"{fmt(timing_summary['PBP_MC']['f3_slate_sec_avg'],2)} |")
    A.append(f"| ANALOG_BOOT | {fmt(timing_summary['ANALOG_BOOT']['f3_per_game_ms'],1)} | "
             f"{fmt(timing_summary['ANALOG_BOOT']['avg_per_game_ms'],1)} | "
             f"{fmt(timing_summary['ANALOG_BOOT']['match_sec_f3'],2)} (match) | "
             f"{fmt(timing_summary['ANALOG_BOOT']['f3_slate_sec_avg'],2)} |")
    A.append(f"| COPULA (Clayton+t) | {fmt(timing_summary['COPULA']['f3_per_game_ms'],1)} | "
             f"{fmt(timing_summary['COPULA']['avg_per_game_ms'],1)} | "
             f"{fmt(timing_summary['COPULA']['fit_sec'],2)} (fold fit) | "
             f"{fmt(timing_summary['COPULA']['f3_slate_sec_avg'],2)} |")
    A.append(f"| ENSEMBLE_TOP2 (F3) | {fmt(timing_summary['ensemble_top2']['F3']['f3_per_game_ms'],1)} | - | - | "
             f"{fmt((timing_summary['ensemble_top2']['F3']['f3_per_game_ms'] or 0)*games_per_slate/1000.0,2)} |")
    A.append(f"- F3 average games per ET date={fmt(games_per_slate,2)}.")
    A.append("")
    A.append("## Joint OOS Calibration vs B1/Kalshi-mid & Independent Marginals")
    for fn in ("F1", "F2", "F3"):
        A.append(f"### {fn} (test seasons: {[x['test'] for x in FOLDS if x['name']==fn][0]})")
        A.append("| Cell | Model | n | dBrier | CI_gid dBrier | dBrier CI_date | dLL | CI_gid dLL | q_BH(LL) | pass |")
        A.append("|---|---|---:|---:|---|---|---:|---|---:|---|")
        for cell in ("ALL_SG", "SG2", "SG3", "SG4", "SG6", "ALL_XG"):
            for model in ENGINES:
                r1 = find_formal(fn, cell, model, "B1", "d_brier")
                r2 = find_formal(fn, cell, model, "B1", "d_ll")
                if r1 is None or r2 is None:
                    continue
                ok = bool(prob_pass(r1) and prob_pass(r2))
                A.append(f"| {cell} | {model} | {r1['n']} | {fmt(r1['delta'],5)} | "
                         f"{ci_str(r1['ci_gid'])} | {ci_str(r1['ci_date'])} | "
                         f"{fmt(r2['delta'],5)} | {ci_str(r2['ci_gid'])} | "
                         f"{fmt(r2.get('q_bh'),4)} | {ok} |")
        A.append("")
    A.append("## Downside Simultaneous-Bust Calibration (80-94c YES legs, P>=2 miss)")
    A.append("| Fold | Model | n | HitRate | ECE_model | ECE_base | dECE | CI_gid dECE | dBrier | dLL | q_BH(ECE) | pass |")
    A.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|")
    for fn in ("F1", "F2", "F3"):
        for model in ENGINES:
            r = find_formal(fn, "TAIL_COBUST", model, "B1", "d_ece")
            rb = find_formal(fn, "TAIL_COBUST", model, "B1", "d_brier")
            rl = find_formal(fn, "TAIL_COBUST", model, "B1", "d_ll")
            if r is None or rb is None or rl is None:
                continue
            ok = bool(prob_pass(r) and prob_pass(rb) and prob_pass(rl))
            A.append(f"| {fn} | {model} | {r['n']} | {fmt(r.get('hit_rate'),4)} | "
                     f"{fmt(r.get('ece_model'),4)} | {fmt(r.get('ece_base'),4)} | "
                     f"{fmt(r['delta'],4)} | {ci_str(r['ci_gid'])} | "
                     f"{fmt(rb['delta'],4)} | {fmt(rl['delta'],4)} | "
                     f"{fmt(r.get('q_bh'),4)} | {ok} |")
    A.append("")
    A.append("## F3 Dec-2026 Real Kalshi Asks + H29 RFQ Markup, Exact Ceil Taker Fee ROI")
    A.append("| Cell | Model | n | dates | MeanCost | HitRate | RFQ_ALL ROI | CI_gid | "
             "RFQ_EDGE n | RFQ_EDGE ROI | CI_gid | CI_date | q_BH | pass |")
    A.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|---|---:|---|")
    for model in ENGINES:
        for cell in ("ALL_SG", "SG2", "SG3", "SG4", "SG6", "ALL_XG", "XG2", "XG3", "XG4", "XG6"):
            c = (f3_roi.get(model) or {}).get(cell)
            if not c or c.get("insufficient"):
                continue
            st_all = c.get("RFQ_ALL", {})
            st_e = c.get("RFQ_MODEL_EDGE", {})
            re = find_formal("F3", cell, model, None, "roi", arm="RFQ_MODEL_EDGE")
            ok = roi_pass(re, need_dates=True) if re else False
            A.append(f"| {cell} | {model} | {c['n']} | {c['n_dates']} | {fmt(c['mean_cost'],4)} | "
                     f"{fmt(c['realized_joint_hit'],4)} | {fmt(st_all.get('roi'),4)} | "
                     f"{ci_str(st_all.get('ci_gid'))} | {st_e.get('n','-')} | "
                     f"{fmt(st_e.get('roi'),4)} | {ci_str(st_e.get('ci_gid'))} | "
                     f"{ci_str(st_e.get('ci_date'))} | {fmt(re.get('q_bh') if re else None,4)} | {ok} |")
    A.append("")
    A.append("## Winner, Gates, Frozen Eval & Shadow Maker")
    A.append(f"- Winner (min pooled F1+F2 same-game log-loss): **{winner}**; pooled scores="
             f"{json.dumps(winner_scores)}")
    A.append(f"- Winner joint pass F1/F2/F3 (ALL_SG, Brier+LL, both B1 & INDEP, clustered CI<0, BH q<=0.05): {jp}")
    A.append(f"- Winner tail pass F1/F2/F3 (Brier+LL+ECE vs both baselines): {tp}")
    A.append(f"- Winner F3 RFQ_MODEL_EDGE positive-ROI passing cells (15+ dates, CI>0, BH q<=0.05): "
             f"{sorted(set(roi_hits))}")
    A.append(f"- Gates: **EDGE={EDGE}**, **DEPLOYABLE_FIX={DEPLOYABLE_FIX}**, **verdict={verdict}**.")
    fe_m = (fe or {}).get("metrics", {}) if isinstance(fe, dict) else {}
    A.append(f"- Frozen evaluator (winner F3 ALL_SG real-ask panel): n={fe_m.get('n')}, "
             f"hit_rate={fmt(fe_m.get('hit_rate'),4)}, brier_model={fmt(fe_m.get('brier_model'),4)}, "
             f"log_loss={fmt(fe_m.get('log_loss'),4)}, roi_post_fee={fmt(fe_m.get('roi_post_fee'),4)}; "
             f"blind_recompute={blind.get('result') if isinstance(blind, dict) else None}.")
    sh = results.get("shadow_maker", {})
    A.append(f"- Shadow maker diagnostic (no maker claim): cache_rows={sh.get('shadow_cache_rows')}, "
             f"NBA yes rows={sh.get('shadow_yes_rows')}, dates={len(sh.get('shadow_dates', []))} (<15 diagnostic).")
    A.append("")
    A.append("## Artifacts & Guardrails")
    A.append(f"- Script: `{Path(__file__).name}` (0 live wiring, read-only inputs, no SQLite opened/written).")
    A.append(f"- Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A.append("- Temp prediction dumps deleted after frozen evaluator; no raw prediction parquet/CSV retained.")
    A.append("")

    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(A) + "\n")
    log(f"Markdown written: {OUT_MD.name} ({OUT_MD.stat().st_size/1024:.1f} KB)")

    # ---------------- 5-line MASTER_FINDINGS append ----------------
    marker = "## FBQ-612 verified summary (2026-12-25)"
    lines = [
        f"1. **FBQ-612 joint multi-leg NBA pricing shootout (50k PBP MC vs DuckDB analog-game "
        f"bootstrap vs Survival-Clayton/Student-t lower-tail copulas + top-2 ensemble): "
        f"verdict={verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; winner={winner}; "
        f"formal={len(formal)}, BH q<=0.05={results['multiplicity']['bh_le_005']}, "
        f"Holm q<=0.05={results['multiplicity']['holm_le_005']}; B={B_BOOT} gid/ET-date clustered).",
        f"2. **Marginal anchoring & baselines:** all 4 models anchored to identical pre-tip "
        f"B1_market_close/ Kalshi mid marginals; B1 and independent baselines both = product of anchor "
        f"marginals; banned translated_main_fair rows={hist_audit['nba_translated_main_fair_banned_rows']:,}, "
        f"consensus_main fair==ask rate={fmt(hist_audit['consensus_main_fair_eq_ask_rate'],6)}; "
        f"used translated_main_fair=0.",
        f"3. **OOS joint calibration (winner={winner}):** F1/F2/F3 ALL_SG pass vs both baselines="
        f"{jp}; tail 80-94c co-bust pass F1/F2/F3={tp}; pooled F1+F2 SG logloss winner={winner}, "
        f"ANALOG={fmt(winner_scores.get('ANALOG_BOOT',{}).get('logloss'),4)}, "
        f"PBP={fmt(winner_scores.get('PBP_MC',{}).get('logloss'),4)}, "
        f"COPULA={fmt(winner_scores.get('COPULA',{}).get('logloss'),4)}, "
        f"ENSEMBLE={fmt(winner_scores.get('ENSEMBLE_TOP2',{}).get('logloss'),4)}.",
        f"4. **F3 Dec-2026 real Kalshi asks + H29 RFQ ROI:** global Dec quote_time_log+results ET dates="
        f"{f3_cov['settled_et_dates_dec']}, valid ticker-sides={f3_cov['settled_valid_ticker_sides_dec']:,}, "
        f"F3 main legs={f3_cov['f3_legs']:,} over {f3_cov['f3_legs_dates']} ET dates/{f3_cov['f3_legs_games']} games; "
        f"coverage_gate={results['coverage_gate']}; winner ROI passing cells={sorted(set(roi_hits))}.",
        f"5. **Artifacts/guardrails:** `{STEM}.py/.json/.md` + this 5-line append; ET slate_date, "
        f"Nov 28-29 excluded, DNP excluded, exact ceil taker fees, real-vig/Kalshi asks only; "
        f"frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else None} "
        f"on winner F3 ALL_SG panel; temp prediction dumps deleted; shadow maker diagnostic only "
        f"(rows={sh.get('shadow_cache_rows')}, dates={len(sh.get('shadow_dates', []))}, 0 maker claim); "
        f"no SQLite/live wiring/API/secrets/bets/git push.",
    ]
    try:
        if SMOKE:
            raise RuntimeError("smoke_skip_master_append")
        txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        if marker not in txt:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
            log("MASTER_FINDINGS.md 5-line summary appended")
        else:
            log("MASTER_FINDINGS.md marker already present; append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")

    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "winner": winner, "n_formal_tests": len(formal),
        "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
        "coverage_gate": results["coverage_gate"],
        "winner_joint_pass": jp, "winner_tail_pass": tp,
        "winner_roi_cells": sorted(set(roi_hits)),
        "winner_scores": winner_scores,
        "f3_roi_meta": f3_roi.get("_meta"),
        "frozen_eval": fe_m,
        "blind_result": blind.get("result") if isinstance(blind, dict) else None,
    }), indent=2))


if __name__ == "__main__":
    main()
