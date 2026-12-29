#!/usr/bin/env python3
"""FBQ-467: Same-game alt-spread x alt-total bivariate Student-t / Clayton / Gumbel
copula tail dependence study (NCAAB + NBA).

Research only. Zero live wiring, zero SQLite writes, zero bets/APIs, no git commit/push.
Reuses proven FBQ-465 (NCAAB) and FBQ-461 (NBA/F3) local data builders via importlib.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import pickle
import re
import subprocess
import time
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import norm, t as tdist

STUDY = "FBQ-467"
STEM = "fbq467_corr_sgp_alt_spread_total_student_t_copula"
ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
WORK = RUN / "fbq467_work"
WORK.mkdir(parents=True, exist_ok=True)
MASTER = RUN / "MASTER_FINDINGS.md"
FROZEN_EVAL = RUN / "frozen_evaluator.py"
BLIND_RECOMPUTE = RUN / "blind_recompute.py"
SHADOW_SIM = RUN / "fbq404_work/shadow_sim.parquet"
LEGS_PATH = RUN / "fs_parlay_legs.parquet"
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
NBA_TEAM_GAMES = ROOT / "data/nba_factors/team_games.pkl"

B_BOOT = 2000
SEED = 467
MIN_CELL_N = 20
SPREAD_MAX = 0.05
TAKER = 0.07
MAKER = 0.0175
RFQ_TAX = 1.1348  # SLQ-012 / FBQ-157 documented same-game RFQ markup hurdle
NOV_EXCL = ["2026-11-28", "2026-11-29"]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
CELLS = [
    ("FBO_2_5", "yes", 2.5, "yes", 2.5, "favorite wins by over alt +2.5 AND total over alt +2.5"),
    ("FBO_5_5", "yes", 5.5, "yes", 5.5, "favorite blowout +5.5 AND total over +5.5"),
    ("DGU_0_0", "no", 0.0, "no", 0.0, "favorite fails main line AND total under main line"),
    ("DGU_ALT", "no", -2.5, "no", -2.5, "favorite fails -2.5 alt AND total under -2.5 alt"),
    ("CLOSE_OVER", "no", 0.0, "yes", 2.5, "underdog covers main AND total over +2.5 alt"),
    ("BLOWOUT_UNDER", "yes", 5.5, "no", -2.5, "favorite blowout +5.5 AND total under -2.5 alt"),
]
CELL_NAMES = [c[0] for c in CELLS]
FIT_SPECS = ["B1_CONST", "PRIOR_FBQ457", "T2735U_NEW", "FULL"]
COPS_FOR_SPEC = {
    "B1_CONST": ["gaussian", "student_t", "clayton", "gumbel"],
    "PRIOR_FBQ457": ["gaussian", "student_t"],
    "T2735U_NEW": ["gaussian", "student_t"],
    "FULL": ["gaussian", "student_t", "clayton", "gumbel"],
}
HIST_MODELS = [
    "B1_ST", "B1_CLAYTON", "B1_GUMBEL", "PRIOR_INDEP", "PRIOR_ST",
    "T2735U_ST", "FULL_INDEP", "FULL_ST", "FULL_CLAYTON", "FULL_GUMBEL",
]
TAIL_MODELS = ["B1_ST", "FULL_ST", "FULL_CLAYTON", "FULL_GUMBEL"]
MKT_BASE_MODELS = ["B1_ST", "PRIOR_ST", "FULL_ST", "FULL_CLAYTON", "FULL_GUMBEL"]
F3_SCORE_MODELS = ["B1_INDEP"] + HIST_MODELS
ROI_MODELS = ["B1_ST", "PRIOR_ST", "FULL_ST", "FULL_CLAYTON", "FULL_GUMBEL"]
MAKER_MODELS = ["B1_ST", "FULL_ST", "FULL_CLAYTON", "FULL_GUMBEL"]


def log(msg):
    print(f"[{STUDY} {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m65 = load_mod("m65_fbq467", RUN / "fbq465_ncaab_alt_gameline_maker_execution_frontier.py")
m61 = load_mod("m61_fbq467", RUN / "fbq461_fbq457_c2_cross_league_student_t_alt_game_lines.py")
ms = load_mod("ms_fbq467", RUN / "maker_fill_simulator.py")


# ---------------------------------------------------------------------------
# Small numeric / bootstrap utilities
# ---------------------------------------------------------------------------
def _num(x):
    return pd.to_numeric(x, errors="coerce").astype(float)


def kalshi_fee(price, rate=TAKER):
    p = np.asarray(price, float)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    return codes.astype(np.int64), len(uniq)


def _make_W(codes, C, B, seed):
    rng = np.random.default_rng(int(seed))
    return rng.multinomial(C, np.ones(C, dtype=float) / C, size=B).astype(np.float32)


_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 104729 * _SEED_CTR[0]


def _cluster_sums(M, codes, C):
    M = np.asarray(M, float)
    if M.ndim == 1:
        M = M[:, None]
    out = np.zeros((C, M.shape[1]), dtype=float)
    for k in range(M.shape[1]):
        out[:, k] = np.bincount(codes, weights=M[:, k], minlength=C)
    return out


def _summ_draws(draws, point):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 10:
        return dict(ci=[None, None], p_value=1.0, n_boot=int(len(d)))
    lo = float(np.percentile(d, 2.5)); hi = float(np.percentile(d, 97.5))
    p_lo = (float(np.sum(d <= 0.0)) + 1.0) / (len(d) + 1.0)
    p_hi = (float(np.sum(d >= 0.0)) + 1.0) / (len(d) + 1.0)
    p = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return dict(ci=[lo, hi], p_value=p, n_boot=int(len(d)))


# ---------------------------------------------------------------------------
# Copula layer (Gaussian / Student-t / Clayton / Gumbel)
# ---------------------------------------------------------------------------
_GL_X, _GL_W = np.polynomial.legendre.leggauss(40)
_GL_U = 0.5 * (_GL_X + 1.0)
_GL_WT = 0.5 * _GL_W


def cop_cdf(u, v, family, param):
    u = np.clip(np.asarray(u, float), 1e-7, 1 - 1e-7)
    v = np.clip(np.asarray(v, float), 1e-7, 1 - 1e-7)
    if family == "gaussian":
        rho = float(param["rho"])
        if abs(rho) < 1e-8:
            return u * v
        u_arr = np.atleast_1d(u); v_arr = np.atleast_1d(v)
        y0 = norm.ppf(v_arr)
        q = u_arr[:, None] * _GL_U[None, :]
        x = norm.ppf(np.clip(q, 1e-12, 1 - 1e-12))
        cond = norm.cdf((y0[:, None] - rho * x) / math.sqrt(max(1e-9, 1.0 - rho * rho)))
        out = u_arr * (cond @ _GL_WT)
        out = np.clip(out, 0.0, np.minimum(u_arr, v_arr))
        return out if np.ndim(u) > 0 else float(out[0])
    if family == "student_t":
        rho = float(param["rho"]); nu = float(param["nu"])
        if abs(rho) < 1e-8:
            return u * v
        x0 = tdist.ppf(u, nu); y0 = tdist.ppf(v, nu)
        # integrate over q in [0, u]: x = t_nu^{-1}(q)
        q = u[:, None] * _GL_U[None, :] if np.ndim(u) > 0 else np.array([[float(u) * k for k in _GL_U]])
        x = tdist.ppf(np.clip(q, 1e-12, 1 - 1e-12), nu)
        denom = np.sqrt(max(1e-9, 1.0 - rho * rho) * (nu + x * x) / (nu + 1.0))
        cond = tdist.cdf((y0[:, None] - rho * x) / denom, nu + 1.0)
        out = u * (cond @ _GL_WT)
        return np.clip(out, 0.0, np.minimum(u, v))
    if family == "clayton":
        th = max(1e-4, float(param["theta"]))
        lu = -th * np.log(u); lv = -th * np.log(v)
        m = np.maximum(lu, lv)
        # A = exp(lu)+exp(lv)-1
        with np.errstate(over="ignore", invalid="ignore"):
            a = np.exp(lu - m) + np.exp(lv - m) - np.exp(-m)
            logA = m + np.log(np.clip(a, 1e-120, None))
            out = np.exp(-logA / th)
        return np.clip(out, 0.0, np.minimum(u, v))
    if family == "gumbel":
        th = max(1.00001, float(param["theta"]))
        a = -np.log(u); b = -np.log(v)
        A = a ** th + b ** th
        out = np.exp(-(A ** (1.0 / th)))
        return np.clip(out, 0.0, np.minimum(u, v))
    raise ValueError(family)


def cop_logpdf(u, v, family, param):
    u = np.clip(np.asarray(u, float), 1e-6, 1 - 1e-6)
    v = np.clip(np.asarray(v, float), 1e-6, 1 - 1e-6)
    if family == "gaussian":
        rho = float(np.clip(param["rho"], -0.98, 0.98))
        x = norm.ppf(u); y = norm.ppf(v)
        if abs(rho) < 1e-8:
            return np.zeros_like(u)
        om = 1.0 - rho * rho
        return (-0.5 * math.log(om)
                - (rho * rho * (x * x + y * y) - 2.0 * rho * x * y) / (2.0 * om))
    if family == "student_t":
        rho = float(np.clip(param["rho"], -0.98, 0.98)); nu = float(param["nu"])
        x = tdist.ppf(u, nu); y = tdist.ppf(v, nu)
        om = 1.0 - rho * rho
        quad = (x * x + y * y - 2.0 * rho * x * y) / (nu * om)
        logc = (gammaln((nu + 2.0) / 2.0) + gammaln(nu / 2.0)
                - 2.0 * gammaln((nu + 1.0) / 2.0)
                - 0.5 * math.log(om)
                - ((nu + 2.0) / 2.0) * np.log1p(quad)
                + ((nu + 1.0) / 2.0) * (np.log1p(x * x / nu) + np.log1p(y * y / nu)))
        return logc
    if family == "clayton":
        th = max(1e-4, float(param["theta"]))
        lu = -th * np.log(u); lv = -th * np.log(v)
        m = np.maximum(lu, lv)
        with np.errstate(over="ignore", invalid="ignore"):
            a = np.exp(lu - m) + np.exp(lv - m) - np.exp(-m)
            logA = m + np.log(np.clip(a, 1e-120, None))
        return (math.log1p(th) - (1.0 + th) * (np.log(u) + np.log(v))
                - (2.0 + 1.0 / th) * logA)
    if family == "gumbel":
        th = max(1.00001, float(param["theta"]))
        a = -np.log(u); b = -np.log(v)
        A = a ** th + b ** th
        Alexp = A ** (1.0 / th)
        with np.errstate(divide="ignore", invalid="ignore"):
            logc = (-Alexp - np.log(u) - np.log(v)
                    + (th - 1.0) * (np.log(a) + np.log(b))
                    + (1.0 / th - 2.0) * np.log(A)
                    + np.log(np.clip(Alexp + th - 1.0, 1e-12, None)))
        return logc
    raise ValueError(family)


def cop_tail_dep(family, param):
    if family == "gaussian":
        return dict(lam_lower=0.0, lam_upper=0.0)
    if family == "student_t":
        nu = float(param["nu"]); rho = float(np.clip(param["rho"], -0.999, 0.999))
        lam = float(2.0 * tdist.cdf(-math.sqrt((nu + 1.0) * (1.0 - rho) / (1.0 + rho)), nu + 1.0))
        return dict(lam_lower=lam, lam_upper=lam)
    if family == "clayton":
        th = max(1e-4, float(param["theta"]))
        return dict(lam_lower=float(2.0 ** (-1.0 / th)), lam_upper=0.0)
    if family == "gumbel":
        th = max(1.00001, float(param["theta"]))
        return dict(lam_lower=0.0, lam_upper=float(2.0 - 2.0 ** (1.0 / th)))
    return {}


def fit_copula(u, v, family):
    u = np.clip(np.asarray(u, float), 1e-6, 1 - 1e-6)
    v = np.clip(np.asarray(v, float), 1e-6, 1 - 1e-6)
    n = len(u)
    if family == "gaussian":
        def obj(r):
            return -float(cop_logpdf(u, v, "gaussian", dict(rho=r)).sum())
        res = minimize(lambda x: obj(x[0]), [0.1], method="L-BFGS-B", bounds=[(-0.95, 0.95)])
        rho = float(np.clip(res.x[0], -0.95, 0.95))
        param = dict(rho=rho)
        nll = obj(rho)
    elif family == "student_t":
        best = (1e99, None)
        for nu in [3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 25.0, 40.0]:
            def obj_r(r):
                return -float(cop_logpdf(u, v, "student_t", dict(rho=r, nu=nu)).sum())
            res = minimize(lambda x: obj_r(x[0]), [0.1], method="L-BFGS-B", bounds=[(-0.95, 0.95)])
            rho = float(np.clip(res.x[0], -0.95, 0.95))
            nll_v = obj_r(rho)
            if nll_v < best[0]:
                best = (nll_v, dict(rho=rho, nu=float(nu)))
        nll, param = best
    elif family == "clayton":
        def obj_t(th):
            return -float(cop_logpdf(u, v, "clayton", dict(theta=th)).sum())
        res = minimize(lambda x: obj_t(x[0]), [0.5], method="L-BFGS-B", bounds=[(0.02, 15.0)])
        th = float(res.x[0]); param = dict(theta=th); nll = obj_t(th)
    elif family == "gumbel":
        def obj_t(th):
            return -float(cop_logpdf(u, v, "gumbel", dict(theta=th)).sum())
        res = minimize(lambda x: obj_t(x[0]), [1.3], method="L-BFGS-B", bounds=[(1.001, 15.0)])
        th = float(res.x[0]); param = dict(theta=th); nll = obj_t(th)
    else:
        raise ValueError(family)
    td = cop_tail_dep(family, param)
    return dict(family=family, param=param, nll=float(nll), n=int(n), **td)


# ---------------------------------------------------------------------------
# Creative t2735u PBP / DuckDB-derived variables
# ---------------------------------------------------------------------------
NC_CREATIVE_FEATS = [
    "nc_foul_x_close", "nc_foul_x_trail_late", "nc_blowout_slow_under",
    "nc_blowout_bench", "nc_lead_vol_foul", "nc_paint_foul", "nc_fb_foul",
    "nc_tov_foul", "nc_close_three_over", "nc_close_pace_over", "nc_blowout_x_spread_x",
]
NBA_CREATIVE_FEATS = [
    "nba_garbage_rate", "nba_close_foul", "nba_blowout_bench", "nba_blowout_garbage",
    "nba_close_starter", "nba_lead_starter", "nba_comeback_x", "nba_blown_x",
    "nba_trail_x_fta", "nba_pf_x_pace", "nba_bench_x_pace", "nba_garbage_x_pace",
    "nba_blowout_x_spread", "nba_close_x_spread",
]


def add_nc_creative(df):
    df = df.copy()
    n = len(df)
    def g(c, default=np.nan):
        if c in df.columns:
            return pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        return np.full(n, default, dtype=float)
    pace = g("pace"); close = g("close_rate"); blow = g("blowout_rate")
    three = g("three_pa_rate"); fta = g("fta_rate"); fouls = g("fouls_poss")
    tov = g("tov_rate"); paint = g("paint_rate"); fb = g("fb_rate")
    lead = g("lead_changes"); abs_sp = g("abs_spread"); msd = g("margin_sd")
    df["nc_foul_x_close"] = close * fouls
    df["nc_foul_x_trail_late"] = close * fta * pace
    df["nc_blowout_slow_under"] = blow * (1.0 - pace / 70.0)
    df["nc_blowout_bench"] = blow * msd
    df["nc_lead_vol_foul"] = (lead / 10.0) * fouls
    df["nc_paint_foul"] = paint * fouls
    df["nc_fb_foul"] = fb * fouls
    df["nc_tov_foul"] = tov * fouls
    df["nc_close_three_over"] = close * three
    df["nc_close_pace_over"] = close * pace
    df["nc_blowout_x_spread_x"] = blow * abs_sp
    return df


NBA_PBP_BASE = ["garbage_secs", "q4_trail_starter_min", "q4_close_starter_min",
                "q4_lead_starter_min", "bench_min", "bench_share", "secs_trail10",
                "blowout_game", "close_game", "comeback", "blown_lead", "fta_drawn",
                "pf", "pace"]


def _nba_creative_from_pbp(gm, hcols, acols, abs_sp):
    def avg(k):
        return 0.5 * (np.asarray(hcols[k], float) + np.asarray(acols[k], float))
    out = {}
    out["nba_garbage_rate"] = avg("garbage_secs") / 60.0
    out["nba_close_foul"] = avg("close_game") * avg("q4_trail_starter_min")
    out["nba_blowout_bench"] = avg("blowout_game") * avg("bench_share")
    out["nba_blowout_garbage"] = avg("blowout_game") * avg("garbage_secs") / 60.0
    out["nba_close_starter"] = avg("close_game") * avg("q4_close_starter_min")
    out["nba_lead_starter"] = avg("close_game") * avg("q4_lead_starter_min")
    out["nba_comeback_x"] = avg("comeback") * avg("secs_trail10") / 600.0
    out["nba_blown_x"] = avg("blown_lead") * avg("q4_trail_starter_min")
    out["nba_trail_x_fta"] = avg("secs_trail10") / 600.0 * avg("fta_drawn")
    out["nba_pf_x_pace"] = avg("pf") * avg("pace") / 100.0
    out["nba_bench_x_pace"] = avg("bench_min") * avg("pace") / 100.0
    out["nba_garbage_x_pace"] = avg("garbage_secs") / 60.0 * avg("pace") / 100.0
    out["nba_blowout_x_spread"] = avg("blowout_game") * np.abs(abs_sp) / 10.0
    out["nba_close_x_spread"] = avg("close_game") * np.abs(abs_sp) / 10.0
    return out


def add_nba_creative_hist(gm, tb):
    gm = gm.copy()
    need = [c for c in NBA_PBP_BASE if c in tb.columns]
    tb2 = tb[tb["season"].isin([2023, 2024, 2025])].copy()
    tb2["date_s"] = tb2["date"].astype(str)
    tb2 = tb2.sort_values(["team", "season", "date_s", "gid"]).reset_index(drop=True)
    g = tb2.groupby(["team", "season"], sort=False)
    roll_cols = []
    for c in need:
        col = "pbp_" + c
        tb2[col] = g[c].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
        roll_cols.append(col)
    tb2["gid"] = tb2["gid"].astype(str)
    gm["gid_s"] = gm["gid"].astype(str)
    h = tb2[["gid", "team"] + roll_cols].rename(
        columns={c: c + "_h" for c in roll_cols} | {"team": "home_team"}).rename(columns={"gid": "gid_s"})
    a = tb2[["gid", "team"] + roll_cols].rename(
        columns={c: c + "_a" for c in roll_cols} | {"team": "away_team"}).rename(columns={"gid": "gid_s"})
    gm = gm.merge(h, on=["gid_s", "home_team"], how="left")
    gm = gm.merge(a, on=["gid_s", "away_team"], how="left")
    hcols = {c: gm.get(c + "_h", pd.Series(np.nan, index=gm.index)).to_numpy(float) for c in need}
    acols = {c: gm.get(c + "_a", pd.Series(np.nan, index=gm.index)).to_numpy(float) for c in need}
    abs_sp = pd.to_numeric(gm["spread_line"], errors="coerce").to_numpy(float)
    feats = _nba_creative_from_pbp(gm, hcols, acols, abs_sp)
    for k, v in feats.items():
        gm[k] = v
    return gm.drop(columns=["gid_s"] + [c for c in gm.columns if c.startswith("pbp_")])


def add_nba_creative_f3(gm, tb):
    gm = gm.copy()
    need = [c for c in NBA_PBP_BASE if c in tb.columns]
    tb2 = tb[tb["season"] == 2025].copy()
    tb2["date_s"] = tb2["date"].astype(str)
    tb2 = tb2.sort_values(["team", "date_s", "gid"])
    last10 = tb2.groupby("team").tail(10).groupby("team")[need].mean()
    hcols = {}; acols = {}
    for c in need:
        mp_h = gm["home_team"].astype(str).str.upper().map(last10[c]).to_numpy(float)
        mp_a = gm["away_team"].astype(str).str.upper().map(last10[c]).to_numpy(float)
        hcols[c] = mp_h; acols[c] = mp_a
    abs_sp = pd.to_numeric(gm.get("spread_line", pd.Series(np.nan, index=gm.index)), errors="coerce").to_numpy(float)
    feats = _nba_creative_from_pbp(gm, hcols, acols, abs_sp)
    for k, v in feats.items():
        gm[k] = v
    return gm


# ---------------------------------------------------------------------------
# Historical datasets
# ---------------------------------------------------------------------------
def build_hist_datasets():
    log("building NCAAB historical dataset via FBQ-465 ...")
    nc, rv_audit = m65.build_ncaab_dataset()
    nc = add_nc_creative(nc)
    log(f"  NCAAB rows={len(nc):,} seasons={nc['season_label'].value_counts().to_dict()}")
    log("building NBA historical dataset via FBQ-461 + PBP creative features ...")
    nba = m61.build_nba_hist_raw()
    nba = m61.finalize_nba(nba)
    tb = pd.read_pickle(NBA_TEAM_GAMES)
    nba = add_nba_creative_hist(nba, tb)
    nba["y_fav"] = nba["y_mar"].to_numpy(float) * np.where(
        pd.to_numeric(nba["spread_line"], errors="coerce").to_numpy(float) < 0, 1.0, -1.0)
    nc["y_fav"] = nc["y_mar"].to_numpy(float) * np.where(
        pd.to_numeric(nc["spread_line"], errors="coerce").to_numpy(float) < 0, 1.0, -1.0)
    log(f"  NBA rows={len(nba):,} seasons={nba['season_label'].value_counts().to_dict()}")
    # real-vig audit of fs_parlay_legs for NBA/NCAAB (no ROI from translated_main_fair)
    audit = {}
    try:
        con = duckdb.connect()
        ps = con.execute(f"""
            SELECT sport, price_source, count(*) n,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{LEGS_PATH}')
            WHERE upper(sport) IN ('NBA','NCAAB')
            GROUP BY 1,2 ORDER BY n DESC
        """).df().to_dict("records")
        con.close()
        audit["fs_parlay_legs_price_source"] = ps
        audit["translated_main_fair_rows_used"] = 0
        audit["note"] = ("Historical game lines anchored on cbb closing_lines (NCAAB explicit close) and "
                         "ESPN closing lines (NBA); ZERO fs_parlay_legs translated_main_fair rows used. "
                         "F3 uses real Kalshi leg asks only (spread<=0.05, exact ceil fees).")
    except Exception as e:
        audit = {"error": str(e), "translated_main_fair_rows_used": 0}
    audit["ncaab_audit"] = rv_audit if isinstance(rv_audit, dict) else {}
    return {"NCAAB": nc, "NBA": nba}, audit


# ---------------------------------------------------------------------------
# Feature specs + marginal fits
# ---------------------------------------------------------------------------
def get_specs(sport):
    if sport == "NCAAB":
        prior = list(dict.fromkeys(m65.FEAT_PRIOR))
        t27 = list(dict.fromkeys(list(m65.T2735U_FEATURES) + NC_CREATIVE_FEATS))
        full = list(dict.fromkeys(list(m65.FEAT_FULL) + NC_CREATIVE_FEATS))
    else:
        prior = list(dict.fromkeys(m61.FEAT_NBA_PRIOR))
        t27 = list(dict.fromkeys(list(m61.T2735U_NBA) + NBA_CREATIVE_FEATS))
        full = list(dict.fromkeys(list(m61.FEAT_NBA_FULL) + NBA_CREATIVE_FEATS))
    return [("PRIOR_FBQ457", prior), ("T2735U_NEW", t27), ("FULL", full)]


def fit_marginals(tr, sport):
    specs = get_specs(sport)
    out = {}
    for market, ycol in [("spread", "y_fav"), ("total", "y_tot")]:
        b1 = m65.fit_spec_train(tr, "B1_CONST", [], ycol)
        d = {"B1_CONST": b1}
        for name, cols in specs:
            d[name] = m65.fit_spec_train(tr, name, cols, ycol)
        out[market] = d
    return out


def fit_copulas_from_train(tr, fits, sport):
    # transform train residuals with each spec's marginals
    out = {}
    yF = pd.to_numeric(tr["y_fav"], errors="coerce").to_numpy(float)
    yT = pd.to_numeric(tr["y_tot"], errors="coerce").to_numpy(float)
    ok = np.isfinite(yF) & np.isfinite(yT)
    tr2 = tr.loc[ok].copy(); yF = yF[ok]; yT = yT[ok]
    for spec in FIT_SPECS:
        fitM = fits["spread"][spec]; fitT = fits["total"][spec]
        sigM = np.maximum(m65.predict_sig(fitM, tr2), 1e-6)
        sigT = np.maximum(m65.predict_sig(fitT, tr2), 1e-6)
        u = np.clip(tdist.cdf(yF / sigM, fitM["df"]), 1e-6, 1 - 1e-6)
        v = np.clip(tdist.cdf(yT / sigT, fitT["df"]), 1e-6, 1 - 1e-6)
        out[spec] = {}
        for fam in COPS_FOR_SPEC[spec]:
            out[spec][fam] = fit_copula(u, v, fam)
    return out


def spec_model_map():
    # model name -> (spec, family or 'indep')
    return {
        "B1_INDEP": ("B1_CONST", "indep"),
        "B1_ST": ("B1_CONST", "student_t"),
        "B1_CLAYTON": ("B1_CONST", "clayton"),
        "B1_GUMBEL": ("B1_CONST", "gumbel"),
        "PRIOR_INDEP": ("PRIOR_FBQ457", "indep"),
        "PRIOR_ST": ("PRIOR_FBQ457", "student_t"),
        "T2735U_ST": ("T2735U_NEW", "student_t"),
        "FULL_INDEP": ("FULL", "indep"),
        "FULL_ST": ("FULL", "student_t"),
        "FULL_CLAYTON": ("FULL", "clayton"),
        "FULL_GUMBEL": ("FULL", "gumbel"),
    }


SPEC_MODEL_MAP = spec_model_map()


def pair_joint_probs(u, v, sideA, sideB, family, param):
    """u=F_M(a), v=F_T(b); side in {'yes','no'}; return joint P."""
    if family == "indep":
        pA = (1.0 - u) if sideA == "yes" else u
        pB = (1.0 - v) if sideB == "yes" else v
        return pA * pB
    C = cop_cdf(u, v, family, param)
    if sideA == "yes" and sideB == "yes":
        out = 1.0 - u - v + C
    elif sideA == "no" and sideB == "no":
        out = C
    elif sideA == "yes" and sideB == "no":
        out = v - C
    else:  # no, yes
        out = u - C
    pA = (1.0 - u) if sideA == "yes" else u
    pB = (1.0 - v) if sideB == "yes" else v
    lo = np.maximum(0.0, pA + pB - 1.0)
    hi = np.minimum(pA, pB)
    return np.clip(out, lo, hi)


# ---------------------------------------------------------------------------
# Historical pair tests
# ---------------------------------------------------------------------------
TESTS = []


def _add_test(**rec):
    TESTS.append(rec)


def run_hist(games_by_sport):
    log("=== Historical OOS pair-copula tests F1/F2 (6 cells; vs B1_INDEP) ===")
    hist_fits = []
    hist_scores = []
    for sport, games in games_by_sport.items():
        for fold in FOLDS:
            fname = fold["name"]
            tr = games[games["season_label"].isin(fold["train"])].copy()
            te = games[games["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip {sport} {fname} train={len(tr)} test={len(te)}")
                continue
            fits = fit_marginals(tr, sport)
            cops = fit_copulas_from_train(tr, fits, sport)
            for spec in FIT_SPECS:
                for fam, pf in cops[spec].items():
                    hist_fits.append(dict(sport=sport, fold=fname, spec=spec, market="pair_copula",
                                          family=fam, param=pf["param"], nll=pf["nll"],
                                          lam_lower=pf["lam_lower"], lam_upper=pf["lam_upper"],
                                          n_train=int(pf["n"])))
            for market in ["spread", "total"]:
                for spec in FIT_SPECS:
                    fo = fits[market][spec]
                    sig = m65.predict_sig(fo, te)
                    hist_fits.append(dict(sport=sport, fold=fname, spec=spec, market=market,
                                          family="marginal_t", df=float(fo["df"]),
                                          sigma_mean=float(np.mean(sig)),
                                          sigma_const=float(fo["sigma_const"]),
                                          n_train=int(fo["n_train"]),
                                          ycol=("y_fav" if market == "spread" else "y_tot"),
                                          realized_sd=float(np.nanstd(te["y_fav" if market == "spread" else "y_tot"].to_numpy(float)))))
            # precompute test marginal sigmas / dfs for specs
            sigM = {}; sigT = {}; dfM = {}; dfT = {}
            for spec in FIT_SPECS:
                fitM = fits["spread"][spec]; fitT = fits["total"][spec]
                sigM[spec] = np.maximum(m65.predict_sig(fitM, te), 1e-6)
                sigT[spec] = np.maximum(m65.predict_sig(fitT, te), 1e-6)
                dfM[spec] = float(fitM["df"]); dfT[spec] = float(fitT["df"])
            yF = pd.to_numeric(te["y_fav"], errors="coerce").to_numpy(float)
            yT = pd.to_numeric(te["y_tot"], errors="coerce").to_numpy(float)
            ok = np.isfinite(yF) & np.isfinite(yT)
            te = te.loc[ok].reset_index(drop=True); yF = yF[ok]; yT = yT[ok]
            if len(te) < 50:
                continue
            gid_arr = te["gid"].astype(str).to_numpy() if "gid" in te.columns else te["game_id"].astype(str).to_numpy()
            date_arr = (te["date"].astype(str).to_numpy() if "date" in te.columns
                        else te["game_day"].astype(str).str[:10].to_numpy())
            for cell, sideA, a, sideB, b, _desc in CELLS:
                # outcomes
                yA = (yF > a) if sideA == "yes" else (yF <= a)
                yB = (yT > b) if sideB == "yes" else (yT <= b)
                ypair = (yA & yB).astype(float)
                probs = {}
                for model in HIST_MODELS + ["B1_INDEP"]:
                    if model in probs:
                        continue
                    spec, fam = SPEC_MODEL_MAP[model]
                    u = np.clip(tdist.cdf(a / sigM[spec], dfM[spec]), 1e-7, 1 - 1e-7)
                    v = np.clip(tdist.cdf(b / sigT[spec], dfT[spec]), 1e-7, 1 - 1e-7)
                    if fam == "indep":
                        p = pair_joint_probs(u, v, sideA, sideB, "indep", None)
                    else:
                        p = pair_joint_probs(u, v, sideA, sideB, fam, cops[spec][fam]["param"])
                    probs[model] = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
                pbase = probs["B1_INDEP"]
                for cl_name, clv in [("gid", gid_arr), ("date", date_arr)]:
                    codes, C = _factorize(clv)
                    if C < 2:
                        continue
                    W = _make_W(codes, C, B_BOOT, next_seed())
                    cnts = np.bincount(codes, minlength=C).astype(float)
                    den = W @ cnts
                    delta_cols = []; meta = []
                    for metric in ["brier", "logloss"]:
                        lb = (pbase - ypair) ** 2 if metric == "brier" else _ll(pbase, ypair)
                        for model in HIST_MODELS:
                            pm = probs[model]
                            lm = (pm - ypair) ** 2 if metric == "brier" else _ll(pm, ypair)
                            delta_cols.append(lm - lb)
                            meta.append((metric, model, float(lb.mean()), float(lm.mean())))
                    Pc = _cluster_sums(np.column_stack(delta_cols), codes, C)
                    draws_all = (W @ Pc) / np.maximum(den[:, None], 1.0)
                    pts = np.column_stack(delta_cols).mean(axis=0)
                    for j, (metric, model, bl, ml) in enumerate(meta):
                        sm = _summ_draws(draws_all[:, j], pts[j])
                        rec = dict(
                            id=f"HIST|{sport}|{cell}|{model}|{fname}|{metric}|{cl_name}",
                            part="hist", family="copula_hist_score", kind="score",
                            fold=fname, sport=sport, cell=cell, group=model, market="pair",
                            metric=metric, band="all", cluster=cl_name, baseline="B1_INDEP",
                            n=int(len(te)), n_games=int(pd.Series(gid_arr).nunique()),
                            delta=float(pts[j]), ci=sm["ci"], p_value=sm["p_value"],
                            base_loss=bl, model_loss=ml, n_clusters=int(C),
                            side_a=sideA, threshold_a=a, side_b=sideB, threshold_b=b,
                            status="ok")
                        TESTS.append(rec); hist_scores.append(rec)
                    # tail bust: model top-quartile high-probability pair subset vs B1 all
                    # (B1_INDEP probability is constant within a cell, so B1 has no dispersion to rank)
                    for model in TAIL_MODELS:
                        pm = probs[model]
                        thr = float(np.quantile(pm, 0.75))
                        sel_m = pm >= thr
                        if int(sel_m.sum()) < MIN_CELL_N:
                            continue
                        sel_b = np.ones(len(ypair), dtype=bool)
                        Yc_b = np.bincount(codes, weights=ypair, minlength=C)
                        Nc_b = np.bincount(codes, weights=np.ones(len(ypair), dtype=float), minlength=C)
                        Yc_m = np.bincount(codes, weights=np.where(sel_m, ypair, 0.0), minlength=C)
                        Nc_m = np.bincount(codes, weights=sel_m.astype(float), minlength=C)
                        with np.errstate(divide="ignore", invalid="ignore"):
                            draw_yb = (W @ Yc_b) / np.where((W @ Nc_b) > 0, W @ Nc_b, np.nan)
                            draw_ym = (W @ Yc_m) / np.where((W @ Nc_m) > 0, W @ Nc_m, np.nan)
                        draws = draw_yb - draw_ym
                        pt = float(ypair.mean() - ypair[sel_m].mean())
                        sm = _summ_draws(draws, pt)
                        rec = dict(
                            id=f"TAIL|{sport}|{cell}|{model}|{fname}|top25_model|{cl_name}",
                            part="hist", family="tail_bust", kind="tail_bust",
                            fold=fname, sport=sport, cell=cell, group=model,
                            market="pair", metric="tail_bust", band="top25_model_vs_B1all",
                            cluster=cl_name, baseline="B1_INDEP",
                            n=int(sel_m.sum() + len(ypair)),
                            n_sel_model=int(sel_m.sum()), n_sel_b1=int(len(ypair)),
                            model_threshold=thr,
                            delta=pt, ci=sm["ci"], p_value=sm["p_value"],
                            base_bust=float(1.0 - ypair.mean()),
                            model_bust=float(1.0 - ypair[sel_m].mean()),
                            n_clusters=int(C), status="ok")
                        TESTS.append(rec)
            log(f"  hist {sport} {fname}: n_train={len(tr)} n_test={len(te)} tests={len(TESTS)}")
    return dict(fits=hist_fits, n_score_tests=len(hist_scores))


def dependence_diagnostics(games_by_sport):
    out = {}
    for sport, games in games_by_sport.items():
        g = games[np.isfinite(games["y_fav"]) & np.isfinite(games["y_tot"])]
        ym = g["y_fav"].to_numpy(float); yt = g["y_tot"].to_numpy(float)
        d = dict(
            n=int(len(g)),
            pearson_r=float(np.corrcoef(ym, yt)[0, 1]) if len(g) > 2 else None,
            spearman_rho=float(pd.Series(ym).corr(pd.Series(yt), method="spearman")),
            sd_margin=float(np.std(ym)), sd_total=float(np.std(yt)),
        )
        for q in [0.75, 0.90]:
            qm_hi = np.quantile(ym, q); qt_hi = np.quantile(yt, q)
            qm_lo = np.quantile(ym, 1 - q); qt_lo = np.quantile(yt, 1 - q)
            p_hi = float(np.mean((ym > qm_hi) & (yt > qt_hi)))
            p_lo = float(np.mean((ym < qm_lo) & (yt < qt_lo)))
            base = (1 - q) ** 2
            d[f"q{q:.2f}"] = dict(p_hi_hi=p_hi, p_hi_indep=base, ratio_hi=p_hi / base if base > 0 else None,
                                  p_lo_lo=p_lo, p_lo_indep=base, ratio_lo=p_lo / base if base > 0 else None)
        # conditional total residual by favorite margin deciles
        try:
            dec = pd.qcut(ym, 10, labels=False, duplicates="drop")
            d["cond_mean_total_by_margin_decile"] = [float(yt[dec == k].mean()) for k in range(int(np.nanmax(dec)) + 1)]
        except Exception:
            d["cond_mean_total_by_margin_decile"] = []
        out[sport] = d
    return out


# ---------------------------------------------------------------------------
# F3 NCAAB mapping (all real Kalshi tickers, outcomes from cbb scores)
# ---------------------------------------------------------------------------
def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def _team_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.8


def _norm_team(s):
    s = str(s).lower().replace(" st.", " state").replace(" st ", " state")
    return re.sub(r"[^a-z0-9]", "", s)


def build_f3_ncaab_all(nc_games, target=30.0):
    log(f"building full F3 NCAAB real-ask ticker panel (T-{target:g} snapshot, all tickers, cbb outcomes) ...")
    f3 = m65.load_f3_all()
    pan = f3["panel"].copy()
    pan["sd"] = pan["sd"].astype(str)
    pan = pan[~pan["sd"].isin(NOV_EXCL)].copy()
    pan["dist"] = (pd.to_numeric(pan["minutes_to_tip"], errors="coerce") - float(target)).abs()
    pan = pan.sort_values(["ticker", "side", "dist", "minutes_to_tip"],
                          ascending=[True, True, True, False], kind="mergesort")
    first = pan.drop_duplicates(["ticker", "side"], keep="first")
    qdf = first.groupby(["ticker", "series"], as_index=False).agg(
        title=("kalshi_title", "max"), line=("line", "max"), gid=("gid", "max"),
        sd=("sd", "max"), snapshot_ts=("snapshot_ts_utc", "max"),
        mtt=("minutes_to_tip", "max"), yb=("yes_bid", "max"), ya=("yes_ask", "max"),
        nb=("no_bid", "max"), na=("no_ask", "max"))
    for c in ["line", "yb", "ya", "nb", "na"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]; qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)
              & qdf["line"].notna()].copy()
    qdf["N"] = np.round(qdf["line"] + 0.5)
    qdf["team_code"] = qdf["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    # map gids to cbb 2026-27 games (copied from FBQ-465, no result filter)
    cg = nc_games[nc_games["season_label"] == "2026-27"].copy()
    cg["game_id"] = cg["game_id"].astype(str)
    cg["date"] = cg["date"].astype(str).str[:10]
    cg["dt"] = pd.to_datetime(cg["date"], errors="coerce")
    cg["dtok"] = "26" + cg["dt"].dt.strftime("%b").str.upper() + cg["dt"].dt.strftime("%d")
    cg["h_n"] = cg["home_name"].map(_norm_team)
    cg["a_n"] = cg["away_name"].map(_norm_team)
    bytok = {k: v for k, v in cg.groupby("dtok", sort=False)}
    ts_cache = {}

    def tsim_cached(a, b):
        key = (a, b)
        if key not in ts_cache:
            ts_cache[key] = _team_sim(a, b)
        return ts_cache[key]

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h), _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gid, zz in qdf.groupby("gid", sort=False):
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
                sc += 1.2 * max(tsim_cached(tt, str(r.h_n)), tsim_cached(tt, str(r.a_n)))
            if sc > best[0]:
                best = (sc, r)
        rows.append(dict(gid=gid, game_id=best[1].game_id if best[1] is not None else None,
                         match_score=float(best[0])))
    mp = pd.DataFrame(rows)
    z = qdf.merge(mp, on="gid", how="left")
    z = z[z["game_id"].notna() & (z["match_score"] >= 1.3)].copy()
    # feature columns from nc_games
    feat_cols_nc = [c for c in m65.FEAT_KEEP if c in nc_games.columns]
    gcols = list(dict.fromkeys(["game_id", "home_abbr", "away_abbr", "home_name", "away_name",
                                "home_score", "away_score", "total_line", "spread_line",
                                "home_id", "away_id"] + feat_cols_nc))
    z = z.merge(cg[gcols], on="game_id", how="left", suffixes=("", "_cbb"))
    z = z[z["home_score"].notna() & z["total_line"].notna()].copy()
    z["h_n"] = z["home_name"].map(_norm_team); z["a_n"] = z["away_name"].map(_norm_team)
    z["t_n"] = z["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    z["sh"] = [tsim_cached(a, b) for a, b in zip(z["t_n"], z["h_n"])]
    z["sa"] = [tsim_cached(a, b) for a, b in zip(z["t_n"], z["a_n"])]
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
    z["y_yes"] = val_yes.astype(float)
    res_map, n_res, res_dates = m65.load_results_map()
    z["result_res"] = z["ticker"].map(res_map)
    has_res = z["result_res"].notna()
    agree = None
    if has_res.any():
        agree = float((val_yes[has_res] == (z.loc[has_res, "result_res"] == "yes")).mean())
    z = add_nc_creative(z)
    stats = dict(n_legs=int(len(z)), n_games=int(z["game_id"].nunique()), n_dates=int(z["sd"].nunique()),
                 n_tickers=int(z["ticker"].nunique()),
                 outcome_agreement_vs_results=agree,
                 n_with_result=int(has_res.sum()),
                 date_min=str(z["sd"].min()), date_max=str(z["sd"].max()),
                 target_minutes_to_tip=float(target),
                 mapping_gids_total=int(mp["gid"].nunique()),
                 mapping_gids_mapped=int((mp["match_score"] >= 1.3).sum()))
    log(f"  F3 NCAAB all-ticker panel: legs={stats['n_legs']:,} games={stats['n_games']} "
        f"dates={stats['n_dates']} agreement={agree}")
    return z, stats


def build_f3_nba_all(tb):
    log("building F3 NBA real-ask panel via FBQ-461 box JSON mapper ...")
    f3p = m61.load_f3_panel()
    q = f3p["qdf"].copy()
    qn = q[q["sport"].astype(str).str.upper() == "NBA"].copy()
    qn = qn[qn["series"].isin(["KXNBASPREAD", "KXNBATOTAL"])].copy()
    raw = m61.build_f3_nba_raw()
    minfo = m61.f3_market_info(qn)
    gm_f3, stats_map = m61.build_f3_mapped("NBA", qn, raw, minfo, m61.finalize_nba)
    if gm_f3 is None or not len(gm_f3):
        return pd.DataFrame(), dict(n_legs=0, n_games=0, n_dates=0)
    gm_f3 = add_nba_creative_f3(gm_f3, tb)
    legs = m61.build_f3_legs("NBA", qn, gm_f3)
    if not len(legs):
        return legs, dict(n_legs=0, n_games=0, n_dates=0)
    legs["sd"] = legs["date"].astype(str)
    legs = legs[~legs["sd"].isin(NOV_EXCL)].copy()
    if "res_agree" in legs.columns:
        agree = float(pd.Series(legs["res_agree"]).dropna().mean()) if legs["res_agree"].notna().any() else None
        n_with = int(legs["res_agree"].notna().sum())
    else:
        agree = None; n_with = 0
    stats = dict(n_legs=int(len(legs)), n_games=int(legs["gk"].nunique()),
                 n_dates=int(legs["sd"].nunique()), n_tickers=int(legs["ticker"].nunique()),
                 outcome_agreement_vs_results=agree, n_with_result=n_with,
                 date_min=str(legs["sd"].min()), date_max=str(legs["sd"].max()),
                 **stats_map)
    log(f"  F3 NBA panel: legs={stats['n_legs']:,} games={stats['n_games']} dates={stats['n_dates']} agreement={agree}")
    return legs, stats


def build_f3_nba_target(tb, target=150.0):
    """Build NBA F3 panel at a target minutes-to-tip snapshot (for causal maker timing)."""
    log(f"building F3 NBA real-ask panel at T-{target:g} from quote_time_log ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    try:
        qdf = con.execute(f"""
            WITH base AS (
                SELECT ticker, series, sport, kalshi_title, line, game_key, snapshot_ts_utc,
                       game_start_utc, minutes_to_tip, side, yes_bid, yes_ask, no_bid, no_ask,
                       ask_valid, pregame,
                       CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                       row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-{float(target)}),
                                                              minutes_to_tip DESC, snapshot_ts_utc) rn
                FROM read_parquet({farr}, union_by_name=True)
                WHERE series IN ('KXNBASPREAD','KXNBATOTAL') AND pregame AND ask_valid
                  AND minutes_to_tip BETWEEN 5 AND 240
            )
            SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(line) line,
                   max(game_key) gk, max(sd) sd, max(snapshot_ts_utc) snapshot_ts,
                   max(minutes_to_tip) mtt, max(yes_bid) yb, max(yes_ask) ya,
                   max(no_bid) nb, max(no_ask) na
            FROM base WHERE rn=1 GROUP BY ticker, series
        """).df()
    finally:
        con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[~qdf["sd"].isin(NOV_EXCL)].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]; qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    qdf["alt_flag"] = False
    qdf = qdf.sort_values(["series", "gk", "line", "ticker"]).reset_index(drop=True)
    if not len(qdf):
        return pd.DataFrame(), dict(n_legs=0, n_games=0, n_dates=0, target_minutes_to_tip=float(target))
    raw = m61.build_f3_nba_raw()
    minfo = m61.f3_market_info(qdf)
    gm_f3, stats_map = m61.build_f3_mapped("NBA", qdf, raw, minfo, m61.finalize_nba)
    if gm_f3 is None or not len(gm_f3):
        return pd.DataFrame(), dict(n_legs=0, n_games=0, n_dates=0, target_minutes_to_tip=float(target))
    gm_f3 = add_nba_creative_f3(gm_f3, tb)
    legs = m61.build_f3_legs("NBA", qdf, gm_f3)
    if not len(legs):
        return legs, dict(n_legs=0, n_games=0, n_dates=0, target_minutes_to_tip=float(target))
    legs["sd"] = legs["date"].astype(str)
    legs = legs[~legs["sd"].isin(NOV_EXCL)].copy()
    agree = None; n_with = 0
    if "res_agree" in legs.columns and legs["res_agree"].notna().any():
        agree = float(pd.Series(legs["res_agree"]).dropna().mean())
        n_with = int(legs["res_agree"].notna().sum())
    stats = dict(n_legs=int(len(legs)), n_games=int(legs["gk"].nunique()),
                 n_dates=int(legs["sd"].nunique()), n_tickers=int(legs["ticker"].nunique()),
                 outcome_agreement_vs_results=agree, n_with_result=n_with,
                 date_min=str(legs["sd"].min()), date_max=str(legs["sd"].max()),
                 target_minutes_to_tip=float(target), **stats_map)
    log(f"  F3 NBA T-{target:g} panel: legs={stats['n_legs']:,} games={stats['n_games']} dates={stats['n_dates']}")
    return legs, stats


# ---------------------------------------------------------------------------
# F3 pair construction
# ---------------------------------------------------------------------------
def prep_f3_legs_ncaab(z):
    d = z.copy()
    d["sport"] = "NCAAB"
    d["gk"] = d["gid"].astype(str)
    d["pair_gid"] = d["game_id"].astype(str)
    d["date"] = d["sd"].astype(str)
    d["is_home"] = d["is_home"].astype(bool)
    d["is_fav"] = (d["market"] == "spread") & (d["is_home"] == (pd.to_numeric(d["spread_line"], errors="coerce") < 0))
    d["delta_leg"] = pd.to_numeric(d["delta"], errors="coerce")
    return d


def prep_f3_legs_nba(legs):
    d = legs.copy()
    d["sport"] = "NBA"
    d["gk"] = d["gk"].astype(str)
    d["pair_gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str)
    d["is_home"] = ~d["away_side"].astype(bool)
    d["is_fav"] = (d["market"] == "spread") & (d["is_home"] == (pd.to_numeric(d["spread_line"], errors="coerce") < 0))
    d["delta_leg"] = pd.to_numeric(d["delta"], errors="coerce")
    d["spread_line"] = pd.to_numeric(d["spread_line"], errors="coerce")
    d["total_line"] = pd.to_numeric(d["total_line"], errors="coerce")
    return d


def build_f3_pairs(legs, sport, tol=2.0):
    """Build 6 same-game alt-spread x alt-total pair rows per game.
    Uses real Kalshi main lines (favorite rung with mid_yes closest 0.5) as anchors."""
    rows = []
    skipped = dict(no_total=0, no_spread=0, no_main=0)
    for gk, g in legs.groupby("gk", sort=False):
        tt = g[g["market"] == "total"]
        ss = g[(g["market"] == "spread") & g["is_fav"].astype(bool)]
        if not len(tt):
            skipped["no_total"] += 1; continue
        if not len(ss):
            skipped["no_spread"] += 1; continue
        tt = tt.assign(_dev=(pd.to_numeric(tt["mid_yes"], errors="coerce") - 0.5).abs())
        ss = ss.assign(_dev=(pd.to_numeric(ss["mid_yes"], errors="coerce") - 0.5).abs())
        tt = tt.sort_values(["_dev", "line", "ticker"], kind="mergesort")
        ss = ss.sort_values(["_dev", "line", "ticker"], kind="mergesort")
        main_t = float(tt["line"].iloc[0])
        main_s = float(ss["line"].iloc[0])
        if not (np.isfinite(main_t) and np.isfinite(main_s)):
            skipped["no_main"] += 1; continue
        tt = tt.copy(); ss = ss.copy()
        tt["delta_anchor"] = pd.to_numeric(tt["line"], errors="coerce") - main_t
        ss["delta_anchor"] = pd.to_numeric(ss["line"], errors="coerce") - main_s
        base = g.iloc[0]
        for cell, sideA, offA, sideB, offB, _desc in CELLS:
            # spread favorite rung closest to target offset
            sdiff = (ss["delta_anchor"] - offA).abs()
            if not len(sdiff) or float(sdiff.min()) > tol:
                continue
            sr = ss.loc[sdiff.idxmin()]
            tdiff = (tt["delta_anchor"] - offB).abs()
            if not len(tdiff) or float(tdiff.min()) > tol:
                continue
            tr_ = tt.loc[tdiff.idxmin()]
            # chosen leg prices/outcomes/mid probs
            def leg_pack(r, side):
                mid_yes = float(r["mid_yes"])
                y_yes = float(r["y_yes"])
                if side == "yes":
                    ask = float(r["ya"]); mid_side = mid_yes; hit = y_yes
                else:
                    ask = float(r["na"]); mid_side = 1.0 - mid_yes; hit = 1.0 - y_yes
                return ask, mid_side, hit
            s_ask, s_mid, s_hit = leg_pack(sr, sideA)
            t_ask, t_mid, t_hit = leg_pack(tr_, sideB)
            if not (np.all(np.isfinite([s_ask, t_ask, s_mid, t_mid])) and 0 < s_ask < 1 and 0 < t_ask < 1):
                continue
            ask_ind = float(np.clip(s_ask * t_ask, 0.01, 0.99))
            rows.append(dict(
                sport=sport, cell=cell, gk=str(gk), gid=str(base.get("pair_gid", base.get("gid"))),
                date=str(base["date"]), n_dates=1,
                spread_ticker=str(sr["ticker"]), spread_line=float(sr["line"]),
                spread_side=sideA, spread_delta=float(sr["delta_anchor"]),
                spread_ask=s_ask, spread_mid=s_mid, spread_hit=float(s_hit),
                total_ticker=str(tr_["ticker"]), total_line=float(tr_["line"]),
                total_side=sideB, total_delta=float(tr_["delta_anchor"]),
                total_ask=t_ask, total_mid=t_mid, total_hit=float(t_hit),
                main_total=main_t, main_spread=main_s,
                y_pair=float(s_hit * t_hit),
                mkt_indep=float(np.clip(s_mid * t_mid, 1e-6, 1 - 1e-6)),
                ask_indep=ask_ind,
                ask_rfq=float(np.clip(ask_ind * RFQ_TAX, 0.01, 0.99)),
            ))
    out = pd.DataFrame(rows)
    return out, skipped


def score_f3_pairs(pairs, fits, cops, feat_df, sport):
    """Attach model joint probabilities for each pair row."""
    out = pairs.copy()
    feats = feat_df.drop_duplicates("gk").set_index("gk")
    # map game features to rows (preserve order)
    out = out.reset_index(drop=True)
    for spec in FIT_SPECS:
        fitM = fits["spread"][spec]; fitT = fits["total"][spec]
        fg = feats.reindex(out["gk"].astype(str))
        for cols_chk in [fitM.get("feat_cols") or [], fitT.get("feat_cols") or []]:
            for c in cols_chk:
                if c not in fg.columns:
                    fg[c] = np.nan
        sigM = np.maximum(m65.predict_sig(fitM, fg), 1e-6)
        sigT = np.maximum(m65.predict_sig(fitT, fg), 1e-6)
        dfM = float(fitM["df"]); dfT = float(fitT["df"])
        a = out["spread_delta"].to_numpy(float)
        b = out["total_delta"].to_numpy(float)
        u = np.clip(tdist.cdf(a / sigM, dfM), 1e-7, 1 - 1e-7)
        v = np.clip(tdist.cdf(b / sigT, dfT), 1e-7, 1 - 1e-7)
        out[f"_u_{spec}"] = u; out[f"_v_{spec}"] = v
        sideA = out["spread_side"].astype(str).to_numpy()
        sideB = out["total_side"].astype(str).to_numpy()
        # marginal side probs
        pA_yes = 1.0 - u; pB_yes = 1.0 - v
        # model probabilities
        for model in F3_SCORE_MODELS:
            m_spec, fam = SPEC_MODEL_MAP[model]
            if m_spec != spec:
                continue
            if fam == "indep":
                p = np.where(sideA == "yes", pA_yes, u) * np.where(sideB == "yes", pB_yes, v)
            else:
                C = cop_cdf(u, v, fam, cops[spec][fam]["param"])
                yes_yes = 1.0 - u - v + C
                no_no = C
                yes_no = v - C
                no_yes = u - C
                p = np.where((sideA == "yes") & (sideB == "yes"), yes_yes,
                             np.where((sideA == "no") & (sideB == "no"), no_no,
                                      np.where((sideA == "yes") & (sideB == "no"), yes_no, no_yes)))
                pA = np.where(sideA == "yes", pA_yes, u)
                pB = np.where(sideB == "yes", pB_yes, v)
                p = np.clip(p, np.maximum(0.0, pA + pB - 1.0), np.minimum(pA, pB))
            out[f"p_{model}"] = np.clip(p, 1e-7, 1 - 1e-7)
    return out


# ---------------------------------------------------------------------------
# F3 score / taker ROI / maker sims
# ---------------------------------------------------------------------------
def run_f3_scores(pairs_all):
    log("=== F3 joint-probability score tests vs B1_INDEP and market independent ===")
    rows_out = []
    for sport, pdf in pairs_all.items():
        if pdf is None or not len(pdf):
            continue
        for cell in CELL_NAMES:
            d = pdf[pdf["cell"] == cell].copy()
            if len(d) < MIN_CELL_N:
                continue
            y = d["y_pair"].to_numpy(float)
            gid_arr = d["gid"].astype(str).to_numpy()
            date_arr = d["date"].astype(str).to_numpy()
            pbase = d["p_B1_INDEP"].to_numpy(float)
            pmkt = d["mkt_indep"].to_numpy(float)
            for cl_name, clv in [("gid", gid_arr), ("date", date_arr)]:
                codes, C = _factorize(clv)
                if C < 2:
                    continue
                W = _make_W(codes, C, B_BOOT, next_seed())
                cnts = np.bincount(codes, minlength=C).astype(float)
                den = W @ cnts
                delta_cols = []; meta = []
                for baseline_name, p0 in [("B1_INDEP", pbase), ("MKT_INDEP", pmkt)]:
                    models = F3_SCORE_MODELS if baseline_name == "B1_INDEP" else MKT_BASE_MODELS
                    for metric in ["brier", "logloss"]:
                        lb = (p0 - y) ** 2 if metric == "brier" else _ll(p0, y)
                        for model in models:
                            pm = d[f"p_{model}"].to_numpy(float)
                            lm = (pm - y) ** 2 if metric == "brier" else _ll(pm, y)
                            delta_cols.append(lm - lb)
                            meta.append((baseline_name, metric, model, float(lb.mean()), float(lm.mean())))
                Pc = _cluster_sums(np.column_stack(delta_cols), codes, C)
                draws_all = (W @ Pc) / np.maximum(den[:, None], 1.0)
                pts = np.column_stack(delta_cols).mean(axis=0)
                for j, (baseline_name, metric, model, bl, ml) in enumerate(meta):
                    sm = _summ_draws(draws_all[:, j], pts[j])
                    rec = dict(
                        id=f"F3SC|{sport}|{cell}|{model}|{baseline_name}|{metric}|{cl_name}",
                        part="f3", family="copula_f3_score", kind="score", fold="F3",
                        sport=sport, cell=cell, group=model, market="pair", metric=metric,
                        band="all", cluster=cl_name, baseline=baseline_name,
                        n=int(len(d)), n_games=int(d["gid"].nunique()),
                        n_dates=int(d["date"].nunique()),
                        delta=float(pts[j]), ci=sm["ci"], p_value=sm["p_value"],
                        base_loss=bl, model_loss=ml, n_clusters=int(C),
                        status="ok")
                    TESTS.append(rec); rows_out.append(rec)
    log(f"  F3 score tests={len(rows_out)}")
    return rows_out


def run_f3_taker_roi(pairs_all):
    log("=== F3 taker combo ROI arms (real Kalshi leg asks; exact ceil 0.07 fee; INDEP vs RFQ tax) ===")
    roi_rows = []
    for sport, pdf in pairs_all.items():
        if pdf is None or not len(pdf):
            continue
        for cell in CELL_NAMES:
            d = pdf[pdf["cell"] == cell].copy()
            if len(d) < MIN_CELL_N:
                continue
            y = d["y_pair"].to_numpy(float)
            gid_arr = d["gid"].astype(str).to_numpy()
            date_arr = d["date"].astype(str).to_numpy()
            price_variants = {
                "INDEP_ASK": d["ask_indep"].to_numpy(float),
                "RFQ_TAX": d["ask_rfq"].to_numpy(float),
            }
            for cl_name, clv in [("gid", gid_arr), ("date", date_arr)]:
                codes, C = _factorize(clv)
                if C < 2:
                    continue
                W = _make_W(codes, C, B_BOOT, next_seed())
                Pcols = []; Dcols = []; arms = []
                for pv_name, price in price_variants.items():
                    fee = kalshi_fee(price, TAKER)
                    cost = price + fee
                    profit = y - cost
                    for model in ROI_MODELS:
                        pm = d[f"p_{model}"].to_numpy(float)
                        for policy in ["all", "edge"]:
                            if policy == "all":
                                mask = np.ones(len(d), dtype=bool)
                            else:
                                mask = pm > cost
                            if int(mask.sum()) < MIN_CELL_N:
                                continue
                            Pcols.append(np.where(mask, profit, 0.0))
                            Dcols.append(np.where(mask, cost, 0.0))
                            arms.append((pv_name, model, policy, int(mask.sum()),
                                         int(pd.Series(date_arr[mask]).nunique()), float(price[mask].mean())))
                if not Pcols:
                    continue
                Pc = _cluster_sums(np.column_stack(Pcols), codes, C)
                Dc = _cluster_sums(np.column_stack(Dcols), codes, C)
                with np.errstate(divide="ignore", invalid="ignore"):
                    draws_all = (W @ Pc) / (W @ Dc)
                pts = np.sum(np.column_stack(Pcols), axis=0) / np.maximum(np.sum(np.column_stack(Dcols), axis=0), 1e-12)
                for j, (pv_name, model, policy, n_sel, n_dates, mean_price) in enumerate(arms):
                    sm = _summ_draws(draws_all[:, j], float(pts[j]))
                    rec = dict(
                        id=f"ROI|{sport}|{cell}|{model}|{pv_name}|{policy}|{cl_name}",
                        part="f3", family="taker_roi", kind="roi", fold="F3",
                        sport=sport, cell=cell, group=model, model=model,
                        market="pair", metric="roi", band="all", cluster=cl_name,
                        price_variant=pv_name, policy=policy,
                        n=n_sel, n_trades=n_sel, n_dates=n_dates,
                        n_games=int(d.groupby("gid").size().shape[0]),
                        mean_price=mean_price,
                        roi=float(pts[j]), ci=sm["ci"], p_value=sm["p_value"],
                        n_clusters=int(C), fee_rate=TAKER, status="ok")
                    TESTS.append(rec); roi_rows.append(rec)
    log(f"  F3 taker ROI tests={len(roi_rows)}")
    return roi_rows


def _f3_quote_history(selected_tickers, target=30.0):
    if not selected_tickers:
        return pd.DataFrame()
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    try:
        sel = pd.DataFrame({"ticker": sorted(set(map(str, selected_tickers)))})
        con.register("sel_t", sel)
        qh = con.execute(f"""
            SELECT q.ticker, q.series, q.side, q.line, q.snapshot_ts_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.game_start_utc,
                   CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
            FROM read_parquet({farr}, union_by_name=True) q
            INNER JOIN sel_t s ON q.ticker = s.ticker
            WHERE q.series IN ('KXNCAAMBSPREAD','KXNCAAMBTOTAL','KXNBASPREAD','KXNBATOTAL')
              AND q.pregame AND q.ask_valid AND q.minutes_to_tip > 0 AND q.minutes_to_tip <= 240
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND q.game_start_utc IS NOT NULL
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= 0.05
        """).df()
    finally:
        con.close()
    if not len(qh):
        return qh
    qh["sd"] = qh["sd"].astype(str)
    qh = qh[~qh["sd"].isin(NOV_EXCL)].copy()
    for c in ["line", "minutes_to_tip", "bid", "ask"]:
        qh[c] = pd.to_numeric(qh[c], errors="coerce")
    qh["ts"] = pd.to_datetime(qh["snapshot_ts_utc"], utc=True)
    qh = qh.dropna(subset=["ticker", "side", "ts", "bid", "ask"])
    qh = qh.sort_values(["ticker", "side", "ts"], kind="mergesort").reset_index(drop=True)
    # future min ask after each quote (strictly after)
    rev = qh.iloc[::-1]
    fmin_incl = rev.groupby(["ticker", "side"], sort=False)["ask"].cummin()
    qh["_fmin_incl"] = fmin_incl
    g = qh.groupby(["ticker", "side"], sort=False)
    qh["future_min_ask"] = g["_fmin_incl"].shift(-1)
    qh["n_future"] = g["ts"].transform("size") - g.cumcount() - 1
    qh = qh.drop(columns=["_fmin_incl"])
    # entry snapshot = nearest target minutes-to-tip
    qh["_dist"] = (qh["minutes_to_tip"] - float(target)).abs()
    ent = qh.sort_values(["ticker", "side", "_dist", "minutes_to_tip", "ts"],
                         ascending=[True, True, True, False, True], kind="mergesort")
    ent = ent.drop_duplicates(["ticker", "side"], keep="first").copy()
    ent["entry_bid"] = ent["bid"]; ent["entry_ask"] = ent["ask"]
    ent["entry_ts"] = ent["ts"]
    ent["L_bid"] = ent["entry_bid"]
    # passive limit at bid+1c capped strictly below ask by at least 1c if possible
    b1 = ent["entry_bid"].to_numpy(float) + 0.01
    a1 = ent["entry_ask"].to_numpy(float) - 0.01
    ent["L_1c"] = np.where(b1 <= a1 + 1e-9, b1, ent["entry_bid"].to_numpy(float))
    fma = ent["future_min_ask"].to_numpy(float)
    ent["fill_bid"] = np.isfinite(fma) & (fma <= ent["L_bid"].to_numpy(float) + 1e-9)
    ent["fill_1c"] = np.isfinite(fma) & (fma <= ent["L_1c"].to_numpy(float) + 1e-9)
    ent["entry_sd"] = ent["sd"].astype(str)
    return ent[["ticker", "side", "series", "line", "entry_bid", "entry_ask", "entry_ts",
                "minutes_to_tip", "future_min_ask", "L_bid", "L_1c", "fill_bid", "fill_1c",
                "entry_sd"]].copy()


def run_f3_maker_full(pairs_all, target=150.0):
    log(f"=== F3 full-panel maker fill simulation at T-{target:g} entry (strict min ask <= L pre-tip; both legs fill) ===")
    tickers = []
    for sport, pdf in pairs_all.items():
        if pdf is None or not len(pdf):
            continue
        tickers += pdf["spread_ticker"].astype(str).tolist()
        tickers += pdf["total_ticker"].astype(str).tolist()
    qh = _f3_quote_history(tickers, target=target)
    log(f"  quote history rows={len(qh):,} unique ticker-sides={len(qh):,}")
    if not len(qh):
        return dict(tests=[], pairs_with_quotes=0, n_fills=0)
    key_cols = ["ticker", "side"]
    map_df = qh.set_index(key_cols)
    maker_tests = []
    pair_stats = []
    for sport, pdf in pairs_all.items():
        if pdf is None or not len(pdf):
            continue
        d = pdf.copy().reset_index(drop=True)
        # attach leg quote facts
        s_idx = pd.MultiIndex.from_arrays([d["spread_ticker"].astype(str), d["spread_side"].astype(str)])
        t_idx = pd.MultiIndex.from_arrays([d["total_ticker"].astype(str), d["total_side"].astype(str)])
        for pref, idx in [("s", s_idx), ("t", t_idx)]:
            sub = map_df.reindex(idx).reset_index(drop=True)
            for col in ["entry_bid", "entry_ask", "L_bid", "L_1c", "fill_bid", "fill_1c", "future_min_ask"]:
                d[f"{pref}_{col}"] = sub[col].to_numpy()
        d["both_quote"] = (d["s_entry_bid"].notna() & d["t_entry_bid"].notna())
        d["fill_bid"] = (d["s_fill_bid"].fillna(False).astype(bool) & d["t_fill_bid"].fillna(False).astype(bool))
        d["fill_1c"] = (d["s_fill_1c"].fillna(False).astype(bool) & d["t_fill_1c"].fillna(False).astype(bool))
        d = d[d["both_quote"]].copy()
        if not len(d):
            continue
        # combo maker prices at passive limits
        d["price_bid"] = np.clip(d["s_L_bid"].to_numpy(float) * d["t_L_bid"].to_numpy(float), 0.01, 0.99)
        d["price_1c"] = np.clip(d["s_L_1c"].to_numpy(float) * d["t_L_1c"].to_numpy(float), 0.01, 0.99)
        for lim, fill_col, price_col in [("bid", "fill_bid", "price_bid"), ("bid+1c", "fill_1c", "price_1c")]:
            d[f"fee_{lim}"] = ms.maker_fee_ceil(d[price_col].to_numpy(float))
            d[f"cost_{lim}"] = d[price_col].to_numpy(float) + d[f"fee_{lim}"].to_numpy(float)
            d[f"profit_{lim}"] = d["y_pair"].to_numpy(float) - d[f"cost_{lim}"].to_numpy(float)
            d[f"fillp_{lim}"] = d[fill_col].to_numpy(bool) & (d["y_pair"].notna().to_numpy())
        for cell in CELL_NAMES:
            dc = d[d["cell"] == cell].copy().reset_index(drop=True)
            if len(dc) < MIN_CELL_N:
                continue
            y = dc["y_pair"].to_numpy(float)
            gid_arr = dc["gid"].astype(str).to_numpy()
            date_arr = dc["date"].astype(str).to_numpy()
            pair_stats.append(dict(sport=sport, cell=cell, n_pairs=int(len(dc)),
                                   n_games=int(dc["gid"].nunique()), n_dates=int(dc["date"].nunique()),
                                   fill_bid_rate=float(dc["fillp_bid"].mean()),
                                   fill_1c_rate=float(dc["fillp_bid+1c"].mean()),
                                   y_all=float(y.mean()),
                                   y_fill_bid=float(y[dc["fillp_bid"]].mean()) if dc["fillp_bid"].any() else None,
                                   y_fill_1c=float(y[dc["fillp_bid+1c"]].mean()) if dc["fillp_bid+1c"].any() else None,
                                   ask_indep_mean=float(dc["ask_indep"].mean())))
            for cl_name, clv in [("gid", gid_arr), ("date", date_arr)]:
                codes, C = _factorize(clv)
                if C < 2:
                    continue
                W = _make_W(codes, C, B_BOOT, next_seed())
                # maker ROI arms
                Pcols = []; Dcols = []; arms = []
                for lim in ["bid", "bid+1c"]:
                    fill = dc[f"fillp_{lim}"].to_numpy(bool)
                    cost = dc[f"cost_{lim}"].to_numpy(float)
                    profit = dc[f"profit_{lim}"].to_numpy(float)
                    for model in MAKER_MODELS:
                        pm = dc[f"p_{model}"].to_numpy(float)
                        for policy in ["all", "edge"]:
                            if policy == "all":
                                sel = fill
                            else:
                                sel = fill & (pm > cost)
                            nsel = int(sel.sum())
                            if nsel < MIN_CELL_N:
                                continue
                            Pcols.append(np.where(sel, profit, 0.0))
                            Dcols.append(np.where(sel, cost, 0.0))
                            arms.append((lim, model, policy, nsel,
                                         int(pd.Series(date_arr[sel]).nunique())))
                if Pcols:
                    Pc = _cluster_sums(np.column_stack(Pcols), codes, C)
                    Dc = _cluster_sums(np.column_stack(Dcols), codes, C)
                    with np.errstate(divide="ignore", invalid="ignore"):
                        draws_all = (W @ Pc) / (W @ Dc)
                    pts = np.sum(np.column_stack(Pcols), axis=0) / np.maximum(np.sum(np.column_stack(Dcols), axis=0), 1e-12)
                    for j, (lim, model, policy, nsel, ndates) in enumerate(arms):
                        sm = _summ_draws(draws_all[:, j], float(pts[j]))
                        rec = dict(
                            id=f"MAKER|{sport}|{cell}|{model}|{lim}|{policy}|{cl_name}",
                            part="f3", family="maker_frontier", kind="maker", fold="F3",
                            sport=sport, cell=cell, group=model, model=model,
                            market="pair", metric="roi_fill", band="all", cluster=cl_name,
                            limit=lim, policy=policy, n_fill=nsel, n=nsel, n_dates=ndates,
                            n_games=int(dc["gid"].nunique()),
                            roi_fill=float(pts[j]), ci=sm["ci"], p_value=sm["p_value"],
                            n_clusters=int(C), fee_rate=MAKER, status="ok")
                        TESTS.append(rec); maker_tests.append(rec)
                # adverse selection reduction: |AS_edge| - |AS_all|, same model & limit
                for lim in ["bid", "bid+1c"]:
                    fill = dc[f"fillp_{lim}"].to_numpy(bool)
                    cost = dc[f"cost_{lim}"].to_numpy(float)
                    for model in MAKER_MODELS:
                        pm = dc[f"p_{model}"].to_numpy(float)
                        sel_edge = fill & (pm > cost)
                        sel_all = fill
                        if int(sel_edge.sum()) < MIN_CELL_N or int(sel_all.sum()) < MIN_CELL_N:
                            continue
                        # quantities for arm a: y on fill&sel and sel ; delta= abs(AS_edge)-abs(AS_all)
                        # AS = mean(y | fill & sel) - mean(y | sel)
                        def _as_draws_and_point(sel_mask):
                            num_f = np.bincount(codes, weights=np.where(fill & sel_mask, y, 0.0), minlength=C)
                            den_f = np.bincount(codes, weights=(fill & sel_mask).astype(float), minlength=C)
                            num_a = np.bincount(codes, weights=np.where(sel_mask, y, 0.0), minlength=C)
                            den_a = np.bincount(codes, weights=sel_mask.astype(float), minlength=C)
                            with np.errstate(divide="ignore", invalid="ignore"):
                                yf = (W @ num_f) / np.where((W @ den_f) > 0, W @ den_f, np.nan)
                                ya = (W @ num_a) / np.where((W @ den_a) > 0, W @ den_a, np.nan)
                            return yf - ya, float(y[fill & sel_mask].mean() - y[sel_mask].mean())
                        d_edge, pt_edge = _as_draws_and_point(sel_edge)
                        d_all, pt_all = _as_draws_and_point(sel_all)
                        draws = np.abs(d_edge) - np.abs(d_all)
                        pt = abs(pt_edge) - abs(pt_all)
                        sm = _summ_draws(draws, float(pt))
                        rec = dict(
                            id=f"AS|{sport}|{cell}|{model}|{lim}|edge_vs_all|{cl_name}",
                            part="f3", family="as_reduction", kind="as", fold="F3",
                            sport=sport, cell=cell, group=model, model=model,
                            market="pair", metric="abs_as_delta", band="all", cluster=cl_name,
                            limit=lim, comparison="edge_vs_all",
                            n=int(sel_edge.sum()), n_base=int(sel_all.sum()),
                            n_dates=int(pd.Series(date_arr[sel_edge]).nunique()),
                            delta=float(pt), ci=sm["ci"], p_value=sm["p_value"],
                            arm_as=pt_edge, base_as=pt_all, n_clusters=int(C), status="ok")
                        TESTS.append(rec)
        log(f"  maker full {sport}: pairs_with_quote={len(d):,} fills_bid={int(d['fill_bid'].sum()):,} "
            f"fills_1c={int(d['fill_1c'].sum()):,}")
    log(f"  maker full tests={len(maker_tests)}")
    return dict(tests=maker_tests, pair_stats=pair_stats,
                entry_target_minutes_to_tip=float(target),
                n_selected_tickers=len(set(map(str, tickers))),
                n_quote_rows=int(len(qh)),
                n_pairs_with_quotes=int(sum(p.get("n_pairs", 0) for p in pair_stats)))


def run_shadow_maker_diagnostic(pairs_ncaab):
    """Guardrail 3: maker_fill_simulator.py against fbq404_work/shadow_sim.parquet."""
    log("=== Guardrail-3 shadow maker simulation via maker_fill_simulator.py on shadow_sim.parquet ===")
    out = dict(shadow_cache_rows=0, shadow_dates=0, ok=False)
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_cache_rows"] = int(len(sh))
        out["shadow_dates"] = int(sh["slate_date"].nunique())
        shn = sh[sh["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])].copy()
        out["ncaab_rows"] = int(len(shn))
        out["ncaab_dates"] = int(shn["slate_date"].nunique())
        cells = {}
        for name, d in [("NCAAB_ALL", shn),
                        ("NCAAB_SPREAD", shn[shn["series"] == "KXNCAAMBSPREAD"]),
                        ("NCAAB_TOTAL", shn[shn["series"] == "KXNCAAMBTOTAL"])]:
            if not len(d):
                continue
            st = ms.cell_stats(d, "L_bid", "fill_bid", B=B_BOOT, seed=next_seed(),
                               rate=MAKER, include_date=True)
            st1 = ms.cell_stats(d, "L_1c", "fill_1c", B=B_BOOT, seed=next_seed(),
                                rate=MAKER, include_date=True)
            cells[name] = dict(
                n=int(len(d)), n_fill_bid=int(d["fill_bid"].sum()), n_fill_1c=int(d["fill_1c"].sum()),
                y_all=st["point"]["y_all"], y_fill_bid=st["point"]["y_fill"],
                adverse_vs_all_bid=st["point"]["adverse_vs_all"],
                roi_fill_bid=st["point"]["roi_fill_ceil"],
                ci_gid_bid=st["ci_gid"].get("roi_fill_ceil"), ci_date_bid=st["ci_date"].get("roi_fill_ceil"),
                y_fill_1c=st1["point"]["y_fill"],
                adverse_vs_all_1c=st1["point"]["adverse_vs_all"],
                roi_fill_1c=st1["point"]["roi_fill_ceil"],
                ci_gid_1c=st1["ci_gid"].get("roi_fill_ceil"), ci_date_1c=st1["ci_date"].get("roi_fill_ceil"),
            )
        out["leg_cells"] = cells
        # pair-level shadow replication on F3 NCAAB pairs where ticker+side present
        if pairs_ncaab is not None and len(pairs_ncaab):
            key = shn.drop_duplicates(["ticker", "side"]).set_index(["ticker", "side"])
            p = pairs_ncaab.copy()
            si = pd.MultiIndex.from_arrays([p["spread_ticker"].astype(str), p["spread_side"].astype(str)])
            ti = pd.MultiIndex.from_arrays([p["total_ticker"].astype(str), p["total_side"].astype(str)])
            sub_s = key.reindex(si).reset_index(drop=True)
            sub_t = key.reindex(ti).reset_index(drop=True)
            for col in ["bid", "ask", "L_bid", "L_1c", "fill_bid", "fill_1c"]:
                p[f"s_{col}"] = sub_s[col].to_numpy()
                p[f"t_{col}"] = sub_t[col].to_numpy()
            p = p[p["s_bid"].notna() & p["t_bid"].notna()].copy()
            if len(p):
                p["both_fill_bid"] = p["s_fill_bid"].fillna(False).astype(bool) & p["t_fill_bid"].fillna(False).astype(bool)
                p["both_fill_1c"] = p["s_fill_1c"].fillna(False).astype(bool) & p["t_fill_1c"].fillna(False).astype(bool)
                p["price_bid"] = np.clip(p["s_L_bid"].to_numpy(float) * p["t_L_bid"].to_numpy(float), 0.01, 0.99)
                p["price_1c"] = np.clip(p["s_L_1c"].to_numpy(float) * p["t_L_1c"].to_numpy(float), 0.01, 0.99)
                for lim, fc, pc in [("bid", "both_fill_bid", "price_bid"), ("1c", "both_fill_1c", "price_1c")]:
                    fee = ms.maker_fee_ceil(p[pc].to_numpy(float))
                    cost = p[pc].to_numpy(float) + fee
                    fill = p[fc].to_numpy(bool)
                    y = p["y_pair"].to_numpy(float)
                    p[f"profit_{lim}"] = y - cost
                    p[f"cost_{lim}"] = cost
                    p[f"fill_{lim}"] = fill
                pair_cells = {}
                for cell in CELL_NAMES:
                    dc = p[p["cell"] == cell]
                    if len(dc) < 10:
                        continue
                    dct = dict(n=int(len(dc)), n_games=int(dc["gid"].nunique()),
                               n_dates=int(dc["date"].nunique()),
                               y_all=float(dc["y_pair"].mean()))
                    for lim in ["bid", "1c"]:
                        fill = dc[f"fill_{lim}"].to_numpy(bool)
                        nf = int(fill.sum())
                        dct[f"n_fill_{lim}"] = nf
                        dct[f"y_fill_{lim}"] = float(dc.loc[fill, "y_pair"].mean()) if nf else None
                        dct[f"as_{lim}"] = (float(dc.loc[fill, "y_pair"].mean() - dc["y_pair"].mean())
                                            if nf else None)
                        dct[f"roi_fill_{lim}"] = (float(dc.loc[fill, f"profit_{lim}"].sum()
                                                        / dc.loc[fill, f"cost_{lim}"].sum())
                                                  if nf and dc.loc[fill, f"cost_{lim}"].sum() > 0 else None)
                    pair_cells[cell] = dct
                out["pair_overlap_rows"] = int(len(p))
                out["pair_overlap_dates"] = int(p["date"].nunique())
                out["pair_cells"] = pair_cells
            else:
                out["pair_overlap_rows"] = 0
        out["ok"] = True
    except Exception as e:
        out["error"] = str(e)
    log(f"  shadow maker diagnostic ok={out.get('ok')} ncaab_rows={out.get('ncaab_rows')} "
        f"dates={out.get('ncaab_dates')}")
    return out


# ---------------------------------------------------------------------------
# Multiplicity, gates, frozen evaluator
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = m65.bh_adjust(p); qholm = m65.holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = m65.bh_adjust(p[idx])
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
        ci = t.get("ci") or [None, None]; q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_INDEP" and is_sig_improve(t)]
    key = lambda t: (t.get("sport"), t.get("cell"), t.get("group"), t.get("metric"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    tail_pass = [t for t in TESTS if t.get("kind") == "tail_bust"
                 and t.get("fold") in ("F1", "F2") and is_sig_improve(t)]
    tkey = lambda t: (t.get("sport"), t.get("cell"), t.get("group"), t.get("band"), t.get("cluster"))
    tf1 = {tkey(t) for t in tail_pass if t.get("fold") == "F1"}
    tf2 = {tkey(t) for t in tail_pass if t.get("fold") == "F2"}
    matched_tail = sorted(tf1 & tf2)

    as_pass = [t for t in TESTS if t.get("family") == "as_reduction" and t.get("fold") == "F3"
               and is_sig_improve(t)]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t

    def ok(t):
        if t is None:
            return False
        v = t.get("roi") if "roi" in t else t.get("roi_fill")
        ci = t.get("ci") or [None, None]; q = t.get("q_bh"); nd = t.get("n_dates") or 0
        return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                and q is not None and q <= 0.05 and int(nd) >= 15)

    roi_pass_both = []; roi_pass_gid_only = []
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
    # Best hist deltas summary
    hist_best = sorted([t for t in hist_pass if t.get("cluster") == "gid"],
                       key=lambda x: x.get("delta"))[:10]
    roi_best = sorted([t for t in TESTS if t.get("kind") in ("roi", "maker") and t.get("fold") == "F3"
                       and t.get("cluster") == "gid" and t.get("n") is not None and t.get("n") >= MIN_CELL_N],
                      key=lambda x: -(x.get("roi") if "roi" in x else x.get("roi_fill") or -9))[:10]
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_pass_matched=hist_pass_matched, n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:25]],
        tail_bust_pass=tail_pass_matched, matched_tail_specs=[list(x) for x in matched_tail[:25]],
        adverse_sel_reduction_pass=as_pass_any, n_as_pass=len(as_pass),
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both), n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        hist_best=[dict(id=t["id"], delta=t["delta"], ci=t["ci"], q_bh=t["q_bh"]) for t in hist_best],
        roi_best=[dict(id=t["id"], roi=t.get("roi", t.get("roi_fill")), ci=t["ci"], q_bh=t["q_bh"],
                       n=t.get("n"), n_dates=t.get("n_dates")) for t in roi_best],
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_INDEP closing-line const Student-t "
              "independence (clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or "
              "fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (both gid and ET-date cluster CIs >0, "
              "BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 hist improvement OR matched F1&F2 tail-bust "
              "reduction OR |Delta_AS| reduction (F3, q<=0.05)."))


def run_frozen_eval(pairs_all):
    log("=== frozen_evaluator + blind_recompute on primary F3 pair diagnostic ===")
    frames = []
    for sport, d in pairs_all.items():
        if d is None or not len(d):
            continue
        x = d.copy()
        x["sport"] = sport
        frames.append(x)
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 same-game alt-spread x alt-total pair rows; p_market=product of real Kalshi leg asks (independent combo proxy); p_model=FULL_ST copula; taker fee")
    blind_summary = None
    try:
        if not frames:
            return fsum, blind_summary
        z = pd.concat(frames, ignore_index=True)
        z = z[z["p_FULL_ST"].notna() & z["y_pair"].notna()].copy()
        if len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_pair"].astype(int).to_numpy(),
            "p_market": z["ask_indep"].to_numpy(float),
            "p_model": z["p_FULL_ST"].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": (z["sport"].astype(str) + "|" + z["gk"].astype(str)).to_numpy(),
            "split": "F3",
            "ticker": (z["spread_ticker"].astype(str) + "|" + z["total_ticker"].astype(str)
                       + "|" + z["cell"].astype(str) + "|" + z["spread_side"].astype(str)
                       + "|" + z["total_side"].astype(str)).to_numpy(),
            "series": ("PAIR_" + z["sport"].astype(str) + "_" + z["cell"].astype(str)).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"; outj = WORK / "tmp_eval_F3.json"; cpath = WORK / "tmp_claimed.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_PAIR_FULL_ST_COPULA_ALL",
               "--family", "fbq467_pair_copula", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_PAIR_FULL_ST_COPULA_ALL"
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq467_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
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
# Output report
# ---------------------------------------------------------------------------
def sanitize(obj):
    s = json.dumps(obj, default=str)
    s = s.replace(str(ROOT) + "/", "").replace(str(WORK), "fbq467_work")
    return json.loads(s)


def write_outputs(result):
    jpath = RUN / f"{STEM}.json"
    with open(jpath, "w") as fh:
        json.dump(sanitize(result), fh, indent=2, default=str)
    g = result["gates"]; r = result; cov = r["f3_coverage"]
    L = []
    L.append(f"# {STUDY}: Same-Game Alt-Spread x Alt-Total Bivariate Student-t / Clayton / Gumbel Copula")
    L.append("")
    L.append(f"**Verdict: {'EDGE' if g['EDGE'] else ('DEPLOYABLE FIX' if g['DEPLOYABLE_FIX'] else 'NO EDGE')}** "
             f"(`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`). Research only; zero live wiring.")
    L.append("")
    L.append("## 1. Executive Summary")
    L.append(f"- **Gate:** hist matched F1&F2 improvement vs B1={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}, n_pass_tests={g['n_hist_pass_tests']}); tail-bust matched={g['tail_bust_pass']}; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}).")
    L.append(f"- **Dependence:** NCAAB fav-margin residual vs total residual Spearman rho={r['dependence']['NCAAB'].get('spearman_rho')}, Pearson r={r['dependence']['NCAAB'].get('pearson_r')}; NBA Spearman rho={r['dependence']['NBA'].get('spearman_rho')}, Pearson r={r['dependence']['NBA'].get('pearson_r')}. Upper-tail 90/90 ratio vs independence: NCAAB {r['dependence']['NCAAB'].get('q0.90',{}).get('ratio_hi')}, NBA {r['dependence']['NBA'].get('q0.90',{}).get('ratio_hi')}; lower-tail 10/10 ratio: NCAAB {r['dependence']['NCAAB'].get('q0.90',{}).get('ratio_lo')}, NBA {r['dependence']['NBA'].get('q0.90',{}).get('ratio_lo')}.")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} with_p={r['multiplicity']['n_with_p']}, BH q<=0.05={r['multiplicity']['n_bh_0_05']}, Holm q<=0.05={r['multiplicity']['n_holm_0_05']}; B={B_BOOT} game- and ET-date-clustered bootstrap CIs.")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; gate={cov['full_f3_coverage_gate']}; Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York; real Kalshi asks only (spread<=0.05), exact ceil taker fees.")
    L.append(f"- **Guardrails:** zero fs_parlay_legs translated_main_fair rows used (audit rows={r['guardrails_audit']['translated_main_fair_rows_used']}); no SQLite DB opened; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows={r['shadow_maker'].get('shadow_cache_rows')}, dates={r['shadow_maker'].get('shadow_dates')}) plus full F3 quote-panel maker frontier; frozen_evaluator+blind_recompute on F3 primary pair diagnostic (temp files deleted).")
    L.append("")
    L.append("## 2. Method & Data")
    L.append("- **Historical:** NCAAB Game-level closing_lines (2023-24..2025-26; book explicit close) + team_box rolling causal features; NBA ESPN closing lines + team_games causal rolling features. `y_fav = favorite margin - |spread_line|`, `y_tot = total - total_line`.")
    L.append("- **Copulas:** Gaussian, Student-t (grid nu 3..40, rho MLE), Clayton (lower tail), Gumbel (upper tail) on probability-integral transforms of Student-t marginals; pair cells: " + "; ".join(f"`{c[0]}` {c[5]}" for c in CELLS) + ".")
    L.append("- **Creative t2735u variables:** NCAAB late-foul/close/pace/paint/fast-break/turnover interactions; NBA PBP-derived garbage-time, Q4 starter minutes, bench share, blown-lead/c comeback/trail-time interactions (`nba_*`), plus prior FBQ-457 features. All strictly pregame causal (team rolling priors, shift 1).")
    L.append("- **Tail-bust definition:** model top-quartile (top 25%) high-probability pair subset bust rate minus B1_INDEP all-rows bust rate (B1_INDEP probability is constant within a cell, so it has no dispersion to rank).")
    L.append("- **Maker timing:** shadow_sim.parquet diagnostic uses the cached late-window shadow fill cache (10 ET dates); full F3 quote-panel maker frontier uses causal T-150 entry snapshots and strictly-later pre-tip min ask quotes, both legs must fill. Primary taker/score F3 uses T-30 real asks.")
    L.append("- **F3 pairs:** real Kalshi KXNCAAMBSPREAD/TOTAL + KXNBASPREAD/TOTAL pregame T-30 real asks (spread<=0.05); anchors = Kalshi main lines (rung with mid closest 0.50); pair rungs nearest target offsets +/-2.5/5.5; both YES/NO sides; outcomes from cbb scores (NCAAB validated vs results.jsonl agreement=" + str(r["f3_mapping"]["NCAAB"].get("outcome_agreement_vs_results")) + ") and NBA box JSON scores (validated vs results where present=" + str(r["f3_mapping"]["NBA"].get("outcome_agreement_vs_results")) + ").")
    L.append("- **Important F3 pricing caveat:** quote_time_log contains real single-leg Kalshi asks but no direct same-game spread x total combo asks; combo prices are constructed from the product of the two real Kalshi leg asks (`INDEP_ASK`) and with the documented same-game RFQ markup hurdle 1.1348 (`RFQ_TAX`). These are real-leg-ask combo proxies, not observed combo quotes; results are labeled accordingly and EDGE claims from proxy prices carry that limitation.")
    L.append("")
    L.append("## 3. Copula Fit & Tail-Dependence Diagnostics")
    L.append("| Sport | Fold | Spec | Family | param | nu/rho | lam_L | lam_U | nll |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for f in r["hist_fits"]:
        if f.get("market") != "pair_copula":
            continue
        p = f.get("param") or {}
        pstr = json.dumps(p, sort_keys=True)
        nu = p.get("nu", p.get("rho", p.get("theta")))
        L.append(f"| {f['sport']} | {f['fold']} | {f['spec']} | {f['family']} | {pstr} | {nu} | "
                 f"{f.get('lam_lower'):.4f} | {f.get('lam_upper'):.4f} | {f.get('nll'):.1f} |")
    L.append("")
    L.append("## 4. Historical OOS F1/F2 Pair-Copula Tests (vs B1_INDEP)")
    L.append("Best formally significant tests (gid cluster; all tests in JSON):")
    L.append("| id | delta | CI | q_BH | base_loss | model_loss |")
    L.append("|---|---|---|---|---|---|")
    hist_sig = [t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") == "score"
                and t.get("cluster") == "gid" and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    hist_sig = sorted(hist_sig, key=lambda x: (x.get("fold"), x["delta"]))[:30]
    for t in hist_sig:
        L.append(f"| {t['id']} | {t['delta']:.5f} | {t['ci']} | {t['q_bh']:.4f} | {t.get('base_loss',0):.5f} | {t.get('model_loss',0):.5f} |")
    if not hist_sig:
        L.append("| (no hist test with BH q<=0.05) | | | | | |")
    L.append("")
    L.append("Matched F1&F2 hist specs: " + (", ".join(str(x) for x in g["matched_hist_specs"]) if g["matched_hist_specs"] else "none"))
    L.append("")
    L.append("## 5. F3 Real-Ask Pair Pricing, Taker ROI & Maker Simulation")
    L.append("F3 pair panel summary:")
    L.append("| Sport | Cell | n pairs | n games | n dates | mean ask INDEP | hit | mean p_FULL_ST | mean p_B1_INDEP |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for x in r["f3_pair_summary"]:
        L.append(f"| {x['sport']} | {x['cell']} | {x['n_pairs']} | {x['n_games']} | {x['n_dates']} | {x['mean_ask_indep']:.3f} | {x['hit_rate']:.3f} | {x['mean_p_full_st']:.3f} | {x['mean_p_b1_indep']:.3f} |")
    L.append("")
    L.append("Best F3 taker/maker ROI tests (gid cluster, n>=20; full grid in JSON):")
    L.append("| id | roi | CI | q_BH | n | n_dates |")
    L.append("|---|---|---|---|---|---|")
    for x in g.get("roi_best", []):
        L.append(f"| {x['id']} | {x['roi']} | {x['ci']} | {x['q_bh']} | {x['n']} | {x['n_dates']} |")
    L.append("")
    L.append(f"- **Shadow maker diagnostic (Guardrail 3, 10 ET dates < 15):** ok={r['shadow_maker'].get('ok')}, ncaab rows={r['shadow_maker'].get('ncaab_rows')}, dates={r['shadow_maker'].get('ncaab_dates')}; leg cells=" + json.dumps(r["shadow_maker"].get("leg_cells", {}))[:900])
    L.append(f"- **F3 full maker frontier (T-{r['f3_maker'].get('entry_target_minutes_to_tip')} entry):** selected tickers={r['f3_maker'].get('n_selected_tickers')}, quote history rows={r['f3_maker'].get('n_quote_rows')}, maker tests={len(r['f3_maker'].get('tests', []))}.")
    L.append("")
    L.append("## 6. Frozen Evaluator / Blind Recompute")
    L.append("```json")
    L.append(json.dumps({"frozen_eval": r.get("frozen_eval"), "blind_recompute": r.get("blind_recompute")}, indent=2)[:4000])
    L.append("```")
    L.append("")
    L.append("## 7. Gate Verdict & Limitations")
    L.append(f"- **EDGE={g['EDGE']}**, **DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}**.")
    L.append("- Gates computed strictly from formal tests with BH q<=0.05 across all tests and B=2000 gid/ET-date clustered bootstrap.")
    L.append("- Historical F1/F2 use closing lines from cbb/ESPN (no fs_parlay_legs translated_main_fair rows); F3 uses real Kalshi single-leg asks and product-of-leg-asks / RFQ-tax combo proxies because direct same-game spread x total combo quotes are absent in quote_time_log.")
    L.append("- NCAAB F3 outcomes are derived from cbb box scores and validated against settled results.jsonl; NBA F3 outcomes come from box JSON scores (results.jsonl has no NBA game-line settlements).")
    L.append("- Maker full-panel simulation uses causal T-150 quote_time_log entry snapshots for selected pair tickers with strict min ask <= passive limit pre-tip and both-leg fill; shadow_sim.parquet covers only 10 dates and is a diagnostic, not a 15+ date gate arm.")
    L.append("")
    L.append("## 8. Artifacts & Inputs")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- JSON: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Inputs: data/cbb/games.parquet, data/cbb/closing_lines.parquet, data/cbb/team_box_*.parquet; research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv; data/nba_factors/team_games.pkl; data/raw/nba_box/*.json; research/model_continuous/quote_time_log/log/*.parquet; research/forward_tracker/results.jsonl; research/freebuff_runs/fs_parlay_legs.parquet (audit only); research/freebuff_runs/fbq404_work/shadow_sim.parquet; maker_fill_simulator.py; frozen_evaluator.py; blind_recompute.py.")
    L.append("")
    mpath = RUN / f"{STEM}.md"
    with open(mpath, "w") as fh:
        fh.write("\n".join(L) + "\n")
    # append 5-line verified summary to MASTER_FINDINGS.md
    best_m = ""
    if g.get("roi_best"):
        best_m = f"best ROI arm={g['roi_best'][0]['id']} roi={g['roi_best'][0]['roi']:.4f} ci={g['roi_best'][0]['ci']} q={g['roi_best'][0]['q_bh']}"
    hist_txt = f"hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched={g['hist_pass_matched']} n_hist_pass_tests={g['n_hist_pass_tests']}"
    agg = r["guardrails_audit"]
    summary = [
        f"\n## {STUDY} verified summary (2026-12-24)",
        f"1. **Verdict:** **{'EDGE' if g['EDGE'] else ('DEPLOYABLE FIX' if g['DEPLOYABLE_FIX'] else 'NO EDGE')}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`); same-game alt-spread x alt-total bivariate Student-t / Clayton / Gumbel copula study (NCAAB + NBA, F1/F2 historical closing-line OOS + F3 Dec-2026 real Kalshi asks).",
        f"2. **Hist OOS F1/F2:** {hist_txt}; tail-bust matched={g['tail_bust_pass']}; NCAAB Spearman rho={r['dependence']['NCAAB'].get('spearman_rho'):.4f}, NBA rho={r['dependence']['NBA'].get('spearman_rho'):.4f}; upper-tail 90/90 ratio NCAAB={r['dependence']['NCAAB'].get('q0.90',{}).get('ratio_hi')} NBA={r['dependence']['NBA'].get('q0.90',{}).get('ratio_hi')}, lower-tail 10/10 ratio NCAAB={r['dependence']['NCAAB'].get('q0.90',{}).get('ratio_lo')} NBA={r['dependence']['NBA'].get('q0.90',{}).get('ratio_lo')}. t2735u creative PBP/box groups tested in T2735U_NEW and FULL.",
        f"3. **F3 real-ask & multiplier gate:** F3 coverage gate={cov['full_f3_coverage_gate']} (quote_time_log legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}, results rows={cov['results_jsonl']['n_rows']:,}); mapped NCAAB legs={r['f3_mapping']['NCAAB'].get('n_legs')}, games={r['f3_mapping']['NCAAB'].get('n_games')}, dates={r['f3_mapping']['NCAAB'].get('n_dates')}; NBA legs={r['f3_mapping']['NBA'].get('n_legs')}, games={r['f3_mapping']['NBA'].get('n_games')}, dates={r['f3_mapping']['NBA'].get('n_dates')}; F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); {best_m}. Combo asks are product-of-real-leg-asks / RFQ-tax 1.1348 proxies (no observed same-game spread x total combo quotes).",
        f"4. **Guardrails/multiplicity:** tests={r['multiplicity']['n_tests']}, BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}; translated_main_fair rows used={agg.get('translated_main_fair_rows_used',0)}; ET slate_date joins + Nov 28-29 excluded; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows={r['shadow_maker'].get('shadow_cache_rows')}, dates={r['shadow_maker'].get('shadow_dates')}) plus full F3 quote-panel maker frontier; no SQLite opened, no live/API/secrets/bets/commit/push.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`, this 5-line verified summary; frozen_evaluator+blind_recompute run on primary F3 pair diagnostic with temp prediction CSV/JSON deleted.",
    ]
    try:
        existing = MASTER.read_text()
    except Exception:
        existing = ""
    if f"## {STUDY} verified summary" not in existing:
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
    log(f"wrote {jpath.name}, {mpath.name}, appended MASTER_FINDINGS.md")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("starting FBQ-467 ...")
    games_by_sport, guard_audit = build_hist_datasets()
    hist = run_hist(games_by_sport)
    dep = dependence_diagnostics(games_by_sport)
    # F3 NCAAB + NBA real-ask panels
    f3_nc_all, f3_nc_stats = build_f3_ncaab_all(games_by_sport["NCAAB"])
    tb = pd.read_pickle(NBA_TEAM_GAMES)
    f3_nba_legs, f3_nba_stats = build_f3_nba_all(tb)
    f3_legs_nc = prep_f3_legs_ncaab(f3_nc_all)
    f3_legs_nba = prep_f3_legs_nba(f3_nba_legs) if len(f3_nba_legs) else pd.DataFrame()
    # build pairs
    pairs_nc, skip_nc = build_f3_pairs(f3_legs_nc, "NCAAB", tol=2.0)
    pairs_nba, skip_nba = build_f3_pairs(f3_legs_nba, "NBA", tol=2.0) if len(f3_legs_nba) else (pd.DataFrame(), {})
    log(f"F3 pairs: NCAAB={len(pairs_nc):,} NBA={len(pairs_nba):,} skips_nc={skip_nc} skips_nba={skip_nba}")
    # T-150 causal maker-timing panels/pairs
    f3_nc_m, f3_nc_m_stats = build_f3_ncaab_all(games_by_sport["NCAAB"], target=150.0)
    f3_legs_nc_m = prep_f3_legs_ncaab(f3_nc_m)
    pairs_nc_m, skip_nc_m = build_f3_pairs(f3_legs_nc_m, "NCAAB", tol=2.0)
    f3_nba_m_legs_raw, f3_nba_m_stats = build_f3_nba_target(tb, target=150.0)
    if len(f3_nba_m_legs_raw):
        f3_legs_nba_m = prep_f3_legs_nba(f3_nba_m_legs_raw)
        pairs_nba_m, skip_nba_m = build_f3_pairs(f3_legs_nba_m, "NBA", tol=2.0)
    else:
        f3_legs_nba_m = pd.DataFrame(); pairs_nba_m, skip_nba_m = pd.DataFrame(), {}
    log(f"F3 T-150 maker pairs: NCAAB={len(pairs_nc_m):,} NBA={len(pairs_nba_m):,} skips_nc={skip_nc_m} skips_nba={skip_nba_m}")
    
    # fit final models/cops on ALL_HIST for F3
    final_fits = {}; final_cops = {}; final_fit_summary = []
    for sport, games in games_by_sport.items():
        tr = games[games["season_label"].isin(ALL_HIST)].copy()
        fits = fit_marginals(tr, sport)
        cops = fit_copulas_from_train(tr, fits, sport)
        final_fits[sport] = fits; final_cops[sport] = cops
        for spec in FIT_SPECS:
            for fam, pf in cops[spec].items():
                final_fit_summary.append(dict(sport=sport, fold="FINAL_ALL_HIST", spec=spec,
                                              market="pair_copula", family=fam, param=pf["param"],
                                              nll=pf["nll"], lam_lower=pf["lam_lower"],
                                              lam_upper=pf["lam_upper"], n_train=pf["n"]))
        for market in ["spread", "total"]:
            for spec in FIT_SPECS:
                fo = fits[market][spec]
                final_fit_summary.append(dict(sport=sport, fold="FINAL_ALL_HIST", spec=spec,
                                              market=market, family="marginal_t",
                                              df=float(fo["df"]), sigma_const=float(fo["sigma_const"]),
                                              n_train=int(fo["n_train"])))
    # feature tables for F3 predictions
    feat_nc = f3_legs_nc[[c for c in f3_legs_nc.columns if c not in ("is_fav",)]].drop_duplicates("gk") if len(f3_legs_nc) else pd.DataFrame()
    # select game-level feature columns (FEAT_KEEP + creative) present
    nc_cols = [c for c in list(dict.fromkeys(list(m65.FEAT_PRIOR) + list(m65.FEAT_FULL) + NC_CREATIVE_FEATS)) if c in f3_legs_nc.columns]
    feat_nc = f3_legs_nc.drop_duplicates("gk")[["gk"] + nc_cols].copy() if len(f3_legs_nc) else pd.DataFrame()
    nba_cols = [c for c in list(dict.fromkeys(list(m61.FEAT_NBA_PRIOR) + list(m61.FEAT_NBA_FULL) + NBA_CREATIVE_FEATS)) if c in f3_legs_nba.columns]
    feat_nba = f3_legs_nba.drop_duplicates("gk")[["gk"] + nba_cols].copy() if len(f3_legs_nba) else pd.DataFrame()
    feat_nc_m = f3_legs_nc_m.drop_duplicates("gk")[["gk"] + [c for c in nc_cols if c in f3_legs_nc_m.columns]].copy() if len(f3_legs_nc_m) else pd.DataFrame()
    feat_nba_m = f3_legs_nba_m.drop_duplicates("gk")[["gk"] + [c for c in nba_cols if c in f3_legs_nba_m.columns]].copy() if len(f3_legs_nba_m) else pd.DataFrame()
    # score pairs
    pnc = score_f3_pairs(pairs_nc, final_fits["NCAAB"], final_cops["NCAAB"], feat_nc, "NCAAB") if len(pairs_nc) else pairs_nc
    pnba = score_f3_pairs(pairs_nba, final_fits["NBA"], final_cops["NBA"], feat_nba, "NBA") if len(pairs_nba) else pairs_nba
    pairs_all = {"NCAAB": pnc, "NBA": pnba}
    pnc_m = score_f3_pairs(pairs_nc_m, final_fits["NCAAB"], final_cops["NCAAB"], feat_nc_m, "NCAAB") if len(pairs_nc_m) else pairs_nc_m
    pnba_m = score_f3_pairs(pairs_nba_m, final_fits["NBA"], final_cops["NBA"], feat_nba_m, "NBA") if len(pairs_nba_m) else pairs_nba_m
    pairs_maker_all = {"NCAAB": pnc_m, "NBA": pnba_m}
    # F3 pair summary
    pair_summary = []
    for sport, d in pairs_all.items():
        if d is None or not len(d):
            continue
        for cell in CELL_NAMES:
            x = d[d["cell"] == cell]
            if not len(x):
                continue
            pair_summary.append(dict(
                sport=sport, cell=cell, n_pairs=int(len(x)), n_games=int(x["gid"].nunique()),
                n_dates=int(x["date"].nunique()),
                mean_spread_ask=float(x["spread_ask"].mean()),
                mean_total_ask=float(x["total_ask"].mean()),
                mean_ask_indep=float(x["ask_indep"].mean()),
                mean_ask_rfq=float(x["ask_rfq"].mean()),
                hit_rate=float(x["y_pair"].mean()),
                mean_p_b1_indep=float(x["p_B1_INDEP"].mean()),
                mean_p_full_st=float(x["p_FULL_ST"].mean()),
                mean_p_full_clayton=float(x["p_FULL_CLAYTON"].mean()),
                mean_p_full_gumbel=float(x["p_FULL_GUMBEL"].mean()),
                mean_mkt_indep=float(x["mkt_indep"].mean()),
            ))
    # F3 formal score & taker ROI
    run_f3_scores(pairs_all)
    run_f3_taker_roi(pairs_all)
    # maker sims
    shadow_maker = run_shadow_maker_diagnostic(pnc if pnc is not None else pd.DataFrame())
    f3_maker = run_f3_maker_full(pairs_maker_all, target=150.0)
    # multiplicity, gates, frozen eval
    mult = apply_multiplicity()
    gates = compute_gates()
    frozen_eval, blind_recompute = run_frozen_eval(pairs_all)
    # assemble
    coverage = m65.load_f3_all()["cov_full"] if False else None
    # compact coverage from m65 cache
    try:
        f3cov = m65.load_f3_all()
        cov_full = f3cov["cov_full"]
    except Exception:
        cov_full = {}
    result = sanitize(dict(
        study=STUDY,
        generated_at=time.strftime("%Y-%m-%d %H:%M:%S"),
        config=dict(B=B_BOOT, seed=SEED, min_cell_n=MIN_CELL_N, spread_max=SPREAD_MAX,
                    taker_fee_rate=TAKER, maker_fee_rate=MAKER, rfq_tax=RFQ_TAX,
                    folds=FOLDS, cells=[dict(name=c[0], spread_side=c[1], spread_offset=c[2],
                                             total_side=c[3], total_offset=c[4], desc=c[5]) for c in CELLS],
                    fit_specs=FIT_SPECS, hist_models=HIST_MODELS,
                    f3_sports=["NCAAB", "NBA"]),
        f3_coverage=cov_full,
        guardrails_audit=guard_audit,
        data_audit=dict(
            NCAAB=dict(rows=int(len(games_by_sport["NCAAB"])),
                       seasons=games_by_sport["NCAAB"]["season_label"].value_counts().to_dict(),
                       features=len(get_specs("NCAAB")[2][1]),
                       creative=NC_CREATIVE_FEATS),
            NBA=dict(rows=int(len(games_by_sport["NBA"])),
                     seasons=games_by_sport["NBA"]["season_label"].value_counts().to_dict(),
                     features=len(get_specs("NBA")[2][1]),
                     creative=NBA_CREATIVE_FEATS),
            feature_specs={s: {n: len(c) for n, c in get_specs(s)} for s in ["NCAAB", "NBA"]},
        ),
        dependence=dep,
        f3_mapping=dict(NCAAB=f3_nc_stats, NBA=f3_nba_stats),
        f3_pair_skips=dict(NCAAB=skip_nc, NBA=skip_nba),
        f3_pair_summary=pair_summary,
        hist_fits=hist["fits"],
        final_fits=final_fit_summary,
        n_hist_tests=len(TESTS),
        shadow_maker=shadow_maker,
        f3_mapping_t150=dict(NCAAB=f3_nc_m_stats, NBA=f3_nba_m_stats),
        f3_maker=dict(entry_target_minutes_to_tip=f3_maker.get("entry_target_minutes_to_tip"),
                      n_selected_tickers=f3_maker.get("n_selected_tickers"),
                      n_quote_rows=f3_maker.get("n_quote_rows"),
                      n_pairs_with_quotes=f3_maker.get("n_pairs_with_quotes"),
                      pair_stats=f3_maker.get("pair_stats", []),
                      tests=f3_maker.get("tests", [])),
        frozen_eval=frozen_eval,
        blind_recompute=blind_recompute,
        multiplicity=mult,
        gates=gates,
        tests=TESTS,
    ))
    write_outputs(result)
    # Cleanup intermediate files / cache
    try:
        for pth in list(WORK.glob("tmp_*")) + list(WORK.glob("*.pkl")):
            try:
                pth.unlink()
            except Exception:
                pass
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception:
        pass
    log("done.")


if __name__ == "__main__":
    main()
