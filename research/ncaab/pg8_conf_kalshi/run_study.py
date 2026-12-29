#!/usr/bin/env python3
"""Preregistered test: pg8_conf vs sportsbook closes and real pre-tip Kalshi asks.
Prereg: research/ncaab/pg8_conf_kalshi/PREREG.md (commit 954ff20b9).
Read-only on data/cbb/, research/codex_manager/, and research/ncaab/capture|ask_gap_diagnosis.
Zero bets, zero live edits, zero protected DB reads.
"""
from __future__ import annotations

import json
import math; import time; SQRT2_INV = 1.0 / math.sqrt(2.0)
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import norm

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "ncaab" / "pg8_conf_kalshi"
DATA = ROOT / "data" / "cbb"
FC_PATH = ROOT / "research" / "ncaab" / "ask_gap_diagnosis" / "fresh_contracts.parquet"
CL_PATH = DATA / "closing_lines.parquet"
FEAT_PATH = DATA / "features.parquet"

sys.path.insert(0, str(ROOT / "research" / "codex_manager" / "ncaab_sigma_prior"))
from run_tests import (
    BASE_CONFIG,
    RatingEngineCopy,
    binary_ll,
    cluster_boot_mean_ci,
    gt_prob_normal,
    wilson_ci,
)

SEED = 20261223
N_BOOT = 2000
TRAIN_SEASONS = {2024, 2025, 2026}
HOLDOUT_SEASON = 2027


def fee_exact(a: np.ndarray) -> np.ndarray:
    return 0.07 * a * (1.0 - a)


def fit_affine_2grp(raw: np.ndarray, actual: np.ndarray, early: np.ndarray) -> dict:
    X = np.column_stack([np.ones(len(raw)), raw])
    beta, *_ = np.linalg.lstsq(X, actual, rcond=None)
    pred = X @ beta
    res = actual - pred
    sd_early = float(np.std(res[early], ddof=2))
    sd_reg = float(np.std(res[~early], ddof=2))
    return dict(
        intercept=float(beta[0]),
        slope=float(beta[1]),
        sd_early=sd_early,
        sd_reg=sd_reg,
        n_train=int(len(raw)),
        n_early=int(early.sum()),
        n_reg=int((~early).sum()),
    )


def apply_affine_2grp(raw: np.ndarray, early: np.ndarray, params: dict) -> tuple[np.ndarray, np.ndarray]:
    mu = params["intercept"] + params["slope"] * raw
    sd = np.where(early, params["sd_early"], params["sd_reg"])
    return mu, sd


def fit_ols_cr1(X: np.ndarray, y: np.ndarray, clusters: np.ndarray) -> dict:
    """OLS with CR1 cluster-robust covariance (date-clustered)."""
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    res = y - X @ beta
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    meat = np.zeros((k, k))
    for g in range(G):
        m = inv == g
        s = X[m].T @ res[m]
        meat += np.outer(s, s)
    dof = (G / max(1, G - 1)) * ((n - 1) / max(1, n - k))
    cov = dof * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    return dict(beta=beta, se=se, n=int(n), G=int(G))


def gt_prob_side(mu: np.ndarray, sd: np.ndarray, strike: np.ndarray, side: np.ndarray, no_ties: bool) -> np.ndarray:
    """Side-aware probability matching fresh_contracts.parquet convention:
    side=+1 -> home - away > line (0 if GAME, strike if SPREAD)
    side=-1 -> away - home > line
    """
    eff_line = np.where(np.isnan(strike), 0.0, strike)
    eff_mu = np.where(side >= 0, mu, -mu)
    return gt_prob_normal(eff_mu, sd, line=eff_line, no_ties=no_ties)


def fit_mu_spread_ladder(strikes: np.ndarray, sides: np.ndarray, mids: np.ndarray, sd: float) -> float:
    def obj(mu: float) -> float:
        p = np.array([0.5 * math.erfc((((float(int(st))+0.5) - (mu if sd_i>=0 else -mu)) / sd) * SQRT2_INV) for st, sd_i in zip(strikes, sides)])
        return float(np.sum((p - mids) ** 2))
    r = minimize_scalar(obj, bounds=(-55.0, 55.0), method="bounded", options={"xatol": 1e-3})
    return float(r.x)


def fit_mu_total_ladder(strikes: np.ndarray, mids: np.ndarray, sd: float) -> float:
    def obj(mu: float) -> float:
        p = np.array([0.5 * math.erfc((((float(int(st))+0.5) - mu) / sd) * SQRT2_INV) for st in strikes])
        return float(np.sum((p - mids) ** 2))
    r = minimize_scalar(obj, bounds=(85.0, 225.0), method="bounded", options={"xatol": 1e-3})
    return float(r.x)


def eval_prob_pair(y: np.ndarray, p_cand: np.ndarray, p_bench: np.ndarray, games: np.ndarray, seed: int = SEED) -> dict:
    b_c = (p_cand - y) ** 2
    b_b = (p_bench - y) ** 2
    ll_c = binary_ll(y, p_cand)
    ll_b = binary_ll(y, p_bench)
    return dict(
        brier_cand=float(b_c.mean()),
        brier_bench=float(b_b.mean()),
        dBrier=cluster_boot_mean_ci(b_c - b_b, games, n_boot=N_BOOT, seed=seed),
        ll_cand=float(ll_c.mean()),
        ll_bench=float(ll_b.mean()),
        dLL=cluster_boot_mean_ci(ll_c - ll_b, games, n_boot=N_BOOT, seed=seed + 1),
    )


def eval_taker_roi(df: pd.DataFrame, p_col: str, min_edge: float, seed: int = SEED) -> dict:
    p = df[p_col].to_numpy(float)
    a = df["ya"].to_numpy(float)
    y = df["outcome"].to_numpy(float)
    f = fee_exact(a)
    cost = a + f
    m = p >= cost + min_edge
    n = int(m.sum())
    if n == 0:
        return dict(n=0, n_games=0, n_dates=0, roi=None, ci95=[None, None], hit=None, pred=None, avg_cost=None)
    ret = (y[m] - cost[m]) / cost[m]
    gm = df["game_id"].to_numpy()[m]
    dt = df["pt_date"].to_numpy()[m]
    boot = cluster_boot_mean_ci(ret, gm, n_boot=N_BOOT, seed=seed)
    return dict(
        n=n,
        n_games=int(pd.Series(gm).nunique()),
        n_dates=int(pd.Series(dt).nunique()),
        hit=float(y[m].mean()),
        pred=float(p[m].mean()),
        avg_ask=float(a[m].mean()),
        avg_fee=float(f[m].mean()),
        avg_cost=float(cost[m].mean()),
        hit_minus_cost_pp=float((y[m].mean() - cost[m].mean()) * 100.0),
        roi=boot["mean"],
        ci95=boot["ci95"],
        total_pnl_per_1_dollar=float(ret.sum()),
    )


def eval_floor_rule(df: pd.DataFrame, p_model_col: str, p_mkt_col: str | None, floor: float = 0.80, seed: int = SEED) -> dict:
    p_mod = df[p_model_col].to_numpy(float)
    m_mod = p_mod >= floor
    if p_mkt_col is not None:
        p_mkt = df[p_mkt_col].to_numpy(float)
        m_mkt = p_mkt >= floor
        m = m_mod & m_mkt
        label = "Rule_C_both"
    else:
        m = m_mod
        label = "Rule_A_model"
    n = int(m.sum())
    if n == 0:
        return dict(label=label, n=0)
    a = df["ya"].to_numpy(float)[m]
    y = df["outcome"].to_numpy(float)[m]
    f = fee_exact(a)
    cost = a + f
    ret = (y - cost) / cost
    gm = df["game_id"].to_numpy()[m]
    boot = cluster_boot_mean_ci(ret, gm, n_boot=N_BOOT, seed=seed)
    lo_w, hi_w = wilson_ci(int(y.sum()), n)
    return dict(
        label=label,
        n=n,
        n_games=int(pd.Series(gm).nunique()),
        n_dates=int(pd.Series(df["pt_date"].to_numpy()[m]).nunique()),
        hit=float(y.mean()),
        hit_wilson95=[lo_w, hi_w],
        pred_model=float(p_mod[m].mean()),
        pred_mkt=float(df[p_mkt_col].to_numpy(float)[m].mean()) if p_mkt_col else None,
        avg_cost=float(cost.mean()),
        roi=boot["mean"],
        roi_ci95=boot["ci95"],
    )


def eval_market_slice(sub: pd.DataFrame, name: str, has_mkt_anchor: bool, is_total: bool = False) -> dict:
    y = sub["outcome"].to_numpy(float)
    gm = sub["game_id"].to_numpy()
    p_g = sub["p_global"].to_numpy(float)
    p_c = sub["p_conf"].to_numpy(float)
    p_o = sub["p_model"].to_numpy(float)
    p_a = np.clip(sub["ya"].to_numpy(float), 1e-6, 1.0 - 1e-6)
    p_m = np.clip(sub["mid"].to_numpy(float), 1e-6, 1.0 - 1e-6)

    out = dict(
        slice=name,
        n=int(len(sub)),
        n_games=int(sub["game_id"].nunique()),
        n_dates=int(sub["pt_date"].nunique()),
        brier=dict(
            pg8_global=float(((p_g - y) ** 2).mean()),
            pg8_conf=float(((p_c - y) ** 2).mean()),
            official_fc=float(((p_o - y) ** 2).mean()),
            kalshi_ask=float(((p_a - y) ** 2).mean()),
            kalshi_mid=float(((p_m - y) ** 2).mean()),
        ),
        conf_minus_global=eval_prob_pair(y, p_c, p_g, gm, seed=SEED),
        conf_minus_official_fc=eval_prob_pair(y, p_c, p_o, gm, seed=SEED + 10),
        conf_minus_ask=eval_prob_pair(y, p_c, p_a, gm, seed=SEED + 20),
        global_minus_ask=eval_prob_pair(y, p_g, p_a, gm, seed=SEED + 30),
        conf_minus_mid=eval_prob_pair(y, p_c, p_m, gm, seed=SEED + 40),
        roi_conf_ge2pp=eval_taker_roi(sub, "p_conf", 0.02, seed=SEED + 50),
        roi_global_ge2pp=eval_taker_roi(sub, "p_global", 0.02, seed=SEED + 51),
        roi_conf_ge0pp=eval_taker_roi(sub, "p_conf", 0.00, seed=SEED + 52),
        roi_global_ge0pp=eval_taker_roi(sub, "p_global", 0.00, seed=SEED + 53),
        floor80_global_A=eval_floor_rule(sub, "p_global", None, 0.80, seed=SEED + 60),
        floor80_conf_A=eval_floor_rule(sub, "p_conf", None, 0.80, seed=SEED + 61),
    )

    if has_mkt_anchor:
        am = sub["p_mkt_anchor"].notna().to_numpy()
        sa = sub[am]
        if len(sa) > 0:
            ya_s = sa["outcome"].to_numpy(float)
            gm_s = sa["game_id"].to_numpy()
            pm = sa["p_mkt_anchor"].to_numpy(float)
            pmc = sa["p_mkt_plus_conf"].to_numpy(float)
            out["mkt_anchor_matched"] = dict(
                n=int(len(sa)),
                n_games=int(sa["game_id"].nunique()),
                n_dates=int(sa["pt_date"].nunique()),
                brier_mkt_anchor=float(((pm - ya_s) ** 2).mean()),
                brier_mkt_plus_conf=float(((pmc - ya_s) ** 2).mean()),
                mkt_plus_conf_minus_mkt=eval_prob_pair(ya_s, pmc, pm, gm_s, seed=SEED + 70),
                roi_mkt_plus_conf_ge2pp=eval_taker_roi(sa, "p_mkt_plus_conf", 0.02, seed=SEED + 71),
                floor80_conf_C=eval_floor_rule(sa, "p_conf", "p_mkt_anchor", 0.80, seed=SEED + 72),
                floor80_global_C=eval_floor_rule(sa, "p_global", "p_mkt_anchor", 0.80, seed=SEED + 73),
                floor80_mkt_B=eval_floor_rule(sa, "p_mkt_anchor", None, 0.80, seed=SEED + 74),
            )
            if not is_total:
                # Calibration bins for pg8_conf >= 0.80 (checking Codex Manager's [0.80,0.85) caveat)
                bins = []
                for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.001)]:
                    bm = (sa["p_conf"] >= lo) & (sa["p_conf"] < hi)
                    nb = int(bm.sum())
                    if nb > 0:
                        k = int(sa.loc[bm, "outcome"].sum())
                        bins.append(dict(
                            bin=f"[{lo:.2f},{min(hi,1.0):.2f})",
                            n=nb,
                            hit=float(k / nb),
                            pred_conf=float(sa.loc[bm, "p_conf"].mean()),
                            pred_mkt=float(sa.loc[bm, "p_mkt_anchor"].mean()),
                            avg_ask=float(sa.loc[bm, "ya"].mean()),
                            wilson95=list(wilson_ci(k, nb)),
                        ))
                out["conf_bins_ge80"] = bins
                # Also Rule C_only vs A_only for pg8_conf
                m_c = sa["p_conf"].to_numpy(float) >= 0.80
                m_m = sa["p_mkt_anchor"].to_numpy(float) >= 0.80
                m_ao = m_c & (~m_m)
                m_bo = (~m_c) & m_m
                for tag, mm in [("A_only_conf", m_ao), ("B_only_conf", m_bo)]:
                    nm = int(mm.sum())
                    if nm > 0:
                        yy = sa["outcome"].to_numpy(float)[mm]
                        aa = sa["ya"].to_numpy(float)[mm]
                        cc = aa + fee_exact(aa)
                        ret = (yy - cc) / cc
                        bt = cluster_boot_mean_ci(ret, sa["game_id"].to_numpy()[mm], n_boot=N_BOOT, seed=SEED + 80)
                        out[tag] = dict(
                            n=nm,
                            hit=float(yy.mean()),
                            pred_conf=float(sa["p_conf"].to_numpy(float)[mm].mean()),
                            avg_ask=float(aa.mean()),
                            roi=bt["mean"],
                            ci95=bt["ci95"],
                        )
    return out


def main() -> None:
    games = pd.read_parquet(DATA / "games.parquet")
    part = pd.read_parquet(DATA / "participation.parquet")
    print(f"Loaded games={len(games)}, part={len(part)}")

    # 1. Build pg8_global and pg8_conf strictly via RatingEngineCopy
    t0 = time.time(); print("Running pg8_global...", flush=True)
    eng_g = RatingEngineCopy(games, part, BASE_CONFIG, use_conf_prior=False)
    df_g = eng_g.run_all(seasons=(2023, 2024, 2025, 2026, 2027))
    print(f"[{time.time()-t0:.1f}s] Running pg8_conf...", flush=True)
    eng_c = RatingEngineCopy(games, part, BASE_CONFIG, use_conf_prior=True)
    df_c = eng_c.run_all(seasons=(2023, 2024, 2025, 2026, 2027))

    # Merge features
    merged = df_g[["game_id", "season", "game_day", "start_utc", "neutral", "home_id", "away_id",
                   "margin", "total_points", "min_games",
                   "raw_margin", "raw_total"]].rename(
        columns={"raw_margin": "raw_margin_g", "raw_total": "raw_total_g"}
    ).merge(
        df_c[["game_id", "raw_margin", "raw_total"]].rename(
            columns={"raw_margin": "raw_margin_c", "raw_total": "raw_total_c"}
        ),
        on="game_id",
        how="inner",
    )
    assert len(merged) == len(df_g) == len(df_c), f"merge mismatch {len(merged)} {len(df_g)} {len(df_c)}"

    # Verification 1: pg8_global vs data/cbb/features.parquet
    feat = pd.read_parquet(FEAT_PATH)[["game_id", "raw_margin", "raw_total", "min_games"]]
    chk = merged.merge(feat, on="game_id", how="inner")
    max_rm_diff = float(np.max(np.abs(chk["raw_margin_g"] - chk["raw_margin"])))
    max_rt_diff = float(np.max(np.abs(chk["raw_total_g"] - chk["raw_total"])))
    max_mg_diff = int(np.max(np.abs(chk["min_games_x"] - chk["min_games_y"])))
    print(f"Parity vs features.parquet: n={len(chk)}, max|rm|={max_rm_diff:.3e}, max|rt|={max_rt_diff:.3e}, max|mg|={max_mg_diff}")
    assert max_rm_diff < 1e-8 and max_rt_diff < 1e-8, "Parity check failed!"

    # Fit affine 2-group normal calibrators strictly on 2024-2026
    tr_m = merged["season"].isin(TRAIN_SEASONS).to_numpy()
    te_m = (merged["season"] == HOLDOUT_SEASON).to_numpy()
    early_all = (merged["min_games"] < 5).to_numpy()

    cal_mg = fit_affine_2grp(merged.loc[tr_m, "raw_margin_g"].to_numpy(), merged.loc[tr_m, "margin"].to_numpy(), early_all[tr_m])
    cal_mc = fit_affine_2grp(merged.loc[tr_m, "raw_margin_c"].to_numpy(), merged.loc[tr_m, "margin"].to_numpy(), early_all[tr_m])
    cal_tg = fit_affine_2grp(merged.loc[tr_m, "raw_total_g"].to_numpy(), merged.loc[tr_m, "total_points"].to_numpy(), early_all[tr_m])
    cal_tc = fit_affine_2grp(merged.loc[tr_m, "raw_total_c"].to_numpy(), merged.loc[tr_m, "total_points"].to_numpy(), early_all[tr_m])

    merged["mu_g"], merged["sd_g"] = apply_affine_2grp(merged["raw_margin_g"].to_numpy(), early_all, cal_mg)
    merged["mu_c"], merged["sd_c"] = apply_affine_2grp(merged["raw_margin_c"].to_numpy(), early_all, cal_mc)
    merged["mu_tg"], merged["sd_tg"] = apply_affine_2grp(merged["raw_total_g"].to_numpy(), early_all, cal_tg)
    merged["mu_tc"], merged["sd_tc"] = apply_affine_2grp(merged["raw_total_c"].to_numpy(), early_all, cal_tc)
    merged["delta_conf"] = merged["mu_c"] - merged["mu_g"]
    merged["delta_conf_total"] = merged["mu_tc"] - merged["mu_tg"]

    # Verification 2: reproduce 2026-27 MAE from f26cbaaf0
    te_df = merged[te_m]
    mae_g_27 = float(np.abs(te_df["margin"] - te_df["mu_g"]).mean())
    mae_c_27 = float(np.abs(te_df["margin"] - te_df["mu_c"]).mean())
    print(f"2026-27 actuals check (n={len(te_df)}): pg8_global MAE={mae_g_27:.4f}, pg8_conf MAE={mae_c_27:.4f}, diff={mae_c_27-mae_g_27:.4f}")
    assert abs(mae_c_27 - 11.0107) < 0.05, f"Unexpected pg8_conf MAE {mae_c_27}"

    # 2. Test A — Sportsbook closes (2024-2026 train -> 2026-27 holdout)
    cl = pd.read_parquet(CL_PATH)[["game_id", "home_spread", "total", "book"]].copy()
    cl["mkt_margin"] = -cl["home_spread"]
    cl_m = merged.merge(cl, on="game_id", how="inner")
    cl_sp = cl_m[cl_m["mkt_margin"].notna()].copy()
    cl_tot = cl_m[cl_m["total"].notna()].copy()
    corr_sp = float(np.corrcoef(cl_sp["margin"], cl_sp["mkt_margin"])[0, 1])
    corr_tot = float(np.corrcoef(cl_tot["total_points"], cl_tot["total"])[0, 1])
    print(f"Close sign check: margin corr={corr_sp:.4f} (n={len(cl_sp)}), total corr={corr_tot:.4f} (n={len(cl_tot)})")
    assert corr_sp > 0.5 and corr_tot > 0.3

    def run_close_test(df_c: pd.DataFrame, y_col: str, off_col: str, mkt_col: str, d_col: str, label: str) -> dict:
        tr = df_c[df_c["season"].isin(TRAIN_SEASONS)].copy()
        te = df_c[df_c["season"] == HOLDOUT_SEASON].copy()
        y_tr = tr[y_col].to_numpy(float)
        y_te = te[y_col].to_numpy(float)
        days_tr = tr["game_day"].to_numpy()
        days_te = te["game_day"].to_numpy()

        # Official-anchored regression
        X_off = np.column_stack([np.ones(len(tr)), tr[off_col].to_numpy(float), tr[d_col].to_numpy(float)])
        r_off = fit_ols_cr1(X_off, y_tr, days_tr)
        # Market-anchored regression
        X_mkt = np.column_stack([np.ones(len(tr)), tr[mkt_col].to_numpy(float), tr[d_col].to_numpy(float)])
        r_mkt = fit_ols_cr1(X_mkt, y_tr, days_tr)
        # Market-only regression
        X_m0 = np.column_stack([np.ones(len(tr)), tr[mkt_col].to_numpy(float)])
        r_m0 = fit_ols_cr1(X_m0, y_tr, days_tr)

        c_off, se_off = float(r_off["beta"][2]), float(r_off["se"][2])
        c_mkt, se_mkt = float(r_mkt["beta"][2]), float(r_mkt["se"][2])
        pct_priced = float(1.0 - c_mkt / c_off) if abs(c_off) > 1e-9 else None

        # Holdout predictions
        p_m0 = r_m0["beta"][0] + r_m0["beta"][1] * te[mkt_col].to_numpy(float)
        p_mc = r_mkt["beta"][0] + r_mkt["beta"][1] * te[mkt_col].to_numpy(float) + r_mkt["beta"][2] * te[d_col].to_numpy(float)
        d_se = (y_te - p_mc) ** 2 - (y_te - p_m0) ** 2
        d_ae = np.abs(y_te - p_mc) - np.abs(y_te - p_m0)
        b_se = cluster_boot_mean_ci(d_se, days_te, n_boot=N_BOOT, seed=SEED)
        b_ae = cluster_boot_mean_ci(d_ae, days_te, n_boot=N_BOOT, seed=SEED + 1)

        # Gap to market close: |mu_conf - mkt| - |mu_global - mkt|
        conf_col = off_col.replace("mu_g", "mu_c").replace("mu_tg", "mu_tc")
        gap_d = np.abs(te[conf_col].to_numpy(float) - te[mkt_col].to_numpy(float)) - np.abs(te[off_col].to_numpy(float) - te[mkt_col].to_numpy(float))
        slices_gap = {}
        for sname, smask in [
            ("all", np.ones(len(te), dtype=bool)),
            ("min_games_lt5", (te["min_games"] < 5).to_numpy()),
            ("min_games_ge5", (te["min_games"] >= 5).to_numpy()),
            ("post_dec2", (te["game_day"] > "2026-12-02").to_numpy()),
        ]:
            if smask.sum() > 0:
                bg = cluster_boot_mean_ci(gap_d[smask], days_te[smask], n_boot=N_BOOT, seed=SEED + 2)
                ba = cluster_boot_mean_ci(
                    (np.abs(te[conf_col] - te[y_col]) - np.abs(te[off_col] - te[y_col])).to_numpy(float)[smask],
                    days_te[smask], n_boot=N_BOOT, seed=SEED + 3
                )
                bm = cluster_boot_mean_ci(d_se[smask], days_te[smask], n_boot=N_BOOT, seed=SEED + 4)
                slices_gap[sname] = dict(
                    n=int(smask.sum()),
                    n_dates=bg["n_dates"],
                    mae_global_vs_mkt=float(np.abs(te.loc[smask, off_col] - te.loc[smask, mkt_col]).mean()),
                    mae_conf_vs_mkt=float(np.abs(te.loc[smask, conf_col] - te.loc[smask, mkt_col]).mean()),
                    dMAE_vs_mkt=bg,
                    dMAE_vs_actual=ba,
                    dSE_mkt_plus_conf_minus_mkt=bm,
                    dRMSE_mkt_plus_conf_minus_mkt=float(np.sqrt(np.mean((y_te[smask] - p_mc[smask]) ** 2)) - np.sqrt(np.mean((y_te[smask] - p_m0[smask]) ** 2))),
                )

        # Also check delta_conf correlation with (mkt - global) on 2026-27
        corr_mkt_shift = float(np.corrcoef(te[d_col], te[mkt_col] - te[off_col])[0, 1])

        return dict(
            label=label,
            n_train=int(len(tr)),
            n_test=int(len(te)),
            c_off=c_off,
            c_off_ci95=[c_off - 1.959964 * se_off, c_off + 1.959964 * se_off],
            c_mkt=c_mkt,
            c_mkt_ci95=[c_mkt - 1.959964 * se_mkt, c_mkt + 1.959964 * se_mkt],
            mkt_intercept=float(r_mkt["beta"][0]),
            mkt_slope=float(r_mkt["beta"][1]),
            pct_priced_by_market=pct_priced,
            corr_delta_conf_vs_mkt_minus_global_2027=corr_mkt_shift,
            oos_dSE_all=b_se,
            oos_dMAE_all=b_ae,
            oos_rmse_mkt_only=float(np.sqrt(np.mean((y_te - p_m0) ** 2))),
            oos_rmse_mkt_plus_conf=float(np.sqrt(np.mean((y_te - p_mc) ** 2))),
            slices=slices_gap,
        )

    test_a_margin = run_close_test(cl_sp, "margin", "mu_g", "mkt_margin", "delta_conf", "margin_spread")
    test_a_total = run_close_test(cl_tot, "total_points", "mu_tg", "total", "delta_conf_total", "total")

    # 3. Test B — Real pre-tip Kalshi asks (fresh_contracts.parquet)
    fc = pd.read_parquet(FC_PATH)
    fc = fc[fc["series"].isin(["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])].copy()
    fc = fc[(fc["lag_min"] <= 60.0) & fc["two_sided"] & (fc["yb"] > 0) & (fc["ya"] > fc["yb"]) & (fc["ya"] < 1.0)].copy()

    # Merge our reconstructed pg8_global & pg8_conf means/SDs
    cols_add = ["game_id", "mu_g", "sd_g", "mu_c", "sd_c", "mu_tg", "sd_tg", "mu_tc", "sd_tc",
                "delta_conf", "delta_conf_total", "min_games"]
    fc = fc.merge(merged[cols_add].rename(columns={"min_games": "min_games_eng"}), on="game_id", how="inner")

    # Compute exact probabilities for pg8_global and pg8_conf
    p_g = np.empty(len(fc))
    p_c = np.empty(len(fc))
    for s, no_ties, is_tot in [
        ("KXNCAAMBGAME", True, False),
        ("KXNCAAMBSPREAD", False, False),
        ("KXNCAAMBTOTAL", False, True),
    ]:
        m = (fc["series"] == s).to_numpy()
        if is_tot:
            p_g[m] = gt_prob_normal(fc.loc[m, "mu_tg"].to_numpy(), fc.loc[m, "sd_tg"].to_numpy(), fc.loc[m, "strike"].to_numpy(), no_ties=False)
            p_c[m] = gt_prob_normal(fc.loc[m, "mu_tc"].to_numpy(), fc.loc[m, "sd_tc"].to_numpy(), fc.loc[m, "strike"].to_numpy(), no_ties=False)
        else:
            p_g[m] = gt_prob_side(fc.loc[m, "mu_g"].to_numpy(), fc.loc[m, "sd_g"].to_numpy(), fc.loc[m, "strike"].to_numpy(), fc.loc[m, "side"].to_numpy(), no_ties=no_ties)
            p_c[m] = gt_prob_side(fc.loc[m, "mu_c"].to_numpy(), fc.loc[m, "sd_c"].to_numpy(), fc.loc[m, "strike"].to_numpy(), fc.loc[m, "side"].to_numpy(), no_ties=no_ties)
    fc["p_global"] = p_g
    fc["p_conf"] = p_c

    # Verify pg8_global probability vs fresh_contracts p_model on identical games (difference = 2024-26 vs official cal)
    for s in ["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]:
        sub = fc[fc["series"] == s]
        md = float(np.max(np.abs(sub["p_global"] - sub["p_model"])))
        med = float(np.median(np.abs(sub["p_global"] - sub["p_model"])))
        print(f"pg8_global vs fc.p_model {s}: n={len(sub)}, median|diff|={med:.5f}, max|diff|={md:.5f}")

    # Build real-time Kalshi ladder anchors (LOO for SPREAD/TOTAL; full SPREAD ladder for GAME)
    sd_sp_close = 10.5
    sd_tot_close = 15.5
    c_mkt_sp = test_a_margin["c_mkt"]
    c_mkt_tot = test_a_total["c_mkt"]

    fc["p_mkt_anchor"] = np.nan
    fc["p_mkt_plus_conf"] = np.nan
    game_mu_kalshi = {}

    # SPREAD LOO
    print(f"[{time.time()-t0:.1f}s] Fitting Kalshi LOO anchors...", flush=True); sp_idx = fc.index[fc["series"] == "KXNCAAMBSPREAD"]
    sp_df = fc.loc[sp_idx]
    for gid, grp in sp_df.groupby("game_id"):
        strikes = grp["strike"].to_numpy(float)
        sides = grp["side"].to_numpy(float)
        mids = grp["mid"].to_numpy(float)
        ok_interior = (mids > 0.03) & (mids < 0.97)
        if ok_interior.sum() >= 3:
            game_mu_kalshi[gid] = fit_mu_spread_ladder(strikes[ok_interior], sides[ok_interior], mids[ok_interior], sd_sp_close)
        if ok_interior.sum() >= 4:
            idxs = grp.index.to_numpy()
            dc = float(grp["delta_conf"].iloc[0])
            for k in range(len(idxs)):
                loo = ok_interior.copy()
                loo[k] = False
                if loo.sum() >= 3:
                    mu_k = fit_mu_spread_ladder(strikes[loo], sides[loo], mids[loo], sd_sp_close)
                    fc.at[idxs[k], "p_mkt_anchor"] = float(gt_prob_side(np.array([mu_k]), np.array([sd_sp_close]), np.array([strikes[k]]), np.array([sides[k]]), no_ties=False)[0])
                    fc.at[idxs[k], "p_mkt_plus_conf"] = float(gt_prob_side(np.array([mu_k + c_mkt_sp * dc]), np.array([sd_sp_close]), np.array([strikes[k]]), np.array([sides[k]]), no_ties=False)[0])

    # GAME from SPREAD ladder
    gm_idx = fc.index[fc["series"] == "KXNCAAMBGAME"]
    for i in gm_idx:
        gid = fc.at[i, "game_id"]
        if gid in game_mu_kalshi:
            mu_k = game_mu_kalshi[gid]
            dc = float(fc.at[i, "delta_conf"])
            sd_g_i = float(fc.at[i, "sd_g"])
            # Use close-like SD for ladder anchor consistent with leg_gate_kalshi
            side_i = float(fc.at[i, "side"])
            fc.at[i, "p_mkt_anchor"] = float(gt_prob_side(np.array([mu_k]), np.array([sd_sp_close]), np.array([np.nan]), np.array([side_i]), no_ties=True)[0])
            fc.at[i, "p_mkt_plus_conf"] = float(gt_prob_side(np.array([mu_k + c_mkt_sp * dc]), np.array([sd_sp_close]), np.array([np.nan]), np.array([side_i]), no_ties=True)[0])

    # TOTAL LOO
    tot_idx = fc.index[fc["series"] == "KXNCAAMBTOTAL"]
    tot_df = fc.loc[tot_idx]
    for gid, grp in tot_df.groupby("game_id"):
        strikes = grp["strike"].to_numpy(float)
        mids = grp["mid"].to_numpy(float)
        ok_interior = (mids > 0.03) & (mids < 0.97)
        if ok_interior.sum() >= 4:
            idxs = grp.index.to_numpy()
            dc_t = float(grp["delta_conf_total"].iloc[0])
            for k in range(len(idxs)):
                loo = ok_interior.copy()
                loo[k] = False
                if loo.sum() >= 3:
                    mu_k = fit_mu_total_ladder(strikes[loo], mids[loo], sd_tot_close)
                    fc.at[idxs[k], "p_mkt_anchor"] = float(gt_prob_normal(np.array([mu_k]), np.array([sd_tot_close]), np.array([strikes[k]]), no_ties=False)[0])
                    fc.at[idxs[k], "p_mkt_plus_conf"] = float(gt_prob_normal(np.array([mu_k + c_mkt_tot * dc_t]), np.array([sd_tot_close]), np.array([strikes[k]]), no_ties=False)[0])

    print(f"[{time.time()-t0:.1f}s] Evaluating slices & bootstraps...", flush=True); test_b = {}
    for s, is_tot in [("KXNCAAMBGAME", False), ("KXNCAAMBSPREAD", False), ("KXNCAAMBTOTAL", True)]:
        sub = fc[fc["series"] == s].copy()
        test_b[s] = dict(
            all=eval_market_slice(sub, f"{s}_all", True, is_total=is_tot),
            min_games_lt5=eval_market_slice(sub[sub["min_games_eng"] < 5], f"{s}_mg_lt5", True, is_total=is_tot) if (sub["min_games_eng"] < 5).sum() > 0 else dict(n=0),
            min_games_ge5=eval_market_slice(sub[sub["min_games_eng"] >= 5], f"{s}_mg_ge5", True, is_total=is_tot) if (sub["min_games_eng"] >= 5).sum() > 0 else dict(n=0),
        )

    # 4. Evaluate preregistered verdicts
    gm_all = test_b["KXNCAAMBGAME"]["all"]
    sp_all = test_b["KXNCAAMBSPREAD"]["all"]

    model_close_pass = test_a_margin["slices"]["all"]["dMAE_vs_mkt"]["ci95"][1] < 0
    model_kalshi_pass = (gm_all["conf_minus_global"]["dBrier"]["ci95"][1] < 0) or (sp_all["conf_minus_global"]["dBrier"]["ci95"][1] < 0)
    verdict_model = "PASS_MODEL" if (model_close_pass and model_kalshi_pass) else "FAIL_MODEL"

    res_close_pass = (
        (test_a_margin["c_mkt_ci95"][0] > 0 or test_a_margin["c_mkt_ci95"][1] < 0)
        and test_a_margin["oos_dSE_all"]["mean"] < 0
        and np.sign(test_a_margin["c_mkt"]) == np.sign(test_a_margin["c_off"])
    )
    res_gm_pass = gm_all["mkt_anchor_matched"]["mkt_plus_conf_minus_mkt"]["dBrier"]["ci95"][1] < 0
    res_sp_pass = sp_all["mkt_anchor_matched"]["mkt_plus_conf_minus_mkt"]["dBrier"]["ci95"][1] < 0
    verdict_residual = "PASS_RESIDUAL" if (res_close_pass and (res_gm_pass or res_sp_pass)) else "MARKET_PRICED_KILL"

    ask_gm_pass = (gm_all["conf_minus_ask"]["dBrier"]["ci95"][1] < 0) and (gm_all["roi_conf_ge2pp"]["ci95"][0] is not None and gm_all["roi_conf_ge2pp"]["ci95"][0] > 0)
    ask_sp_pass = (sp_all["conf_minus_ask"]["dBrier"]["ci95"][1] < 0) and (sp_all["roi_conf_ge2pp"]["ci95"][0] is not None and sp_all["roi_conf_ge2pp"]["ci95"][0] > 0)
    verdict_ask = "PASS_ASK" if (ask_gm_pass or ask_sp_pass) else "NO_EDGE"

    summary = dict(
        prereg="research/ncaab/pg8_conf_kalshi/PREREG.md (954ff20b9)",
        verification=dict(
            parity_n=int(len(chk)),
            max_raw_margin_diff=max_rm_diff,
            max_raw_total_diff=max_rt_diff,
            max_min_games_diff=max_mg_diff,
            mae_2027_global=mae_g_27,
            mae_2027_conf=mae_c_27,
            mae_2027_diff=mae_c_27 - mae_g_27,
            close_margin_corr=corr_sp,
            close_total_corr=corr_tot,
        ),
        calibrators_2024_2026=dict(margin_global=cal_mg, margin_conf=cal_mc, total_global=cal_tg, total_conf=cal_tc),
        verdicts=dict(
            model_upgrade=verdict_model,
            market_residual=verdict_residual,
            standalone_vs_ask=verdict_ask,
        ),
        test_a_close_margin=test_a_margin,
        test_a_close_total=test_a_total,
        test_b_kalshi=test_b,
    )

    out_json = OUT / "results.json"
    out_json.write_text(json.dumps(summary, indent=2))
    print(f"Wrote {out_json}")
    print("VERDICTS:", json.dumps(summary["verdicts"]))
    print(f"Test A margin: c_off={test_a_margin['c_off']:.4f} {test_a_margin['c_off_ci95']}, c_mkt={test_a_margin['c_mkt']:.4f} {test_a_margin['c_mkt_ci95']}, %priced={test_a_margin['pct_priced_by_market']*100:.1f}%, corr_shift={test_a_margin['corr_delta_conf_vs_mkt_minus_global_2027']:.4f}")
    print(f"Test A margin gap-to-close (all): {test_a_margin['slices']['all']['mae_global_vs_mkt']:.4f} -> {test_a_margin['slices']['all']['mae_conf_vs_mkt']:.4f}, dMAE={test_a_margin['slices']['all']['dMAE_vs_mkt']['mean']:.4f} {test_a_margin['slices']['all']['dMAE_vs_mkt']['ci95']}")
    for s in ["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]:
        a = test_b[s]["all"]
        print(f"Test B {s} (n={a['n']}, g={a['n_games']}, d={a['n_dates']}): dB(c-g)={a['conf_minus_global']['dBrier']['mean']:+.5f} {a['conf_minus_global']['dBrier']['ci95']}, dB(c-ask)={a['conf_minus_ask']['dBrier']['mean']:+.5f} {a['conf_minus_ask']['dBrier']['ci95']}, dB(m+c-m)={a['mkt_anchor_matched']['mkt_plus_conf_minus_mkt']['dBrier']['mean']:+.5f} {a['mkt_anchor_matched']['mkt_plus_conf_minus_mkt']['dBrier']['ci95']}, ROI2pp_c={a['roi_conf_ge2pp']['roi']}")


if __name__ == "__main__":
    main()
