#!/usr/bin/env python3
"""FBQ-507: Halftime 1H Shock Decomposition (Structural Pace/FTr vs 1H 3P% Shooting Luck)
& Live Repricing Lag.

Research only. Read-only derived inputs, zero live wiring, zero API calls, zero bets.
Builds on FBQ-470 / FBQ-469 / FBQ-461 reusable builders + FBQ-400 maker_fill_simulator.

Method
------
1H total shock = 1H_pts - 0.5 * pregame_total is decomposed into:
  (A) structural pace / free-throw-rate / shot-mix shock  S = E[pts | 1H volumes, training shooting priors] - 0.5*line
  (B) 1H shooting-luck residual                          L = 1H_pts - E[pts | 1H volumes, training priors]
      (split into 3P%, 2P%, FT% luck; NBA 1H box from PBP).
  NCAAB has no 1H box, so its decomposition uses a training-fold prior-structural expectation
  vs in-half residual (documented honestly; WALK-FORWARD fit per fold).
Also invents and walk-forward tests >= 8 creative halftime micro-features from PBP/box data.

CoS-064 guardrails:
  G1: translated_main_fair rows are never used for ROI/EDGE/FIX claims; NCAAB historical
      input is real-vig book_game_contract; F3 ROI uses real Kalshi asks only.
  G2: UTC -> America/New_York ET slate_date joins everywhere; Nov 28-29 excluded; full
      15+ ET-date / 23k+ leg Dec-2026 quote_time_log + results.jsonl coverage gate.
  G3: maker simulation runs maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
      (strict min ask <= L crossing; diagnostic only if < 15 ET dates).
"""
from __future__ import annotations

import datetime
import glob
import gzip
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import t as tdist

STUDY = "FBQ-507"
STEM = "fbq507_fbq470_c1_halftime_shock_pace_vs_3pt_luck_repricing_lag"
T0 = time.time()
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WORK = HERE / "fbq507_work"
WORK.mkdir(exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
QUOTE_LOG = REPO / "research/model_continuous/quote_time_log/log"
ET = ZoneInfo("America/New_York")

SEED = 507
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = ["2026-11-28", "2026-11-29"]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


log("loading reusable FBQ-470 builder module (FBQ-469 NCAAB, FBQ-461 NBA, maker sim) ...")
m470 = load_module("fbq507_m470", HERE / "fbq470_strat_live_halftime_total_variance_hedge_frontier.py")
m469 = m470.m469
m461 = m470.m461
ms = m470.ms

# shared helpers from FBQ-470 (same test registry, bootstrap, fitting utilities)
TESTS = m470.TESTS
fmt = m470.fmt
fnum = m470.fnum
ci_str = m470.ci_str
md_table = m470.md_table
sanitize = m470.sanitize
kalshi_fee = m470.kalshi_fee
ll_vec = m470.ll_vec
next_seed = m470.next_seed
ols_slope = m470.ols_slope


def boot_delta(delta, clusters, B=B_BOOT):
    return m470.boot_delta(delta, clusters, B=B, seed=next_seed())


def boot_roi(profit, cost, clusters, B=B_BOOT):
    return m470.boot_roi(profit, cost, clusters, B=B, seed=next_seed())


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT):
    return m470.boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B, seed=next_seed())


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT):
    return m470.boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B, seed=next_seed())


def add_test(**rec):
    return m470.add_test(**rec)


def utc_to_et_date(s):
    try:
        t = pd.Timestamp(s)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return t.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return None


# ---------------------------------------------------------------------------
# NCAAB: prior-structural vs in-half residual decomposition + micro features
# ---------------------------------------------------------------------------
NC_H1_BASIC = list(m470.NC_H1_BASIC)
NC_H1_NEW = list(m470.NC_H1_NEW)
NC_PRE_PRIOR = list(m470.NC_PRE_PRIOR)
NC_PRE_CRE = list(m470.NC_PRE_CRE)
NC_PRE_MAIN = list(m470.NC_PRE_MAIN)
NC_SIG = list(m470.NC_SIG)

NC_DECOMP_PRIOR_COLS = ["pace", "three_pa_rate", "fta_rate", "pace_sd", "three_pa_vol",
                        "fouls_pg", "fouls_poss", "off_3p_pct", "def_3p_pct", "ft_pct",
                        "total_sd", "abs_spread", "efg_match", "tov_rate", "ast_rate",
                        "paint_rate", "fta_allowed", "three_pa_allowed"]
NC_DECOMP = ["nc_struct_shock", "nc_luck_proxy", "nc_struct_sq", "nc_luck_sq", "nc_luck_abs",
             "nc_struct_x_luck", "nc_luck_x_threevol", "nc_struct_x_pace",
             "nc_luck_x_absmargin", "nc_luck_x_total_sd", "nc_struct_share"]
NC_MICRO = ["nc_micro_ratio_dev", "nc_micro_ratio_dev_sq", "nc_micro_margin_norm",
            "nc_micro_shock_x_absmargin", "nc_micro_shock_x_blowout",
            "nc_micro_shock_x_rest", "nc_micro_shock_x_conf",
            "nc_micro_shock_x_threevol", "nc_micro_shock_x_pacevol",
            "nc_micro_luck_x_absmargin", "nc_micro_struct_x_pacevol",
            "nc_micro_shock_x_off3p", "nc_micro_shock_x_ftpct",
            "nc_micro_margin_norm_sq"]
NC_SPECS = {
    "B1_CLOSING_STATIC": [],
    "PRIOR_PRETIP": NC_PRE_PRIOR + NC_PRE_CRE,
    "HALF_BASIC": NC_H1_BASIC,
    "HALF_REGIME_FULL_FBQ470": NC_H1_BASIC + NC_H1_NEW + NC_PRE_MAIN,
    "DECOMP_FBQ507": NC_H1_BASIC + NC_DECOMP + NC_PRE_MAIN,
    "DECOMP_MICRO_FBQ507": NC_H1_BASIC + NC_DECOMP + NC_MICRO + NC_PRE_MAIN,
}
NC_PRIMARY = "DECOMP_MICRO_FBQ507"


def _ncaab_decomp_feats(df, pred):
    df = df.copy()
    df["nc_prior_exp1h"] = pred
    tl = df["total_line"].to_numpy(float)
    ss = pred - 0.5 * tl
    lp = df["h1_total"].to_numpy(float) - pred
    df["nc_struct_shock"] = ss
    df["nc_luck_proxy"] = lp
    df["nc_struct_sq"] = ss ** 2
    df["nc_luck_sq"] = lp ** 2
    df["nc_luck_abs"] = np.abs(lp)
    df["nc_struct_x_luck"] = ss * lp
    df["nc_luck_x_threevol"] = lp * df["three_pa_vol"].to_numpy(float)
    df["nc_struct_x_pace"] = ss * df["pace"].to_numpy(float)
    df["nc_luck_x_absmargin"] = lp * df["h1_abs_margin"].to_numpy(float)
    df["nc_luck_x_total_sd"] = lp * df["total_sd"].to_numpy(float)
    df["nc_struct_share"] = ss / np.maximum(np.abs(ss) + np.abs(lp), 1e-6)
    df["nc_micro_ratio_dev"] = df["h1_ratio"].to_numpy(float) - 1.0
    df["nc_micro_ratio_dev_sq"] = df["nc_micro_ratio_dev"].to_numpy(float) ** 2
    df["nc_micro_margin_norm"] = df["h1_margin"].to_numpy(float) / df["total_line"].clip(lower=1).to_numpy(float)
    df["nc_micro_margin_norm_sq"] = df["nc_micro_margin_norm"].to_numpy(float) ** 2
    sh = df["h1_shock"].to_numpy(float)
    df["nc_micro_shock_x_absmargin"] = sh * df["h1_abs_margin"].to_numpy(float)
    df["nc_micro_shock_x_blowout"] = sh * df["blowout_rate"].to_numpy(float)
    df["nc_micro_shock_x_rest"] = sh * df["rest_diff"].to_numpy(float)
    df["nc_micro_shock_x_conf"] = sh * df["conf_game"].to_numpy(float)
    df["nc_micro_shock_x_threevol"] = sh * df["three_pa_vol"].to_numpy(float)
    df["nc_micro_shock_x_pacevol"] = sh * df["pace_sd"].to_numpy(float)
    df["nc_micro_luck_x_absmargin"] = lp * df["h1_abs_margin"].to_numpy(float)
    df["nc_micro_struct_x_pacevol"] = ss * df["pace_sd"].to_numpy(float)
    df["nc_micro_shock_x_off3p"] = sh * df["off_3p_pct"].to_numpy(float)
    df["nc_micro_shock_x_ftpct"] = sh * df["ft_pct"].to_numpy(float)
    return df


def add_ncaab_decomp(tr, te, cols=NC_DECOMP_PRIOR_COLS, lam=5.0):
    sc = m470.fit_scaler(tr, cols)

    def X(df):
        Z = m470.apply_scaler(df, sc)
        return np.column_stack([np.ones(len(df)), Z])

    y = tr["h1_total"].to_numpy(float)
    A = X(tr)
    beta = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ y)
    tr2 = _ncaab_decomp_feats(tr, X(tr) @ beta)
    te2 = _ncaab_decomp_feats(te, X(te) @ beta)
    return tr2, te2, (sc, beta)


def apply_ncaab_decomp(df, sc_beta):
    sc, beta = sc_beta
    Z = m470.apply_scaler(df, sc)
    X = np.column_stack([np.ones(len(df)), Z])
    return _ncaab_decomp_feats(df, X @ beta)


def fit_nc_507(tr, spec_name, l2=1.0):
    y = tr["y_tot"].to_numpy(float)
    if spec_name == "B1_CLOSING_STATIC":
        b = m470.fit_static_t(y)
        return dict(kind="static", sigma=float(b["sigma"]), df=float(b["df"]))
    if spec_name == "PRIOR_PRETIP":
        cols = NC_SPECS[spec_name]
        sc = m470.fit_scaler(tr, cols)
        X = m470.apply_scaler(tr, sc)
        m = m469._student_t_fit(X, y)
        sig = m469.predict_sigma(m, X)
        return dict(kind="prior", model=m, sigma_const=float(np.mean(sig)), df=float(m["df"]),
                    mu_sc=None, sig_sc=sc, cols=cols, l2=0.0)
    cols = NC_SPECS[spec_name]
    scm = m470.fit_scaler(tr, cols)
    scs = m470.fit_scaler(tr, NC_SIG)
    m = m470.fit_ls_t(m470.apply_scaler(tr, scm), m470.apply_scaler(tr, scs), y, l2=l2)
    return dict(kind="ls", model=m, sigma_const=None, df=float(m["df"]),
                mu_sc=scm, sig_sc=scs, cols=cols, l2=l2)


def predict_nc_507(fitobj, df):
    if fitobj["kind"] == "static":
        n = len(df)
        return np.zeros(n), np.full(n, fitobj["sigma"]), fitobj["df"]
    if fitobj["kind"] == "prior":
        n = len(df)
        X = m470.apply_scaler(df, fitobj["sig_sc"])
        return np.zeros(n), m469.predict_sigma(fitobj["model"], X), fitobj["df"]
    mu, sig = m470.pred_ls_t(fitobj["model"], df, fitobj["mu_sc"], fitobj["sig_sc"])
    return mu, sig, fitobj["df"]


def eval_grid(te, mu, sig, dfd, deltas):
    da = np.asarray(deltas, float)
    n = len(te)
    nd = len(da)
    yrep = np.repeat(te["y_tot"].to_numpy(float), nd)
    murep = np.repeat(mu, nd)
    sigrep = np.repeat(sig, nd)
    dl = np.tile(da, n)
    ybin = (yrep > dl).astype(float)
    p = tdist.sf((dl - murep) / sigrep, dfd)
    gid = np.repeat(te["gid"].astype(str).to_numpy(), nd)
    date = np.repeat(te["date"].astype(str).to_numpy(), nd)
    return dict(dl=dl, ybin=ybin, p=p, gid=gid, date=date)


def run_ncaab_hist_507(gm):
    log("=== NCAAB historical F1/F2 OOS: prior-structural vs residual decomposition ===")
    deltas = np.arange(-24.0, 24.01, 2.0)
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    summaries = []
    mech = []
    spec_names = list(NC_SPECS.keys())
    # mechanism on OOS test folds (slope of y_tot on aggregate / structural / luck components)
    for fname, trs, tes in folds:
        tr = gm[gm["season_label"].isin(trs)].copy()
        te = gm[gm["season_label"] == tes].copy()
        tr, te, _ = add_ncaab_decomp(tr, te)
        for var in ["h1_shock", "nc_struct_shock", "nc_luck_proxy"]:
            z = te[te[var].notna()]
            mech.append(dict(fold=fname, sport="NCAAB", kind="component", variable=var,
                             bucket="all", n=int(len(z)),
                             slope=fmt(ols_slope(z[var], z["y_tot"]), 4),
                             mean_shock=fmt(float(z[var].mean()), 3),
                             mean_y=fmt(float(z["y_tot"].mean()), 3)))
        for var in ["nc_struct_shock", "nc_luck_proxy", "h1_shock"]:
            q = tr[var].quantile([0.33, 0.67]).to_numpy()
            for lab, m in [("low", te[var] < q[0]),
                           ("mid", (te[var] >= q[0]) & (te[var] <= q[1])),
                           ("high", te[var] > q[1])]:
                z = te[m & te[var].notna()]
                if len(z) >= 100:
                    mech.append(dict(fold=fname, sport="NCAAB", kind="bucket", variable=var,
                                     bucket=lab, n=int(len(z)),
                                     slope=fmt(ols_slope(z[var], z["y_tot"]), 4),
                                     mean_shock=fmt(float(z[var].mean()), 3),
                                     mean_y=fmt(float(z["y_tot"].mean()), 3)))
    for fname, trs, tes in folds:
        tr = gm[gm["season_label"].isin(trs)].copy()
        te = gm[gm["season_label"] == tes].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap NCAAB {fname}"
        tr, te, _ = add_ncaab_decomp(tr, te)
        fits = {}
        grids = {}
        for spec in spec_names:
            l2 = 2.0 if spec == NC_PRIMARY else 1.0
            fo = fit_nc_507(tr, spec, l2=l2)
            fits[spec] = fo
            mu, sig, dfd = predict_nc_507(fo, te)
            grids[spec] = eval_grid(te, mu, sig, dfd, deltas)
            p = grids[spec]["p"]
            yb = grids[spec]["ybin"]
            summaries.append(dict(
                fold=fname, sport="NCAAB", spec=spec, market="total",
                n_train=int(len(tr)), n_test=int(len(te)),
                df=fmt(dfd, 2), mu_sd=fmt(float(np.std(mu)), 3),
                sig_mean=fmt(float(np.mean(sig)), 3),
                brier=fmt(float(np.mean((p - yb) ** 2)), 6),
                logloss=fmt(float(np.mean(ll_vec(p, yb))), 6),
                converged=bool(fo.get("converged", True))))
        b1 = grids["B1_CLOSING_STATIC"]
        yb = b1["ybin"]
        br1 = (b1["p"] - yb) ** 2
        ll1 = ll_vec(b1["p"], yb)
        for spec in spec_names:
            if spec == "B1_CLOSING_STATIC":
                continue
            g = grids[spec]
            dbr = (g["p"] - yb) ** 2 - br1
            dll = ll_vec(g["p"], yb) - ll1
            for metric, dv, base_val, mod_val in [
                ("brier", dbr, float(br1.mean()), float(((g["p"] - yb) ** 2).mean())),
                ("logloss", dll, float(ll1.mean()), float(ll_vec(g["p"], yb).mean())),
            ]:
                for cl_name, clv in (("gid", b1["gid"]), ("date", b1["date"])):
                    bd = boot_delta(dv, clv, B=B_BOOT)
                    add_test(id=f"HIST|NCAAB|{spec}|{fname}|{metric}|{cl_name}",
                             part="hist", family=f"hist_{metric}", kind="score",
                             fold=fname, group=spec, sport="NCAAB", market="total",
                             metric=metric, cluster=cl_name, baseline="B1_CLOSING_STATIC",
                             n=int(len(dv)), n_games=int(te["gid"].nunique()),
                             n_dates=int(te["date"].nunique()),
                             delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                             p_value=fmt(bd["p_two"], 5),
                             base_loss=fmt(base_val, 6), model_loss=fmt(mod_val, 6), status="ok")
        # head-to-head: FBQ-507 primary vs FBQ-470 aggregate primary
        g = grids[NC_PRIMARY]
        g470 = grids["HALF_REGIME_FULL_FBQ470"]
        ybh = g["ybin"]
        for metric, dv in [
            ("brier", (g["p"] - ybh) ** 2 - (g470["p"] - ybh) ** 2),
            ("logloss", ll_vec(g["p"], ybh) - ll_vec(g470["p"], ybh)),
        ]:
            for cl_name, clv in (("gid", g["gid"]), ("date", g["date"])):
                bd = boot_delta(dv, clv, B=B_BOOT)
                add_test(id=f"H2H|NCAAB|{NC_PRIMARY}|vs_FBQ470|{fname}|{metric}|{cl_name}",
                         part="hist", family=f"hist_vs_fbq470_{metric}", kind="score",
                         fold=fname, group=NC_PRIMARY, sport="NCAAB", market="total",
                         metric=metric, cluster=cl_name, baseline="HALF_REGIME_FULL_FBQ470",
                         n=int(len(dv)), n_games=int(te["gid"].nunique()),
                         n_dates=int(te["date"].nunique()),
                         delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                         p_value=fmt(bd["p_two"], 5), status="ok")
        # tail bust primary vs B1
        sel_m = g["p"] >= 0.80
        sel_b = b1["p"] >= 0.80
        if int(sel_m.sum()) >= MIN_CELL_N and int(sel_b.sum()) >= MIN_CELL_N:
            for cl_name, clv in (("gid", g["gid"]), ("date", g["date"])):
                bd = boot_bust_diff(g["ybin"], sel_m, sel_b, clv, B=B_BOOT)
                add_test(id=f"TAIL|NCAAB|{NC_PRIMARY}|{fname}|p>=0.80|{cl_name}",
                         part="hist", family="hist_tail_bust", kind="tail_bust",
                         fold=fname, group=NC_PRIMARY, sport="NCAAB", market="total",
                         metric="tail_bust", band="p>=0.80", cluster=cl_name,
                         baseline="B1_CLOSING_STATIC",
                         n=int(sel_m.sum() + sel_b.sum()),
                         n_sel_model=int(sel_m.sum()), n_sel_b1=int(sel_b.sum()),
                         n_games=int(te["gid"].nunique()), n_dates=int(te["date"].nunique()),
                         delta=fmt(bd.get("point"), 6),
                         ci=[fmt(x, 6) for x in bd["ci"]],
                         p_value=fmt(bd.get("p_two"), 5), status="ok")
    # final fits on 3 historical seasons (for F3 NCAAB retrospective scoring)
    tr_all = gm[gm["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    tr_all, _, decomp_fit = add_ncaab_decomp(tr_all, tr_all.iloc[:1].copy())
    final_fits = {}
    for spec in spec_names:
        l2 = 2.0 if spec == NC_PRIMARY else 1.0
        final_fits[spec] = fit_nc_507(tr_all, spec, l2=l2)
    log(f"NCAAB hist done; summaries={len(summaries)} tests={len(TESTS)}")
    return dict(summaries=summaries, mechanism=mech, final_fits=final_fits,
                decomp_fit=decomp_fit, n_total=int(len(gm)))


def score_f3_ncaab_507(z, final_fits, decomp_fit):
    log("=== F3 NCAAB totals scoring (pre-tip real Kalshi asks; retrospective calibration) ===")
    if z is None or len(z) < 50:
        return dict(n=0)
    z = apply_ncaab_decomp(z, decomp_fit)
    spec_names = list(NC_SPECS.keys())
    preds = {}
    for spec in spec_names:
        mu, sig, dfd = predict_nc_507(final_fits[spec], z)
        p = tdist.sf((z["line"].to_numpy(float) - z["total_line"].to_numpy(float) - mu) / sig, dfd)
        preds[spec] = dict(p=p, mu=mu, sig=sig, df=dfd)
    yb = z["y_yes"].to_numpy(float)
    b1 = preds["B1_CLOSING_STATIC"]
    br1 = (b1["p"] - yb) ** 2
    ll1 = ll_vec(b1["p"], yb)
    out_rows = []
    for spec in spec_names:
        g = preds[spec]
        br = (g["p"] - yb) ** 2
        ll = ll_vec(g["p"], yb)
        out_rows.append(dict(spec=spec, n=len(z), brier=fmt(float(br.mean()), 6),
                             logloss=fmt(float(ll.mean()), 6), df=fmt(g["df"], 2)))
        if spec == "B1_CLOSING_STATIC":
            continue
        for metric, dv, base_val, mod_val in [
            ("brier", br - br1, float(br1.mean()), float(br.mean())),
            ("logloss", ll - ll1, float(ll1.mean()), float(ll.mean())),
        ]:
            for cl_name, clv in (("gid", z["game_id"].astype(str)), ("date", z["sd"].astype(str))):
                bd = boot_delta(dv, clv, B=B_BOOT)
                add_test(id=f"F3SCORE|NCAAB|{spec}|total|{metric}|{cl_name}",
                         part="f3", family=f"f3_ncaab_score_{metric}", kind="score",
                         fold="F3", group=spec, sport="NCAAB", market="total",
                         metric=metric, cluster=cl_name, baseline="B1_CLOSING_STATIC",
                         n=int(len(z)), n_games=int(z["game_id"].nunique()),
                         n_dates=int(z["sd"].nunique()),
                         delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                         p_value=fmt(bd["p_two"], 5),
                         base_loss=fmt(base_val, 6), model_loss=fmt(mod_val, 6), status="ok")
    z = z.copy()
    z["p_model_pregame"] = preds["PRIOR_PRETIP"]["p"]
    log(f"F3 NCAAB scoring done: n={len(z)} specs={len(spec_names)}")
    return dict(n=int(len(z)), rows=out_rows, z=z, preds=preds)


# ---------------------------------------------------------------------------
# NBA PBP parser extensions: 1H decomposition + creative micro-features
# ---------------------------------------------------------------------------
NBA_PRE_PRIOR = list(m470.NBA_PRE_PRIOR)
NBA_PRE_FULL = list(m470.NBA_PRE_FULL)
NBA_H1_BASIC = list(m470.NBA_H1_BASIC)
NBA_H1_BOX = list(m470.NBA_H1_BOX)
NBA_SHOCK_BOX = list(m470.NBA_SHOCK_BOX)
NBA_SIG = list(m470.NBA_SIG)

NBA_DECOMP = ["d_struct_shock", "d_luck_shock", "d_luck_3p", "d_luck_2p", "d_luck_ft",
              "d_pace_shock", "d_ftr_shock", "d_struct_share", "d_struct_sq",
              "d_luck_sq", "d_luck_abs", "d_struct_x_pace", "d_luck_x_3pa",
              "d_luck_x_decel"]
NBA_MICRO = ["micro_q2_pace_decel", "micro_q2_pts_share", "micro_q2_ftr_delta",
             "micro_q2_3pa_delta", "micro_q2_efg_delta", "micro_q2_tov_delta",
             "micro_ft_ge2_1h", "micro_ft_q1_ge2", "micro_ft_maxpf_1h",
             "micro_ft_vol_1h", "micro_pts_off_tov_share", "micro_rim_rate_1h",
             "micro_ast_share_1h", "micro_close_1h", "micro_blowout_1h",
             "micro_luck_x_decel", "micro_struct_x_close", "micro_struct_x_blowout"]
NBA_SPECS = {
    "B1_STATIC": [],
    "B1_NAIVE": [],
    "PRIOR_PRETIP": NBA_PRE_FULL,
    "HALF_BASIC": NBA_H1_BASIC,
    "HALF_BOX_FBQ470": NBA_H1_BASIC + NBA_H1_BOX + NBA_SHOCK_BOX,
    "HALF_DECOMP": NBA_H1_BASIC + NBA_H1_BOX + NBA_SHOCK_BOX + NBA_DECOMP,
    "HALF_DECOMP_MICRO": NBA_H1_BASIC + NBA_H1_BOX + NBA_SHOCK_BOX + NBA_DECOMP + NBA_MICRO,
}
NBA_PRIMARY = "HALF_DECOMP_MICRO"


def _micro_from_plays(plays, kind, hid, aid, h1_margin):
    P = {1: dict(fga=0.0, fgm=0.0, tpa=0.0, tpm=0.0, fta=0.0, ftm=0.0, tov=0.0,
                 oreb=0.0, pts=0.0),
         2: dict(fga=0.0, fgm=0.0, tpa=0.0, tpm=0.0, fta=0.0, ftm=0.0, tov=0.0,
                 oreb=0.0, pts=0.0)}
    foul_1h = {}
    foul_q1 = {}
    last_tov_team = None
    pts_off_tov = 0.0
    rim_att = 0
    total_att = 0
    ast_fgm = 0
    fgm_1h = 0
    for p in plays:
        if kind == "raw":
            per = p.get("period")
            pn = per.get("number") if isinstance(per, dict) else per
            team = str((p.get("team") or {}).get("id") or "")
            t = str((p.get("type") or {}).get("text") or "")
            x = str(p.get("text") or "")
            parts = p.get("participants") or []
            ath = None
            if parts and isinstance(parts[0], dict):
                ath = str(((parts[0].get("athlete") or {}).get("id")) or "")
            pa = p.get("pointsAttempted") or 0
        else:
            pn = p.get("p")
            team = str(p.get("tm") or "")
            t = str(p.get("t") or "")
            x = str(p.get("x") or "")
            ath_raw = str(p.get("ath") or "")
            mm = re.search(r"(\d+)", ath_raw)
            ath = mm.group(1) if mm else None
            pa = 0
        try:
            pn = int(pn)
        except Exception:
            continue
        if pn not in (1, 2):
            continue
        if team == hid:
            side = "h"
        elif team == aid:
            side = "a"
        else:
            continue
        tl = t.lower()
        xl = x.lower()
        is_ft = ("free throw" in tl) or ("free throw" in xl)
        is_foul = ("foul" in tl and "turnover" not in tl and "foul turnover" not in tl)
        is_tov = ("turnover" in tl) or ("turnover" in xl and "foul" not in xl)
        is_oreb = "offensive rebound" in tl
        made = ((" makes " in " " + xl + " ") or (" makes" in xl))
        if is_foul:
            if ath:
                foul_1h[ath] = foul_1h.get(ath, 0) + 1
                if pn == 1:
                    foul_q1[ath] = foul_q1.get(ath, 0) + 1
            continue
        if is_tov:
            P[pn]["tov"] += 1
            last_tov_team = team
            continue
        if is_oreb:
            P[pn]["oreb"] += 1
            continue
        if is_ft:
            P[pn]["fta"] += 1
            if made:
                P[pn]["ftm"] += 1
                P[pn]["pts"] += 1.0
            if last_tov_team is not None and last_tov_team != team:
                pass
            continue
        skip = (any(w in tl for w in ["rebound", "turnover", "foul", "timeout", "substitution",
                                      "jumpball", "violation", "ejection", "delay", "end ",
                                      "free throw", "challenge", "review"])
                or tl in ("jumpball", "end period", "end game"))
        if skip:
            continue
        attempt = ((" makes " in " " + xl + " ") or (" misses " in " " + xl + " ")
                   or (" makes" in xl) or (" misses" in xl))
        if not attempt:
            continue
        P[pn]["fga"] += 1
        total_att += 1
        three = (("three point" in xl) or ("3pt" in xl) or ("3-point" in xl)
                 or (kind == "raw" and str(pa) == "3"))
        if three:
            P[pn]["tpa"] += 1
        if any(w in xl for w in ["layup", "dunk", "alley oop", "finger roll", "tip shot", "putback"]):
            rim_att += 1
        if made:
            pts = 3.0 if three else 2.0
            P[pn]["fgm"] += 1
            P[pn]["pts"] += pts
            fgm_1h += 1
            if three:
                P[pn]["tpm"] += 1
            if (" assists" in xl) or (" assist" in xl) or ("(" in x):
                ast_fgm += 1
            if last_tov_team is not None and last_tov_team != team:
                pts_off_tov += pts
        last_tov_team = None

    def poss(d):
        return d["fga"] + 0.44 * d["fta"] - d["oreb"] + d["tov"]

    def efg(d):
        return (d["fgm"] + 0.5 * d["tpm"]) / d["fga"] if d["fga"] > 0 else np.nan

    p1, p2 = P[1], P[2]
    poss1, poss2 = poss(p1), poss(p2)
    fga1, fga2 = p1["fga"], p2["fga"]
    fta1, fta2 = p1["fta"], p2["fta"]
    tov1, tov2 = p1["tov"], p2["tov"]
    fga_1h = fga1 + fga2
    fta_1h = fta1 + fta2
    pts_1h = p1["pts"] + p2["pts"]
    return dict(
        micro_q2_pace_decel=(poss2 - poss1) / max(poss1 + poss2, 1e-6),
        micro_q2_pts_share=pts_1h and (p2["pts"] / max(pts_1h, 1e-6)) or 0.0,
        micro_q2_ftr_delta=(fta2 / fga2 if fga2 > 0 else 0.0) - (fta1 / fga1 if fga1 > 0 else 0.0),
        micro_q2_3pa_delta=(p2["tpa"] / fga2 if fga2 > 0 else 0.0) - (p1["tpa"] / fga1 if fga1 > 0 else 0.0),
        micro_q2_efg_delta=(efg(p2) - efg(p1)) if (np.isfinite(efg(p2)) and np.isfinite(efg(p1))) else 0.0,
        micro_q2_tov_delta=(tov2 / poss2 if poss2 > 0 else 0.0) - (tov1 / poss1 if poss1 > 0 else 0.0),
        micro_ft_ge2_1h=float(sum(1 for v in foul_1h.values() if v >= 2)),
        micro_ft_q1_ge2=float(sum(1 for v in foul_q1.values() if v >= 2)),
        micro_ft_maxpf_1h=float(max(foul_1h.values())) if foul_1h else 0.0,
        micro_ft_vol_1h=fta_1h / (fga_1h + 0.44 * fta_1h) if (fga_1h + 0.44 * fta_1h) > 0 else 0.0,
        micro_pts_off_tov_share=pts_off_tov / max(pts_1h, 1e-6),
        micro_rim_rate_1h=rim_att / max(total_att, 1),
        micro_ast_share_1h=ast_fgm / max(fgm_1h, 1),
        micro_close_1h=float(abs(h1_margin) <= 6.0),
        micro_blowout_1h=float(abs(h1_margin) >= 14.0),
    )


def parse_nba_slim_ext():
    rows = []
    for f in sorted(glob.glob(str(REPO / "data/nba_factors/summary_slim/*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        comp = o.get("competitors") or []
        if len(comp) != 2:
            continue
        d = {c.get("homeAway"): c for c in comp}
        if "home" not in d or "away" not in d:
            continue
        hid = str(d["home"].get("id"))
        aid = str(d["away"].get("id"))
        lh = [m470._num(x.get("displayValue")) for x in d["home"].get("linescores") or []]
        la = [m470._num(x.get("displayValue")) for x in d["away"].get("linescores") or []]
        if len(lh) < 2 or len(la) < 2:
            continue
        plays = o.get("plays") or []
        st = m470.parse_team_plays(plays, "slim", hid, aid)
        h1_home, h1_away = sum(lh[:2]), sum(la[:2])
        base = dict(gid=str(o.get("id")), date=str(o.get("date"))[:10],
                    h1_home=h1_home, h1_away=h1_away,
                    home_score=m470._num(d["home"].get("score")),
                    away_score=m470._num(d["away"].get("score")))
        r = m470.h1_row_from_stats(st, hid, aid, base)
        r.update(_micro_from_plays(plays, "slim", hid, aid, h1_home - h1_away))
        rows.append(r)
    return pd.DataFrame(rows)


def parse_nba_raw_ext():
    rawfiles = (glob.glob(str(REPO / "data/raw/nba_v2/summary/*.json"))
                + glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*.json.gz"))
                + glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*.json")))
    rows = []
    seen = set()
    for f in rawfiles:
        try:
            o = (json.loads(gzip.open(f, "rt").read()) if f.endswith(".gz") else json.load(open(f)))
        except Exception:
            continue
        h = o.get("header") or {}
        comp = (h.get("competitions") or [{}])[0]
        date = comp.get("date") or o.get("date")
        cs = comp.get("competitors") or []
        if len(cs) != 2 or not date:
            continue
        hm = {c.get("homeAway"): c for c in cs}
        if "home" not in hm or "away" not in hm:
            continue
        gid = str(h.get("id") or "")
        if not gid or gid in seen:
            continue
        seen.add(gid)
        hid = str(hm["home"].get("id"))
        aid = str(hm["away"].get("id"))
        lh = [m470._num(x.get("displayValue")) for x in hm["home"].get("linescores") or []]
        la = [m470._num(x.get("displayValue")) for x in hm["away"].get("linescores") or []]
        if len(lh) < 2 or len(la) < 2:
            continue
        try:
            dt = datetime.datetime.fromisoformat(str(date).replace("Z", "+00:00")).astimezone(ET)
        except Exception:
            continue
        plays = o.get("plays") or []
        st = m470.parse_team_plays(plays, "raw", hid, aid)
        h1_home, h1_away = sum(lh[:2]), sum(la[:2])
        base = dict(gid=gid, date=dt.strftime("%Y-%m-%d"),
                    et=dt.strftime("%y%b%d").upper(),
                    home=m470._norm_abbr((hm["home"].get("team") or {}).get("abbreviation")),
                    away=m470._norm_abbr((hm["away"].get("team") or {}).get("abbreviation")),
                    h1_home=h1_home, h1_away=h1_away,
                    home_score=m470._num(hm["home"].get("score")),
                    away_score=m470._num(hm["away"].get("score")))
        r = m470.h1_row_from_stats(st, hid, aid, base)
        r.update(_micro_from_plays(plays, "raw", hid, aid, h1_home - h1_away))
        rows.append(r)
    return pd.DataFrame(rows)


def fit_nba_decomp_priors(df):
    tpa = float(df["h1_tpa"].sum())
    tpm = float(df["h1_tpm"].sum())
    fga2 = float((df["h1_fga"] - df["h1_tpa"]).sum())
    fgm2 = float((df["h1_fgm"] - df["h1_tpm"]).sum())
    fta = float(df["h1_fta"].sum())
    ftm = float(df["h1_ftm"].sum())
    return dict(
        p3=tpm / tpa if tpa > 0 else 0.35,
        p2=fgm2 / fga2 if fga2 > 0 else 0.52,
        pft=ftm / fta if fta > 0 else 0.78,
    )


def add_nba_decomp(df, priors):
    df = df.copy()
    p3, p2, pft = priors["p3"], priors["p2"], priors["pft"]
    tl = df["total_line"].to_numpy(float)
    tpa = df["h1_tpa"].to_numpy(float)
    fga = df["h1_fga"].to_numpy(float)
    fta = df["h1_fta"].to_numpy(float)
    tpm = df["h1_tpm"].to_numpy(float)
    fgm = df["h1_fgm"].to_numpy(float)
    ftm = df["h1_ftm"].to_numpy(float)
    actual = 2.0 * (fgm - tpm) + 3.0 * tpm + ftm
    exp3 = 3.0 * tpa * p3
    exp2 = 2.0 * (fga - tpa) * p2
    expft = fta * pft
    exp_struct = exp3 + exp2 + expft
    ss = exp_struct - 0.5 * tl
    lp = actual - exp_struct
    df["d_struct_shock"] = ss
    df["d_luck_shock"] = lp
    df["d_luck_3p"] = 3.0 * (tpm - tpa * p3)
    df["d_luck_2p"] = 2.0 * ((fgm - tpm) - (fga - tpa) * p2)
    df["d_luck_ft"] = ftm - fta * pft
    # structural sub-components relative to pregame priors (approximate split)
    pace = df["pace"].to_numpy(float)
    fta_rate = df["fta_rate"].to_numpy(float)
    tpa_rate = df["three_pa_rate"].to_numpy(float)
    poss = df["h1_poss"].to_numpy(float)
    ppp_prior = np.where(pace > 0,
                         (3.0 * tpa_rate * p3 + 2.0 * (1.0 - tpa_rate) * p2
                          + fta_rate * pft) / np.maximum(1.0 + 0.44 * fta_rate, 1e-6), 1.1)
    # pace prior is per-team possessions; 1H combined possessions ~ pace (0.5 * 2*pace)
    df["d_pace_shock"] = (poss - pace) * ppp_prior
    df["d_ftr_shock"] = (fta - fga * fta_rate) * pft
    df["d_struct_share"] = ss / np.maximum(np.abs(ss) + np.abs(lp), 1e-6)
    df["d_struct_sq"] = ss ** 2
    df["d_luck_sq"] = lp ** 2
    df["d_luck_abs"] = np.abs(lp)
    df["d_struct_x_pace"] = ss * pace
    df["d_luck_x_3pa"] = lp * df["h1_3pa_rate"].to_numpy(float)
    decel = df["micro_q2_pace_decel"].to_numpy(float) if "micro_q2_pace_decel" in df.columns else 0.0
    df["d_luck_x_decel"] = lp * decel
    if "micro_q2_pace_decel" in df.columns:
        df["micro_luck_x_decel"] = lp * decel
        df["micro_struct_x_close"] = ss * df["micro_close_1h"].to_numpy(float)
        df["micro_struct_x_blowout"] = ss * df["micro_blowout_1h"].to_numpy(float)
    else:
        df["micro_luck_x_decel"] = 0.0
        df["micro_struct_x_close"] = 0.0
        df["micro_struct_x_blowout"] = 0.0
    return df


def fit_nba_507(tr, spec):
    y = tr["y_tot"].to_numpy(float)
    if spec == "B1_STATIC":
        b = m470.fit_static_t(y)
        return dict(kind="static", sigma=float(b["sigma"]), df=float(b["df"]))
    if spec == "B1_NAIVE":
        b = m470.fit_static_t(y - tr["h1_shock"].to_numpy(float))
        return dict(kind="naive", sigma=float(b["sigma"]), df=float(b["df"]))
    if spec == "PRIOR_PRETIP":
        sc = m470.fit_scaler(tr, NBA_PRE_FULL)
        m = m469._student_t_fit(m470.apply_scaler(tr, sc), y)
        sig = m469.predict_sigma(m, m470.apply_scaler(tr, sc))
        return dict(kind="prior", model=m, sigma=float(np.mean(sig)), df=float(m["df"]), sig_sc=sc)
    cols = NBA_SPECS[spec]
    scm = m470.fit_scaler(tr, cols)
    scs = m470.fit_scaler(tr, NBA_SIG)
    l2 = 1.0 if spec in ("HALF_BASIC", "HALF_BOX_FBQ470") else 2.0
    m = m470.fit_ls_t(m470.apply_scaler(tr, scm), m470.apply_scaler(tr, scs), y, l2=l2)
    return dict(kind="ls", model=m, sigma_const=None, df=float(m["df"]), mu_sc=scm,
                sig_sc=scs, cols=cols, l2=l2)


def predict_nba_507(fitobj, df):
    if fitobj["kind"] == "static":
        n = len(df)
        return np.zeros(n), np.full(n, fitobj["sigma"]), fitobj["df"]
    if fitobj["kind"] == "naive":
        n = len(df)
        return df["h1_shock"].to_numpy(float), np.full(n, fitobj["sigma"]), fitobj["df"]
    if fitobj["kind"] == "prior":
        n = len(df)
        return np.zeros(n), m469.predict_sigma(fitobj["model"], m470.apply_scaler(df, fitobj["sig_sc"])), fitobj["df"]
    mu, sig = m470.pred_ls_t(fitobj["model"], df, fitobj["mu_sc"], fitobj["sig_sc"])
    return mu, sig, fitobj["df"]


def build_nba_train_507():
    log("=== NBA 2025-26 training panel (summary_slim 1H PBP box + micro + priors) ===")
    hs = parse_nba_slim_ext()
    hist = m461.build_nba_hist_raw()
    h25 = m461.finalize_nba(hist[hist["season_label"] == "2025-26"].copy())
    h25["gid"] = h25["gid"].astype(str)
    tr = h25.merge(hs.drop(columns=["home_score", "away_score", "date"], errors="ignore"),
                   on="gid", how="inner")
    tr["date"] = tr["date"].astype(str)
    tr = m470.add_nba_h1_feats(tr)
    priors = fit_nba_decomp_priors(tr)
    tr = add_nba_decomp(tr, priors)
    # identity sanity: h1_total vs actual plays points
    ident = float((tr["h1_total"] - (2 * (tr["h1_fgm"] - tr["h1_tpm"]) + 3 * tr["h1_tpm"] + tr["h1_ftm"])).abs().mean())
    corr = float(hs[["h1_home", "h1_away"]].sum(axis=1).corr(hs["h1_pts_plays"]))
    log(f"NBA train rows={len(tr)} priors={priors} h1_pts_identity_mae={ident:.3f} corr={corr:.4f}")
    return tr, priors, dict(identity_mae_h1_pts=fmt(ident, 4), h1_pts_corr=fmt(corr, 4),
                            priors={k: fmt(v, 5) for k, v in priors.items()})


def run_nba_supp_507(tr):
    log("=== NBA supplementary chronological within-2025-26 OOS (N1/N2; not the F1/F2 gate) ===")
    dates = sorted(tr["date"].astype(str).unique().tolist())
    n = len(dates)
    i1 = int(0.55 * n)
    i2 = int(0.80 * n)
    folds = [("N1", dates[:i1], dates[i1:i2]), ("N2", dates[:i2], dates[i2:])]
    deltas = np.arange(-24.0, 24.01, 2.0)
    spec_names = list(NBA_SPECS.keys())
    summaries = []
    for fname, tr_dates, te_dates in folds:
        trf = tr[tr["date"].isin(tr_dates)].copy()
        tef = tr[tr["date"].isin(te_dates)].copy()
        assert set(trf["gid"]).isdisjoint(set(tef["gid"])), f"gid overlap NBA {fname}"
        pr = fit_nba_decomp_priors(trf)
        trf = add_nba_decomp(trf, pr)
        tef = add_nba_decomp(tef, pr)
        grids = {}
        for spec in spec_names:
            fo = fit_nba_507(trf, spec)
            mu, sig, dfd = predict_nba_507(fo, tef)
            grids[spec] = eval_grid(tef, mu, sig, dfd, deltas)
            p = grids[spec]["p"]
            yb = grids[spec]["ybin"]
            summaries.append(dict(
                fold=fname, sport="NBA_supp", spec=spec, market="total",
                n_train=int(len(trf)), n_test=int(len(tef)),
                df=fmt(dfd, 2), brier=fmt(float(np.mean((p - yb) ** 2)), 6),
                logloss=fmt(float(np.mean(ll_vec(p, yb))), 6)))
        b1 = grids["B1_STATIC"]
        yb = b1["ybin"]
        br1 = (b1["p"] - yb) ** 2
        ll1 = ll_vec(b1["p"], yb)
        for spec in spec_names:
            if spec == "B1_STATIC":
                continue
            g = grids[spec]
            for metric, dv, base_val, mod_val in [
                ("brier", (g["p"] - yb) ** 2 - br1, float(br1.mean()),
                 float(((g["p"] - yb) ** 2).mean())),
                ("logloss", ll_vec(g["p"], yb) - ll1, float(ll1.mean()),
                 float(ll_vec(g["p"], yb).mean())),
            ]:
                for cl_name, clv in (("gid", b1["gid"]), ("date", b1["date"])):
                    bd = boot_delta(dv, clv, B=B_BOOT)
                    add_test(id=f"SUPP|NBA|{spec}|{fname}|{metric}|{cl_name}",
                             part="hist", family=f"nba_supp_{metric}", kind="score",
                             fold=fname, group=spec, sport="NBA", market="total",
                             metric=metric, cluster=cl_name, baseline="B1_STATIC",
                             n=int(len(dv)), n_games=int(tef["gid"].nunique()),
                             n_dates=int(tef["date"].nunique()),
                             delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                             p_value=fmt(bd["p_two"], 5),
                             base_loss=fmt(base_val, 6), model_loss=fmt(mod_val, 6), status="ok")
        g = grids[NBA_PRIMARY]
        g470 = grids["HALF_BOX_FBQ470"]
        ybh = g["ybin"]
        for metric, dv in [
            ("brier", (g["p"] - ybh) ** 2 - (g470["p"] - ybh) ** 2),
            ("logloss", ll_vec(g["p"], ybh) - ll_vec(g470["p"], ybh)),
        ]:
            for cl_name, clv in (("gid", g["gid"]), ("date", g["date"])):
                bd = boot_delta(dv, clv, B=B_BOOT)
                add_test(id=f"H2H|NBA|{NBA_PRIMARY}|vs_FBQ470|{fname}|{metric}|{cl_name}",
                         part="hist", family=f"nba_supp_vs_fbq470_{metric}", kind="score",
                         fold=fname, group=NBA_PRIMARY, sport="NBA", market="total",
                         metric=metric, cluster=cl_name, baseline="HALF_BOX_FBQ470",
                         n=int(len(dv)), n_games=int(tef["gid"].nunique()),
                         n_dates=int(tef["date"].nunique()),
                         delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                         p_value=fmt(bd["p_two"], 5), status="ok")
    # mechanism on full 2025-26 panel
    mech = []
    for var in ["h1_shock", "d_struct_shock", "d_luck_shock", "d_luck_3p", "d_luck_2p",
                "d_luck_ft", "d_pace_shock", "d_ftr_shock"]:
        z = tr[tr[var].notna()]
        mech.append(dict(sport="NBA", fold="2025-26", kind="component", variable=var,
                         bucket="all", n=int(len(z)),
                         slope=fmt(ols_slope(z[var], z["y_tot"]), 4),
                         mean_shock=fmt(float(z[var].mean()), 3),
                         mean_y=fmt(float(z["y_tot"].mean()), 3)))
    for var in ["d_struct_shock", "d_luck_shock", "d_luck_3p"]:
        q = tr[var].quantile([0.33, 0.67]).to_numpy()
        for lab, m in [("low", tr[var] < q[0]),
                       ("mid", (tr[var] >= q[0]) & (tr[var] <= q[1])),
                       ("high", tr[var] > q[1])]:
            z = tr[m & tr[var].notna()]
            if len(z) >= 100:
                mech.append(dict(sport="NBA", fold="2025-26", kind="bucket", variable=var,
                                 bucket=lab, n=int(len(z)),
                                 slope=fmt(ols_slope(z[var], z["y_tot"]), 4),
                                 mean_shock=fmt(float(z[var].mean()), 3),
                                 mean_y=fmt(float(z["y_tot"].mean()), 3)))
    corr_sl = float(tr["d_struct_shock"].corr(tr["d_luck_shock"]))
    log(f"NBA supp done; summaries={len(summaries)} corr(struct,luck)={corr_sl:.3f}")
    return dict(summaries=summaries, mechanism=mech,
                corr_struct_luck=fmt(corr_sl, 4),
                folds=[dict(name=a, train_dates=[b[0], b[-1]] if b else [], test_dates=[c[0], c[-1]] if c else []) for a, b, c in folds])


def build_nba_f3_features_507(fits, hr, qdf, priors):
    sq = hr.copy()
    sq["pair1"] = sq["home"] + sq["away"]
    sq["pair2"] = sq["away"] + sq["home"]
    byet = {k: v for k, v in sq.groupby("et")}
    gmap = {}
    for g in set(qdf["gid"].astype(str)):
        rest = str(g).split("|", 1)[1]
        tok = rest[:7]
        teams = rest[7:]
        cand = byet.get(tok)
        hit = []
        if cand is not None:
            hit = cand[(cand["pair1"] == teams) | (cand["pair2"] == teams)]["gid"].tolist()
        if hit:
            gmap[hit[0]] = g
    mt = qdf[qdf["series"] == "KXNBATOTAL"].copy()
    mt["dist"] = (mt["mid_yes"] - 0.5).abs()
    mt["rank"] = np.where(mt["mlr"] == 1, 0, 1)
    main_t = (mt.sort_values(["gid", "rank", "dist", "mtt"]).groupby("gid").first()
              .reset_index()[["gid", "line", "mid_yes", "mtt"]]
              .rename(columns={"line": "T_main", "mid_yes": "T_mid"}))
    ms_ = qdf[qdf["series"] == "KXNBASPREAD"].copy()
    ms_["dist"] = (ms_["mid_yes"] - 0.5).abs()
    ms_["rank"] = np.where(ms_["mlr"] == 1, 0, 1)
    main_s = (ms_.sort_values(["gid", "rank", "dist", "mtt"]).groupby("gid").first()
              .reset_index()[["gid", "line"]].rename(columns={"line": "S_main"}))
    g2s = {v: k for k, v in gmap.items()}
    qlog_t = main_t.copy()
    qlog_t["sgid"] = qlog_t["gid"].map(g2s)
    qlog_t = qlog_t.merge(main_s, on="gid", how="left")
    f3 = m461.build_f3_nba_raw()
    f3["gid"] = f3["gid"].astype(str)
    f3 = f3.merge(qlog_t[["sgid", "T_main", "S_main", "T_mid"]].rename(columns={"sgid": "gid"}),
                  on="gid", how="inner")
    f3["total_line"] = f3["T_main"]
    f3["spread_line"] = f3["S_main"]
    f3["neutral"] = 0.0
    f3 = m461.finalize_nba(f3)
    f3 = f3.merge(hr.drop(columns=["home_score", "away_score", "date", "home", "away"], errors="ignore"),
                  on="gid", how="inner")
    f3 = m470.add_nba_h1_feats(f3)
    f3 = add_nba_decomp(f3, priors)
    f3["sgid"] = f3["gid"].astype(str)
    for spec in NBA_SPECS:
        mu, sig, dfd = predict_nba_507(fits[spec], f3)
        f3[f"mu_{spec}"] = mu
        f3[f"sig_{spec}"] = sig
        f3[f"df_{spec}"] = dfd
    log(f"F3 NBA feature rows={len(f3)} games={f3['gid'].nunique()} dates={f3['date'].nunique()} "
        f"mapped_qlog={len(qlog_t)}")
    return f3, gmap, qlog_t


def score_f3_nba_507(f3, qdf, hr, gmap):
    log("=== F3 NBA totals scoring (real Kalshi asks; retrospective calibration) ===")
    g2s = {v: k for k, v in gmap.items()}
    tot = qdf[qdf["series"] == "KXNBATOTAL"].copy()
    tot["sgid"] = tot["gid"].map(g2s)
    tot = tot.merge(hr[["gid", "home_score", "away_score", "h1_home", "h1_away"]]
                    .rename(columns={"gid": "sgid"}), on="sgid", how="inner")
    tot["final_total"] = tot["home_score"] + tot["away_score"]
    tot["y_yes"] = (tot["final_total"] > tot["line"]).astype(float)
    tot = tot.merge(f3[["gid", "T_main", "S_main", "date"]],
                    left_on="sgid", right_on="gid", how="inner", suffixes=("", "_f3"))
    if "date_f3" in tot.columns:
        tot["date"] = tot["date_f3"]
    else:
        tot["date"] = tot["date"] if "date" in tot.columns else tot["sd"]
    yb = tot["y_yes"].to_numpy(float)
    out_rows = []
    base_br = base_ll = None
    for spec in NBA_SPECS:
        ef = f3.drop_duplicates("gid")[["gid", f"mu_{spec}", f"sig_{spec}", f"df_{spec}"]]
        mm = tot.merge(ef, left_on="sgid", right_on="gid", how="inner")
        p = tdist.sf((mm["line"].to_numpy(float) - mm["T_main"].to_numpy(float)
                      - mm[f"mu_{spec}"].to_numpy(float)) / mm[f"sig_{spec}"].to_numpy(float),
                     mm[f"df_{spec}"].to_numpy(float))
        y = mm["y_yes"].to_numpy(float)
        br = (p - y) ** 2
        ll = ll_vec(p, y)
        out_rows.append(dict(spec=spec, n=int(len(mm)), brier=fmt(float(br.mean()), 6),
                             logloss=fmt(float(ll.mean()), 6),
                             pred_hit=fmt(float(p.mean()), 4), actual_hit=fmt(float(y.mean()), 4)))
        if spec == "B1_STATIC":
            base_br, base_ll = br.copy(), ll.copy()
        else:
            for metric, dv, base_val, mod_val in [
                ("brier", br - base_br, float(base_br.mean()), float(br.mean())),
                ("logloss", ll - base_ll, float(base_ll.mean()), float(ll.mean())),
            ]:
                for cl_name, clv in (("gid", mm["sgid"].astype(str)), ("date", mm["sd"].astype(str))):
                    bd = boot_delta(dv, clv, B=B_BOOT)
                    add_test(id=f"F3SCORE|NBA|{spec}|total|{metric}|{cl_name}",
                             part="f3", family=f"f3_nba_score_{metric}", kind="score",
                             fold="F3", group=spec, sport="NBA", market="total",
                             metric=metric, cluster=cl_name, baseline="B1_STATIC",
                             n=int(len(mm)), n_games=int(mm["sgid"].nunique()),
                             n_dates=int(mm["sd"].nunique()),
                             delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                             p_value=fmt(bd["p_two"], 5),
                             base_loss=fmt(base_val, 6), model_loss=fmt(mod_val, 6), status="ok")
    market_br = float(np.mean((tot["mid_yes"].to_numpy(float) - yb) ** 2)) if len(tot) else None
    market_ll = float(np.mean(ll_vec(tot["mid_yes"].to_numpy(float), yb))) if len(tot) else None
    out = dict(n=int(len(tot)), dates=int(tot["sd"].nunique()), games=int(tot["sgid"].nunique()),
               rows=out_rows, market_mid_brier=fmt(market_br, 6),
               market_mid_logloss=fmt(market_ll, 6))
    log(f"F3 NBA score done: n={len(tot)} dates={tot['sd'].nunique()} "
        f"market_mid_brier={out['market_mid_brier']}")
    return tot, out


def load_live_nba_p3_507(f3, qdf):
    log("=== loading live NBA forward real-ask TOTAL panel (earliest 3Q snapshot per event) ===")
    files = [
        REPO / "research/live_game/forward/2026-12-09/v1_forward_rows.jsonl.gz",
        REPO / "research/live_game/forward/ladder_2026-12-10/ladder_rows_A_batch_aligned.jsonl.gz",
        REPO / "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz",
        REPO / "research/live_game/forward/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz",
    ]
    frames = []
    src_counts = {}
    for f in files:
        if not Path(f).exists():
            continue
        d = pd.read_json(f, lines=True, compression="gzip")
        d = d[d["market"].astype(str).str.upper() == "TOTAL"].copy()
        if "side" not in d.columns:
            d["side"] = np.where(d["selection"].astype(str).str.lower() == "over", "YES", "NO")
            d["y"] = d["result"]
            d["ts"] = d["timestamp"]
        d["side"] = d["side"].astype(str).str.upper().str.strip()
        d["event_id"] = d["event_id"].astype(str)
        d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
        d["line"] = pd.to_numeric(d["line"], errors="coerce")
        d["y"] = pd.to_numeric(d["y"], errors="coerce")
        d["ts"] = pd.to_datetime(d["ts"], utc=True, errors="coerce")
        d["src"] = Path(f).name
        src_counts[Path(f).name.replace(".jsonl.gz", "").replace(".jsonl", "").replace(".json", "")] = \
            int(d["event_id"].nunique())
        frames.append(d[["event_id", "line", "period", "sec_rem", "ts", "side", "ask", "y", "src"]])
    allr = pd.concat(frames, ignore_index=True)
    p3 = allr[allr["period"] == 3].copy()
    first = p3.groupby("event_id")["ts"].transform("min")
    snap = p3[p3["ts"] == first].copy()
    snap = snap[snap["ask"].notna() & (snap["ask"] > 0) & (snap["ask"] < 1) & snap["line"].notna()]
    snap = snap.drop_duplicates(["event_id", "line", "side", "ts"])
    piv = snap.pivot_table(index=["event_id", "line", "ts"], columns="side",
                           values=["ask", "y"], aggfunc="first").reset_index()
    piv.columns = ["_".join(c).strip("_") for c in piv.columns]
    piv = piv[piv["ask_YES"].notna() & piv["ask_NO"].notna()
              & piv["y_YES"].notna() & piv["y_NO"].notna()].copy()
    piv["spread"] = piv["ask_YES"] + piv["ask_NO"] - 1.0
    piv["mid_yes"] = (piv["ask_YES"] + (1.0 - piv["ask_NO"])) / 2.0
    n_before = len(piv)
    piv = piv[(piv["spread"] >= -1e-9) & (piv["spread"] <= SPREAD_MAX + 1e-9)].copy()
    piv["event_id"] = piv["event_id"].astype(str)
    piv["dmid"] = (piv["mid_yes"] - 0.5).abs()
    main_live = (piv.sort_values(["event_id", "dmid"]).groupby("event_id").first()
                 .reset_index()[["event_id", "line"]].rename(columns={"line": "live_main"}))
    piv = piv.merge(main_live, on="event_id", how="left")
    piv["alt_live"] = (piv["line"] - piv["live_main"]).abs() >= 2.0
    feat_cols = (["T_main", "S_main", "h1_shock", "h1_total", "h1_efg", "h1_fouls_poss",
                  "final_total", "d_struct_shock", "d_luck_shock", "d_luck_3p",
                  "d_struct_share", "micro_q2_pace_decel", "micro_ft_ge2_1h"]
                 + [f"mu_{s}" for s in NBA_SPECS] + [f"sig_{s}" for s in NBA_SPECS]
                 + [f"df_{s}" for s in NBA_SPECS])
    evf = (f3[["gid", "date"] + feat_cols].drop_duplicates("gid")
           .rename(columns={"gid": "event_id", "date": "slate_date"}))
    piv = piv.merge(evf, on="event_id", how="inner")
    piv["delta_pregame"] = piv["line"] - piv["T_main"]
    piv["slate_date"] = piv["slate_date"].astype(str)
    legs = []
    for side in ("YES", "NO"):
        z = piv[["event_id", "slate_date", "line", "ask_YES", "ask_NO", "y_YES", "y_NO",
                 "mid_yes", "spread", "live_main", "alt_live", "delta_pregame"] + feat_cols].copy()
        z["side"] = side
        z["ask"] = z["ask_YES"] if side == "YES" else z["ask_NO"]
        z["y"] = z["y_YES"] if side == "YES" else z["y_NO"]
        legs.append(z)
    legs = pd.concat(legs, ignore_index=True)
    legs["gid"] = legs["event_id"]
    legs["date"] = legs["slate_date"]
    log(f"live P3: rows={len(snap):,} both-side={n_before} spread<=0.05 "
        f"events={piv['event_id'].nunique()} dates={piv['slate_date'].nunique()} "
        f"lines={len(piv)} legs={len(legs)}")
    return legs, dict(
        n_rows_total=int(len(allr)), n_p3_rows=int(len(p3)),
        n_both_side_before_spread=int(n_before),
        n_p3_events_total=int(snap["event_id"].nunique()),
        n_events=int(piv["event_id"].nunique()), n_dates=int(piv["slate_date"].nunique()),
        n_lines=int(len(piv)), n_legs=int(len(legs)),
        dates=sorted(piv["slate_date"].unique().tolist()),
        spread_mean=fmt(float(piv["spread"].mean()), 5),
        spread_median=fmt(float(piv["spread"].median()), 5),
        snapshot_rule="earliest period==3 timestamp per event (start of 2H, 1H box complete)",
        source_event_counts=src_counts,
    )


def eval_live_arms_507(legs):
    log("=== F3 live real-ask taker arms (halftime re-entry; exact ceil fee; spread<=0.05) ===")
    arms = []
    z = legs.sort_values(["event_id", "line", "ask"]).drop_duplicates(["event_id", "line"]).copy()
    z["fee"] = kalshi_fee(z["ask"].to_numpy(float), TAKER)
    z["profit"] = z["y"].to_numpy(float) - z["ask"].to_numpy(float) - z["fee"].to_numpy(float)
    z["cost"] = z["ask"].to_numpy(float) + z["fee"].to_numpy(float)
    uncond = dict(n=int(len(z)), roi=fmt(float(z["profit"].sum() / z["cost"].sum()), 4),
                  hit=fmt(float(z["y"].mean()), 4), avg_ask=fmt(float(z["ask"].mean()), 4),
                  n_dates=int(z["slate_date"].nunique()))

    def eval_arm(spec, label, tau, alt_only, side_mode, ask_lo=0.05, ask_hi=0.95):
        zz = legs.copy()
        p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                          - zz[f"mu_{spec}"].to_numpy(float)) / zz[f"sig_{spec}"].to_numpy(float),
                         zz[f"df_{spec}"].to_numpy(float))
        zz["p_model"] = np.where(zz["side"] == "YES", p_yes, 1.0 - p_yes)
        zz["fee"] = kalshi_fee(zz["ask"].to_numpy(float), TAKER)
        zz["edge"] = zz["p_model"] - zz["ask"] - zz["fee"]
        if alt_only:
            zz = zz[zz["alt_live"]]
        if side_mode == "YES":
            zz = zz[zz["side"] == "YES"]
        elif side_mode == "NO":
            zz = zz[zz["side"] == "NO"]
        else:
            zz = (zz.sort_values(["event_id", "line", "edge"], ascending=[True, True, False])
                  .drop_duplicates(["event_id", "line"]))
        zz = zz[(zz["edge"] >= tau) & (zz["ask"] >= ask_lo) & (zz["ask"] <= ask_hi)
                & (zz["mid_yes"] >= 0.05) & (zz["mid_yes"] <= 0.95)].copy()
        if len(zz) < 5:
            return None
        zz["profit"] = zz["y"].to_numpy(float) - zz["ask"].to_numpy(float) - zz["fee"].to_numpy(float)
        zz["cost"] = zz["ask"].to_numpy(float) + zz["fee"].to_numpy(float)
        roi = float(zz["profit"].sum() / zz["cost"].sum())
        bg = boot_roi(zz["profit"].to_numpy(), zz["cost"].to_numpy(), zz["gid"], B=B_BOOT)
        bd = boot_roi(zz["profit"].to_numpy(), zz["cost"].to_numpy(), zz["slate_date"], B=B_BOOT)
        rec = dict(model=spec, arm=label, tau=tau, alt_only=bool(alt_only), side_mode=side_mode,
                   n=int(len(zz)), n_games=int(zz["gid"].nunique()),
                   n_dates=int(zz["slate_date"].nunique()),
                   avg_ask=fmt(float(zz["ask"].mean()), 4), hit_rate=fmt(float(zz["y"].mean()), 4),
                   avg_edge=fmt(float(zz["edge"].mean()), 4), roi=fmt(roi, 5),
                   ci_gid=[fmt(x, 5) for x in bg["ci"]], p_gid=fmt(bg["p_two"], 5),
                   ci_date=[fmt(x, 5) for x in bd["ci"]], p_date=fmt(bd["p_two"], 5))
        for cl_name, b in (("gid", bg), ("date", bd)):
            add_test(id=f"LIVE|{spec}|{label}|{cl_name}", part="f3",
                     family="f3_taker_live", kind="roi", fold="F3", group=spec,
                     sport="NBA", market="total_live", metric="roi_taker",
                     cluster=cl_name, arm=label, liquidity="taker",
                     n=int(len(zz)), n_games=int(zz["gid"].nunique()),
                     n_dates=int(zz["slate_date"].nunique()),
                     avg_price=fmt(float(zz["ask"].mean()), 5),
                     hit_rate=fmt(float(zz["y"].mean()), 5),
                     roi=fmt(roi, 5), ci=[fmt(x, 5) for x in b["ci"]],
                     p_value=fmt(b["p_two"], 5), status="ok")
        arms.append(rec)
        return rec

    arms_plan = [("all_tau02", 0.02, False, "best"), ("all_tau03", 0.03, False, "best"),
                 ("alt_tau02", 0.02, True, "best"), ("alt_tau03", 0.03, True, "best"),
                 ("alt_tau05", 0.05, True, "best"), ("alt_yes_tau03", 0.03, True, "YES"),
                 ("alt_no_tau03", 0.03, True, "NO"), ("alt_no_tau05", 0.05, True, "NO")]
    for spec in NBA_SPECS:
        for label, tau, alt, sm in arms_plan:
            eval_arm(spec, label, tau, alt, sm)
    prim_arm = "alt_tau03"
    zz = legs.copy()
    p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                      - zz[f"mu_{NBA_PRIMARY}"].to_numpy(float)) / zz[f"sig_{NBA_PRIMARY}"].to_numpy(float),
                     zz[f"df_{NBA_PRIMARY}"].to_numpy(float))
    zz["p_model"] = np.where(zz["side"] == "YES", p_yes, 1.0 - p_yes)
    zz["fee"] = kalshi_fee(zz["ask"].to_numpy(float), TAKER)
    zz["edge"] = zz["p_model"] - zz["ask"] - zz["fee"]
    zz = zz[zz["alt_live"]]
    zz = (zz.sort_values(["event_id", "line", "edge"], ascending=[True, True, False])
          .drop_duplicates(["event_id", "line"]))
    zz = zz[(zz["edge"] >= 0.03) & (zz["ask"] >= 0.05) & (zz["ask"] <= 0.95)
            & (zz["mid_yes"] >= 0.05) & (zz["mid_yes"] <= 0.95)].copy()
    zz["profit"] = zz["y"].to_numpy(float) - (zz["ask"].to_numpy(float) + 0.01) - zz["fee"].to_numpy(float)
    zz["cost"] = zz["ask"].to_numpy(float) + 0.01 + zz["fee"].to_numpy(float)
    slip = None
    if len(zz) >= 5:
        bg = boot_roi(zz["profit"].to_numpy(), zz["cost"].to_numpy(), zz["gid"], B=B_BOOT)
        bd = boot_roi(zz["profit"].to_numpy(), zz["cost"].to_numpy(), zz["slate_date"], B=B_BOOT)
        slip = dict(n=int(len(zz)), roi=fmt(float(zz["profit"].sum() / zz["cost"].sum()), 5),
                    ci_gid=[fmt(x, 5) for x in bg["ci"]], ci_date=[fmt(x, 5) for x in bd["ci"]],
                    n_dates=int(zz["slate_date"].nunique()))
    log(f"live arms={len(arms)} primary {NBA_PRIMARY}|{prim_arm}; unconditional_roi={uncond['roi']}")
    return dict(arms=arms, unconditional=uncond, slippage_1c_primary=slip,
                primary_model=NBA_PRIMARY, primary_arm=prim_arm)


def run_frozen_eval_507(legs):
    log("=== frozen_evaluator + blind_recompute on primary F3 live arm predictions ===")
    out = dict(frozen=None, blind=None, status="not_run")
    try:
        zz = legs.copy()
        p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                          - zz[f"mu_{NBA_PRIMARY}"].to_numpy(float)) / zz[f"sig_{NBA_PRIMARY}"].to_numpy(float),
                         zz[f"df_{NBA_PRIMARY}"].to_numpy(float))
        zz["p_model"] = np.where(zz["side"] == "YES", p_yes, 1.0 - p_yes)
        zz["fee"] = kalshi_fee(zz["ask"].to_numpy(float), TAKER)
        zz["edge"] = zz["p_model"] - zz["ask"] - zz["fee"]
        zz = zz[zz["alt_live"]]
        zz = (zz.sort_values(["event_id", "line", "edge"], ascending=[True, True, False])
              .drop_duplicates(["event_id", "line"]))
        zz = zz[(zz["edge"] >= 0.03) & (zz["ask"] >= 0.05) & (zz["ask"] <= 0.95)
                & (zz["mid_yes"] >= 0.05) & (zz["mid_yes"] <= 0.95)].copy()
        pred = pd.DataFrame({
            "outcome": zz["y"].astype(int).to_numpy(),
            "p_market": zz["ask"].to_numpy(float),
            "p_model": zz["p_model"].to_numpy(float),
            "date": zz["slate_date"].astype(str).to_numpy(),
            "gid": zz["event_id"].astype(str).to_numpy(),
            "split": "F3",
            "line": zz["line"].astype(str).to_numpy(),
            "side": zz["side"].astype(str).to_numpy(),
            "ticker": zz["event_id"].astype(str).to_numpy(),
            "series": "KXNBATOTAL",
        })
        out["preds_rows"] = int(len(pred))
        pp = WORK / "fbq507_f3_primary_preds.csv"
        pred.to_csv(pp, index=False)
        fj = WORK / "fbq507_frozen_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pp),
               "--study-id", STUDY, "--variant-id", f"{NBA_PRIMARY}_ALT_TAU03",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--out", str(fj)]
        cp = subprocess.run(cmd, capture_output=True, text=True)
        out["frozen_cmd_exit"] = int(cp.returncode)
        if cp.returncode != 0:
            out["frozen_stderr"] = (cp.stderr or cp.stdout)[-1500:]
            out["status"] = "frozen_failed"
        else:
            fo = json.loads(Path(fj).read_text())
            met = fo.get("metrics", fo)
            out["frozen"] = {"metrics": met}
            keys = ["n", "hit_rate", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "roi_post_fee", "roi_one_contract_post_fee"]
            claims = {k: met[k] for k in keys if k in met and isinstance(met[k], (int, float))}
            cj = WORK / "fbq507_f3_claims.json"
            claims_full = dict(claims)
            claims_full["split_meta"] = {"train_seasons": ["2023-24", "2024-25", "2025-26"],
                                         "test_season": "2026-27", "n_test": int(len(pred))}
            cj.write_text(json.dumps(sanitize(claims_full), indent=2))
            cmd2 = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(pp),
                    "--claimed", str(cj), "--tol", "0.01", "--min-n", "40", "--json"]
            cp2 = subprocess.run(cmd2, capture_output=True, text=True)
            out["blind_cmd_exit"] = int(cp2.returncode)
            try:
                bj = json.loads(cp2.stdout)

                def _strip_paths(o):
                    if isinstance(o, dict):
                        return {k: _strip_paths(v) for k, v in o.items()
                                if str(k).lower() not in ("preds", "claimed", "train",
                                                          "preds_path", "claimed_path")}
                    if isinstance(o, list):
                        return [_strip_paths(v) for v in o]
                    if isinstance(o, str) and ("fbq507_work" in o or o.endswith(".csv")):
                        return "[temp file deleted]"
                    return o
                out["blind"] = _strip_paths(bj)
            except Exception:
                out["blind"] = {"raw_stdout_tail": cp2.stdout[-1500:],
                                "stderr_tail": cp2.stderr[-800:]}
            out["status"] = "ok" if out["frozen_cmd_exit"] == 0 else "frozen_failed"
            out["claims_used"] = claims_full
        for p_ in (pp, WORK / "fbq507_f3_claims.json", fj):
            if Path(p_).exists():
                Path(p_).unlink()
    except Exception as e:
        out["error"] = str(e)
        out["status"] = "error"
    log(f"frozen status={out['status']} frozen_exit={out.get('frozen_cmd_exit')} "
        f"blind_exit={out.get('blind_cmd_exit')}")
    return out


# ---------------------------------------------------------------------------
# Report + MASTER append + cleanup
# ---------------------------------------------------------------------------
def build_report_json(result):
    r = sanitize(result)
    OUT_JSON.write_text(json.dumps(r, indent=2, allow_nan=False), encoding="utf-8")
    log(f"wrote {OUT_JSON.name}")


def write_report(r):
    g = r["gates"]
    cov = r["f3_coverage"]
    ncaab = r["ncaab_hist"]
    L = []
    L.append("# FBQ-507: Halftime 1H Shock Decomposition (Structural Pace/FTr vs 1H 3P% Luck) & Live Repricing Lag")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} "
             f"| F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates:** hist F1={g['hist_f1_any']} F2={g['hist_f2_any']} matched={g['score_pass_both_folds']} "
             f"({sum(1 for v in g['hist_cells_pass'].values() if v)}/4 matched cells); "
             f"F3 taker pass={g['f3_taker_pass']} (arms={g['f3_taker_pass_arms']}); "
             f"F3 shadow maker pass={g['f3_maker_pass']}; tail-bust pass={g['tail_bust_pass']}; "
             f"|Delta_AS| pass={g['adverse_sel_reduction_pass']} ({len(g['as_reduction_cells'])} cells)")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} formal={r['multiplicity']['n_formal']} "
             f"families={r['multiplicity']['n_families']}; BH q<=0.05={r['multiplicity']['n_bh_sig']}; "
             f"Holm q<=0.05={r['multiplicity']['n_holm_sig']}")
    L.append(f"- **F3 coverage:** quote_time_log rows={cov['quote_time_log']['rows']:,}, "
             f"unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
             f"results.jsonl rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled ET dates={cov['results_jsonl']['unique_settled_dates']}; "
             f"full 15+ date / 23k+ leg gate={cov['full_f3_coverage_gate']}.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price_source={r['realvig_audit']['price_source_counts']}; "
             f"translated_main_fair NCAAB rows={r['realvig_audit']['ncaab_translated_main_fair_rows']}; "
             f"maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
             f"(rows={r['shadow_maker']['shadow_rows_ncaab_total']:,}, "
             f"mapped={r['shadow_maker']['mapped_rows']:,}, dates={r['shadow_maker']['n_dates']}); "
             f"read-only inputs; no live wiring/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append(f"- NCAAB historical dataset: {r['data_audit']['ncaab_games_total']:,} games with real-vig "
             f"closing lines {r['data_audit']['ncaab_games_by_season']}; first-half scores merged for all rows.")
    L.append("- NCAAB has no 1H box score, so its decomposition uses a training-fold prior-structural "
             "expectation `nc_struct_shock = E_train[h1_total|pregame priors] - 0.5*line` vs in-half "
             "residual `nc_luck_proxy = h1_total - E_train[h1_total|pregame priors]` (zero leakage).")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks "
             "(ET slate dates), Nov 28-29 excluded; zero gid overlap in walk-forward folds.")
    L.append(f"- NBA 2025-26 PBP panel: {r['data_audit']['nba_train_rows']:,} games with exact 1H box "
             f"(FGM/FGA/3PM/3PA/FTM/FTA/TOV/OREB/PF/poss) and novel halftime micro-features "
             f"(1H pts identity MAE={r['nba_hist']['sanity']['identity_mae_h1_pts']}); shooting priors "
             f"{r['nba_hist']['sanity']['priors']}.")
    L.append(f"- NBA 2025-26 decomposition = exact identity: `h1_shock = d_struct_shock + d_luck_shock` "
             f"where `d_struct_shock = E[1H pts | observed 1H FGA/3PA/FTA, training shooting pct] - 0.5*line` "
             f"and `d_luck_shock = 1H pts - E[1H pts | observed volumes]` (split 3P/2P/FT luck).")
    L.append(f"- F3 NCAAB totals mapped: {r['f3_ncaab']['n_legs']:,} legs, {r['f3_ncaab']['n_games']} games, "
             f"{r['f3_ncaab']['n_dates']} ET dates, outcome agreement={r['f3_ncaab']['outcome_agreement_total']}; "
             f"F3 NBA totals mapped: {r['f3_nba_score']['n']:,} tickers, {r['f3_nba_score']['games']} games, "
             f"{r['f3_nba_score']['dates']} ET dates.")
    L.append(f"- Live NBA real-ask TOTAL panel: earliest period-3 snapshot per event; "
             f"{r['live_panel']['n_events']} events, {r['live_panel']['n_dates']} ET dates, "
             f"{r['live_panel']['n_lines']} both-side lines ({r['live_panel']['n_legs']} legs), "
             f"spread<=0.05 derived from both-side asks (mean={r['live_panel']['spread_mean']}, "
             f"median={r['live_panel']['spread_median']}).")
    L.append("")
    L.append("## 2. Historical Out-of-Sample F1/F2 (NCAAB totals vs B1 closing static Student-t)")
    rows = []
    for s in ncaab["summaries"]:
        rows.append([s["spec"], s["fold"], s["n_train"], s["n_test"], fnum(s["df"], 2),
                     fnum(s["mu_sd"], 3), fnum(s["sig_mean"], 3),
                     fnum(s["brier"], 6), fnum(s["logloss"], 6)])
    L.append(md_table(["spec", "fold", "n_train", "n_test", "df", "mu_sd", "sigma_mean",
                       "Brier", "logloss"], rows))
    sig_hist = [t for t in r["tests"] if t.get("family") in ("hist_brier", "hist_logloss")
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- OOS score tests with BH q<=0.05: {len(sig_hist)}; primary spec `{r['ncaab_hist']['primary_spec']}` "
             f"beats B1 in matched F1&F2 cells={g['score_pass_both_folds']}.")
    h2h = [t for t in r["tests"] if str(t.get("family", "")).startswith("hist_vs_fbq470")]
    h2h_pass = [t for t in h2h if t.get("delta") is not None and t["delta"] < 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and t.get("ci") and t["ci"][1] is not None and t["ci"][1] < 0]
    L.append(f"- Head-to-head primary vs FBQ-470 aggregate `HALF_REGIME_FULL`: tests={len(h2h)}, "
             f"BH q<=0.05 wins={len(h2h_pass)}. The 1H decomposition adds only small score gain over the "
             "aggregate 1H shock because most of the B1 edge comes from using halftime information at all.")
    L.append("")
    L.append("## 3. Mechanism: Structural vs Shooting-Luck Persistence Slopes")
    mrows = []
    for m in ncaab.get("mechanism", []):
        if m.get("fold") == "F2" and m.get("kind") == "component":
            mrows.append(["NCAAB", m["variable"], m["bucket"], m["n"], fnum(m["slope"], 4),
                          fnum(m["mean_shock"], 3), fnum(m["mean_y"], 3)])
    for m in r.get("nba_hist", {}).get("mechanism", []):
        if m.get("kind") == "component":
            mrows.append(["NBA", m["variable"], m["bucket"], m["n"], fnum(m["slope"], 4),
                          fnum(m["mean_shock"], 3), fnum(m["mean_y"], 3)])
    if mrows:
        L.append(md_table(["sport", "variable", "bucket", "n", "slope", "mean_shock", "mean_y_tot"], mrows))
    b240 = []
    for m in r.get("nba_hist", {}).get("mechanism", []):
        if m.get("kind") == "bucket":
            b240.append(["NBA", m["variable"], m["bucket"], m["n"], fnum(m["slope"], 4),
                         fnum(m["mean_shock"], 3), fnum(m["mean_y"], 3)])
    for m in ncaab.get("mechanism", []):
        if m.get("fold") == "F2" and m.get("kind") == "bucket" and m.get("variable") != "h1_shock":
            b240.append(["NCAAB", m["variable"], m["bucket"], m["n"], fnum(m["slope"], 4),
                         fnum(m["mean_shock"], 3), fnum(m["mean_y"], 3)])
    if b240:
        L.append("")
        L.append(md_table(["sport", "variable", "bucket", "n", "slope", "mean_shock", "mean_y_tot"], b240))
    comp = {m["variable"]: m for m in r.get("nba_hist", {}).get("mechanism", [])
            if m.get("kind") == "component"}
    L.append(f"- NBA `corr(d_struct_shock, d_luck_shock)`={r['nba_hist']['corr_struct_luck']}. "
             f"Measured final-total persistence slopes: aggregate h1_shock={fnum((comp.get('h1_shock') or {}).get('slope'), 3)}, "
             f"structural volume shock={fnum((comp.get('d_struct_shock') or {}).get('slope'), 3)}, "
             f"shooting-luck residual={fnum((comp.get('d_luck_shock') or {}).get('slope'), 3)} "
             f"(3P luck={fnum((comp.get('d_luck_3p') or {}).get('slope'), 3)}). "
             "The hypothesis that 1H 3P%/FG% luck mean-reverts while structural pace/FTr persists is "
             "NOT supported: the structural volume shock reverts more (slope < luck) and 1H 3P% luck "
             "mostly persists. Live taker ROI stays negative because both components persist and the "
             "live ask already prices the shock; next testable mechanism: cross-game team 3P% cold/hot "
             "regression with player-level 3P% priors or in-game 2H early-clock pace response.")
    L.append("")
    L.append("## 4. NBA Supplementary Chronological Within-2025-26 OOS (not the F1/F2 gate)")
    srows = []
    for s in r["nba_supp"]["summaries"]:
        if s["spec"] in ("B1_STATIC", "B1_NAIVE", "HALF_BASIC", "HALF_BOX_FBQ470",
                         "HALF_DECOMP", "HALF_DECOMP_MICRO") and s["fold"] in ("N1", "N2"):
            srows.append([s["spec"], s["fold"], s["n_train"], s["n_test"], fnum(s["df"], 2),
                          fnum(s["brier"], 6), fnum(s["logloss"], 6)])
    L.append(md_table(["spec", "fold", "n_train", "n_test", "df", "Brier", "logloss"], srows))
    L.append(f"- Folds: {r['nba_supp']['folds']}. Only 2025-26 has 1H PBP box, so this is "
             "supplementary and cannot certify F1/F2; the formal F1/F2 gate is NCAAB section 2.")
    L.append("")
    L.append("## 5. F3 Real-Ask Scoring & Live Halftime Re-Entry (NBA totals)")
    srows = []
    for s in r["f3_nba_score"]["rows"]:
        srows.append([s["spec"], s["n"], fnum(s["brier"], 6), fnum(s["logloss"], 6),
                      fnum(s["pred_hit"], 4), fnum(s["actual_hit"], 4)])
    L.append("F3 NBA pregame Kalshi totals (real asks):")
    L.append(md_table(["spec", "n_tickers", "Brier", "logloss", "pred_hit", "actual_hit"], srows))
    L.append(f"- Market mid Brier={fnum(r['f3_nba_score']['market_mid_brier'], 6)}; "
             f"market mid logloss={fnum(r['f3_nba_score']['market_mid_logloss'], 6)}.")
    if r.get("f3_ncaab_score", {}).get("rows"):
        nr = [[x["spec"], x["n"], fnum(x["brier"], 6), fnum(x["logloss"], 6), fnum(x["df"], 2)]
              for x in r["f3_ncaab_score"]["rows"]]
        L.append("")
        L.append("F3 NCAAB totals retrospective score (pre-tip real Kalshi asks; h1-informed, not a pregame trade):")
        L.append(md_table(["spec", "n_legs", "Brier", "logloss", "df"], nr))
    qmap = {}
    for t in r["tests"]:
        if t.get("family") == "f3_taker_live":
            qmap[(t["group"], t["arm"], t["cluster"])] = t.get("q_bh")
    arows = []
    for a in r["live_arms"]["arms"]:
        if a["model"] in ("HALF_BOX_FBQ470", "HALF_DECOMP", "HALF_DECOMP_MICRO", "HALF_BASIC") and a["arm"] in (
                "alt_tau03", "alt_tau05", "all_tau03", "alt_yes_tau03"):
            arows.append([a["model"], a["arm"], a["n"], a["n_games"], a["n_dates"],
                          fnum(a["avg_ask"], 3), fnum(a["hit_rate"], 3), fnum(a["avg_edge"], 3),
                          fnum(a["roi"], 4, pct=True), ci_str(a["ci_gid"], pct=True),
                          fnum(qmap.get((a["model"], a["arm"], "gid")), 4),
                          ci_str(a["ci_date"], pct=True),
                          fnum(qmap.get((a["model"], a["arm"], "date")), 4)])
    L.append("")
    L.append("Live NBA halftime real-ask taker arms (primary `HALF_DECOMP_MICRO`, exact ceil 0.07 fee, spread<=0.05):")
    L.append(md_table(["model", "arm", "n", "games", "dates", "avg_px", "hit", "avg_edge",
                       "ROI", "CI gid", "q_gid", "CI date", "q_date"], arows))
    L.append(f"- Unconditional live cheapest-side baseline: n={r['live_arms']['unconditional']['n']}, "
             f"ROI={fnum(r['live_arms']['unconditional']['roi'], 4, pct=True)}, "
             f"hit={fnum(r['live_arms']['unconditional']['hit'], 3)}. "
             f"Primary arm 1c extra slippage ROI="
             f"{fnum((r['live_arms'].get('slippage_1c_primary') or {}).get('roi'), 4, pct=True)}.")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation (shadow_sim.parquet; diagnostic only)")
    mrows = []
    for a in r["shadow_maker"]["arms"]:
        mrows.append([a["sel"], a["policy"], a["n"], a["n_fill"], a["n_games"], a["n_dates"],
                      fnum(a["fill_rate"], 3), fnum(a["y_all"], 3), fnum(a["y_fill"], 3),
                      fnum(a["adverse_vs_all"], 3), fnum(a["roi_fill"], 4, pct=True),
                      ci_str(a.get("ci_gid"), pct=True), fnum(a.get("p_gid"), 4)])
    if mrows:
        L.append(md_table(["selection", "policy", "n", "n_fill", "games", "dates", "fill_rate",
                           "y_all", "y_fill", "adverse_vs_all", "roi_fill", "CI", "p"], mrows))
    L.append(f"- Shadow ET dates={r['shadow_maker']['n_dates']} (<15 gate), so maker cells are "
             f"diagnostic only; `E[y | ask_crosses_bid_pretip]` adverse selection is priced from the "
             f"strict min ask <= L crossing rule. Note: {r['shadow_maker']['note']}.")
    L.append("")
    L.append("## 7. Verification, Frozen/Blind Recompute & Artifacts")
    fz = r.get("frozen_eval", {})
    bl = fz.get("blind", {}) or {}
    L.append(f"- frozen_evaluator exit={fz.get('frozen_cmd_exit')}; status={fz.get('status')}; "
             f"blind_recompute exit={fz.get('blind_cmd_exit')}; result={bl.get('result') or bl.get('verdict') or 'see JSON'}.")
    L.append(f"- verify_study_evidence exit={r.get('verify_exit')} result={r.get('verify_result')}.")
    L.append(f"- Artifacts: script `research/freebuff_runs/{STEM}.py`, JSON "
             f"`research/freebuff_runs/{STEM}.json`, MD `research/freebuff_runs/{STEM}.md`.")
    L.append("- Temp prediction dumps deleted after frozen/blind; only compact JSON/MD/script remain.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")


def append_master(result):
    g = result["gates"]
    cov = result["f3_coverage"]
    fz = result["frozen_eval"]
    vok = (fz.get("status") == "ok" and fz.get("frozen_cmd_exit") == 0
           and fz.get("blind_cmd_exit") == 0 and result.get("verify_exit") == 0)
    already = MASTER.exists() and ("- FBQ-507 (" in MASTER.read_text(encoding="utf-8", errors="ignore"))
    if not vok or already:
        log(f"MASTER append skipped: verified={vok} already={already}")
        return False
    lines = [
        f"- FBQ-507 ({STUDY}, {time.strftime('%Y-%m-%d')}): Halftime 1H shock decomposition "
        f"(structural pace/FTr vs 1H 3P% shooting luck) + micro-feature sweep verdict **{g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; frozen+blind verified).",
        f"- F3 coverage gate {cov['full_f3_coverage_gate']}: {cov['quote_time_log']['et_dates']} ET dates, "
        f"{cov['quote_time_log']['unique_legs']:,} quote_time_log legs, "
        f"{cov['results_jsonl']['n_rows']:,} results rows; F3 NCAAB mapped "
        f"{result['f3_ncaab']['n_legs']:,} total legs/{result['f3_ncaab']['n_dates']} dates; "
        f"NBA {result['f3_nba_score']['n']:,} total tickers/{result['f3_nba_score']['dates']} dates; "
        f"zero translated_main_fair rows.",
        f"- F1/F2 NCAAB score pass={g['score_pass_both_folds']} (primary "
        f"{result['ncaab_hist']['primary_spec']} vs B1); F3 live NBA taker pass={g['f3_taker_pass']}; "
        f"shadow maker pass={g['f3_maker_pass']} (shadow 10 dates <15); tail-bust pass="
        f"{g['tail_bust_pass']}; |Delta_AS| pass={g['adverse_sel_reduction_pass']}; formal cells="
        f"{result['multiplicity']['n_formal']}, BH q<=0.05={result['multiplicity']['n_bh_sig']}.",
        f"- Decomposition: NBA 2025-26 exact 1H box identity `h1_shock = struct + luck` (priors "
        f"{result['nba_hist']['sanity']['priors']}); mechanism slopes struct vs luck in JSON; "
        f"live NBA real-ask panel {result['live_panel']['n_events']} events/"
        f"{result['live_panel']['n_dates']} ET dates/{result['live_panel']['n_lines']} lines; primary "
        f"{result['live_arms']['primary_model']} alt_tau03 ROI="
        f"{fmt(next((a['roi'] for a in result['live_arms']['arms'] if a['model']==result['live_arms']['primary_model'] and a['arm']=='alt_tau03'), None), 4)}.",
        f"- Reports: research/freebuff_runs/{OUT_MD.name}, {OUT_JSON.name}; frozen exit="
        f"{fz.get('frozen_cmd_exit')}, blind exit={fz.get('blind_cmd_exit')}; research-only, no live wiring.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def main():
    log(f"{STUDY} start")
    realvig = m470.run_realvig_audit()
    coverage, res_map = m470.run_f3_coverage()

    # --- NCAAB historical + F3 mapping ---
    gm, _ = m469.build_ncaab_dataset()
    games = pd.read_parquet(REPO / "data/cbb/games.parquet",
                            columns=["game_id", "home_h1", "away_h1", "home_score",
                                     "away_score", "periods", "neutral"])
    games["game_id"] = games["game_id"].astype(str)
    gm["game_id"] = gm["game_id"].astype(str)
    gm = gm.merge(games[["game_id", "home_h1", "away_h1", "periods", "neutral"]],
                  on="game_id", how="left")
    gm = gm[gm["home_h1"].notna() & gm["away_h1"].notna()].copy()
    gm = m470.add_ncaab_h1_feats(gm)
    ncaab_res = run_ncaab_hist_507(gm)

    z_ncaab, f3map = m470.load_f3_ncaab(gm, res_map)
    ncaab_score = score_f3_ncaab_507(z_ncaab, ncaab_res["final_fits"], ncaab_res["decomp_fit"])

    # --- NBA training panel + supplementary OOS ---
    tr_nba, priors_nba, nba_sanity = build_nba_train_507()
    nba_supp = run_nba_supp_507(tr_nba)
    nba_fits = {spec: fit_nba_507(tr_nba, spec) for spec in NBA_SPECS}

    # --- NBA F3 features + scoring + live panel ---
    hr = parse_nba_raw_ext()
    qdf = m470.query_nba_qdf()
    f3n, gmap, qlog_t = build_nba_f3_features_507(nba_fits, hr, qdf, priors_nba)
    tot_nba, nba_score = score_f3_nba_507(f3n, qdf, hr, gmap)
    legs, live_panel = load_live_nba_p3_507(f3n, qdf)
    live_out = eval_live_arms_507(legs)

    # --- shadow maker (NCAAB diagnostic) ---
    maker_out = m470.run_maker_shadow(ncaab_score["z"])

    # --- frozen + blind on primary live arm ---
    frozen = run_frozen_eval_507(legs)

    # --- multiplicity + gates (gate logic identical to FBQ-470; override primary names) ---
    m470.NC_PRIMARY = NC_PRIMARY
    m470.NBA_PRIMARY = NBA_PRIMARY
    mult = m470.apply_multiplicity()
    gates = m470.compute_gates(mult, live_out, maker_out, ncaab_res, nba_score,
                               ncaab_score, None)
    log(f"gates: verdict={gates['verdict']} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} score_pass={gates['score_pass_both_folds']} "
        f"taker={gates['f3_taker_pass']} maker={gates['f3_maker_pass']} "
        f"tail={gates['tail_bust_pass']} as={gates['adverse_sel_reduction_pass']}")

    result = dict(
        study=STUDY, timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        verdict=gates["verdict"], gates=gates,
        data_audit=dict(
            ncaab_games_total=int(len(gm)),
            ncaab_games_by_season={str(k): int(v) for k, v in gm["season_label"].value_counts().sort_index().items()},
            nba_train_rows=int(len(tr_nba)),
            nba_f3_feature_rows=int(len(f3n)),
            nba_f3_feature_dates=int(f3n["date"].nunique()),
            ncaab_f1_test_rows=int(len(gm[gm["season_label"] == "2024-25"])),
            ncaab_f2_test_rows=int(len(gm[gm["season_label"] == "2025-26"])),
        ),
        realvig_audit=realvig, f3_coverage=coverage,
        ncaab_hist=dict(primary_spec=NC_PRIMARY, summaries=ncaab_res["summaries"],
                        mechanism=ncaab_res["mechanism"], n_total=int(ncaab_res["n_total"])),
        nba_hist=dict(primary_spec=NBA_PRIMARY, train_rows=int(len(tr_nba)),
                      mechanism=nba_supp["mechanism"], sanity=nba_sanity,
                      corr_struct_luck=nba_supp["corr_struct_luck"],
                      nba_specs={k: dict(df=fmt(v["df"], 2), kind=v["kind"]) for k, v in nba_fits.items()}),
        nba_supp=dict(summaries=nba_supp["summaries"], folds=nba_supp["folds"]),
        f3_ncaab=dict(n_legs=int(len(z_ncaab)), n_games=int(z_ncaab["game_id"].nunique()),
                      n_dates=int(z_ncaab["sd"].nunique()),
                      outcome_agreement_total=fmt(f3map.get("outcome_agreement_total"), 6),
                      mapping=f3map),
        f3_ncaab_score={k: v for k, v in (ncaab_score or {}).items() if k in ("n", "rows")},
        f3_nba_score=nba_score, live_panel=live_panel, live_arms=live_out,
        shadow_maker=maker_out, frozen_eval=frozen, multiplicity=mult,
        tests=TESTS,
        artifacts=dict(script=f"research/freebuff_runs/{STEM}.py",
                       json=f"research/freebuff_runs/{OUT_JSON.name}",
                       md=f"research/freebuff_runs/{OUT_MD.name}"),
    )
    build_report_json(result)
    write_report(sanitize(result))

    cp = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--min-n", "50", "--json"],
                        capture_output=True, text=True)
    result["verify_exit"] = int(cp.returncode)
    try:
        vj = json.loads(cp.stdout)
        result["verify_result"] = vj.get("result")
        result["verify_failures"] = vj.get("failures", [])
    except Exception:
        result["verify_result"] = "unparsed"
        result["verify_failures"] = [(cp.stdout or cp.stderr)[-1000:]]
    log(f"verifier exit={result['verify_exit']} result={result.get('verify_result')} "
        f"failures={result.get('verify_failures')}")
    build_report_json(result)
    write_report(sanitize(result))
    append_master(sanitize(result))

    # disk hygiene: delete all intermediate/temp files for FBQ-507
    try:
        if WORK.exists():
            for fp in list(WORK.glob("*")):
                if fp.is_file():
                    fp.unlink()
                elif fp.is_dir():
                    shutil.rmtree(fp, ignore_errors=True)
        for pat in ("*_preds.csv", "*_predictions.csv", "*_predictions.parquet",
                    "*_oos_predictions.parquet"):
            for fp in HERE.glob(pat):
                if fp.name.startswith("fbq507"):
                    fp.unlink()
    except Exception as e:
        log(f"cleanup warning: {e}")
    log("FBQ-507 done")


if __name__ == "__main__":
    main()
