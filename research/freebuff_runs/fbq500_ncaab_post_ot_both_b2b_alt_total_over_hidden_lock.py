#!/usr/bin/env python3
"""FBQ-500: NCAAB Hidden Locks (IDEA-386).

Post-OT short-rest & both-B2B fatigue -> KXNCAAMBTOTAL alt-OVER (35-70c & 75-85c)
and hard UNDER veto, strictly vs B1_market_close / real Kalshi asks.

Research only. Read-only SQLite (never opened here); zero live wiring; no bets/APIs/secrets.
Writes only inside research/freebuff_runs/. All heavy compute in local NumPy/Pandas/DuckDB.
"""
import os
import sys
import json
import math
import time
import glob
import re
import subprocess
import importlib.util
from difflib import SequenceMatcher

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import t as tdist

T0 = time.time()
SEED = 20261224
B_BOOT = 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MIN_ROI_N = 20
STUDY = "FBQ-500"
VARIANT = "FATIGUE_CORE"
FAMILY = "NCAAB_HIDDEN_TOTAL_FATIGUE"

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
CBB_DIR = os.path.join(ROOT, "data/cbb")
QUOTE_LOG = os.path.join(ROOT, "research/model_continuous/quote_time_log/log")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
LEGS_PATH = os.path.join(HERE, "fs_parlay_legs.parquet")
SHADOW_SIM = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
MAKER_SIM = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
VERIFY_TOOL = os.path.join(HERE, "verify_study_evidence.py")
MASTER_MD = os.path.join(HERE, "MASTER_FINDINGS.md")
M469 = os.path.join(HERE, "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py")

OUT_PY = os.path.join(HERE, "fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.py")
OUT_JSON = os.path.join(HERE, "fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.json")
OUT_MD = os.path.join(HERE, "fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.md")
TMP_PREDS = os.path.join(HERE, "_fbq500_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq500_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq500_tmp_claim.json")

DELTA_GRID = np.array([d for d in np.arange(-20.0, 20.01, 2.0) if abs(d) > 0.5])
BANDS = [("35_70", 0.35, 0.70), ("75_85", 0.75, 0.85)]
TRIGGERS = ["any_ot_short", "both_b2b", "fatigue_any", "fta_foul_tilt", "def_efg_dropoff"]
F3_ARMS = ["OVER_YES_35_70", "OVER_YES_75_85", "UNDER_NO_35_70", "UNDER_NO_75_85"]
CORE_FEATS = ["any_ot_short", "both_b2b"]
MECH_FEATS = ["any_ot_short", "both_b2b", "fatigue_fta", "fatigue_def_efg", "fatigue_off_efg"]
CREATIVE_FEATS = [
    "any_ot_short", "both_b2b", "fatigue_x_pace", "ot_x_fta_allowed", "b2b_x_ot_rate",
    "fatigue_x_market_gap", "fatigue_x_rest_diff", "pace_vol_5", "pace_trend",
    "three_pa_match", "three_pa_vol", "fta_match", "fouls_pg", "margin_vol_5",
    "ot_rate", "close_rate", "blowout_rate", "tov_pressure", "efg_match",
    "rest_diff", "b2b_any", "three_in_four_any", "conf_game", "neutral_x_three",
    "rest_x_three", "total_vs_form", "market_total_x_pace",
]
CREATIVE_SINGLE = [
    "pace_vol_5", "pace_trend", "three_pa_match", "three_pa_vol", "fta_match",
    "fouls_pg", "margin_vol_5", "ot_rate", "close_rate", "blowout_rate",
    "tov_pressure", "efg_match", "rest_diff", "b2b_any", "three_in_four_any",
    "conf_game", "neutral_x_three", "rest_x_three", "total_vs_form",
    "market_total_x_pace", "fatigue_x_pace", "ot_x_fta_allowed", "b2b_x_ot_rate",
    "fatigue_x_market_gap", "fatigue_x_rest_diff",
]


def log(msg):
    print(f"[FBQ-500 {time.time() - T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    """Replace NaN/Inf with None recursively and convert numpy scalars."""
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


def taker_fee_ceil(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)) if len(y) else None,
        "mean_model": float(np.mean(pm)) if len(y) else None,
        "mean_market": float(np.mean(pk)) if len(y) else None,
        "brier_model": float(np.mean(br_m)) if len(y) else None,
        "brier_market": float(np.mean(br_k)) if len(y) else None,
        "d_brier": float(np.mean(d_br)) if len(y) else None,
        "logloss_model": float(np.mean(ll_m)) if len(y) else None,
        "logloss_market": float(np.mean(ll_k)) if len(y) else None,
        "d_ll": float(np.mean(d_ll)) if len(y) else None,
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            out[f"n_clusters_{tag}"] = int(C)
            continue
        out[f"n_clusters_{tag}"] = int(C)
        sums_br = np.bincount(codes, weights=d_br, minlength=C)
        sums_ll = np.bincount(codes, weights=d_ll, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = rng.integers(0, C, size=(B, C))
        cb = cnts[idx].sum(axis=1)
        bb = sums_br[idx].sum(axis=1) / np.maximum(cb, 1)
        bl = sums_ll[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl >= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {
        "d_brier": float(max(out["p_gid"]["d_brier"] or 0.0, out["p_date"]["d_brier"] or 0.0)),
        "d_ll": float(max(out["p_gid"]["d_ll"] or 0.0, out["p_date"]["d_ll"] or 0.0)),
    }
    return out


def boot_roi(profit, capital, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    ok = np.isfinite(profit) & np.isfinite(capital)
    profit, capital = profit[ok], capital[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    out = {
        "n": int(len(profit)),
        "cost_sum": float(np.sum(capital)) if len(profit) else None,
        "profit_sum": float(np.sum(profit)) if len(profit) else None,
        "roi": float(np.sum(profit) / np.sum(capital)) if len(profit) and np.sum(capital) > 0 else None,
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2 or len(profit) == 0:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            out[f"n_clusters_{tag}"] = int(C)
            continue
        out[f"n_clusters_{tag}"] = int(C)
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=capital, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = rng.integers(0, C, size=(B, C))
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    out["p_le0_cons"] = float(max(x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None)) \
        if any(x is not None for x in [out.get("p_le0_gid"), out.get("p_le0_date")]) else None
    return out


def boot_diff_means(y, flag, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    f = np.asarray(flag, float)
    ok = np.isfinite(y) & np.isfinite(f)
    y, f = y[ok], f[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    hi = f > 0.5
    lo = ~hi
    out = {"n": int(len(y)), "n_high": int(hi.sum()), "n_low": int(lo.sum()),
           "mean_high": float(np.mean(y[hi])) if hi.any() else None,
           "mean_low": float(np.mean(y[lo])) if lo.any() else None,
           "delta": float(np.mean(y[hi]) - np.mean(y[lo])) if hi.any() and lo.any() else None}
    if not hi.any() or not lo.any():
        for tag in ["gid", "date"]:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = 1.0
            out[f"n_clusters_{tag}"] = 0
        out["p_cons"] = 1.0
        return out
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            out[f"n_clusters_{tag}"] = int(C)
            continue
        out[f"n_clusters_{tag}"] = int(C)
        sh = np.bincount(codes, weights=np.where(hi, y, 0.0), minlength=C)
        sl = np.bincount(codes, weights=np.where(lo, y, 0.0), minlength=C)
        ch = np.bincount(codes, weights=hi.astype(float), minlength=C)
        cl_ = np.bincount(codes, weights=lo.astype(float), minlength=C)
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = rng.integers(0, C, size=(B, C))
        nh = ch[idx].sum(1); nl = cl_[idx].sum(1)
        bh = np.where(nh > 0, sh[idx].sum(1) / np.maximum(nh, 1), np.nan)
        bl = np.where(nl > 0, sl[idx].sum(1) / np.maximum(nl, 1), np.nan)
        db = bh - bl
        out[f"ci_{tag}"] = _ci95(db)
        out[f"p_{tag}"] = float((np.sum(db <= 0.0) + 1.0) / (B + 1.0))
    out["p_cons"] = float(max(x for x in [out.get("p_gid"), out.get("p_date")] if x is not None)) \
        if any(x is not None for x in [out.get("p_gid"), out.get("p_date")]) else None
    return out


def bh_adjust(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    res = np.empty(m)
    res[order] = q
    out[ok] = res
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    adj = ranked * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0.0, 1.0)
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out


def us_odds_to_p(odds):
    odds = np.asarray(odds, float)
    odds = np.where((~np.isfinite(odds)) | (odds == 0) | (odds == -100) | (odds == 100), -110.0, odds)
    imp = np.where(odds < 0, -odds / (-odds + 100.0), 100.0 / (odds + 100.0))
    imp = np.where(np.isfinite(imp), imp, 0.5)
    return np.clip(imp, 1e-6, 1.0)


def devig_over(over_odds, under_odds):
    po = us_odds_to_p(over_odds)
    pu = us_odds_to_p(under_odds)
    p = po / (po + pu)
    return np.clip(np.where(np.isfinite(p), p, 0.5), 0.01, 0.99)


def fit_t_mle(y, mu=0.0):
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    sd0 = float(np.std(y)) if len(y) else 1.0
    sd0 = sd0 if sd0 > 1e-6 else 1.0

    def obj(th):
        ls, ldf = th
        df = 2.0 + np.exp(np.clip(ldf, -4.0, 6.0))
        sig = np.exp(np.clip(ls, -6.0, 4.0))
        z = (y - mu) / sig
        z2 = z * z
        n = len(y)
        nll = np.sum(ls + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        return nll

    res = minimize(obj, [math.log(sd0), math.log(6.0)], method="Nelder-Mead",
                   options={"maxiter": 1200, "xatol": 1e-4, "fatol": 1e-4})
    return float(math.exp(res.x[0])), float(2.0 + math.exp(np.clip(res.x[1], -4.0, 6.0)))


def fit_location_model(y, X_raw, feat_cols, sigma, df, l2=0.1, maxiter=400):
    y = np.asarray(y, float)
    X = np.asarray(X_raw, float) if len(feat_cols) else np.zeros((len(y), 0))
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    med = np.zeros(X.shape[1])
    for j in range(X.shape[1]):
        col = X[:, j]
        fin = col[np.isfinite(col)]
        med[j] = float(np.median(fin)) if len(fin) else 0.0
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0) if Xf.shape[1] else np.zeros(0)
    sd = Xf.std(axis=0) if Xf.shape[1] else np.zeros(0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Xs = (Xf - mean[None, :]) / sd[None, :] if Xf.shape[1] else np.zeros((len(y), 0))
    X1 = np.column_stack([np.ones(len(y)), Xs]) if Xs.shape[1] else np.ones((len(y), 1))
    sig = float(sigma)

    def obj_grad(b):
        mu = X1 @ b
        z = (y - mu) / sig
        denom = df + z * z
        nll = np.sum(0.5 * (df + 1.0) * np.log1p(z * z / df)) + 0.5 * l2 * np.sum(b[1:] ** 2)
        gmu = -(df + 1.0) * z / (sig * denom)
        grad = X1.T @ gmu
        grad[1:] += l2 * b[1:]
        return nll, grad

    res = minimize(lambda b: obj_grad(b), np.zeros(X1.shape[1]), jac=True,
                   method="L-BFGS-B", options={"maxiter": maxiter})
    beta = res.x
    raw_coef = {}
    for j, c in enumerate(feat_cols):
        raw_coef[c] = float(beta[1 + j] / sd[j])
    intercept_raw = float(beta[0] - np.sum(beta[1:] * mean / sd)) if Xf.shape[1] else float(beta[0])
    return {
        "feat_cols": list(feat_cols), "mean": mean, "sd": sd, "med": med,
        "beta_std": beta, "beta_intercept": float(beta[0]),
        "raw_coef": raw_coef, "intercept_raw": intercept_raw,
        "sigma": float(sigma), "df": float(df), "l2": float(l2),
        "n_train": int(len(y)), "converged": bool(res.success),
    }


def predict_mu(model, df):
    feat_cols = model["feat_cols"]
    y_len = len(df)
    if not feat_cols:
        return np.full(y_len, model["beta_intercept"], float)
    X = df[feat_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, model["med"][None, :])
    Xs = (X - model["mean"][None, :]) / model["sd"][None, :]
    X1 = np.column_stack([np.ones(y_len), Xs])
    return X1 @ model["beta_std"]


def t_sf(delta, mu, sigma, df):
    return tdist.sf((np.asarray(delta, float) - np.asarray(mu, float)) / float(sigma), float(df))


# ---------------------------------------------------------------------------
# Historical data build (causal schedule + team-box priors + closing odds)
# ---------------------------------------------------------------------------
def build_schedule():
    g = pd.read_parquet(os.path.join(CBB_DIR, "games.parquet"))
    g["et"] = pd.to_datetime(g["start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    g["et"] = g["et"].fillna(g["game_day"].astype(str).str[:10])
    g["game_id_s"] = g["game_id"].astype(str)
    g["season_i"] = pd.to_numeric(g["season"], errors="coerce")
    g = g.sort_values(["season_i", "start_utc", "game_id_s"]).reset_index(drop=True)
    rows = []
    last = {}
    for r in g.itertuples(index=False):
        s = int(r.season_i) if pd.notna(r.season_i) else -1
        et = r.et
        d = pd.Timestamp(et) if isinstance(et, str) and et else None
        hk = (s, int(r.home_id)) if pd.notna(r.home_id) else None
        ak = (s, int(r.away_id)) if pd.notna(r.away_id) else None

        def prev_state(key):
            if key is None or key not in last or d is None:
                return np.nan, False
            prev_d, prev_ot = last[key]
            rd = float(max(0, (d - prev_d).days))
            return rd, bool(prev_ot)

        hr, hpo = prev_state(hk)
        ar, apo = prev_state(ak)
        rows.append((hr, ar, hpo, apo))
        final_ok = bool(r.final) if pd.notna(r.final) else False
        per = pd.to_numeric(getattr(r, "periods", np.nan), errors="coerce")
        if final_ok and pd.notna(per) and float(per) > 0 and d is not None:
            is_ot = float(per) > 2.0
            if hk is not None:
                last[hk] = (d, is_ot)
            if ak is not None:
                last[ak] = (d, is_ot)
    sc = pd.DataFrame(rows, columns=["h_rest", "a_rest", "h_prev_ot", "a_prev_ot"])
    g = pd.concat([g, sc], axis=1)
    g["h_b2b"] = (pd.to_numeric(g["h_rest"], errors="coerce") == 1)
    g["a_b2b"] = (pd.to_numeric(g["a_rest"], errors="coerce") == 1)
    g["h_ot_s"] = g["h_prev_ot"].fillna(False) & (pd.to_numeric(g["h_rest"], errors="coerce") <= 3)
    g["a_ot_s"] = g["a_prev_ot"].fillna(False) & (pd.to_numeric(g["a_rest"], errors="coerce") <= 3)
    g["any_ot_short"] = g["h_ot_s"] | g["a_ot_s"]
    g["both_b2b"] = g["h_b2b"] & g["a_b2b"]
    g["fatigue_any"] = g["any_ot_short"] | g["both_b2b"]
    keep = ["game_id_s", "et", "season_i", "home_id", "away_id", "home_abbr", "away_abbr",
            "home_name", "away_name", "home_score", "away_score", "periods", "neutral",
            "h_rest", "a_rest", "h_prev_ot", "a_prev_ot", "h_b2b", "a_b2b", "h_ot_s",
            "a_ot_s", "any_ot_short", "both_b2b", "fatigue_any"]
    return g[keep].copy()


def build_team_features():
    """Team-box rolling priors (strictly earlier ET date, last 10 team games)."""
    con = duckdb.connect()
    con.execute("SET threads=2")
    tb_files = "[" + ",".join("'" + os.path.join(CBB_DIR, f"team_box_{y}.parquet") + "'"
                             for y in [2024, 2025, 2026, 2027]) + "]"
    tb = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               three_point_field_goals_made AS tpm, three_point_field_goals_attempted AS tpa,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               turnovers AS tov, fouls
        FROM read_parquet({tb_files}, union_by_name=True) WHERE season IN (2024,2025,2026,2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, home_id, start_utc, game_day FROM read_parquet(
            '{os.path.join(CBB_DIR, 'games.parquet')}')
        WHERE season IN (2024,2025,2026,2027)
    """).df()
    con.close()
    tb["game_id"] = tb["game_id"].astype(str)
    games["game_id"] = games["game_id"].astype(str)
    games["et"] = pd.to_datetime(games["start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    games["et"] = games["et"].fillna(games["game_day"].astype(str).str[:10])
    tb = tb.merge(games[["game_id", "et", "home_id"]], on="game_id", how="left")
    for c in ["season", "team_id", "opponent_team_id", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
              "team_score", "opponent_team_score", "tov", "fouls"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    opp_cols = ["fgm", "fga", "tpm", "tpa", "fta"]
    opp = tb[["game_id", "team_id"] + opp_cols].rename(
        columns={c: "o_" + c for c in opp_cols}).rename(columns={"team_id": "opp_id"})
    tb = tb.merge(opp, left_on=["game_id", "opponent_team_id"], right_on=["game_id", "opp_id"], how="left")
    fga = tb["fga"].to_numpy(float); fta = tb["fta"].to_numpy(float)
    fgm = tb["fgm"].to_numpy(float); tpm = tb["tpm"].to_numpy(float)
    ofga = tb["o_fga"].to_numpy(float); ofta = tb["o_fta"].to_numpy(float)
    ofgm = tb["o_fgm"].to_numpy(float); otpm = tb["o_tpm"].to_numpy(float)
    tb["fta_rate"] = np.where(fga > 0, fta / fga, np.nan)
    tb["fta_allowed"] = np.where(ofga > 0, ofta / ofga, np.nan)
    tb["efg"] = np.where(fga > 0, (fgm + 0.5 * tpm) / fga, np.nan)
    tb["o_efg"] = np.where(ofga > 0, (ofgm + 0.5 * otpm) / ofga, np.nan)
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    tb["et_ord"] = pd.to_datetime(tb["et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    tb = tb.sort_values(["season", "team_id", "et_ord", "game_id"]).reset_index(drop=True)
    feats = ["fta_rate", "fta_allowed", "efg", "o_efg"]
    out = {f: np.full(len(tb), np.nan) for f in feats}
    n_prior = np.full(len(tb), np.nan)
    grp = tb.groupby(["season", "team_id"], sort=False).indices
    for _, idx in grp.items():
        idx = np.asarray(idx)
        dates = tb.loc[idx, "et_ord"].to_numpy(float)
        dates_f = np.where(np.isfinite(dates), dates, -1e9)
        first = np.r_[True, dates_f[1:] != dates_f[:-1]]
        pos = np.arange(len(idx))
        a = np.maximum.accumulate(np.where(first, pos, 0))
        lo = np.maximum(0, a - 10)
        n_prior[idx] = (a - lo).astype(float)
        for f in feats:
            v = tb.loc[idx, f].to_numpy(float)
            fin = np.isfinite(v).astype(float)
            v0 = np.where(np.isfinite(v), v, 0.0)
            cs = np.r_[0.0, np.cumsum(v0)]
            cf = np.r_[0.0, np.cumsum(fin)]
            cnt = cf[a] - cf[lo]
            out[f][idx] = np.where(cnt > 0, (cs[a] - cs[lo]) / np.maximum(cnt, 1.0), np.nan)
    for f in feats:
        tb[f] = out[f]
    tb["n_prior"] = n_prior
    cols = feats + ["n_prior"]
    h = tb[tb["is_home"] == 1][["game_id"] + cols].rename(columns={c: c + "_h" for c in cols})
    a = tb[tb["is_home"] == 0][["game_id"] + cols].rename(columns={c: c + "_a" for c in cols})
    tm = h.merge(a, on="game_id", how="outer").drop_duplicates("game_id")
    tm = tm.rename(columns={"game_id": "game_id_s"})
    return tm


def attach_fatigue(df):
    df = df.copy()
    for c in ["h_rest", "a_rest"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ["h_prev_ot", "a_prev_ot"]:
        df[c] = df[c].fillna(False).astype(bool)
    df["h_ot_s"] = df["h_prev_ot"] & (df["h_rest"] <= 3)
    df["a_ot_s"] = df["a_prev_ot"] & (df["a_rest"] <= 3)
    df["any_ot_short"] = df["h_ot_s"] | df["a_ot_s"]
    df["h_b2b"] = df["h_rest"] == 1
    df["a_b2b"] = df["a_rest"] == 1
    df["both_b2b"] = df["h_b2b"] & df["a_b2b"]
    df["fatigue_any"] = df["any_ot_short"] | df["both_b2b"]
    df["h_fat"] = df["h_ot_s"] | df["h_b2b"]
    df["a_fat"] = df["a_ot_s"] | df["a_b2b"]
    fh = df["h_fat"].to_numpy(bool); fa = df["a_fat"].to_numpy(bool)
    fth = pd.to_numeric(df["fta_rate_h"], errors="coerce").to_numpy(float)
    fta_ = pd.to_numeric(df["fta_rate_a"], errors="coerce").to_numpy(float)
    flh = pd.to_numeric(df["fta_allowed_h"], errors="coerce").to_numpy(float)
    fla = pd.to_numeric(df["fta_allowed_a"], errors="coerce").to_numpy(float)
    oeh = pd.to_numeric(df["o_efg_h"], errors="coerce").to_numpy(float)
    oea = pd.to_numeric(df["o_efg_a"], errors="coerce").to_numpy(float)
    efh = pd.to_numeric(df["efg_h"], errors="coerce").to_numpy(float)
    efa = pd.to_numeric(df["efg_a"], errors="coerce").to_numpy(float)

    def pick(vh, va):
        return np.where(fh & ~fa, vh, np.where(fa & ~fh, va, np.where(fh & fa, np.nanmean(np.column_stack([vh, va]), axis=1), np.nan)))

    df["fatigue_fta"] = pick(fth, fta_)
    df["fatigue_fta_allowed"] = pick(flh, fla)
    df["fatigue_def_efg"] = pick(oeh, oea)
    df["fatigue_off_efg"] = pick(efh, efa)
    return df


def build_full_games():
    log("building NCAAB causal dataset: fbq469 shared base + schedule + team-box priors ...")
    spec = importlib.util.spec_from_file_location("m469", M469)
    m469 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m469)
    gm, rv_audit = m469.build_ncaab_dataset()
    gm["game_id_s"] = gm["game_id"].astype(str)
    gm["gid"] = gm["gid"].astype(str)
    gm["date"] = gm["date"].astype(str)
    sched = build_schedule()
    tf = build_team_features()
    log(f"schedule rows={len(sched):,} team-feature games={len(tf):,}")
    gm = gm.merge(tf, on="game_id_s", how="left")
    gm = gm.merge(sched[["game_id_s", "et", "neutral", "h_rest", "a_rest", "h_prev_ot",
                         "a_prev_ot"]], on="game_id_s", how="left")
    gm = attach_fatigue(gm)
    cl = pd.read_parquet(os.path.join(CBB_DIR, "closing_lines.parquet"))
    cl["game_id_s"] = cl["game_id"].astype(str)
    cl["priority"] = pd.to_numeric(cl.get("priority"), errors="coerce")
    cl = cl.sort_values(["game_id_s", "priority"]).drop_duplicates("game_id_s", keep="first")
    gm = gm.merge(cl[["game_id_s", "over_odds", "under_odds", "book"]], on="game_id_s", how="left")
    gm["y_tot"] = pd.to_numeric(gm["y_tot"], errors="coerce")
    gm["total_line"] = pd.to_numeric(gm["total_line"], errors="coerce")
    gm["over_odds"] = pd.to_numeric(gm["over_odds"], errors="coerce")
    gm["under_odds"] = pd.to_numeric(gm["under_odds"], errors="coerce")
    f1tr = gm[gm["season_label"] == "2023-24"]
    fat = f1tr[f1tr["fatigue_any"]]
    fta_cut = float(np.nanpercentile(fat["fatigue_fta"], 60))
    fta_allowed_cut = float(np.nanpercentile(fat["fatigue_fta_allowed"], 50))
    efg_cut = float(np.nanpercentile(fat["fatigue_def_efg"], 60))
    gm["fta_foul_tilt"] = (gm["fatigue_any"] & (gm["fatigue_fta"] >= fta_cut)
                            & (gm["fatigue_fta_allowed"] >= fta_allowed_cut))
    gm["def_efg_dropoff"] = gm["fatigue_any"] & (gm["fatigue_def_efg"] >= efg_cut)
    pace_ref = float(np.nanmean(pd.to_numeric(f1tr["pace"], errors="coerce")))
    def add_creative(df, pace_ref=pace_ref):
        df = df.copy()
        fatv = df["fatigue_any"].fillna(False).astype(float).to_numpy(float)
        pace = pd.to_numeric(df.get("pace", np.nan), errors="coerce").to_numpy(float)
        df["fatigue_x_pace"] = fatv * (pace - pace_ref)
        df["ot_x_fta_allowed"] = np.where(fatv > 0.5, pd.to_numeric(df["fatigue_fta_allowed"], errors="coerce"), 0.0)
        df["b2b_x_ot_rate"] = df["both_b2b"].astype(float) * pd.to_numeric(df.get("ot_rate", np.nan), errors="coerce")
        df["fatigue_x_market_gap"] = fatv * pd.to_numeric(df.get("total_vs_form", np.nan), errors="coerce")
        df["fatigue_x_rest_diff"] = fatv * pd.to_numeric(df.get("rest_diff", np.nan), errors="coerce")
        return df
    gm = add_creative(gm)
    meta = dict(
        n_games=int(len(gm)),
        seasons=gm["season_label"].value_counts().to_dict(),
        trigger_counts=gm.groupby("season_label")[["any_ot_short", "both_b2b", "fatigue_any",
                                                   "fta_foul_tilt", "def_efg_dropoff"]].sum().astype(int).to_dict(),
        cutoffs=dict(fta=fta_cut, fta_allowed=fta_allowed_cut, def_efg=efg_cut, pace_ref=pace_ref,
                     n_f1_fatigue=int(len(fat))),
        closing_odds_nonnull=float(gm["over_odds"].notna().mean()),
        date_min=str(gm["date"].min()), date_max=str(gm["date"].max()),
        rv_audit=rv_audit,
    )
    log(f"gm rows={len(gm):,} cutoffs fta={fta_cut:.4f} efg={efg_cut:.4f} "
        f"triggers={meta['trigger_counts']}")
    return gm, sched, tf, meta


# ---------------------------------------------------------------------------
# F3 Dec-2026 quote_time_log + results.jsonl coverage/panel
# ---------------------------------------------------------------------------
def load_f3_coverage_and_panel():
    log("loading full Dec-2026 quote_time_log + results.jsonl (ET slate_date) ...")
    files = sorted(glob.glob(os.path.join(QUOTE_LOG, "*.parquet")))
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET threads=2")
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, game_id,
                   main_line_rank, snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   bid, ask, (ask-bid) spread, yes_bid, yes_ask,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series='KXNCAAMBTOTAL' AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240 AND minutes_to_tip > 0
              AND bid > 0 AND ask > 0 AND ask < 1 AND (ask-bid) >= 0 AND (ask-bid) <= {SPREAD_MAX}
              AND game_start_utc IS NOT NULL
              AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= DATE '2026-12-01'
        )
        SELECT ticker, side, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) game_key, max(game_id) game_id,
               max(main_line_rank) main_line_rank, max(sd) sd, max(snapshot_ts_utc) snapshot_ts,
               max(game_start_utc) game_start_utc, max(minutes_to_tip) mtt,
               max(bid) bid, max(ask) ask, max(spread) spread,
               max(yes_bid) yes_bid, max(yes_ask) yes_ask
        FROM base WHERE rn=1 GROUP BY ticker, side
    """
    raw = con.execute(q).df()
    con.close()
    raw["sd"] = raw["sd"].astype(str)
    raw = raw[~raw["sd"].isin(list(NOV_EXCL))].copy()
    for c in ["line", "main_line_rank", "bid", "ask", "spread", "yes_bid", "yes_ask", "mtt"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    # results map
    res_map = {}
    n_res = 0
    ts_list = []
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                ts_list.append(str(ts))
    res_dates = []
    if ts_list:
        dts = pd.to_datetime(pd.Series(ts_list), utc=True, errors="coerce").dt.tz_convert(
            "America/New_York").dt.strftime("%Y-%m-%d").dropna()
        res_dates = sorted(dts.unique().tolist())
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        full_f3_coverage_gate=full_gate,
        note=("ET slate_date from game_start_utc via America/New_York (no UTC[:10]); "
              "Nov 28-29 excluded; zero translated_main_fair rows used."),
    )
    # pivot yes/no sides per ticker
    yy = raw[raw["side"].astype(str).str.lower() == "yes"].copy()
    nn = raw[raw["side"].astype(str).str.lower() == "no"].copy()
    ycols = {"ticker": "ticker", "title": "title", "sub": "sub", "line": "line", "game_key": "game_key",
             "game_id": "game_id", "main_line_rank": "main_line_rank", "sd": "sd",
             "snapshot_ts": "snapshot_ts", "game_start_utc": "game_start_utc", "mtt": "mtt",
             "bid": "yes_bid_side", "ask": "yes_ask", "spread": "yes_spread",
             "yes_bid": "yes_bid", "yes_ask": "yes_ask_col"}
    yes = yy[list(ycols.keys())].rename(columns=ycols)
    ncols = {"ticker": "ticker", "bid": "no_bid", "ask": "no_ask", "spread": "no_spread"}
    no = nn[list(ncols.keys())].rename(columns=ncols)
    meta = yes.merge(no, on="ticker", how="inner")
    meta = meta[(meta["yes_spread"] >= -1e-9) & (meta["yes_spread"] <= SPREAD_MAX + 1e-9)
                & (meta["no_spread"] >= -1e-9) & (meta["no_spread"] <= SPREAD_MAX + 1e-9)].copy()
    meta["result"] = meta["ticker"].map(res_map)
    n_pivot_tickers = int(len(meta))
    meta = meta[meta["result"].isin(["yes", "no"])].copy()
    coverage["kxncaambtotal_panel"] = {
        "total_pivot_tickers": n_pivot_tickers,
        "settled_tickers": int(len(meta)),
        "unsettled_or_void_excluded": int(n_pivot_tickers - len(meta)),
    }
    meta["hit_yes"] = (meta["result"] == "yes").astype(int)
    meta["hit_no"] = (meta["result"] == "no").astype(int)
    meta["is_alt"] = (pd.to_numeric(meta["main_line_rank"], errors="coerce") > 1.0)
    meta["gid"] = meta["game_key"].astype(str)
    meta["slate_date"] = meta["sd"].astype(str)
    log(f"F3 coverage gate={full_gate} legs={cov_all['legs']:,} dates={cov_all['et_dates']} "
        f"results={n_res:,}/{len(res_dates)}; settled KXNCAAMBTOTAL tickers={len(meta):,} "
        f"games={meta['game_key'].nunique()} dates={meta['sd'].nunique()}")
    return coverage, meta


def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def map_f3_game_keys(game_keys, game_ids_hint, sched27):
    """Map Kalshi game_key/gid to cbb 2026-27 game_id (direct + fuzzy fallback)."""
    cg = sched27.copy()
    cg["game_id_s"] = cg["game_id_s"].astype(str)
    cg["et"] = cg["et"].astype(str)
    bydate = {k: v for k, v in cg.groupby("et", sort=False)}
    id_set = set(cg["game_id_s"])
    direct = {}
    rows = []
    for gid in sorted(set(str(x) for x in game_keys)):
        hint = game_ids_hint.get(gid)
        hint_s = str(hint) if hint is not None and str(hint) not in ("", "None", "nan") else None
        if hint_s is not None and hint_s in id_set:
            rows.append((gid, hint_s, 1.0, "direct"))
            continue
        mt = gid.split("|")[1] if "|" in gid else gid
        tok = mt[:7].upper()
        rest = mt[7:]
        cand_dates = []
        try:
            d0 = pd.to_datetime("20" + tok, format="%Y%b%d")
            cand_dates = [d0.strftime("%Y-%m-%d"), (d0 - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
                          (d0 + pd.Timedelta(days=1)).strftime("%Y-%m-%d")]
        except Exception:
            cand_dates = []
        cands = []
        for ds in cand_dates:
            if ds in bydate:
                cands.append(bydate[ds])
                if len(cands) == 1:
                    pass
        if not cands:
            rows.append((gid, None, 0.0, "unmapped"))
            continue
        cand_df = pd.concat(cands, ignore_index=True).drop_duplicates("game_id_s")
        best_sc, best_id = 0.0, None
        for r in cand_df.itertuples(index=False):
            a_ab = str(getattr(r, "away_abbr", ""))
            h_ab = str(getattr(r, "home_abbr", ""))
            sc = 0.0
            for i in range(2, max(3, len(rest) - 1)):
                l, r2 = rest[:i], rest[i:]
                sc = max(sc, _seq_sim(l, a_ab) + _seq_sim(r2, h_ab),
                         _seq_sim(l, h_ab) + _seq_sim(r2, a_ab))
            if sc > best_sc:
                best_sc, best_id = sc, str(r.game_id_s)
        if best_id is not None and best_sc >= 1.25:
            rows.append((gid, best_id, float(best_sc), "fuzzy"))
        else:
            rows.append((gid, None, float(best_sc), "unmapped"))
    mp = pd.DataFrame(rows, columns=["gid", "game_id_s", "match_score", "method"])
    return mp


# ---------------------------------------------------------------------------
# Historical OOS evaluation vs B1_market_close
# ---------------------------------------------------------------------------
def fit_fold_models(tr):
    tr = tr[tr["y_tot"].notna()].copy()
    ytr = tr["y_tot"].to_numpy(float)
    sigma_b, df_b = fit_t_mle(ytr)
    models = {}
    for name, feats in [("FATIGUE_CORE", CORE_FEATS), ("FATIGUE_MECH", MECH_FEATS),
                        ("T2735U_CREATIVE", CREATIVE_FEATS), ("DRIFT_ONLY", [])]:
        X = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float) if feats else np.zeros((len(tr), 0))
        models[name] = fit_location_model(ytr, X, feats, sigma_b, df_b, l2=0.1)
    return sigma_b, df_b, models


def eval_cells(te, mu_model, shift_b1, sigma, df, model_name, fold, trigger_list, seed_base):
    te = te[te["y_tot"].notna()].copy()
    k = len(DELTA_GRID)
    n = len(te)
    if n == 0:
        return []
    dgrid = np.tile(DELTA_GRID, n)
    yrep = np.repeat(te["y_tot"].to_numpy(float), k)
    p_b1 = t_sf(dgrid, np.repeat(shift_b1, k), sigma, df)
    p_mod = t_sf(dgrid, np.repeat(mu_model, k), sigma, df)
    ybin = (yrep > dgrid).astype(float)
    gid = np.repeat(te["gid"].astype(str).to_numpy(), k)
    date = np.repeat(te["date"].astype(str).to_numpy(), k)
    out = []
    for ti, trig in enumerate(trigger_list):
        if trig not in te.columns:
            continue
        trg = te[trig].fillna(False).astype(bool).to_numpy()
        trgrep = np.repeat(trg, k)
        for bi, (band, lo, hi) in enumerate(BANDS):
            mk = trgrep & (p_b1 >= lo - 1e-12) & (p_b1 <= hi + 1e-12)
            nm = int(mk.sum())
            rec = {"fold": fold, "model": model_name, "trigger": trig, "band": band,
                   "lo": lo, "hi": hi, "n": nm}
            if nm >= 10:
                r = boot_two_metrics(ybin[mk], p_mod[mk], p_b1[mk], gid[mk], date[mk],
                                     seed=seed_base + ti * 17 + bi * 3 + 1)
                rec.update(r)
                rec["n_games"] = int(pd.Series(gid[mk]).nunique())
                rec["n_dates"] = int(pd.Series(date[mk]).nunique())
            else:
                rec.update({"n_games": int(pd.Series(gid[mk]).nunique()) if nm else 0,
                            "n_dates": int(pd.Series(date[mk]).nunique()) if nm else 0,
                            "hit_rate": float(np.mean(ybin[mk])) if nm else None,
                            "brier_model": None, "brier_market": None, "d_brier": None,
                            "logloss_model": None, "logloss_market": None, "d_ll": None,
                            "ci_gid": {"d_brier": [None, None], "d_ll": [None, None]},
                            "ci_date": {"d_brier": [None, None], "d_ll": [None, None]},
                            "p_gid": {"d_brier": None, "d_ll": None},
                            "p_date": {"d_brier": None, "d_ll": None},
                            "p_cons": {"d_brier": None, "d_ll": None}})
            out.append(rec)
    return out


def formal_from_cells(cells, primary_model_only=False):
    formal = []
    for c in cells:
        for metric in ["d_brier", "d_ll"]:
            p_raw = (c.get("p_cons") or {}).get(metric)
            formal.append({
                "id": f"{c['fold']}|{c['trigger']}|{c['band']}|{c['model']}|{metric}",
                "fold": c["fold"], "trigger": c["trigger"], "band": c["band"],
                "model": c["model"], "metric": metric, "n": c.get("n"),
                "n_games": c.get("n_games"), "n_dates": c.get("n_dates"),
                "delta": c.get(metric),
                "ci_gid": (c.get("ci_gid") or {}).get(metric),
                "ci_date": (c.get("ci_date") or {}).get(metric),
                "p_raw": p_raw if p_raw is not None else 1.0,
            })
    return formal


def run_hist_folds(gm):
    log("running historical expanding-WF F1/F2 vs B1_market_close ...")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    hist_cells, hist_fits = [], {}
    for fold, train_s, test_s in folds:
        tr = gm[gm["season_label"].isin(train_s)].copy()
        te = gm[gm["season_label"] == test_s].copy()
        sigma_b, df_b, models = fit_fold_models(tr)
        shift_te = sigma_b * tdist.ppf(devig_over(te["over_odds"], te["under_odds"]), df_b)
        fold_info = {"fold": fold, "train": train_s, "test": test_s,
                     "n_train": int(tr["y_tot"].notna().sum()), "n_test": int(te["y_tot"].notna().sum()),
                     "b1_sigma": sigma_b, "b1_df": df_b,
                     "models": {}}
        for name, mdl in models.items():
            fold_info["models"][name] = {
                "intercept_raw": mdl["intercept_raw"], "raw_coef": mdl["raw_coef"],
                "sigma": mdl["sigma"], "df": mdl["df"], "n_train": mdl["n_train"],
                "converged": mdl["converged"],
            }
        # primary model cells: all 5 triggers
        pars = [("FATIGUE_CORE", TRIGGERS), ("FATIGUE_MECH", TRIGGERS),
                ("T2735U_CREATIVE", ["any_ot_short", "fatigue_any"]),
                ("DRIFT_ONLY", ["fatigue_any"])]
        for mi, (name, trigs) in enumerate(pars):
            mu_te = predict_mu(models[name], te)
            cells = eval_cells(te, mu_te, shift_te, sigma_b, df_b, name, fold, trigs,
                               seed_base=SEED + 1000 * (1 if fold == "F2" else 0) + 100 * mi)
            hist_cells.extend(cells)
        hist_fits[fold] = {"fold_info": fold_info,
                           "b1": {"sigma": sigma_b, "df": df_b}}
        log(f"{fold}: train={fold_info['n_train']:,} test={fold_info['n_test']:,} "
            f"B1 sigma={sigma_b:.3f} df={df_b:.2f} cells={sum(1 for c in hist_cells if c['fold']==fold)}")
    formal = formal_from_cells(hist_cells)
    return hist_cells, formal, hist_fits


def run_hist_creative_univariate(gm):
    log("WF-testing creative t2735u candidate variables (univariate F1/F2) ...")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    rows = []
    for fold, train_s, test_s in folds:
        tr = gm[gm["season_label"].isin(train_s)]
        te = gm[(gm["season_label"] == test_s) & gm["y_tot"].notna()].copy()
        for fi, feat in enumerate(CREATIVE_SINGLE):
            if feat not in gm.columns:
                continue
            tv = pd.to_numeric(tr[feat], errors="coerce").to_numpy(float)
            tv = tv[np.isfinite(tv)]
            if len(tv) < 20:
                continue
            cut = float(np.nanpercentile(tv, 60))
            x = pd.to_numeric(te[feat], errors="coerce").to_numpy(float)
            flag = np.where(np.isfinite(x), (x > cut).astype(float), np.nan)
            nhi = int(np.sum(flag > 0.5)); nlo = int(np.sum(flag <= 0.5))
            if nhi == 0 or nlo == 0:
                r = {"n": int(np.isfinite(flag).sum()), "n_high": nhi, "n_low": nlo,
                     "mean_high": None, "mean_low": None, "delta": None,
                     "ci_gid": [None, None], "ci_date": [None, None],
                     "p_gid": None, "p_date": None, "p_cons": 1.0}
            else:
                r = boot_diff_means(te["y_tot"].to_numpy(float), flag,
                                    te["gid"].astype(str).to_numpy(), te["date"].astype(str).to_numpy(),
                                    seed=SEED + 5000 + fi * 7 + (0 if fold == "F1" else 1))
            r.update({"fold": fold, "feature": feat, "cut_p60_train": cut})
            rows.append(r)
    pv = [r.get("p_cons") if r.get("delta") is not None else 1.0 for r in rows]
    qb = bh_adjust(pv)
    qh = holm_adjust(pv)
    for r, q1, q2 in zip(rows, qb, qh):
        r["q_bh"] = float(q1) if np.isfinite(q1) else None
        r["q_holm"] = float(q2) if np.isfinite(q2) else None
    return rows


def run_hist_realask(gm):
    log("historical real-ask sensitivity: fs_parlay_legs NCAAB book_game_contract totals ...")
    audit = {"price_source": "book_game_contract", "translated_main_fair_rows": 0,
             "consensus_main_rows": 0, "note": "main-line book contract ask (alt_dist=0); sensitivity only, not alt rungs"}
    try:
        legs = pd.read_parquet(LEGS_PATH)
        ncaab = legs[legs["sport"].astype(str).str.upper() == "NCAAB"].copy()
        ps = ncaab["price_source"].astype(str).value_counts().to_dict()
        audit["price_source_counts"] = {str(k): int(v) for k, v in ps.items()}
        audit["translated_main_fair_rows"] = int(ps.get("translated_main_fair", 0))
        audit["consensus_main_rows"] = int(ps.get("consensus_main", 0))
        t = ncaab[(ncaab["market"].astype(str).str.lower() == "total")
                  & (ncaab["price_source"].astype(str) == "book_game_contract")].copy()
        audit["ncaab_total_rows"] = int(len(t))
        if len(t) == 0:
            return {"audit": audit, "cells": []}
        for c in ["ask", "fair", "hit", "line", "alt_dist"]:
            t[c] = pd.to_numeric(t[c], errors="coerce")
        audit["ask_minus_fair_median"] = float((t["ask"] - t["fair"]).median())
        audit["alt_dist_values"] = {str(k): int(v) for k, v in t["alt_dist"].value_counts().head(5).items()}
        t["gid"] = t["gid"].astype(str)
        gmt = gm[["gid", "date", "season_label"] + TRIGGERS].drop_duplicates("gid").copy()
        t = t.merge(gmt, on="gid", how="left", suffixes=("", "_gm"))
        audit["matched_rows"] = int(t["season_label"].notna().sum())
        audit["date_match_frac"] = float(np.mean(t.loc[t["season_label"].notna(), "date"].astype(str)
                                                  == t.loc[t["season_label"].notna(), "date_gm"].astype(str)))
        cells = []
        for season in ["2024-25", "2025-26"]:
            sub_s = t[t["season_label"] == season]
            for side_lbl in ["YES", "NO"]:
                sub = sub_s[sub_s["side"].astype(str).str.upper() == side_lbl]
                for trig in TRIGGERS:
                    if trig not in sub.columns:
                        continue
                    m = sub[trig].fillna(False).astype(bool) & (sub["ask"] >= 0.35) & (sub["ask"] <= 0.70)
                    sb = sub[m].copy()
                    if len(sb) == 0:
                        cells.append({"season": season, "side": side_lbl, "trigger": trig, "n": 0})
                        continue
                    ask = sb["ask"].to_numpy(float)
                    y = sb["hit"].to_numpy(float)
                    fee = taker_fee_ceil(ask)
                    profit = y - ask - fee
                    cap = ask + fee
                    r = boot_roi(profit, cap, sb["gid"].astype(str).to_numpy(),
                                 sb["date_gm"].astype(str).to_numpy(),
                                 seed=SEED + 7000 + len(cells) * 13)
                    r.update({"season": season, "side": side_lbl, "trigger": trig,
                              "mean_ask": float(np.mean(ask)), "hit_rate": float(np.mean(y)),
                              "n_games": int(sb["gid"].nunique()),
                              "n_dates": int(sb["date_gm"].nunique())})
                    cells.append(r)
        return {"audit": audit, "cells": cells}
    except Exception as e:
        audit["error"] = str(e)
        return {"audit": audit, "cells": []}


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi ask evaluation
# ---------------------------------------------------------------------------
def build_sched27(sched, tf, gm, cutoffs, pace_ref):
    s27 = sched[sched["season_i"] == 2027].copy()
    s27 = s27.merge(tf, on="game_id_s", how="left")
    gm27 = gm[gm["season_label"] == "2026-27"].copy()
    extra = gm27[["game_id_s", "pace", "ot_rate", "total_vs_form", "rest_diff"]].drop_duplicates("game_id_s")
    s27 = s27.merge(extra, on="game_id_s", how="left")
    s27 = attach_fatigue(s27)
    s27["fta_foul_tilt"] = (s27["fatigue_any"] & (s27["fatigue_fta"] >= cutoffs["fta"])
                             & (s27["fatigue_fta_allowed"] >= cutoffs["fta_allowed"]))
    s27["def_efg_dropoff"] = s27["fatigue_any"] & (s27["fatigue_def_efg"] >= cutoffs["def_efg"])
    fatv = s27["fatigue_any"].fillna(False).astype(float).to_numpy(float)
    pace = pd.to_numeric(s27.get("pace", np.nan), errors="coerce").to_numpy(float)
    s27["fatigue_x_pace"] = fatv * (pace - pace_ref)
    s27["ot_x_fta_allowed"] = np.where(fatv > 0.5, pd.to_numeric(s27["fatigue_fta_allowed"], errors="coerce"), 0.0)
    s27["b2b_x_ot_rate"] = s27["both_b2b"].astype(float) * pd.to_numeric(s27.get("ot_rate", np.nan), errors="coerce")
    s27["fatigue_x_market_gap"] = fatv * pd.to_numeric(s27.get("total_vs_form", np.nan), errors="coerce")
    s27["fatigue_x_rest_diff"] = fatv * pd.to_numeric(s27.get("rest_diff", np.nan), errors="coerce")
    return s27


def run_f3_eval(gm, sched27, meta, cutoffs):
    log("evaluating F3 Dec-2026 KXNCAAMBTOTAL real Kalshi asks ...")
    hints = meta.dropna(subset=["game_id"]).groupby("game_key")["game_id"].first().to_dict()
    mp = map_f3_game_keys(meta["game_key"].unique(), hints, sched27)
    mapping_counts = mp["method"].value_counts().to_dict()
    mp = mp.rename(columns={"gid": "game_key"})
    m2 = meta.merge(mp, on="game_key", how="left")
    s_cols = ["game_id_s", "et", "any_ot_short", "both_b2b", "fatigue_any", "fta_foul_tilt",
              "def_efg_dropoff", "fatigue_fta", "fatigue_def_efg", "fatigue_fta_allowed",
              "fatigue_off_efg", "pace", "ot_rate", "total_vs_form", "rest_diff"]
    m2 = m2.merge(sched27[s_cols].drop_duplicates("game_id_s"), on="game_id_s", how="left")
    m2["date_match"] = (m2["sd"].astype(str) == m2["et"].astype(str))
    for trig in TRIGGERS:
        if trig not in m2.columns:
            m2[trig] = False
        m2[trig] = m2[trig].fillna(False).astype(bool)
    mapped = m2["game_id_s"].notna()
    # reference line: closing total line where available, else Kalshi main line
    main_line = (m2[m2["main_line_rank"] == 1]
                 .groupby("game_key")["line"].first().rename("main_line"))
    main_mid = (m2[m2["main_line_rank"] == 1]
                .assign(mid=lambda d: (pd.to_numeric(d["yes_bid"], errors="coerce") +
                                       pd.to_numeric(d["yes_ask"], errors="coerce")) / 2.0)
                .groupby("game_key")["mid"].first().rename("main_mid"))
    gm27_line = (gm[gm["season_label"] == "2026-27"]
                 .assign(game_id_s=lambda d: d["game_id_s"].astype(str))
                 .groupby("game_id_s")["total_line"].first().rename("closing_line"))
    m2 = m2.merge(main_line, on="game_key", how="left")
    m2 = m2.merge(main_mid, on="game_key", how="left")
    m2 = m2.merge(gm27_line, on="game_id_s", how="left")
    m2["ref_line"] = pd.to_numeric(m2["closing_line"], errors="coerce").fillna(
        pd.to_numeric(m2["main_line"], errors="coerce"))
    m2["ref_source"] = np.where(pd.to_numeric(m2["closing_line"], errors="coerce").notna(),
                                 "closing_line", np.where(m2["main_line"].notna(), "kalshi_main", "missing"))
    m2["delta_alt"] = pd.to_numeric(m2["line"], errors="coerce") - m2["ref_line"]
    # train final models on historical 2023-24..2025-26 only
    hist = gm[gm["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    sigma_b, df_b, models = fit_fold_models(hist)
    # attach creative feature columns from sched27 for mapped rows
    add_cols = [c for c in CREATIVE_FEATS if c in sched27.columns and c not in m2.columns]
    if add_cols:
        m2 = m2.merge(sched27[["game_id_s"] + add_cols].drop_duplicates("game_id_s"),
                      on="game_id_s", how="left")
    mu_core = predict_mu(models["FATIGUE_CORE"], m2)
    mu_mech = predict_mu(models["FATIGUE_MECH"], m2)
    mu_drift = predict_mu(models["DRIFT_ONLY"], m2)
    m2["mu_core"] = mu_core
    m2["mu_mech"] = mu_mech
    m2["mu_drift"] = mu_drift
    m2["p_model_yes"] = t_sf(m2["delta_alt"].to_numpy(float), mu_core, sigma_b, df_b)
    m2["p_model_mech_yes"] = t_sf(m2["delta_alt"].to_numpy(float), mu_mech, sigma_b, df_b)
    m2["p_model_drift_yes"] = t_sf(m2["delta_alt"].to_numpy(float), mu_drift, sigma_b, df_b)
    m2.loc[~mapped, ["p_model_yes", "p_model_mech_yes", "p_model_drift_yes"]] = np.nan
    # B1 market close at F3 alt lines (Kalshi main line mid -> location)
    mid = np.clip(pd.to_numeric(m2["main_mid"], errors="coerce").to_numpy(float), 0.01, 0.99)
    shift_mkt = sigma_b * tdist.ppf(mid, df_b)
    line_vs_main = pd.to_numeric(m2["line"], errors="coerce").to_numpy(float) - pd.to_numeric(m2["main_line"], errors="coerce").to_numpy(float)
    m2["p_b1_yes"] = t_sf(line_vs_main, shift_mkt, sigma_b, df_b)
    m2.loc[m2["main_line"].isna(), "p_b1_yes"] = np.nan
    # F3 taker ROI arms
    cells, formal_f3 = {}, []
    for trig in TRIGGERS:
        for arm in F3_ARMS:
            side = "yes" if arm.startswith("OVER") else "no"
            if arm.endswith("35_70"):
                lo, hi = 0.35, 0.70
            else:
                lo, hi = 0.75, 0.85
            ask_col = "yes_ask" if side == "yes" else "no_ask"
            hit_col = "hit_yes" if side == "yes" else "hit_no"
            ask = pd.to_numeric(m2[ask_col], errors="coerce").to_numpy(float)
            mask = (m2["game_id_s"].notna().to_numpy(bool) & m2["is_alt"].fillna(False).to_numpy(bool)
                    & m2[trig].fillna(False).to_numpy(bool)
                    & np.isfinite(ask) & (ask >= lo - 1e-12) & (ask <= hi + 1e-12))
            sub = m2[mask].copy()
            key = f"{trig}|{arm}"
            if len(sub) == 0:
                rec = {"trigger": trig, "arm": arm, "side": side, "band": [lo, hi], "n": 0,
                       "n_games": 0, "n_dates": 0, "insufficient": True}
                cells[key] = rec
                formal_f3.append({"id": f"F3|{trig}|{arm}|roi", "fold": "F3", "trigger": trig,
                                  "band": arm, "model": "FATIGUE_CORE", "metric": "roi",
                                  "n": 0, "n_games": 0, "n_dates": 0, "delta": None,
                                  "ci_gid": [None, None], "ci_date": [None, None], "p_raw": 1.0})
                continue
            a = sub[ask_col].to_numpy(float)
            y = sub[hit_col].to_numpy(float)
            fee = taker_fee_ceil(a)
            profit = y - a - fee
            cap = a + fee
            r = boot_roi(profit, cap, sub["game_id_s"].astype(str).to_numpy(),
                         sub["sd"].astype(str).to_numpy(), seed=SEED + 9000 + len(formal_f3) * 19)
            p_raw = r.get("p_le0_cons")
            rec = {"trigger": trig, "arm": arm, "side": side, "band": [lo, hi],
                   "n": int(len(sub)), "n_games": int(sub["game_id_s"].nunique()),
                   "n_dates": int(sub["sd"].nunique()), "mean_ask": float(np.mean(a)),
                   "hit_rate": float(np.mean(y)), "roi": r["roi"],
                   "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                   "p_le0_gid": r["p_le0_gid"], "p_le0_date": r["p_le0_date"],
                   "p_le0_cons": p_raw}
            cells[key] = rec
            formal_f3.append({"id": f"F3|{trig}|{arm}|roi", "fold": "F3", "trigger": trig,
                              "band": arm, "model": "FATIGUE_CORE", "metric": "roi",
                              "n": rec["n"], "n_games": rec["n_games"], "n_dates": rec["n_dates"],
                              "delta": rec["roi"], "ci_gid": rec["ci_gid"],
                              "ci_date": rec["ci_date"],
                              "p_raw": p_raw if p_raw is not None else 1.0})
    # F3 probability diagnostics vs real ask
    prob_diag = {}
    for tag, fmask in [
        ("all_mapped_alt_yes", m2["game_id_s"].notna() & m2["is_alt"]),
        ("trigger_union_alt_yes_35_85", m2["game_id_s"].notna() & m2["is_alt"] & m2["fatigue_any"]
         & pd.to_numeric(m2["yes_ask"], errors="coerce").between(0.35, 0.85)),
    ]:
        sb = m2[fmask & m2["p_model_yes"].notna()].copy()
        if len(sb) >= 10:
            r = boot_two_metrics(sb["hit_yes"].to_numpy(float),
                                 sb["p_model_yes"].to_numpy(float),
                                 pd.to_numeric(sb["yes_ask"], errors="coerce").to_numpy(float),
                                 sb["game_id_s"].astype(str).to_numpy(),
                                 sb["sd"].astype(str).to_numpy(), seed=SEED + 12000)
            r["n_games"] = int(sb["game_id_s"].nunique())
            r["n_dates"] = int(sb["sd"].nunique())
            prob_diag[tag] = r
        else:
            prob_diag[tag] = {"n": int(len(sb))}
    prim = m2[m2["game_id_s"].notna() & m2["is_alt"] & m2["p_model_yes"].notna()].copy()
    prim["p_model_yes"] = prim["p_model_yes"].clip(1e-6, 1 - 1e-6)
    summary = {
        "total_settled_tickers": int(len(meta)),
        "total_game_keys": int(meta["game_key"].nunique()),
        "mapping_counts_game_keys": {str(k): int(v) for k, v in mapping_counts.items()},
        "mapped_tickers": int(m2["game_id_s"].notna().sum()),
        "unmapped_tickers": int(m2["game_id_s"].isna().sum()),
        "mapped_games": int(m2["game_id_s"].dropna().nunique()),
        "mapped_dates": int(m2.loc[m2["game_id_s"].notna(), "sd"].nunique()),
        "date_match_frac": float(m2.loc[m2["game_id_s"].notna(), "date_match"].mean()) if mapped.any() else None,
        "alt_tickers": int(m2["is_alt"].sum()),
        "trigger_mapped_game_counts": {t: int(m2.loc[m2["game_id_s"].notna() & m2["is_alt"] & m2[t], "game_id_s"].nunique()) for t in TRIGGERS},
        "trigger_mapped_date_counts": {t: int(m2.loc[m2["game_id_s"].notna() & m2["is_alt"] & m2[t], "sd"].nunique()) for t in TRIGGERS},
        "ref_source_counts": {str(k): int(v) for k, v in m2.loc[m2["game_id_s"].notna(), "ref_source"].value_counts().to_dict().items()},
        "b1_sigma": sigma_b, "b1_df": df_b,
        "final_model_raw_coef": {k: models[k]["raw_coef"] for k in models},
        "final_model_intercept_raw": {k: models[k]["intercept_raw"] for k in models},
        "prob_diag": prob_diag,
        "primary_panel_rows": int(len(prim)),
        "primary_panel_dates": int(prim["sd"].nunique()) if len(prim) else 0,
        "primary_panel_games": int(prim["game_id_s"].nunique()) if len(prim) else 0,
    }
    log(f"F3 mapped tickers={summary['mapped_tickers']}/{summary['total_settled_tickers']} "
        f"games={summary['mapped_games']} dates={summary['mapped_dates']} "
        f"map={mapping_counts} alt_tickers={summary['alt_tickers']} primary={len(prim)}")
    return {"summary": summary, "cells": cells, "formal": formal_f3, "meta": m2, "primary": prim}


def run_shadow_maker(sched27, meta):
    log("maker fill-conditional simulation via maker_fill_simulator.py on shadow_sim.parquet ...")
    out = {"shadow_dates": [], "returns": {}, "note": (
        "Diagnostic maker sim; shadow_sim has 10 NCAAB dates (<15), so no maker ROI/EDGE claim. "
        "Fill-conditional adverse selection priced via L_bid/L_1c strict min ask <= L pre-tip.")}
    try:
        sys.path.insert(0, HERE)
        import maker_fill_simulator as MS
        sh = MS.standardize_shadow_cache(SHADOW_SIM)
        sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
        sh["minutes_to_tip"] = pd.to_numeric(sh["minutes_to_tip"], errors="coerce")
        sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).astype(int)
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh["gid_sh"] = sh["gid"].astype(str)
        nca = sh[(sh["sport"].astype(str).str.upper() == "NCAAB")
                 & (sh["series"].astype(str) == "KXNCAAMBTOTAL")
                 & (sh["spread"] <= SPREAD_MAX + 1e-6)
                 & (sh["minutes_to_tip"] > 0)].copy()
        out["shadow_ncaab_total_rows"] = int(len(nca))
        if len(nca) == 0:
            return out
        out["shadow_dates"] = sorted(nca["slate_date"].unique().tolist())
        out["shadow_games"] = int(nca["gid_sh"].nunique())
        # quote metadata for shadow tickers
        files = sorted(glob.glob(os.path.join(QUOTE_LOG, "*.parquet")))
        farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
        tks = sorted(nca["ticker"].astype(str).unique().tolist())
        con = duckdb.connect()
        con.execute("SET threads=2")
        tdf = con.execute(f"""
            SELECT ticker, max(line) line, max(game_key) game_key, max(game_id) game_id,
                   max(main_line_rank) main_line_rank,
                   max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) sd
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series='KXNCAAMBTOTAL' AND ticker IN (SELECT unnest(?::VARCHAR[]))
            GROUP BY ticker
        """, [tks]).df()
        con.close()
        if len(tdf):
            nca = nca.merge(tdf.drop(columns=["game_key", "game_id", "sd"], errors="ignore"),
                            on="ticker", how="left")
        if "line" not in nca.columns:
            nca["line"] = pd.to_numeric(nca["ticker"].astype(str).str.split("-").str[-1], errors="coerce") - 0.5
        else:
            nca["line"] = pd.to_numeric(nca["line"], errors="coerce")
        nca["main_line_rank"] = pd.to_numeric(nca.get("main_line_rank"), errors="coerce")
        nca["is_alt"] = nca["main_line_rank"] > 1.0
        # map shadow game_keys using direct game_id hint if present else fuzzy
        hints = {}
        if len(tdf):
            hh = tdf.dropna(subset=["game_key", "game_id"])
            hints = hh.groupby("game_key")["game_id"].first().to_dict()
        mp = map_f3_game_keys(nca["gid_sh"].unique(), hints, sched27).rename(columns={"gid": "gid_sh"})
        nca = nca.merge(mp, on="gid_sh", how="left")
        s_cols = ["game_id_s", "any_ot_short", "both_b2b", "fatigue_any", "fta_foul_tilt",
                  "def_efg_dropoff"]
        nca = nca.merge(sched27[s_cols].drop_duplicates("game_id_s"), on="game_id_s", how="left")
        for trig in TRIGGERS:
            if trig not in nca.columns:
                nca[trig] = False
            nca[trig] = nca[trig].fillna(False).astype(bool)
        nca["gid"] = nca["game_id_s"].fillna(nca["gid_sh"]).astype(str)
        out["shadow_mapped_rows"] = int(nca["game_id_s"].notna().sum())
        out["shadow_mapping_counts"] = {str(k): int(v) for k, v in mp["method"].value_counts().to_dict().items()}
        out["cells"] = {}
        for trig in TRIGGERS:
            for arm in F3_ARMS:
                side = "yes" if arm.startswith("OVER") else "no"
                lo, hi = (0.35, 0.70) if arm.endswith("35_70") else (0.75, 0.85)
                askarr = pd.to_numeric(nca["ask"], errors="coerce").to_numpy(float)
                mask = (nca["side"].astype(str).str.lower() == side) & nca["is_alt"].fillna(False) \
                       & nca[trig] & np.isfinite(askarr) & (askarr >= lo - 1e-12) & (askarr <= hi + 1e-12)
                sub = nca[mask].copy()
                key = f"{trig}|{arm}"
                if len(sub) == 0:
                    out["cells"][key] = {"n": 0, "n_fill_bid": 0, "insufficient": True}
                    continue
                co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                      "n_dates": int(sub["slate_date"].nunique()),
                      "n_fills_bid": int(pd.to_numeric(sub["fill_bid"], errors="coerce").fillna(0).sum()),
                      "n_fills_1c": int(pd.to_numeric(sub["fill_1c"], errors="coerce").fillna(0).sum())}
                for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                    try:
                        st = MS.cell_stats(sub, lim, fill, B=B_BOOT,
                                           seed=SEED + 15000 + len(out["cells"]) * 11 + (0 if tag == "bid" else 1),
                                           include_date=True)
                    except Exception as e:
                        co[tag] = {"error": str(e)}
                        continue
                    if st is None:
                        continue
                    pt = st["point"]
                    co[tag] = {
                        "point": {kk: pt.get(kk) for kk in ["n", "n_fill", "fill_rate", "y_all", "y_fill",
                                                            "adverse_vs_all", "roi_fill_ceil", "tail_bust_rate"]},
                        "ci_gid": {kk: (st.get("ci_gid") or {}).get(kk) for kk in ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                        "ci_date": {kk: (st.get("ci_date") or {}).get(kk) for kk in ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                        "p_roi_fill_pos_gid": (st.get("ci_gid") or {}).get("p_roi_fill_pos"),
                        "p_roi_fill_pos_date": (st.get("ci_date") or {}).get("p_roi_fill_pos"),
                    }
                out["cells"][key] = co
        log(f"shadow NCAAB total rows={len(nca)} mapped={out['shadow_mapped_rows']} "
            f"dates={len(out['shadow_dates'])} active_cells={sum(1 for c in out['cells'].values() if c.get('n',0)>0)}")
        return out
    except Exception as e:
        out["error"] = str(e)
        return out


# ---------------------------------------------------------------------------
# Frozen evaluator + gates + report
# ---------------------------------------------------------------------------
def run_frozen_eval(primary):
    fsum = {"preds_rows": 0, "variant": VARIANT}
    blind_summary = None
    tmp_paths = [TMP_PREDS, TMP_EVAL, TMP_CLAIM]
    try:
        if primary is None or len(primary) < 40:
            fsum["error"] = f"primary rows {0 if primary is None else len(primary)} < 40"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(primary["hit_yes"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(primary["yes_ask"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(primary["p_model_yes"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": primary["sd"].astype(str).to_numpy(),
            "gid": primary["game_id_s"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", STUDY, "--variant-id", VARIANT,
               "--family", FAMILY, "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss_market", "roi_post_fee",
                    "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0", "n_clusters"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split", "comparisons", "blocks", "notes"]
                                 if k in bj}
            fsum["blind_result"] = (blind_summary or {}).get("result")
            fsum["blind_n"] = (blind_summary or {}).get("n_recomputed")
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in tmp_paths:
            try:
                if os.path.exists(pth):
                    os.unlink(pth)
            except Exception:
                pass
        log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(hist_formal, f3_formal, cov, f3_out, shadow, hist_cells):
    combined = finalize_formal(hist_formal + f3_formal)
    n_hist = len(hist_formal)
    hist_f = combined[:n_hist]
    f3_f = combined[n_hist:]
    by_id = {r["id"]: r for r in combined}
    cov_gate = bool(cov.get("full_f3_coverage_gate", False))

    def prob_pass(fold, trig, band, metric):
        r = by_id.get(f"{fold}|{trig}|{band}|FATIGUE_CORE|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0
                    and ci_g[0] is not None and ci_g[1] is not None and ci_g[1] < 0
                    and ci_d[0] is not None and ci_d[1] is not None and ci_d[1] < 0
                    and r.get("q_bh") is not None and r["q_bh"] <= 0.05)

    def f3_arm_pass(trig, arm):
        c = (f3_out.get("cells") or {}).get(f"{trig}|{arm}", {})
        if len(c) == 0 or c.get("insufficient"):
            return False
        r = by_id.get(f"F3|{trig}|{arm}|roi")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] > 0
                    and ci_g[0] is not None and ci_g[0] > 0
                    and ci_d[0] is not None and ci_d[0] > 0
                    and r.get("q_bh") is not None and r["q_bh"] <= 0.05
                    and (r.get("n") or 0) >= MIN_ROI_N
                    and (r.get("n_dates") or 0) >= 15)

    def f3_taker_pass(trig):
        return any(f3_arm_pass(trig, arm) for arm in F3_ARMS)

    # maker cells: BH across all valid maker ROI p-values, strict date/n_fill gate
    maker_tests = []
    for key, c in (shadow.get("cells") or {}).items():
        if c.get("n", 0) == 0:
            continue
        for tag in ["bid", "bid1c"]:
            blk = c.get(tag) or {}
            pg = blk.get("p_roi_fill_pos_gid")
            pd_ = blk.get("p_roi_fill_pos_date")
            vals = [x for x in [pg, pd_] if x is not None]
            p_raw = float(max(vals)) if vals else 1.0
            pt = blk.get("point") or {}
            maker_tests.append({"cell": key, "tag": tag, "n": c.get("n"),
                                "n_games": c.get("n_games"), "n_dates": c.get("n_dates"),
                                "n_fill": pt.get("n_fill"), "p_raw": p_raw,
                                "ci_gid": (blk.get("ci_gid") or {}).get("roi_fill_ceil"),
                                "ci_date": (blk.get("ci_date") or {}).get("roi_fill_ceil"),
                                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                                "adverse_vs_all": pt.get("adverse_vs_all")})
    qm = bh_adjust([m["p_raw"] for m in maker_tests]) if maker_tests else []
    for m, q in zip(maker_tests, qm):
        m["q_bh"] = None if not np.isfinite(q) else float(q)
    maker_roi_pass = False
    for m in maker_tests:
        cg = m.get("ci_gid") or [None, None]
        cd = m.get("ci_date") or [None, None]
        if (m.get("roi_fill_ceil") is not None and m["roi_fill_ceil"] > 0
                and cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0
                and m.get("q_bh") is not None and m["q_bh"] <= 0.05
                and (m.get("n_dates") or 0) >= 15 and (m.get("n_fill") or 0) >= MIN_ROI_N):
            maker_roi_pass = True
    as_pass = bool(maker_roi_pass and any(
        (m.get("adverse_vs_all") is not None and abs(m["adverse_vs_all"]) < 0.01)
        for m in maker_tests))
    deploy_cells, edge_cells = [], []
    cell_detail = {}
    for trig in TRIGGERS:
        for band, lo, hi in BANDS:
            ok_f1_b = prob_pass("F1", trig, band, "d_brier")
            ok_f1_l = prob_pass("F1", trig, band, "d_ll")
            ok_f2_b = prob_pass("F2", trig, band, "d_brier")
            ok_f2_l = prob_pass("F2", trig, band, "d_ll")
            ok_prob = bool(ok_f1_b and ok_f1_l and ok_f2_b and ok_f2_l)
            ok_f3 = f3_taker_pass(trig) if cov_gate else False
            key = f"{trig}|{band}"
            if ok_prob:
                deploy_cells.append(key)
            if ok_prob and ok_f3:
                edge_cells.append(key)
            cell_detail[key] = {"F1_d_brier": ok_f1_b, "F1_d_ll": ok_f1_l,
                                "F2_d_brier": ok_f2_b, "F2_d_ll": ok_f2_l,
                                "prob_pass": ok_prob, "F3_taker_pass": ok_f3,
                                "F3_arms_pass": [a for a in F3_ARMS if f3_arm_pass(trig, a)]}
    EDGE = bool(len(edge_cells) > 0 and cov_gate)
    DEPLOYABLE_FIX = bool(len(deploy_cells) > 0 or as_pass)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    formal_all = combined
    gate = {
        "coverage_gate": cov_gate,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "verdict": verdict,
        "deploy_cells": deploy_cells,
        "edge_cells": edge_cells,
        "cell_detail": cell_detail,
        "maker_roi_pass": bool(maker_roi_pass),
        "maker_as_pass": bool(as_pass),
        "under_veto_note": ("hard UNDER veto tested as UNDER_NO 35-70 and 75-85 alt arms; "
                            "requires same F1/F2 probability pass + F3 ROI gate"),
        "n_formal_tests": int(len(formal_all)),
        "n_formal_hist": int(len(hist_f)),
        "n_formal_f3": int(len(f3_f)),
        "bh_le_005": int(sum(1 for r in formal_all if (r.get("q_bh") or 1.0) <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal_all if (r.get("q_holm") or 1.0) <= 0.05)),
        "maker_tests": maker_tests,
    }
    return gate, hist_f, f3_f, formal_all


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{xv:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{100.0 * xv:+.{nd}f}%"
    except Exception:
        return str(x)


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{pct(ci[0])}, {pct(ci[1])}]"


def write_reports(result):
    js = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(js, fh, indent=2, allow_nan=False)
    meta = result["hist_meta"]
    cov = result["coverage"]
    f3s = result["f3"]["summary"]
    gate = result["gate"]
    hist_cells = result["hist_cells"]
    creative = result["creative_wf"]
    realask = result["hist_realask"]
    shadow = result["shadow"]
    frozen = result["frozen"]
    by_id = {r["id"]: r for r in result["formal"]}
    L = []
    L.append("# FBQ-500: NCAAB Hidden Locks (IDEA-386) - Post-OT Short-Rest & Both-B2B")
    L.append("")
    L.append("## Verdict")
    L.append(f"- **verdict: {gate['verdict']}** (research only; zero live wiring; no bets).")
    L.append(f"- EDGE flag: {gate['EDGE']}; DEPLOYABLE_FIX flag: {gate['DEPLOYABLE_FIX']}; "
             f"coverage gate: {gate['coverage_gate']}; formal tests: {gate['n_formal_tests']} "
             f"(hist {gate['n_formal_hist']}, F3 {gate['n_formal_f3']}); BH q<=0.05: {gate['bh_le_005']}; "
             f"Holm q<=0.05: {gate['holm_le_005']}.")
    L.append("")
    L.append("## Hypothesis")
    L.append("Extend Exp 323 post-OT short-rest (+1.42 pt OVER) and both-B2B fatigue NCAAB total anomalies to "
             "KXNCAAMBTOTAL alt-OVER (35-70c and 75-85c YES) and hard UNDER veto (NO 35-70c/75-85c), "
             "separating FTA-foul fatigue vs defensive eFG drop-off, strictly vs B1_market_close / real Kalshi asks.")
    L.append("")
    L.append("## Data, split and guardrails")
    L.append(f"- Historical causal dataset: {meta['n_games']:,} NCAAB games with closing lines; seasons "
             f"{meta['seasons']}; dates {meta['date_min']}..{meta['date_max']}; closing over/under odds "
             f"nonnull={fmt(meta['closing_odds_nonnull'], 3)}.")
    L.append(f"- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             f"pre-registered mechanism cutoffs fitted on F1 train fatigue games (n={meta['cutoffs']['n_f1_fatigue']}): "
             f"fta_rate p60={fmt(meta['cutoffs']['fta'], 4)}, fta_allowed p50={fmt(meta['cutoffs']['fta_allowed'], 4)}, "
             f"def_efg p60={fmt(meta['cutoffs']['def_efg'], 4)}.")
    L.append(f"- F3 Dec-2026 real Kalshi asks (ET slate_date via America/New_York; Nov 28-29 excluded; "
             f"spread <= {SPREAD_MAX}; exact ceil taker fee {TAKER_RATE}; DNP excluded; zero translated_main_fair rows).")
    L.append(f"- F3 coverage: quote_time_log files={cov['quote_time_log']['n_files']}, rows={cov['quote_time_log']['rows']:,}, "
             f"unique legs={cov['quote_time_log']['unique_legs']:,}, unique games={cov['quote_time_log']['unique_games']:,}, "
             f"ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
             f"results.jsonl rows={cov['results_jsonl']['n_rows']:,} over {cov['results_jsonl']['unique_settled_dates']} settled ET dates; "
             f"full_f3_coverage_gate={cov['full_f3_coverage_gate']}.")
    L.append(f"- F3 settled KXNCAAMBTOTAL tickers={f3s['total_settled_tickers']:,}, game_keys={f3s['total_game_keys']}, "
             f"mapped tickers={f3s['mapped_tickers']:,}, mapped games={f3s['mapped_games']}, mapped dates={f3s['mapped_dates']}, "
             f"alt tickers={f3s['alt_tickers']:,}, mapping={f3s['mapping_counts_game_keys']}, "
             f"date_match_frac={fmt(f3s['date_match_frac'], 3)}; reference lines={f3s['ref_source_counts']}; "
             f"panel tickers={cov.get('kxncaambtotal_panel', {})} (unsettled/void/DNP excluded).")
    L.append(f"- F3 mapped trigger game/date counts (alt settled): games={f3s['trigger_mapped_game_counts']}, "
             f"dates={f3s['trigger_mapped_date_counts']}; small samples: any_ot_short 23 games/10 dates, "
             f"both_b2b 3 games/2 dates, so the 15-ET-date ROI gate is structurally unreachable for trigger arms.")
    L.append("")
    L.append("## Models and B1_market_close baseline")
    L.append(f"- B1_market_close: closing total line + over/under American-odds de-vig shift + Student-t scale/df "
             f"fit on train fold only; F3 final B1 sigma={fmt(f3s['b1_sigma'], 3)}, df={fmt(f3s['b1_df'], 2)}.")
    for fold, fi in result["hist_fits"].items():
        fi = fi["fold_info"]
        L.append(f"- {fold}: n_train={fi['n_train']:,}, n_test={fi['n_test']:,}, B1 sigma={fmt(fi['b1_sigma'], 3)}, "
                 f"df={fmt(fi['b1_df'], 2)}.")
    core_f1 = result["hist_fits"]["F1"]["fold_info"]["models"]["FATIGUE_CORE"]
    core_f2 = result["hist_fits"]["F2"]["fold_info"]["models"]["FATIGUE_CORE"]
    L.append(f"- FATIGUE_CORE location raw coefficients (pts): F1 intercept={fmt(core_f1['intercept_raw'], 3)}, "
             f"{core_f1['raw_coef']}; F2 intercept={fmt(core_f2['intercept_raw'], 3)}, {core_f2['raw_coef']}; "
             f"F3 final intercept={fmt(f3s['final_model_intercept_raw'].get('FATIGUE_CORE'), 3)}, "
             f"{f3s['final_model_raw_coef'].get('FATIGUE_CORE')}.")
    L.append("- Pre-registered ablations: DRIFT_ONLY (intercept-only), FATIGUE_MECH (mechanism continuous), "
             "T2735U_CREATIVE (creative t2735u PBP/DuckDB candidates + invented interactions).")
    L.append("")
    L.append("## Historical OOS F1/F2 vs B1_market_close (FATIGUE_CORE primary)")
    L.append("| fold | trigger | band | n | d_brier | CI_gid | CI_date | q_bh | d_ll | q_bh_ll |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for fold in ["F1", "F2"]:
        for trig in TRIGGERS:
            for band, _, _ in BANDS:
                c = next((x for x in hist_cells if x["fold"] == fold and x["model"] == "FATIGUE_CORE"
                          and x["trigger"] == trig and x["band"] == band), None)
                if c is None:
                    continue
                rb = by_id.get(f"{fold}|{trig}|{band}|FATIGUE_CORE|d_brier", {})
                rl = by_id.get(f"{fold}|{trig}|{band}|FATIGUE_CORE|d_ll", {})
                L.append(f"| {fold} | {trig} | {band} | {c.get('n')} | {fmt(c.get('d_brier'), 6)} | "
                         f"{fmt_ci((c.get('ci_gid') or {}).get('d_brier'), 6)} | "
                         f"{fmt_ci((c.get('ci_date') or {}).get('d_brier'), 6)} | {fmt(rb.get('q_bh'), 4)} | "
                         f"{fmt(c.get('d_ll'), 6)} | {fmt(rl.get('q_bh'), 4)} |")
    L.append("")
    L.append("### Ablations and mechanism models (F1/F2)")
    L.append("| model | fold | trigger | band | n | d_brier | CI_gid | q_bh | d_ll | q_bh_ll |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for model in ["DRIFT_ONLY", "FATIGUE_MECH", "T2735U_CREATIVE"]:
        for c in hist_cells:
            if c["model"] != model:
                continue
            if model == "T2735U_CREATIVE" and c["trigger"] not in ["any_ot_short", "fatigue_any"]:
                continue
            if model == "DRIFT_ONLY" and c["trigger"] != "fatigue_any":
                continue
            rb = by_id.get(f"{c['fold']}|{c['trigger']}|{c['band']}|{c['model']}|d_brier", {})
            rl = by_id.get(f"{c['fold']}|{c['trigger']}|{c['band']}|{c['model']}|d_ll", {})
            L.append(f"| {model} | {c['fold']} | {c['trigger']} | {c['band']} | {c.get('n')} | "
                     f"{fmt(c.get('d_brier'), 6)} | {fmt_ci((c.get('ci_gid') or {}).get('d_brier'), 6)} | "
                     f"{fmt(rb.get('q_bh'), 4)} | {fmt(c.get('d_ll'), 6)} | {fmt(rl.get('q_bh'), 4)} |")
    L.append("")
    L.append("### Creative t2735u candidate variables (WF univariate, top by p)")
    cred = sorted(creative, key=lambda r: (r.get("p_cons") if r.get("p_cons") is not None else 1.0))
    L.append("| fold | feature | n_high | n_low | delta pts | CI_gid | CI_date | p | q_bh |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in cred[:12]:
        L.append(f"| {r.get('fold')} | {r.get('feature')} | {r.get('n_high')} | {r.get('n_low')} | "
                 f"{fmt(r.get('delta'), 3)} | {fmt_ci(r.get('ci_gid'), 3)} | {fmt_ci(r.get('ci_date'), 3)} | "
                 f"{fmt(r.get('p_cons'), 4)} | {fmt(r.get('q_bh'), 4)} |")
    L.append("")
    L.append("### Historical real-ask sensitivity (main-line book_game_contract ask, 2024-25/2025-26)")
    ra_a = realask.get("audit", {})
    L.append(f"- price_source={ra_a.get('price_source')}; translated_main_fair rows={ra_a.get('translated_main_fair_rows')}; "
             f"consensus_main rows={ra_a.get('consensus_main_rows')}; book_game_contract rows={ra_a.get('ncaab_total_rows')}; "
             f"median ask-fair={fmt(ra_a.get('ask_minus_fair_median'), 4)}; alt_dist values={ra_a.get('alt_dist_values')}; "
             f"note: {ra_a.get('note')}.")
    L.append("| season | side | trigger | n | mean_ask | hit_rate | ROI | CI_gid | CI_date | p_le0 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for c in realask.get("cells", []):
        if c.get("n", 0) == 0:
            continue
        L.append(f"| {c['season']} | {c['side']} | {c['trigger']} | {c['n']} | {fmt(c.get('mean_ask'), 3)} | "
                 f"{fmt(c.get('hit_rate'), 3)} | {pct(c.get('roi'))} | {pct_ci(c.get('ci_gid'))} | "
                 f"{pct_ci(c.get('ci_date'))} | {fmt(c.get('p_le0_cons'), 4)} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi ask taker arms (alt rungs, net of exact ceil fee)")
    L.append("| trigger | arm | n | games | dates | mean_ask | hit_rate | ROI | CI_gid | CI_date | p_le0 | q_bh |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for trig in TRIGGERS:
        for arm in F3_ARMS:
            c = (result["f3"]["cells"]).get(f"{trig}|{arm}", {})
            r = by_id.get(f"F3|{trig}|{arm}|roi", {})
            if c.get("n", 0) == 0:
                L.append(f"| {trig} | {arm} | 0 | 0 | 0 | - | - | - | - | - | - | - |")
                continue
            L.append(f"| {trig} | {arm} | {c['n']} | {c['n_games']} | {c['n_dates']} | {fmt(c.get('mean_ask'), 3)} | "
                     f"{fmt(c.get('hit_rate'), 3)} | {pct(c.get('roi'))} | {pct_ci(c.get('ci_gid'))} | "
                     f"{pct_ci(c.get('ci_date'))} | {fmt(c.get('p_le0_cons'), 4)} | {fmt(r.get('q_bh'), 4)} |")
    L.append(f"- F3 probability diagnostics vs real ask: {f3s['prob_diag']}.")
    fm = frozen.get("metrics", {})
    L.append(f"- Frozen evaluator primary F3 alt panel: rows={frozen.get('preds_rows')}, variant={frozen.get('variant')}, "
             f"n={fm.get('n')}, hit_rate={fmt(fm.get('hit_rate'), 4)}, brier_model={fmt(fm.get('brier_model'), 5)}, "
             f"brier_market={fmt(fm.get('brier_market'), 5)}, log_loss={fmt(fm.get('log_loss'), 5)}, "
             f"roi_post_fee={pct(fm.get('roi_post_fee'))}, "
             f"roi_ci_cluster={pct_ci(fm.get('roi_post_fee_boot95_cluster'))}; "
             f"blind_result={frozen.get('blind_result')}, blind_n={frozen.get('blind_n')}.")
    L.append("")
    L.append("## Maker fill-conditional simulation (shadow_sim.parquet)")
    L.append(f"- shadow NCAAB KXNCAAMBTOTAL rows={shadow.get('shadow_ncaab_total_rows')}, "
             f"dates={len(shadow.get('shadow_dates', []))}, games={shadow.get('shadow_games')}, "
             f"mapped rows={shadow.get('shadow_mapped_rows')}, mapping={shadow.get('shadow_mapping_counts')}; "
             f"maker ROI pass={gate['maker_roi_pass']}, maker AS pass={gate['maker_as_pass']}; note: {shadow.get('note')}.")
    active_mk = [(k, v) for k, v in (shadow.get("cells") or {}).items() if v.get("n", 0) > 0]
    if active_mk:
        mx_n = max(v.get("n", 0) for _, v in active_mk)
        mx_fill = max(max(v.get("n_fills_bid", 0), v.get("n_fills_1c", 0)) for _, v in active_mk)
        mx_dates = max(v.get("n_dates", 0) for _, v in active_mk)
        L.append(f"- Active maker diagnostic cells are tiny (max n={mx_n}, max fills={mx_fill}, max dates={mx_dates}): "
                 f"fill-conditional adverse selection (`adverse_vs_all`) and ROI CIs are wide/undefined; "
                 f"all cells fail the required 15-ET-date and n_fill>=20 gate, so no maker ROI/EDGE claim is made "
                 f"even where a diagnostic bootstrap p-value is small.")
    if active_mk:
        L.append("| cell | n | dates | n_fill_bid | roi_fill_bid | CI_gid | CI_date | adverse_vs_all |")
        L.append("|---|---|---|---|---|---|---|---|")
        for k, v in active_mk[:20]:
            blk = v.get("bid") or {}
            pt = blk.get("point") or {}
            L.append(f"| {k} | {v.get('n')} | {v.get('n_dates')} | {v.get('n_fills_bid')} | "
                     f"{pct(pt.get('roi_fill_ceil'))} | {pct_ci((blk.get('ci_gid') or {}).get('roi_fill_ceil'))} | "
                     f"{pct_ci((blk.get('ci_date') or {}).get('roi_fill_ceil'))} | {fmt(pt.get('adverse_vs_all'), 4)} |")
    else:
        L.append("- No active maker cells with alt-trigger overlap in shadow cache (zero filled rows).")
    L.append("")
    L.append("## Gate detail")
    L.append(f"- Trigger x band primary prob pass: {gate['deploy_cells'] or 'none'}; edge cells: {gate['edge_cells'] or 'none'}.")
    L.append(f"- Per-cell pass flags: {gate['cell_detail']}.")
    L.append(f"- Maker tests (BH within maker diagnostic family): {gate['maker_tests']}.")
    L.append(f"- Hard UNDER veto note: {gate['under_veto_note']}.")
    L.append("")
    L.append("## Artifacts")
    L.append("- Script: `fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.py`")
    L.append("- Metrics: `fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.json`")
    L.append("- Report: `fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.md`")
    L.append("- Shared tools/inputs: `fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py`, "
             "`maker_fill_simulator.py`, `frozen_evaluator.py`, `blind_recompute.py`, "
             "`verify_study_evidence.py`, `fs_parlay_legs.parquet`, `fbq404_work/shadow_sim.parquet`.")
    L.append("- Read-only SQLite not opened; raw prediction temp dumps deleted after frozen/blind evals; "
             "no bets/APIs/secrets/live wiring/git commit/push.")
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_JSON} and {OUT_MD}")


def append_master_summary(result):
    gate = result["gate"]
    cov = result["coverage"]
    f3s = result["f3"]["summary"]
    frozen = result["frozen"]
    fm = frozen.get("metrics", {})
    title = "## FBQ-500 verified summary (2026-12-24)"
    try:
        old = open(MASTER_MD, encoding="utf-8").read()
    except Exception:
        old = ""
    if title in old:
        log("MASTER_FINDINGS already contains FBQ-500 verified summary; skip duplicate append")
        return False
    best_roi = None
    for k, c in (result["f3"]["cells"] or {}).items():
        if c.get("roi") is not None and (best_roi is None or c["roi"] > best_roi[1]):
            best_roi = (k, c["roi"])
    lines = [
        title,
        (f"1. **Verdict:** **{gate['verdict']}** (EDGE={gate['EDGE']}, DEPLOYABLE_FIX={gate['DEPLOYABLE_FIX']}); "
         f"NCAAB post-OT short-rest & both-B2B fatigue -> KXNCAAMBTOTAL alt-OVER 35-70c/75-85c and UNDER veto; "
         f"formal tests={gate['n_formal_tests']} (hist={gate['n_formal_hist']}, F3={gate['n_formal_f3']}), "
         f"BH q<=0.05={gate['bh_le_005']}, Holm q<=0.05={gate['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap."),
        (f"2. **Coverage/guardrails:** F1/F2 real closing lines + de-vig odds vs B1_market_close (zero translated_main_fair; "
         f"book_game_contract sensitivity translated_main_fair={result['hist_realask'].get('audit', {}).get('translated_main_fair_rows')}); "
         f"F3 quote_time_log legs={cov['quote_time_log']['unique_legs']:,} over {cov['quote_time_log']['et_dates']} ET dates "
         f"(results={cov['results_jsonl']['n_rows']:,}), gate={cov['full_f3_coverage_gate']}; "
         f"F3 settled KXNCAAMBTOTAL mapped tickers={f3s['mapped_tickers']:,}/{f3s['total_settled_tickers']:,}, "
         f"games={f3s['mapped_games']}, dates={f3s['mapped_dates']}, alt tickers={f3s['alt_tickers']:,}; Nov 28-29 excluded."),
        (f"3. **F1/F2 OOS vs B1_market_close:** FATIGUE_CORE trigger x band cells passing both metrics both folds "
         f"(clustered 95% CI + BH q<=0.05)={len(gate['deploy_cells'])}; mechanism split triggers "
         f"fta_foul_tilt/def_efg_dropoff tested; creative t2735u candidates WF-tested (univariate); "
         f"ablations DRIFT_ONLY/FATIGUE_MECH/T2735U_CREATIVE included; "
         f"best F3 taker arm={best_roi[0] if best_roi else 'none'} ROI={pct(best_roi[1]) if best_roi else '-'}."),
        (f"4. **F3 Dec-2026 real Kalshi asks:** spread<=0.05, exact ceil taker fee 0.07, DNP excluded; "
         f"taker arms passing both gid/date clusters + 15-date gate={sum(1 for c in gate['cell_detail'].values() if c.get('F3_taker_pass'))}; "
         f"maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
         f"(NCAAB total rows={result['shadow'].get('shadow_ncaab_total_rows')}, dates={len(result['shadow'].get('shadow_dates', []))}<15, "
         f"maker pass={gate['maker_roi_pass']}, AS pass={gate['maker_as_pass']}); "
         f"frozen_evaluator primary F3 alt rows={frozen.get('preds_rows')}, blind={frozen.get('blind_result')}, roi_post_fee={pct(fm.get('roi_post_fee'))}; "
         f"temp prediction dumps deleted."),
        ("5. **Artifacts:** `research/freebuff_runs/fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.py`, "
         "`research/freebuff_runs/fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.json`, "
         "`research/freebuff_runs/fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.md`, this 5-line append; "
         "read-only research only; no SQLite writes/live wiring/API/secrets/bets/git push."),
    ]
    with open(MASTER_MD, "a", encoding="utf-8") as fh:
        if old and not old.endswith("\n"):
            fh.write("\n")
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def guard_no_overwrite():
    rels = [os.path.relpath(OUT_MD, ROOT), os.path.relpath(OUT_JSON, ROOT)]
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch"] + rels,
                           capture_output=True, text=True)
        if r.returncode == 0:
            print("NO_OVERWRITE_GUARD: target report JSON/MD is git-tracked; aborting.", flush=True)
            return False
    except Exception:
        pass
    return True


def main():
    import warnings
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    if not guard_no_overwrite():
        return 1
    gm, sched, tf, hist_meta = build_full_games()
    hist_cells, hist_formal, hist_fits = run_hist_folds(gm)
    creative_wf = run_hist_creative_univariate(gm)
    hist_realask = run_hist_realask(gm)
    coverage, meta = load_f3_coverage_and_panel()
    sched27 = build_sched27(sched, tf, gm, hist_meta["cutoffs"], hist_meta["cutoffs"]["pace_ref"])
    f3_out = run_f3_eval(gm, sched27, meta, hist_meta["cutoffs"])
    shadow = run_shadow_maker(sched27, meta)
    frozen, blind = run_frozen_eval(f3_out["primary"])
    gate, hist_f, f3_f, formal_all = compute_gates(
        hist_formal, f3_out["formal"], coverage, f3_out, shadow, hist_cells)
    result = {
        "study": STUDY, "variant": VARIANT, "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "verdict": gate["verdict"],
        "hist_meta": hist_meta,
        "hist_fits": hist_fits,
        "hist_cells": hist_cells,
        "creative_wf": creative_wf,
        "hist_realask": hist_realask,
        "coverage": coverage,
        "f3": {"summary": f3_out["summary"], "cells": f3_out["cells"]},
        "shadow": shadow,
        "frozen": frozen,
        "blind": blind,
        "gate": gate,
        "formal": formal_all,
    }
    write_reports(result)
    v = subprocess.run(["python3", VERIFY_TOOL, OUT_JSON, "--min-n", "50"], capture_output=True, text=True)
    log("verify_study_evidence exit=%d: %s" % (v.returncode, (v.stdout or v.stderr).strip()[:400]))
    if v.returncode == 0:
        append_master_summary(result)
    print(json.dumps(sanitize({
        "verdict": gate["verdict"], "EDGE": gate["EDGE"], "DEPLOYABLE_FIX": gate["DEPLOYABLE_FIX"],
        "coverage_gate": gate["coverage_gate"], "n_formal": gate["n_formal_tests"],
        "bh_le_005": gate["bh_le_005"], "holm_le_005": gate["holm_le_005"],
        "deploy_cells": gate["deploy_cells"], "edge_cells": gate["edge_cells"],
        "f3_mapped_tickers": f3_out["summary"]["mapped_tickers"],
        "f3_mapped_dates": f3_out["summary"]["mapped_dates"],
        "f3_alt_tickers": f3_out["summary"]["alt_tickers"],
        "primary_panel_rows": f3_out["summary"]["primary_panel_rows"],
        "frozen_blind": frozen.get("blind_result"),
        "shadow_rows": shadow.get("shadow_ncaab_total_rows"),
        "verify_exit": v.returncode,
    }), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
