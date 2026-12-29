#!/usr/bin/env python3
"""
MR-69: Out-of-Sample Walk-Forward Evaluation of:
  - IDEA-375: NBA Alt-Spread Skew-t / Favorite-Dog Asymmetric Tail Model (+ V-375a: NBA Alt-Totals, NHL Alt-Pucklines)
  - IDEA-376: Signed (Asymmetric) Model-vs-Ask Shrinkage Calibrator (+ V-376a: Sport x YES/NO x Prop-vs-Game)

Hard rules:
  - Deterministic (SEED=20261223), B=2000 game-clustered AND date-clustered 95% CIs.
  - All SQLite DBs opened strictly read-only (?mode=ro).
  - Exact Kalshi taker ceil fee: ceil(7 * ask * (1 - ask)) / 100, plus continuous 0.07 * ask * (1 - ask).
  - Strictly zero event_id / gid overlap between train and test folds.
"""

import csv
import json
import math
import os
import sqlite3
import time
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit, ndtr, gammaln
from scipy.stats import t as student_t

REPO_DIR = "/workspace/master-betting"
OUT_DIR = os.path.join(REPO_DIR, "research", "model_researcher", "idea375_376_oos_2026-12-23")
IDEA370_CSV = os.path.join(
    REPO_DIR, "research", "model_continuous", "idea370_nba_spread_sigma_2026-12-17", "data_raw", "nba_espn_2023_2026.csv"
)
GAME_LINES_DB = os.path.join(REPO_DIR, "data", "game_lines.db")
NHL_SPREAD_CSV = os.path.join(
    REPO_DIR, "research", "nhl", "cos050_cos051_2026-12-22", "kalshi_nhl_spread_2026_study.csv"
)
FT_LOG = os.path.join(REPO_DIR, "research", "forward_tracker", "log.jsonl")
FT_RES = os.path.join(REPO_DIR, "research", "forward_tracker", "results.jsonl")
REAL_COMBOS = os.path.join(REPO_DIR, "data", "real_kalshi_combos.jsonl")

SEED = 20261223
B_BOOT = 2000
EPS = 1e-6


def kalshi_fee_ceil(ask):
    a = np.asarray(ask, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) * 100.0 / 100.0) / 100.0


def kalshi_fee_exact(ask):
    """Exact Kalshi taker ceil fee: ceil(7 * ask * (1 - ask)) / 100.
    Wait: on Kalshi, fee in dollars per $1 contract is ceil(0.07 * P * (1-P) * 100) / 100
    = ceil(7 * P * (1-P)) / 100.
    """
    a = np.asarray(ask, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


def kalshi_fee_cont(ask):
    a = np.asarray(ask, dtype=float)
    return 0.07 * a * (1.0 - a)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)


def brier_vec(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    return (p - y) ** 2


def logloss_vec(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cluster_boot_ci(vals, cluster_ids, rng, B=B_BOOT):
    """Exact ratio-estimator cluster bootstrap for mean(vals)."""
    vals = np.asarray(vals, dtype=float)
    if len(vals) == 0:
        return {"mean": None, "lo": None, "hi": None, "n": 0, "n_clusters": 0}
    _, inv = np.unique(np.asarray(cluster_ids), return_inverse=True)
    G = int(inv.max()) + 1
    sums = np.bincount(inv, weights=vals, minlength=G)
    cnts = np.bincount(inv, minlength=G).astype(float)
    mean_val = float(vals.mean())
    if G < 2:
        return {"mean": mean_val, "lo": mean_val, "hi": mean_val, "n": int(len(vals)), "n_clusters": G}
    # Chunked to keep memory low when G is large
    chunk = 500
    boots = np.empty(B, dtype=float)
    for start in range(0, B, chunk):
        m = min(chunk, B - start)
        idx = rng.integers(0, G, size=(m, G))
        boots[start:start + m] = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    # Two-sided bootstrap p-value around 0
    p_lo = float(np.mean(boots <= 0.0))
    p_hi = float(np.mean(boots >= 0.0))
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {
        "mean": mean_val,
        "lo": float(lo),
        "hi": float(hi),
        "p_two": p_two,
        "n": int(len(vals)),
        "n_clusters": G,
    }


def dual_cluster_ci(vals, game_ids, dates, rng, B=B_BOOT):
    return {
        "game": cluster_boot_ci(vals, game_ids, rng, B=B),
        "date": cluster_boot_ci(vals, dates, rng, B=B),
    }


def roi_summary(y, ask, game_ids, dates, rng):
    """Executable Kalshi ROI per $1 staked (cost = ask + fee)."""
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    if len(y) == 0:
        return {"n": 0}
    fee_c = kalshi_fee_exact(ask)
    fee_k = kalshi_fee_cont(ask)
    cost_c = ask + fee_c
    cost_k = ask + fee_k
    # Per-contract PnL = y - cost; ROI = sum(y - cost) / sum(cost)
    # Also report per-dollar-staked return = (y - cost) / cost
    pnl_c = y - cost_c
    pnl_k = y - cost_k
    roi_c_total = float(pnl_c.sum() / cost_c.sum())
    roi_k_total = float(pnl_k.sum() / cost_k.sum())
    # Equal-stake ($1) return per bet
    ret_c = pnl_c / cost_c
    ret_k = pnl_k / cost_k
    return {
        "n": int(len(y)),
        "hit_rate": float(y.mean()),
        "mean_ask": float(ask.mean()),
        "hit_minus_ask": float((y - ask).mean()),
        "hit_minus_ask_ci": dual_cluster_ci(y - ask, game_ids, dates, rng),
        "mean_fee_ceil": float(fee_c.mean()),
        "roi_ceil_per_contract_cost": roi_c_total,
        "roi_cont_per_contract_cost": roi_k_total,
        "roi_ceil_1usd_ci": dual_cluster_ci(ret_c, game_ids, dates, rng),
        "roi_cont_1usd_ci": dual_cluster_ci(ret_k, game_ids, dates, rng),
    }


# =============================================================================
# PART 1: IDEA-375 (Skew-t / Student-t / Gaussian Tail Models)
# =============================================================================

def fs_skewt_logpdf(r, mu, sigma, df, gamma):
    """Fernandez-Steel (1998) Skew-t log-PDF."""
    x = (r - mu) / sigma
    log_c = math.log(2.0 / (gamma + 1.0 / gamma)) - math.log(sigma)
    # Standard Student-t logpdf:
    # gammaln((df+1)/2) - gammaln(df/2) - 0.5*log(df*pi) - ((df+1)/2)*log(1 + u^2/df)
    log_t_const = gammaln(0.5 * (df + 1.0)) - gammaln(0.5 * df) - 0.5 * math.log(df * math.pi)
    u = np.where(x < 0.0, x * gamma, x / gamma)
    return log_c + log_t_const - 0.5 * (df + 1.0) * np.log1p((u * u) / df)


def fs_skewt_cdf(r, mu, sigma, df, gamma):
    """Exact Fernandez-Steel (1998) Skew-t CDF."""
    x = (np.asarray(r, dtype=float) - mu) / sigma
    g2 = gamma * gamma
    denom = 1.0 + g2
    left = (2.0 / denom) * student_t.cdf(x * gamma, df)
    right = (1.0 / denom) + (2.0 * g2 / denom) * (student_t.cdf(x / gamma, df) - 0.5)
    return np.where(x < 0.0, left, right)


def verify_fs_skewt():
    """Sanity-check Fernandez-Steel CDF derivative == PDF and continuity at 0."""
    mu, sigma, df, gamma = -1.2, 12.5, 14.0, 0.92
    eps = 1e-6
    for val in [-20.0, -5.0, mu - 1e-4, mu + 1e-4, 5.0, 20.0]:
        num_pdf = (fs_skewt_cdf(val + eps, mu, sigma, df, gamma) - fs_skewt_cdf(val - eps, mu, sigma, df, gamma)) / (2 * eps)
        ana_pdf = math.exp(float(fs_skewt_logpdf(np.array([val]), mu, sigma, df, gamma)[0]))
        assert abs(num_pdf - ana_pdf) < 1e-6, f"FS skew-t mismatch at {val}: {num_pdf} vs {ana_pdf}"
    c_minus = float(fs_skewt_cdf(mu - 1e-12, mu, sigma, df, gamma))
    c_plus = float(fs_skewt_cdf(mu + 1e-12, mu, sigma, df, gamma))
    assert abs(c_minus - c_plus) < 1e-9, f"FS skew-t discontinuity: {c_minus} vs {c_plus}"


def fit_dist_models(r):
    """Fit G0, G1, T0, T1, ST strictly by MLE on training residual array r."""
    r = np.asarray(r, dtype=float)
    n = len(r)
    s0 = float(np.sqrt(np.mean(r * r)))
    m1 = float(np.mean(r))
    s1 = float(np.sqrt(np.mean((r - m1) ** 2)))

    # T0: mu=0, log_sigma, log_df (df >= 2.05)
    def nll_t0(th):
        sig = math.exp(th[0])
        df = 2.05 + math.exp(th[1])
        return -float(np.sum(fs_skewt_logpdf(r, 0.0, sig, df, 1.0)))

    best_t0 = None
    for init_df in [8.0, 15.0, 30.0]:
        res = minimize(nll_t0, [math.log(s0 * 0.92), math.log(init_df - 2.05)], method="Nelder-Mead",
                       options={"maxiter": 4000, "xatol": 1e-8, "fatol": 1e-8})
        res = minimize(nll_t0, res.x, method="BFGS")
        if best_t0 is None or res.fun < best_t0.fun:
            best_t0 = res
    t0_sig = math.exp(best_t0.x[0])
    t0_df = 2.05 + math.exp(best_t0.x[1])

    # T1: mu, log_sigma, log_df
    def nll_t1(th):
        mu = th[0]
        sig = math.exp(th[1])
        df = 2.05 + math.exp(th[2])
        return -float(np.sum(fs_skewt_logpdf(r, mu, sig, df, 1.0)))

    best_t1 = None
    for init_df in [8.0, 15.0, 30.0]:
        res = minimize(nll_t1, [m1, math.log(s1 * 0.92), math.log(init_df - 2.05)], method="Nelder-Mead",
                       options={"maxiter": 4000, "xatol": 1e-8, "fatol": 1e-8})
        res = minimize(nll_t1, res.x, method="BFGS")
        if best_t1 is None or res.fun < best_t1.fun:
            best_t1 = res
    t1_mu = float(best_t1.x[0])
    t1_sig = math.exp(best_t1.x[1])
    t1_df = 2.05 + math.exp(best_t1.x[2])

    # ST: Fernandez-Steel skew-t (mu, log_sigma, log_df, log_gamma)
    def nll_st(th):
        mu = th[0]
        sig = math.exp(th[1])
        df = 2.05 + math.exp(th[2])
        gam = math.exp(th[3])
        if gam < 0.2 or gam > 5.0:
            return 1e12
        return -float(np.sum(fs_skewt_logpdf(r, mu, sig, df, gam)))

    best_st = None
    for init_g in [0.90, 1.0, 1.10]:
        for init_df in [10.0, 20.0]:
            res = minimize(
                nll_st,
                [m1, math.log(s1 * 0.92), math.log(init_df - 2.05), math.log(init_g)],
                method="Nelder-Mead",
                options={"maxiter": 6000, "xatol": 1e-8, "fatol": 1e-8},
            )
            res = minimize(nll_st, res.x, method="BFGS")
            if best_st is None or res.fun < best_st.fun:
                best_st = res
    st_mu = float(best_st.x[0])
    st_sig = math.exp(best_st.x[1])
    st_df = 2.05 + math.exp(best_st.x[2])
    st_gam = math.exp(best_st.x[3])

    kurt = float(np.mean(((r - m1) / s1) ** 4))
    skew = float(np.mean(((r - m1) / s1) ** 3))
    return {
        "n_train": n,
        "train_mean": m1,
        "train_sd": s1,
        "train_skew": skew,
        "train_kurtosis": kurt,
        "G0": {"mu": 0.0, "sigma": s0},
        "G1": {"mu": m1, "sigma": s1},
        "T0": {"mu": 0.0, "sigma": t0_sig, "df": t0_df},
        "T1": {"mu": t1_mu, "sigma": t1_sig, "df": t1_df},
        "ST": {"mu": st_mu, "sigma": st_sig, "df": st_df, "gamma": st_gam},
    }


def predict_tail_probs(model_name, params, k):
    """
    For residual r = fav_margin - abs_spread (or actual_total - total):
      side_A (fav / over): covers +k cushion iff r > -k  =>  P(r > -k) = 1 - CDF(-k)
      side_B (dog / under): covers +k cushion iff r < +k =>  P(r < +k) = CDF(+k)
    """
    p = params[model_name]
    if model_name in ("G0", "G1"):
        p_a = float(1.0 - ndtr((-k - p["mu"]) / p["sigma"]))
        p_b = float(ndtr((k - p["mu"]) / p["sigma"]))
    elif model_name in ("T0", "T1"):
        p_a = float(1.0 - student_t.cdf((-k - p["mu"]) / p["sigma"], p["df"]))
        p_b = float(student_t.cdf((k - p["mu"]) / p["sigma"], p["df"]))
    elif model_name == "ST":
        p_a = float(1.0 - fs_skewt_cdf(-k, p["mu"], p["sigma"], p["df"], p["gamma"]))
        p_b = float(fs_skewt_cdf(k, p["mu"], p["sigma"], p["df"], p["gamma"]))
    else:
        raise ValueError(model_name)
    return p_a, p_b


def load_nba_idea370():
    rows = []
    with open(IDEA370_CSV) as f:
        for r in csv.DictReader(f):
            if r["home_spread"] == "" or r["total"] == "":
                continue
            hspr = float(r["home_spread"])
            tot = float(r["total"])
            hscore = float(r["home_score"])
            ascore = float(r["away_score"])
            fav_margin = (hscore - ascore) if hspr <= 0 else (ascore - hscore)
            abs_spr = abs(hspr)
            rows.append({
                "season": r["season"],
                "event_id": str(r["event_id"]),
                "game_date": r["game_date"],
                "abs_spread": abs_spr,
                "total": tot,
                "fav_margin": fav_margin,
                "spread_resid": fav_margin - abs_spr,
                "actual_total": hscore + ascore,
                "total_resid": (hscore + ascore) - tot,
            })

    con = sqlite3.connect(f"file:{GAME_LINES_DB}?mode=ro", uri=True)
    q = """
    SELECT e.source_event_id, e.game_date, r.home_score, r.away_score,
      (SELECT line FROM game_lines gl WHERE gl.event_key=e.event_key AND gl.market='spread' ORDER BY gl.is_close DESC, gl.fetched_at DESC LIMIT 1) as spr,
      (SELECT line FROM game_lines gl WHERE gl.event_key=e.event_key AND gl.market='total' ORDER BY gl.is_close DESC, gl.fetched_at DESC LIMIT 1) as tot
    FROM game_events e
    JOIN game_results r ON e.event_key=r.event_key
    WHERE e.sport='NBA' AND e.season=2026 AND r.home_score IS NOT NULL AND r.away_score IS NOT NULL
    """
    for eid, gdate, hscore, ascore, spr, tot in con.execute(q).fetchall():
        if spr is None or tot is None:
            continue
        hspr = float(spr)
        tot_f = float(tot)
        h_f, a_f = float(hscore), float(ascore)
        fav_margin = (h_f - a_f) if hspr <= 0 else (a_f - h_f)
        abs_spr = abs(hspr)
        rows.append({
            "season": "2026-27",
            "event_id": str(eid),
            "game_date": str(gdate)[:10],
            "abs_spread": abs_spr,
            "total": tot_f,
            "fav_margin": fav_margin,
            "spread_resid": fav_margin - abs_spr,
            "actual_total": h_f + a_f,
            "total_resid": (h_f + a_f) - tot_f,
        })
    con.close()
    return pd.DataFrame(rows)


def run_idea375_domain(df, resid_col, rungs_all, rungs_p80_fixed, side_a_name, side_b_name, exclude_pickem, rng):
    folds = [
        ("F1_23-24_to_24-25", ["2023-24"], "2024-25"),
        ("F2_23-25_to_25-26", ["2023-24", "2024-25"], "2025-26"),
        ("F3_23-26_to_26-27_YTD", ["2023-24", "2024-25", "2025-26"], "2026-27"),
    ]
    out = {}
    for fname, tr_seasons, te_season in folds:
        tr = df[df["season"].isin(tr_seasons)].copy()
        te = df[df["season"] == te_season].copy()
        # Strict zero event_id overlap assertion
        overlap = set(tr["event_id"]).intersection(set(te["event_id"]))
        assert len(overlap) == 0, f"Overlap in {fname}: {len(overlap)}"

        if exclude_pickem:
            tr_eval = tr[tr["abs_spread"] > 0].copy()
            te_eval = te[te["abs_spread"] > 0].copy()
        else:
            tr_eval = tr
            te_eval = te

        params = fit_dist_models(tr_eval[resid_col].values)

        # Build paired long evaluation table on test set
        r_te = te_eval[resid_col].values
        g_te = te_eval["event_id"].values
        d_te = te_eval["game_date"].values

        # Identify p>=0.80 rungs under G0 (also report fixed k=11.5..14.5)
        g0_p80_rungs = [k for k in rungs_all if predict_tail_probs("G0", params, k)[0] >= 0.80]

        def eval_rung_set(rungs_use):
            recs = []
            for k in rungs_use:
                # Side A (fav / over): r > -k
                y_a = (r_te > -k).astype(float)
                # Side B (dog / under): r < +k
                y_b = (r_te < k).astype(float)
                # Exclude exact pushes (never happens for .5 rungs on integers, guard anyway)
                keep_a = (r_te != -k)
                keep_b = (r_te != k)
                probs = {m: predict_tail_probs(m, params, k) for m in ["G0", "G1", "T0", "T1", "ST"]}
                for side_idx, (sname, y_arr, keep) in enumerate([(side_a_name, y_a, keep_a), (side_b_name, y_b, keep_b)]):
                    idx_k = np.where(keep)[0]
                    for i in idx_k:
                        row = {"k": k, "side": sname, "y": y_arr[i], "gid": g_te[i], "date": d_te[i]}
                        for m in ["G0", "G1", "T0", "T1", "ST"]:
                            row[m] = probs[m][side_idx]
                        recs.append(row)
            ev = pd.DataFrame(recs)
            res_block = {"rungs": rungs_use, "n_rows": int(len(ev)), "n_games": int(ev["gid"].nunique()), "n_dates": int(ev["date"].nunique())}

            # Calibration gap (side_B minus side_A error)
            cal_summary = {}
            for m in ["G0", "G1", "T0", "T1", "ST"]:
                sub_a = ev[ev["side"] == side_a_name]
                sub_b = ev[ev["side"] == side_b_name]
                err_a = float(sub_a["y"].mean() - sub_a[m].mean())
                err_b = float(sub_b["y"].mean() - sub_b[m].mean())
                asymm_gap = float(abs(err_b - err_a))
                cal_summary[m] = {
                    f"{side_a_name}_hit": float(sub_a["y"].mean()),
                    f"{side_a_name}_mean_p": float(sub_a[m].mean()),
                    f"{side_a_name}_err": err_a,
                    f"{side_b_name}_hit": float(sub_b["y"].mean()),
                    f"{side_b_name}_mean_p": float(sub_b[m].mean()),
                    f"{side_b_name}_err": err_b,
                    "abs_side_cal_gap": asymm_gap,
                    "brier": float(brier_vec(ev[m], ev["y"]).mean()),
                    "logloss": float(logloss_vec(ev[m], ev["y"]).mean()),
                }
            g0_gap = cal_summary["G0"]["abs_side_cal_gap"]
            for m in ["G1", "T0", "T1", "ST"]:
                cal_summary[m]["gap_reduction_pct"] = float((g0_gap - cal_summary[m]["abs_side_cal_gap"]) / g0_gap * 100.0) if g0_gap > 1e-12 else 0.0
            res_block["calibration"] = cal_summary

            # Paired OOS delta_Brier and delta_LL vs G0 (negative = better)
            comp = {}
            b0 = brier_vec(ev["G0"], ev["y"])
            l0 = logloss_vec(ev["G0"], ev["y"])
            for m in ["G1", "T0", "T1", "ST"]:
                bm = brier_vec(ev[m], ev["y"])
                lm = logloss_vec(ev[m], ev["y"])
                comp[m] = {
                    "pooled_dBrier": dual_cluster_ci(bm - b0, ev["gid"], ev["date"], rng),
                    "pooled_dLL": dual_cluster_ci(lm - l0, ev["gid"], ev["date"], rng),
                }
                for sname in [side_a_name, side_b_name]:
                    mask = (ev["side"] == sname).values
                    comp[m][f"{sname}_dBrier"] = dual_cluster_ci((bm - b0)[mask], ev["gid"].values[mask], ev["date"].values[mask], rng)
                    comp[m][f"{sname}_dLL"] = dual_cluster_ci((lm - l0)[mask], ev["gid"].values[mask], ev["date"].values[mask], rng)
            res_block["vs_G0"] = comp
            return res_block

        # Continuous density OOS log-likelihood per game
        ll_g0 = -0.5 * math.log(2 * math.pi) - math.log(params["G0"]["sigma"]) - 0.5 * ((r_te / params["G0"]["sigma"]) ** 2)
        ll_g1 = -0.5 * math.log(2 * math.pi) - math.log(params["G1"]["sigma"]) - 0.5 * (((r_te - params["G1"]["mu"]) / params["G1"]["sigma"]) ** 2)
        ll_t0 = fs_skewt_logpdf(r_te, 0.0, params["T0"]["sigma"], params["T0"]["df"], 1.0)
        ll_t1 = fs_skewt_logpdf(r_te, params["T1"]["mu"], params["T1"]["sigma"], params["T1"]["df"], 1.0)
        ll_st = fs_skewt_logpdf(r_te, params["ST"]["mu"], params["ST"]["sigma"], params["ST"]["df"], params["ST"]["gamma"])
        density_ll = {}
        for m, ll_m in [("G1", ll_g1), ("T0", ll_t0), ("T1", ll_t1), ("ST", ll_st)]:
            # Positive gain = higher log-likelihood than G0
            density_ll[m] = dual_cluster_ci(ll_m - ll_g0, g_te, d_te, rng)

        out[fname] = {
            "n_train": int(len(tr_eval)),
            "n_test": int(len(te_eval)),
            "params": params,
            "g0_p80_rungs": g0_p80_rungs,
            "density_ll_gain_vs_G0": density_ll,
            "p80_rungs": eval_rung_set(rungs_p80_fixed),
            "all_rungs": eval_rung_set(rungs_all),
        }
    return out


def run_v375a_nhl_pucklines(rng):
    """V-375a: NHL alt-pucklines (+1.5 fav & dog) on 435 2026-27 games with real Kalshi asks."""
    df = pd.read_csv(NHL_SPREAD_CSV).sort_values(["date", "gid"]).reset_index(drop=True)
    # Remove any Nov 28-29 if present
    df_clean = df[~df["date"].isin(["2026-11-28", "2026-11-29"])].reset_index(drop=True)
    # Strict chronological split: first 150 games train -> remaining OOS
    split_idx = 150
    tr = df_clean.iloc[:split_idx].copy()
    te = df_clean.iloc[split_idx:].copy()
    assert len(set(tr["gid"]).intersection(set(te["gid"]))) == 0

    # Linear expectation of fav_margin from pregame ML mid (strictly on train)
    x_tr = tr["p_fav_ml_mid"].values - 0.5
    y_tr = tr["fav_margin"].values
    slope = float(np.sum(x_tr * y_tr) / np.sum(x_tr * x_tr))
    r_tr = y_tr - slope * x_tr
    params = fit_dist_models(r_tr)

    # Evaluate on OOS fav +1.5 (fav_margin > -1.5 => r > -1.5 - slope*(p_ml-0.5))
    # and dog +1.5 (fav_margin < +1.5 => r < +1.5 - slope*(p_ml-0.5))
    x_te = te["p_fav_ml_mid"].values - 0.5
    mu_game = slope * x_te
    y_fav = (te["fav_margin"].values > -1.5).astype(float)
    y_dog = (te["fav_margin"].values < 1.5).astype(float)
    ask_fav = te["fav_plus15_no_ask"].values
    ask_dog = te["dog_plus15_via_no_fav_m15_ask"].values

    def model_p_nhl(m):
        p = params[m]
        k_fav = -1.5 - mu_game
        k_dog = 1.5 - mu_game
        if m in ("G0", "G1"):
            pf = 1.0 - ndtr((k_fav - p["mu"]) / p["sigma"])
            pd_ = ndtr((k_dog - p["mu"]) / p["sigma"])
        elif m in ("T0", "T1"):
            pf = 1.0 - student_t.cdf((k_fav - p["mu"]) / p["sigma"], p["df"])
            pd_ = student_t.cdf((k_dog - p["mu"]) / p["sigma"], p["df"])
        else:
            pf = 1.0 - fs_skewt_cdf(k_fav, p["mu"], p["sigma"], p["df"], p["gamma"])
            pd_ = fs_skewt_cdf(k_dog, p["mu"], p["sigma"], p["df"], p["gamma"])
        return pf, pd_

    y_all = np.concatenate([y_fav, y_dog])
    ask_all = np.concatenate([ask_fav, ask_dog])
    gid_all = np.concatenate([te["gid"].values, te["gid"].values])
    date_all = np.concatenate([te["date"].values, te["date"].values])

    b_ask = brier_vec(ask_all, y_all)
    l_ask = logloss_vec(ask_all, y_all)
    p_g0_f, p_g0_d = model_p_nhl("G0")
    p_g0 = np.concatenate([p_g0_f, p_g0_d])
    b_g0 = brier_vec(p_g0, y_all)
    l_g0 = logloss_vec(p_g0, y_all)

    models_out = {}
    for m in ["G0", "G1", "T0", "T1", "ST"]:
        pf, pd_ = model_p_nhl(m)
        pm = np.concatenate([pf, pd_])
        bm = brier_vec(pm, y_all)
        lm = logloss_vec(pm, y_all)
        edge_mask = pm > (ask_all + kalshi_fee_exact(ask_all))
        models_out[m] = {
            "brier": float(bm.mean()),
            "logloss": float(lm.mean()),
            "dBrier_vs_G0": dual_cluster_ci(bm - b_g0, gid_all, date_all, rng) if m != "G0" else None,
            "dLL_vs_G0": dual_cluster_ci(lm - l_g0, gid_all, date_all, rng) if m != "G0" else None,
            "dBrier_vs_ask": dual_cluster_ci(bm - b_ask, gid_all, date_all, rng),
            "fav_cal_err": float(y_fav.mean() - pf.mean()),
            "dog_cal_err": float(y_dog.mean() - pd_.mean()),
            "pos_ev_ceil_roi": roi_summary(y_all[edge_mask], ask_all[edge_mask], gid_all[edge_mask], date_all[edge_mask], rng),
        }

    return {
        "note": "Single-season 2026-27 rolling OOS (multi-season NHL game lines not on disk); Nov 28-29 excluded.",
        "n_train_games": int(len(tr)),
        "n_test_games": int(len(te)),
        "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
        "test_dates": [str(te["date"].min()), str(te["date"].max())],
        "ml_slope": slope,
        "params": params,
        "ask_brier": float(b_ask.mean()),
        "ask_logloss": float(l_ask.mean()),
        "models": models_out,
    }


def audit_kalshi_nba_spreads():
    """Check if real Kalshi NBA alt-spread asks exist in real_kalshi_combos.jsonl."""
    legs = {}
    with open(REAL_COMBOS) as f:
        for line in f:
            line = line.strip()
            if not line or "KXNBASPREAD" not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("row_type") == "leg_grades":
                for lg in r.get("legs", []):
                    tk = lg.get("ticker", "")
                    if "KXNBASPREAD" in tk and lg.get("hit") is not None:
                        legs[(tk, lg.get("side", ""))] = {
                            "hit": int(bool(lg["hit"])),
                            "ask": lg.get("side_ask"),
                            "p": lg.get("p_cal") or lg.get("model_p"),
                        }
    n = len(legs)
    if n == 0:
        return {"n_unique_settled_nba_spread_legs": 0, "note": "No graded KXNBASPREAD legs in real_kalshi_combos.jsonl; forward_tracker has only NBA player props."}
    df = pd.DataFrame(list(legs.values()))
    valid = df.dropna(subset=["ask"])
    return {
        "n_unique_settled_nba_spread_legs": n,
        "n_with_ask": int(len(valid)),
        "hit_rate": float(valid["hit"].mean()) if len(valid) else None,
        "mean_ask": float(valid["ask"].mean()) if len(valid) else None,
    }


# =============================================================================
# PART 2: IDEA-376 (Signed Asymmetric Model-vs-Ask Shrinkage + V-376a)
# =============================================================================

def fit_shrinkage_models(p_raw, mkt, y):
    """
    Fit on train set via exact logistic log-loss MLE:
      - SymShrink:    logit(p) = a + logit(mkt) + beta * d
      - SignedShrink: logit(p) = a + logit(mkt) + beta_pos * max(0, d) + beta_neg * min(0, d)
      - SignedFull:   logit(p) = a + c * logit(mkt) + beta_pos * max(0, d) + beta_neg * min(0, d)
    where d = logit(p_raw) - logit(mkt).
    """
    lm = logit(clip_p(mkt))
    lr = logit(clip_p(p_raw))
    d = lr - lm
    d_pos = np.maximum(0.0, d)
    d_neg = np.minimum(0.0, d)
    y = np.asarray(y, dtype=float)
    n = float(len(y))

    # Newton-Raphson with backtracking for exact logistic regression with offset
    def fit_logistic_offset(X, offset):
        k = X.shape[1]
        th = np.zeros(k, dtype=float)
        reg = 1e-6 * np.eye(k)
        for _ in range(50):
            eta = offset + X @ th
            p = expit(eta)
            # NLL gradient & Hessian
            g = (X.T @ (p - y)) / n + (1e-6 / n) * th
            if float(np.linalg.norm(g)) < 1e-10:
                break
            w = np.clip(p * (1.0 - p), 1e-9, None)
            H = ((X.T * w) @ X) / n + reg / n
            step = np.linalg.solve(H, g)
            # Line search
            f0 = float(np.mean(np.logaddexp(0.0, eta) - y * eta))
            alpha = 1.0
            while alpha > 1e-8:
                th_new = th - alpha * step
                eta_new = offset + X @ th_new
                f1 = float(np.mean(np.logaddexp(0.0, eta_new) - y * eta_new))
                if f1 <= f0 + 1e-10:
                    th = th_new
                    break
                alpha *= 0.5
        # Standard errors from inverse Hessian
        eta = offset + X @ th
        p = expit(eta)
        w = np.clip(p * (1.0 - p), 1e-9, None)
        H_raw = (X.T * w) @ X + reg
        se = np.sqrt(np.diag(np.linalg.inv(H_raw)))
        return th, se

    X_sym = np.column_stack([np.ones_like(d), d])
    th_sym, se_sym = fit_logistic_offset(X_sym, lm)

    X_sgn = np.column_stack([np.ones_like(d), d_pos, d_neg])
    th_sgn, se_sgn = fit_logistic_offset(X_sgn, lm)

    X_full = np.column_stack([np.ones_like(d), lm, d_pos, d_neg])
    th_full, se_full = fit_logistic_offset(X_full, np.zeros_like(lm))

    return {
        "n_train": int(len(y)),
        "sym": {"a": float(th_sym[0]), "beta": float(th_sym[1]), "se": se_sym.tolist()},
        "signed": {
            "a": float(th_sgn[0]),
            "beta_pos": float(th_sgn[1]),
            "beta_neg": float(th_sgn[2]),
            "se": se_sgn.tolist(),
            "beta_pos_lt_beta_neg": bool(th_sgn[1] < th_sgn[2]),
        },
        "signed_full": {
            "a": float(th_full[0]),
            "c_mkt": float(th_full[1]),
            "beta_pos": float(th_full[2]),
            "beta_neg": float(th_full[3]),
            "se": se_full.tolist(),
        },
    }


def apply_shrinkage(p_raw, mkt, fit):
    lm = logit(clip_p(mkt))
    lr = logit(clip_p(p_raw))
    d = lr - lm
    d_pos = np.maximum(0.0, d)
    d_neg = np.minimum(0.0, d)

    s = fit["sym"]
    p_sym = expit(lm + s["a"] + s["beta"] * d)

    g = fit["signed"]
    p_sgn = expit(lm + g["a"] + g["beta_pos"] * d_pos + g["beta_neg"] * d_neg)

    f = fit["signed_full"]
    p_full = expit(f["a"] + f["c_mkt"] * lm + f["beta_pos"] * d_pos + f["beta_neg"] * d_neg)
    return p_sym, p_sgn, p_full


def load_multiseason_legs():
    """Load 943k multi-season legs across NBA, NCAAB, NFL, NHL with book no-vig fair anchor."""
    # NBA from fs_parlay_legs (exact p_prior reconstruction verified corr=0.999916)
    nba = pd.read_parquet(
        os.path.join(REPO_DIR, "research", "freebuff_runs", "fs_parlay_legs.parquet"),
        columns=["sport", "season", "date", "gid", "market", "side", "line", "fair", "ask", "hit", "f_mean", "f_sd"],
    )
    nba = nba[nba["sport"] == "NBA"].dropna(subset=["f_mean", "f_sd", "line", "fair", "hit"]).copy()
    z = (nba["f_mean"].values - nba["line"].values) / np.maximum(nba["f_sd"].values, 0.5)
    p_yes = ndtr(z)
    nba["p_raw"] = np.where(nba["side"].values == "YES", p_yes, 1.0 - p_yes)
    nba["is_prop"] = 1
    nba = nba[["sport", "season", "date", "gid", "market", "side", "is_prop", "p_raw", "fair", "ask", "hit"]]

    dfs = [nba]
    for sp, fn, is_prop in [
        ("NCAAB", "fs_parlay_scored_ncaab.parquet", 0),
        ("NFL", "fs_parlay_scored_nfl.parquet", 1),
        ("NHL", "fs_parlay_scored_nhl.parquet", 1),
    ]:
        d = pd.read_parquet(
            os.path.join(REPO_DIR, "research", "freebuff_runs", fn),
            columns=["sport", "season", "date", "gid", "market", "side", "p_prior", "fair", "ask", "hit"],
        ).dropna(subset=["p_prior", "fair", "hit"]).copy()
        d = d.rename(columns={"p_prior": "p_raw"})
        d["is_prop"] = is_prop
        dfs.append(d[["sport", "season", "date", "gid", "market", "side", "is_prop", "p_raw", "fair", "ask", "hit"]])

    full = pd.concat(dfs, ignore_index=True)
    full["date"] = full["date"].astype(str).str[:10]
    full["gid"] = full["sport"].astype(str) + "_" + full["gid"].astype(str)
    full["hit"] = full["hit"].astype(float)
    return full


def eval_shrinkage_fold(tr, te, rng):
    assert len(set(tr["gid"]).intersection(set(te["gid"]))) == 0, "gid overlap!"
    fit = fit_shrinkage_models(tr["p_raw"].values, tr["fair"].values, tr["hit"].values)
    p_sym, p_sgn, p_full = apply_shrinkage(te["p_raw"].values, te["fair"].values, fit)

    y = te["hit"].values
    p_raw = te["p_raw"].values
    mkt = te["fair"].values
    g = te["gid"].values
    d = te["date"].values

    b_raw, l_raw = brier_vec(p_raw, y), logloss_vec(p_raw, y)
    b_mkt, l_mkt = brier_vec(mkt, y), logloss_vec(mkt, y)
    b_sym, l_sym = brier_vec(p_sym, y), logloss_vec(p_sym, y)
    b_sgn, l_sgn = brier_vec(p_sgn, y), logloss_vec(p_sgn, y)
    b_ful, l_ful = brier_vec(p_full, y), logloss_vec(p_full, y)

    # Arm A (p >= fair) vs Arm B (p < fair) hit-minus-fair and model-minus-hit
    def arm_stats(p_vec, anchor):
        a_mask = p_vec >= anchor
        b_mask = ~a_mask
        return {
            "armA_n": int(a_mask.sum()),
            "armA_hit": float(y[a_mask].mean()) if a_mask.sum() else None,
            "armA_mean_p": float(p_vec[a_mask].mean()) if a_mask.sum() else None,
            "armA_mean_anchor": float(anchor[a_mask].mean()) if a_mask.sum() else None,
            "armA_hit_minus_anchor": float((y[a_mask] - anchor[a_mask]).mean()) if a_mask.sum() else None,
            "armA_overconf_p_minus_hit": float((p_vec[a_mask] - y[a_mask]).mean()) if a_mask.sum() else None,
            "armB_n": int(b_mask.sum()),
            "armB_hit": float(y[b_mask].mean()) if b_mask.sum() else None,
            "armB_hit_minus_anchor": float((y[b_mask] - anchor[b_mask]).mean()) if b_mask.sum() else None,
        }

    return {
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "n_games_test": int(te["gid"].nunique()),
        "n_dates_test": int(te["date"].nunique()),
        "fit": fit,
        "brier": {
            "raw": float(b_raw.mean()),
            "mkt": float(b_mkt.mean()),
            "sym": float(b_sym.mean()),
            "signed": float(b_sgn.mean()),
            "signed_full": float(b_ful.mean()),
        },
        "logloss": {
            "raw": float(l_raw.mean()),
            "mkt": float(l_mkt.mean()),
            "sym": float(l_sym.mean()),
            "signed": float(l_sgn.mean()),
            "signed_full": float(l_ful.mean()),
        },
        "signed_vs_raw_dBrier": dual_cluster_ci(b_sgn - b_raw, g, d, rng),
        "signed_vs_raw_dLL": dual_cluster_ci(l_sgn - l_raw, g, d, rng),
        "signed_vs_sym_dBrier": dual_cluster_ci(b_sgn - b_sym, g, d, rng),
        "signed_vs_sym_dLL": dual_cluster_ci(l_sgn - l_sym, g, d, rng),
        "signed_vs_mkt_dBrier": dual_cluster_ci(b_sgn - b_mkt, g, d, rng),
        "signed_vs_mkt_dLL": dual_cluster_ci(l_sgn - l_mkt, g, d, rng),
        "arms_raw": arm_stats(p_raw, mkt),
        "arms_sym": arm_stats(p_sym, mkt),
        "arms_signed": arm_stats(p_sgn, mkt),
    }


def load_forward_tracker():
    """Load Dec 3-22 real Kalshi asks from forward_tracker/log.jsonl + results.jsonl, skipping corrupt lines."""
    res_map = {}
    bad_res = 0
    with open(FT_RES) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                if r.get("ticker") and r.get("result") in ("yes", "no"):
                    res_map[r["ticker"]] = r["result"]
            except Exception:
                bad_res += 1

    rows = []
    bad_log = 0
    with open(FT_LOG) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                bad_log += 1
                continue
            tk = r.get("ticker")
            if tk not in res_map:
                continue
            ask = r.get("ask")
            mp = r.get("model_p")
            side = str(r.get("side") or "").lower()
            if ask is None or mp is None or side not in ("yes", "no"):
                continue
            ask_f = float(ask)
            mp_f = float(mp)
            if not (0.01 <= ask_f <= 0.99 and 0.001 <= mp_f <= 0.999):
                continue
            cp = r.get("cal_p")
            cp_f = float(cp) if cp is not None else mp_f
            tip = str(r.get("tip") or r.get("logged_at") or "")
            date_pt = tip[:10]
            if date_pt in ("2026-11-28", "2026-11-29"):
                continue
            res_str = res_map[tk]
            hit = 1.0 if res_str == side else 0.0
            sport = str(r.get("sport") or "").upper()
            market = str(r.get("market") or "").lower()
            is_prop = 1 if ("player" in market) else 0
            gid = str(r.get("game_id") or r.get("event") or tk)
            rows.append({
                "ticker": tk,
                "side": side.upper(),
                "sport": sport,
                "market": market,
                "is_prop": is_prop,
                "gid": f"{sport}_{gid}",
                "date": date_pt,
                "logged_at": str(r.get("logged_at") or ""),
                "p_raw": mp_f,
                "p_cal_live": cp_f,
                "ask": ask_f,
                "hit": hit,
            })
    df = pd.DataFrame(rows)
    # Deduplicate to unique (ticker, side): latest pre-tip quote
    df_u = df.sort_values("logged_at").drop_duplicates(["ticker", "side"], keep="last").reset_index(drop=True)
    return df_u, {"bad_log_lines": bad_log, "bad_res_lines": bad_res, "raw_matched_rows": int(len(df))}


def eval_forward_tracker_idea376(ft, f2_pooled_fit, rng):
    """Evaluate zero-refit transfer from F2 AND strictly rolling-date OOS on Dec 3-22 real Kalshi asks."""
    dates = sorted(ft["date"].unique())
    # 1. Zero-refit transfer from multi-season F2 fit onto all Dec 3-22 legs
    p_sym_zr, p_sgn_zr, _ = apply_shrinkage(ft["p_raw"].values, ft["ask"].values, f2_pooled_fit)
    y_all = ft["hit"].values
    ask_all = ft["ask"].values
    pr_all = ft["p_raw"].values
    g_all = ft["gid"].values
    d_all = ft["date"].values

    zero_refit = {
        "n": int(len(ft)),
        "dates": [dates[0], dates[-1]],
        "n_dates": len(dates),
        "brier": {
            "raw": float(brier_vec(pr_all, y_all).mean()),
            "cal_live": float(brier_vec(ft["p_cal_live"].values, y_all).mean()),
            "ask": float(brier_vec(ask_all, y_all).mean()),
            "sym_zr": float(brier_vec(p_sym_zr, y_all).mean()),
            "signed_zr": float(brier_vec(p_sgn_zr, y_all).mean()),
        },
        "signed_zr_vs_raw_dBrier": dual_cluster_ci(brier_vec(p_sgn_zr, y_all) - brier_vec(pr_all, y_all), g_all, d_all, rng),
        "signed_zr_vs_sym_dBrier": dual_cluster_ci(brier_vec(p_sgn_zr, y_all) - brier_vec(p_sym_zr, y_all), g_all, d_all, rng),
        "signed_zr_vs_ask_dBrier": dual_cluster_ci(brier_vec(p_sgn_zr, y_all) - brier_vec(ask_all, y_all), g_all, d_all, rng),
        "signed_zr_vs_ask_dLL": dual_cluster_ci(logloss_vec(p_sgn_zr, y_all) - logloss_vec(ask_all, y_all), g_all, d_all, rng),
    }

    # 2. Strictly rolling-date expanding-window OOS (burn-in first 5 dates -> OOS remaining 14 dates)
    burn_n = 5
    oos_dates = dates[burn_n:]
    oos_rows = []
    fit_trace = []
    for dt in oos_dates:
        tr = ft[ft["date"] < dt]
        te = ft[ft["date"] == dt].copy()
        fit_t = fit_shrinkage_models(tr["p_raw"].values, tr["ask"].values, tr["hit"].values)
        psym, psgn, pful = apply_shrinkage(te["p_raw"].values, te["ask"].values, fit_t)
        te["p_sym_oos"] = psym
        te["p_sgn_oos"] = psgn
        te["p_ful_oos"] = pful

        # V-376a: sport x side (also prop-vs-game since NCAAB=game, NBA/NHL=prop)
        p_v376a = np.empty(len(te), dtype=float)
        for (sp, sd), idx in te.groupby(["sport", "side"]).groups.items():
            tr_sub = tr[(tr["sport"] == sp) & (tr["side"] == sd)]
            if len(tr_sub) >= 100:
                f_sub = fit_shrinkage_models(tr_sub["p_raw"].values, tr_sub["ask"].values, tr_sub["hit"].values)
                _, ps_sub, _ = apply_shrinkage(te.loc[idx, "p_raw"].values, te.loc[idx, "ask"].values, f_sub)
                p_v376a[te.index.get_indexer(idx)] = ps_sub
            else:
                p_v376a[te.index.get_indexer(idx)] = te.loc[idx, "p_sgn_oos"].values
        te["p_v376a_oos"] = p_v376a
        oos_rows.append(te)
        fit_trace.append({
            "date": dt,
            "n_train": int(len(tr)),
            "a": fit_t["signed"]["a"],
            "beta_pos": fit_t["signed"]["beta_pos"],
            "beta_neg": fit_t["signed"]["beta_neg"],
        })

    oos = pd.concat(oos_rows, ignore_index=True)
    y = oos["hit"].values
    ask = oos["ask"].values
    pr = oos["p_raw"].values
    pc = oos["p_cal_live"].values
    psym = oos["p_sym_oos"].values
    psgn = oos["p_sgn_oos"].values
    pv = oos["p_v376a_oos"].values
    g = oos["gid"].values
    d = oos["date"].values

    def arm_block(p_vec, label):
        a_mask = p_vec >= ask
        b_mask = ~a_mask
        pos_ev = p_vec > (ask + kalshi_fee_exact(ask))
        pos_ev_80 = pos_ev & (ask >= 0.80)
        return {
            "label": label,
            "armA_n": int(a_mask.sum()),
            "armA_hit": float(y[a_mask].mean()) if a_mask.sum() else None,
            "armA_mean_p": float(p_vec[a_mask].mean()) if a_mask.sum() else None,
            "armA_mean_ask": float(ask[a_mask].mean()) if a_mask.sum() else None,
            "armA_hit_minus_ask": float((y[a_mask] - ask[a_mask]).mean()) if a_mask.sum() else None,
            "armA_hit_minus_ask_ci": dual_cluster_ci((y - ask)[a_mask], g[a_mask], d[a_mask], rng) if a_mask.sum() else None,
            "armA_overconf_p_minus_hit": float((p_vec[a_mask] - y[a_mask]).mean()) if a_mask.sum() else None,
            "armB_n": int(b_mask.sum()),
            "armB_hit": float(y[b_mask].mean()) if b_mask.sum() else None,
            "armB_mean_ask": float(ask[b_mask].mean()) if b_mask.sum() else None,
            "armB_hit_minus_ask": float((y[b_mask] - ask[b_mask]).mean()) if b_mask.sum() else None,
            "armB_hit_minus_ask_ci": dual_cluster_ci((y - ask)[b_mask], g[b_mask], d[b_mask], rng) if b_mask.sum() else None,
            "pos_ev_ceil_roi": roi_summary(y[pos_ev], ask[pos_ev], g[pos_ev], d[pos_ev], rng),
            "pos_ev_ask80_ceil_roi": roi_summary(y[pos_ev_80], ask[pos_ev_80], g[pos_ev_80], d[pos_ev_80], rng),
        }

    # Full-sample descriptive fit on Dec 3-22 (for parameter inspection only, NOT OOS eval)
    full_ft_fit = fit_shrinkage_models(ft["p_raw"].values, ft["ask"].values, ft["hit"].values)
    per_sport_side_fits = {}
    for (sp, sd), grp in ft.groupby(["sport", "side"]):
        per_sport_side_fits[f"{sp}_{sd}"] = fit_shrinkage_models(grp["p_raw"].values, grp["ask"].values, grp["hit"].values)["signed"]

    # Per-sport OOS breakdown for V-376a
    v376a_by_sport = {}
    for sp, grp in oos.groupby("sport"):
        ys = grp["hit"].values
        as_ = grp["ask"].values
        gs = grp["gid"].values
        ds = grp["date"].values
        v376a_by_sport[sp] = {
            "n": int(len(grp)),
            "is_prop": int(grp["is_prop"].iloc[0]),
            "brier_raw": float(brier_vec(grp["p_raw"].values, ys).mean()),
            "brier_ask": float(brier_vec(as_, ys).mean()),
            "brier_signed": float(brier_vec(grp["p_sgn_oos"].values, ys).mean()),
            "brier_v376a": float(brier_vec(grp["p_v376a_oos"].values, ys).mean()),
            "v376a_vs_signed_dBrier": dual_cluster_ci(
                brier_vec(grp["p_v376a_oos"].values, ys) - brier_vec(grp["p_sgn_oos"].values, ys), gs, ds, rng
            ),
            "v376a_vs_ask_dBrier": dual_cluster_ci(
                brier_vec(grp["p_v376a_oos"].values, ys) - brier_vec(as_, ys), gs, ds, rng
            ),
            "signed_vs_ask_dBrier": dual_cluster_ci(
                brier_vec(grp["p_sgn_oos"].values, ys) - brier_vec(as_, ys), gs, ds, rng
            ),
            "armA_raw_overconf": float((grp["p_raw"].values - ys)[grp["p_raw"].values >= as_].mean()) if (grp["p_raw"].values >= as_).sum() else None,
            "armA_v376a_overconf": float((grp["p_v376a_oos"].values - ys)[grp["p_v376a_oos"].values >= as_].mean()) if (grp["p_v376a_oos"].values >= as_).sum() else None,
        }

    arms_raw = arm_block(pr, "raw")
    arms_cal = arm_block(pc, "cal_live")
    arms_sym = arm_block(psym, "sym_oos")
    arms_sgn = arm_block(psgn, "signed_oos")
    arms_v376a = arm_block(pv, "v376a_oos")

    # Overconfidence cut % (p - hit on Arm A, and |hit - ask| on Arm A)
    def pct_cut(old_val, new_val):
        if old_val is None or new_val is None or abs(old_val) < 1e-12:
            return None
        return float((abs(old_val) - abs(new_val)) / abs(old_val) * 100.0)

    return {
        "zero_refit_from_F2": zero_refit,
        "rolling_oos": {
            "burn_in_dates": dates[:burn_n],
            "oos_dates": [oos_dates[0], oos_dates[-1]],
            "n_oos_dates": len(oos_dates),
            "n_oos": int(len(oos)),
            "n_oos_games": int(oos["gid"].nunique()),
            "last_oos_fit": fit_trace[-1],
            "descriptive_full_dec_fit": full_ft_fit["signed"],
            "descriptive_sport_side_fits": per_sport_side_fits,
            "brier": {
                "raw": float(brier_vec(pr, y).mean()),
                "cal_live": float(brier_vec(pc, y).mean()),
                "ask": float(brier_vec(ask, y).mean()),
                "sym_oos": float(brier_vec(psym, y).mean()),
                "signed_oos": float(brier_vec(psgn, y).mean()),
                "v376a_oos": float(brier_vec(pv, y).mean()),
            },
            "logloss": {
                "raw": float(logloss_vec(pr, y).mean()),
                "cal_live": float(logloss_vec(pc, y).mean()),
                "ask": float(logloss_vec(ask, y).mean()),
                "sym_oos": float(logloss_vec(psym, y).mean()),
                "signed_oos": float(logloss_vec(psgn, y).mean()),
                "v376a_oos": float(logloss_vec(pv, y).mean()),
            },
            "signed_vs_raw_dBrier": dual_cluster_ci(brier_vec(psgn, y) - brier_vec(pr, y), g, d, rng),
            "signed_vs_raw_dLL": dual_cluster_ci(logloss_vec(psgn, y) - logloss_vec(pr, y), g, d, rng),
            "signed_vs_sym_dBrier": dual_cluster_ci(brier_vec(psgn, y) - brier_vec(psym, y), g, d, rng),
            "signed_vs_sym_dLL": dual_cluster_ci(logloss_vec(psgn, y) - logloss_vec(psym, y), g, d, rng),
            "signed_vs_ask_dBrier": dual_cluster_ci(brier_vec(psgn, y) - brier_vec(ask, y), g, d, rng),
            "signed_vs_ask_dLL": dual_cluster_ci(logloss_vec(psgn, y) - logloss_vec(ask, y), g, d, rng),
            "v376a_vs_signed_dBrier": dual_cluster_ci(brier_vec(pv, y) - brier_vec(psgn, y), g, d, rng),
            "v376a_vs_signed_dLL": dual_cluster_ci(logloss_vec(pv, y) - logloss_vec(psgn, y), g, d, rng),
            "v376a_vs_ask_dBrier": dual_cluster_ci(brier_vec(pv, y) - brier_vec(ask, y), g, d, rng),
            "v376a_vs_ask_dLL": dual_cluster_ci(logloss_vec(pv, y) - logloss_vec(ask, y), g, d, rng),
            "arms": {
                "raw": arms_raw,
                "cal_live": arms_cal,
                "sym_oos": arms_sym,
                "signed_oos": arms_sgn,
                "v376a_oos": arms_v376a,
            },
            "armA_overconf_cut_pct_signed_vs_raw": pct_cut(arms_raw["armA_overconf_p_minus_hit"], arms_sgn["armA_overconf_p_minus_hit"]),
            "armA_overconf_cut_pct_signed_vs_cal_live": pct_cut(arms_cal["armA_overconf_p_minus_hit"], arms_sgn["armA_overconf_p_minus_hit"]),
            "armA_overconf_cut_pct_v376a_vs_raw": pct_cut(arms_raw["armA_overconf_p_minus_hit"], arms_v376a["armA_overconf_p_minus_hit"]),
            "v376a_by_sport": v376a_by_sport,
        },
    }


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    verify_fs_skewt()

    print("=== 1. Loading NBA IDEA-370 dataset ===")
    nba_df = load_nba_idea370()
    print("NBA games by season:", nba_df["season"].value_counts().to_dict())

    print("=== 2. Running IDEA-375 (NBA Alt-Spreads) ===")
    idea375 = run_idea375_domain(
        nba_df,
        resid_col="spread_resid",
        rungs_all=[8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5],
        rungs_p80_fixed=[11.5, 12.5, 13.5, 14.5],
        side_a_name="fav",
        side_b_name="dog",
        exclude_pickem=True,
        rng=rng,
    )

    print("=== 3. Running V-375a (NBA Alt-Totals & NHL Alt-Pucklines) ===")
    v375a_nba_totals = run_idea375_domain(
        nba_df,
        resid_col="total_resid",
        rungs_all=[10.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5],
        rungs_p80_fixed=[16.5, 18.5, 20.5, 22.5, 24.5],
        side_a_name="over",
        side_b_name="under",
        exclude_pickem=False,
        rng=rng,
    )
    v375a_nhl = run_v375a_nhl_pucklines(rng)
    nba_spread_kalshi_audit = audit_kalshi_nba_spreads()

    print("=== 4. Running IDEA-376 Multi-Season Walk-Forward (943k legs) ===")
    ms = load_multiseason_legs()
    print("Multi-season legs:", ms.shape, ms.groupby(["sport", "season"]).size().to_dict())

    # Pooled multi-season folds
    tr_f1 = ms[ms["season"] == "2023-24"]
    te_f1 = ms[ms["season"] == "2024-25"]
    tr_f2 = ms[ms["season"].isin(["2023-24", "2024-25"])]
    te_f2 = ms[ms["season"] == "2025-26"]

    ms_f1 = eval_shrinkage_fold(tr_f1, te_f1, rng)
    ms_f2 = eval_shrinkage_fold(tr_f2, te_f2, rng)

    # Per-sport multi-season folds
    ms_per_sport = {}
    for sp in ["NBA", "NFL", "NHL", "NCAAB"]:
        sub = ms[ms["sport"] == sp]
        sp_out = {}
        if sp != "NCAAB":
            sp_out["F1_23-24_to_24-25"] = eval_shrinkage_fold(sub[sub["season"] == "2023-24"], sub[sub["season"] == "2024-25"], rng)
            sp_out["F2_23-25_to_25-26"] = eval_shrinkage_fold(sub[sub["season"].isin(["2023-24", "2024-25"])], sub[sub["season"] == "2025-26"], rng)
        else:
            sp_out["F2_24-25_to_25-26"] = eval_shrinkage_fold(sub[sub["season"] == "2024-25"], sub[sub["season"] == "2025-26"], rng)
        ms_per_sport[sp] = sp_out

    # V-376a on multi-season F2 (sport x side)
    p_v376a_f2 = np.empty(len(te_f2), dtype=float)
    v376a_ms_fits = {}
    for (sp, sd), idx in te_f2.groupby(["sport", "side"]).groups.items():
        tr_sub = tr_f2[(tr_f2["sport"] == sp) & (tr_f2["side"] == sd)]
        if len(tr_sub) >= 100:
            f_sub = fit_shrinkage_models(tr_sub["p_raw"].values, tr_sub["fair"].values, tr_sub["hit"].values)
            _, ps_sub, _ = apply_shrinkage(te_f2.loc[idx, "p_raw"].values, te_f2.loc[idx, "fair"].values, f_sub)
            p_v376a_f2[te_f2.index.get_indexer(idx)] = ps_sub
            v376a_ms_fits[f"{sp}_{sd}"] = f_sub["signed"]
        else:
            _, ps_sub, _ = apply_shrinkage(te_f2.loc[idx, "p_raw"].values, te_f2.loc[idx, "fair"].values, ms_f2["fit"])
            p_v376a_f2[te_f2.index.get_indexer(idx)] = ps_sub
    _, p_sgn_f2, _ = apply_shrinkage(te_f2["p_raw"].values, te_f2["fair"].values, ms_f2["fit"])
    y_f2 = te_f2["hit"].values
    mkt_f2 = te_f2["fair"].values
    g_f2 = te_f2["gid"].values
    d_f2 = te_f2["date"].values
    v376a_ms_f2 = {
        "fits": v376a_ms_fits,
        "brier_v376a": float(brier_vec(p_v376a_f2, y_f2).mean()),
        "brier_signed": float(brier_vec(p_sgn_f2, y_f2).mean()),
        "brier_mkt": float(brier_vec(mkt_f2, y_f2).mean()),
        "v376a_vs_signed_dBrier": dual_cluster_ci(brier_vec(p_v376a_f2, y_f2) - brier_vec(p_sgn_f2, y_f2), g_f2, d_f2, rng),
        "v376a_vs_signed_dLL": dual_cluster_ci(logloss_vec(p_v376a_f2, y_f2) - logloss_vec(p_sgn_f2, y_f2), g_f2, d_f2, rng),
        "v376a_vs_mkt_dBrier": dual_cluster_ci(brier_vec(p_v376a_f2, y_f2) - brier_vec(mkt_f2, y_f2), g_f2, d_f2, rng),
        "v376a_vs_mkt_dLL": dual_cluster_ci(logloss_vec(p_v376a_f2, y_f2) - logloss_vec(mkt_f2, y_f2), g_f2, d_f2, rng),
    }

    print("=== 5. Running IDEA-376 & V-376a on Dec 3-22 Real Kalshi Asks ===")
    ft, ft_meta = load_forward_tracker()
    print("FT unique settled legs:", ft.shape, ft["sport"].value_counts().to_dict(), ft_meta)
    ft_eval = eval_forward_tracker_idea376(ft, ms_f2["fit"], rng)

    results = {
        "meta": {
            "seed": SEED,
            "B_boot": B_BOOT,
            "elapsed_sec": round(time.time() - t0, 2),
            "nba_games_by_season": nba_df["season"].value_counts().to_dict(),
            "ft_meta": ft_meta,
        },
        "idea375_nba_alt_spreads": idea375,
        "idea375_kalshi_nba_spread_audit": nba_spread_kalshi_audit,
        "v375a_nba_alt_totals": v375a_nba_totals,
        "v375a_nhl_alt_pucklines": v375a_nhl,
        "idea376_multiseason": {
            "F1_23-24_to_24-25": ms_f1,
            "F2_23-25_to_25-26": ms_f2,
            "per_sport": ms_per_sport,
            "v376a_F2": v376a_ms_f2,
        },
        "idea376_forward_tracker_dec3_22": ft_eval,
    }

    out_json = os.path.join(OUT_DIR, "results.json")
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved {out_json} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
