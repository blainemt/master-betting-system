#!/usr/bin/env python3
"""FBQ-643: Double-ML Orthogonalized Residual Boosting Over logit(B1_market_close):
Removing Market-Priced Collinearity Before Feature Selection.

Research only. Zero live wiring. Reads local parquet/JSONL read-only (DuckDB in-memory).
Writes only under research/freebuff_runs/.

Core design:
  1. Every candidate feature X_j is orthogonalized against logit(market) on the
     training fold only: X_perp = X - E_hat[X | market logit, market logit^2].
  2. Regularized models fit on residuals:
       ORTH_RIDGE  : L2 logistic on [logit_market, X_perp]
       ORTH_LGBM   : LightGBM residual boosting with init_score=logit_market on X_perp
       ORTH_MLP    : MLP on [logit_market, X_perp]
     Ablation:
       RAW_LGBM    : LightGBM on [logit_market, raw X] (no orthogonalization)
  3. Strict head-to-head vs BOTH B1_market_close (real-vig close / real ask) AND
     Kalshi mid across NBA/NHL/NFL/NCAAB F1/F2 (real-vig only, zero translated_main_fair)
     and full 15+ ET slate_date Dec-2026 F3 real Kalshi asks.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.neural_network import MLPClassifier

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-643"
STEM = "fbq643_ml_double_ml_orthogonalized_residual_over_market_logit"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq643_work"

LEGS = HERE / "fs_parlay_legs.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NHL_C = HERE / "fs_nhl_contracts_features.parquet"
FS_NHL_D = HERE / "fs_nhl_dataset.parquet"
FS_NFL_C = HERE / "fs_nfl_contracts_features.parquet"
FS_NFL_D = HERE / "fs_nfl_dataset.parquet"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RESULTS_SV = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

B_BOOT = 2000
SEED = 643001
MIN_N = 50
ET = "America/New_York"
NOV_EXCL = {"11-28", "11-29"}
H29_CUT = 1.0854
NBA_STD_SERIES = ["KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"]
SERIES_TO_NBA_MK = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


def fee_ceil(p):
    if not (math.isfinite(p) and 0 < p < 1):
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_arr(p):
    return np.array([fee_ceil(float(x)) for x in np.asarray(p, float)], dtype=float)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    return " ".join(s.split())


def wilson_lo(k, n, z=1.959963984540054):
    if n <= 0:
        return float("nan")
    p = k / n
    den = 1 + z * z / n
    center = p + z * z / (2 * n)
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return (center - rad) / den


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _code_clusters(vals):
    codes, uniq = pd.factorize(pd.Series(vals).astype(str), sort=False)
    return np.asarray(codes, int), len(uniq)


def score_pair(y, p_mod, p_base, gid, date, seed=SEED, B=B_BOOT):
    y = np.asarray(y, float)
    p_mod = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    p_base = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    bm = (y - p_mod) ** 2
    bb = (y - p_base) ** 2
    lm = -(y * np.log(p_mod) + (1 - y) * np.log(1 - p_mod))
    lb = -(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))
    bdiff = bm - bb
    ldiff = lm - lb
    out = {
        "n": int(len(y)),
        "n_games": int(pd.Series(gid).astype(str).nunique()),
        "n_dates": int(pd.Series(date).astype(str).nunique()),
        "brier_model": float(bm.mean()),
        "brier_base": float(bb.mean()),
        "ll_model": float(lm.mean()),
        "ll_base": float(lb.mean()),
        "delta_brier": float(bdiff.mean()),
        "delta_ll": float(ldiff.mean()),
    }
    for name, codes_raw, off in [("gid", gid, 11), ("date", date, 13)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_brier_{name}"] = [out["delta_brier"], out["delta_brier"]]
            out[f"ci_ll_{name}"] = [out["delta_ll"], out["delta_ll"]]
            out[f"p_brier_{name}"] = 0.5
            out[f"p_ll_{name}"] = 0.5
            continue
        sb = np.bincount(codes, weights=bdiff, minlength=C)
        sl = np.bincount(codes, weights=ldiff, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + off + len(y) % 97)
        idx = rng.integers(0, C, size=(B, C))
        den = np.maximum(cnt[idx].sum(1), 1e-12)
        db = sb[idx].sum(1) / den
        dl = sl[idx].sum(1) / den
        out[f"ci_brier_{name}"] = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
        out[f"ci_ll_{name}"] = [float(np.percentile(dl, 2.5)), float(np.percentile(dl, 97.5))]
        out[f"p_brier_{name}"] = float((np.sum(db >= 0) + 1) / (B + 1))
        out[f"p_ll_{name}"] = float((np.sum(dl >= 0) + 1) / (B + 1))
    out["p_brier"] = float(max(out["p_brier_gid"], out["p_brier_date"]))
    out["p_ll"] = float(max(out["p_ll_gid"], out["p_ll_date"]))
    out["beat_both_brier_ll"] = bool(out["delta_brier"] < 0 and out["delta_ll"] < 0)
    return out


def boot_roi(pnl, cost, gid, date, seed=SEED, B=B_BOOT):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    roi = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else float("nan")
    out = {
        "n": int(len(pnl)),
        "n_games": int(pd.Series(gid).astype(str).nunique()),
        "n_dates": int(pd.Series(date).astype(str).nunique()),
        "roi": roi,
        "mean_pnl": float(pnl.mean()) if len(pnl) else None,
        "total_pnl": float(pnl.sum()),
        "total_cost": float(cost.sum()),
    }
    for name, codes_raw, off in [("gid", gid, 31), ("date", date, 37)]:
        codes, C = _code_clusters(codes_raw)
        if C < 2:
            out[f"ci_roi_{name}"] = [roi, roi]
            out[f"p_roi_{name}"] = 0.5
            continue
        sp = np.bincount(codes, weights=pnl, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + off + len(pnl) % 89)
        idx = rng.integers(0, C, size=(B, C))
        draws = sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
        out[f"ci_roi_{name}"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_roi_{name}"] = float((np.sum(draws <= 0) + 1) / (B + 1))
    out["p_roi"] = float(max(out["p_roi_gid"], out["p_roi_date"]))
    return out


def add_test(tests, **kw):
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("metric", "")
    kw.setdefault("direction", "-")
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("p_raw", None)
    kw.setdefault("n", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


def apply_multiplicity(tests):
    p = np.array([t.get("p_raw") if t.get("p_raw") is not None else np.nan for t in tests], dtype=float)
    qbh = bh_adjust(p)
    pholm = holm_adjust(p)
    for i, t in enumerate(tests):
        t["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        t["p_holm"] = float(pholm[i]) if np.isfinite(pholm[i]) else None
        ok = (t.get("p_raw") is not None and np.isfinite(float(t["p_raw"])) and
              t.get("n") is not None and int(t["n"]) >= MIN_N)
        cg, cd = t.get("ci_gid"), t.get("ci_date")
        if t.get("direction") == "+":
            good = bool(cg is not None and cd is not None and cg[0] is not None and
                        cd[0] is not None and cg[0] > 0 and cd[0] > 0)
        else:
            good = bool(cg is not None and cd is not None and cg[1] is not None and
                        cd[1] is not None and cg[1] < 0 and cd[1] < 0)
        t["pass_bh"] = bool(ok and t["q_bh"] is not None and t["q_bh"] <= 0.05 and good)
        t["pass_holm"] = bool(ok and t["p_holm"] is not None and t["p_holm"] <= 0.05 and good)


# ---------------------------------------------------------------------------
# Double-ML orthogonalization and models
# ---------------------------------------------------------------------------

def fit_orth(train, test, features, market_col="logit_mkt", alpha=1.0):
    m_tr = pd.to_numeric(train[market_col], errors="coerce").to_numpy(float)
    m_te = pd.to_numeric(test[market_col], errors="coerce").to_numpy(float)
    m_tr = np.where(np.isfinite(m_tr), m_tr, 0.0)
    m_te = np.where(np.isfinite(m_te), m_te, 0.0)
    Ztr = np.column_stack([np.ones(len(m_tr)), m_tr, m_tr * m_tr])
    Zte = np.column_stack([np.ones(len(m_te)), m_te, m_te * m_te])
    rz_tr = {}
    rz_te = {}
    r2s = {}
    for f in features:
        x_tr = pd.to_numeric(train[f], errors="coerce").to_numpy(float)
        x_te = pd.to_numeric(test[f], errors="coerce").to_numpy(float)
        x_tr = np.where(np.isfinite(x_tr), x_tr, np.nan)
        x_te = np.where(np.isfinite(x_te), x_te, np.nan)
        med = float(np.nanmedian(x_tr)) if np.isfinite(x_tr).any() else 0.0
        x_tr_i = np.where(np.isfinite(x_tr), x_tr, med)
        x_te_i = np.where(np.isfinite(x_te), x_te, med)
        reg = Ridge(alpha=alpha, fit_intercept=False)
        reg.fit(Ztr, x_tr_i)
        ptr = reg.predict(Ztr)
        pte = reg.predict(Zte)
        res_tr = x_tr_i - ptr
        res_te = x_te_i - pte
        var = float(np.var(x_tr_i))
        r2 = 1.0 - float(np.var(res_tr)) / var if var > 1e-12 else 0.0
        r2s[f] = float(max(0.0, min(1.0, r2)))
        rz_tr[f + "__orth"] = res_tr
        rz_te[f + "__orth"] = res_te
    tr_o = pd.DataFrame(rz_tr)
    te_o = pd.DataFrame(rz_te)
    return tr_o, te_o, r2s


def _select_features(train, test, features):
    out = []
    for f in features:
        if f not in train.columns or f not in test.columns:
            continue
        ctr = float(pd.to_numeric(train[f], errors="coerce").notna().mean())
        cte = float(pd.to_numeric(test[f], errors="coerce").notna().mean())
        if ctr >= 0.30 and cte >= 0.30:
            out.append(f)
    return out


def fit_predict_models(train, test, features, seed=SEED, run_mlp=True):
    feats = _select_features(train, test, features)
    if not feats:
        return {}, [], {}, {"note": "no features passed coverage filter"}
    y_tr = pd.to_numeric(train["y"], errors="coerce").to_numpy(float)
    y_te = pd.to_numeric(test["y"], errors="coerce").to_numpy(float)
    m_tr = pd.to_numeric(train["logit_mkt"], errors="coerce").to_numpy(float)
    m_te = pd.to_numeric(test["logit_mkt"], errors="coerce").to_numpy(float)
    m_tr = np.where(np.isfinite(m_tr), m_tr, 0.0)
    m_te = np.where(np.isfinite(m_te), m_te, 0.0)
    tr_o, te_o, r2s = fit_orth(train, test, feats)
    Xr_tr = tr_o[[f + "__orth" for f in feats]].to_numpy(float)
    Xr_te = te_o[[f + "__orth" for f in feats]].to_numpy(float)
    out = {}
    info = {"features_used": feats, "n_features": len(feats),
            "orth_r2_mean": float(np.mean(list(r2s.values()))) if r2s else None,
            "orth_r2_top": sorted(r2s.items(), key=lambda kv: -kv[1])[:8]}

    # ORTH_RIDGE
    Xtr = np.column_stack([m_tr, Xr_tr])
    Xte = np.column_stack([m_te, Xr_te])
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xtr_s = np.clip((Xtr - mu) / sd, -8, 8)
    Xte_s = np.clip((Xte - mu) / sd, -8, 8)
    if len(np.unique(y_tr)) < 2:
        p = np.full(len(y_te), float(y_tr.mean()) if len(y_tr) else 0.5)
        out["ORTH_RIDGE"] = np.clip(p, 1e-6, 1 - 1e-6)
        out["ORTH_MLP"] = out["ORTH_RIDGE"]
    else:
        clf = LogisticRegression(C=0.5, max_iter=2000, solver="lbfgs")
        clf.fit(Xtr_s, y_tr)
        out["ORTH_RIDGE"] = clf.predict_proba(Xte_s)[:, 1]
        if run_mlp:
            try:
                mlp = MLPClassifier(hidden_layer_sizes=(32, 16), alpha=1e-2, batch_size=512,
                                    learning_rate_init=0.001, max_iter=60, early_stopping=True,
                                    n_iter_no_change=6, validation_fraction=0.1,
                                    random_state=seed)
                mlp.fit(Xtr_s, y_tr)
                out["ORTH_MLP"] = mlp.predict_proba(Xte_s)[:, 1]
            except Exception as e:
                info["mlp_error"] = str(e)
                out["ORTH_MLP"] = out["ORTH_RIDGE"]

    # ORTH_LGBM residual boosting over market logit
    try:
        params = {
            "objective": "binary", "learning_rate": 0.03, "num_leaves": 15,
            "max_depth": 4, "min_data_in_leaf": 300, "feature_fraction": 0.8,
            "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 25.0,
            "verbose": -1, "seed": seed, "num_threads": 2,
        }
        dtr = lgb.Dataset(Xr_tr, label=y_tr, init_score=m_tr, free_raw_data=False)
        booster = lgb.train(params, dtr, num_boost_round=120)
        raw = booster.predict(Xr_te, raw_score=True)
        out["ORTH_LGBM"] = sigmoid(raw + m_te)
    except Exception as e:
        info["lgbm_error"] = str(e)
        out["ORTH_LGBM"] = out["ORTH_RIDGE"]

    # RAW_LGBM ablation (no orthogonalization)
    try:
        X_raw_tr = np.column_stack([m_tr] + [
            np.where(np.isfinite(pd.to_numeric(train[f], errors="coerce").to_numpy(float)),
                     pd.to_numeric(train[f], errors="coerce").to_numpy(float), 0.0) for f in feats])
        X_raw_te = np.column_stack([m_te] + [
            np.where(np.isfinite(pd.to_numeric(test[f], errors="coerce").to_numpy(float)),
                     pd.to_numeric(test[f], errors="coerce").to_numpy(float), 0.0) for f in feats])
        params2 = dict(params)
        dtr2 = lgb.Dataset(X_raw_tr, label=y_tr, free_raw_data=False)
        b2 = lgb.train(params2, dtr2, num_boost_round=120)
        out["RAW_LGBM"] = sigmoid(b2.predict(X_raw_te, raw_score=True))
    except Exception as e:
        info["raw_lgbm_error"] = str(e)
        out["RAW_LGBM"] = out["ORTH_LGBM"]

    for k in list(out):
        out[k] = np.clip(np.asarray(out[k], float), 1e-6, 1 - 1e-6)
    return out, feats, r2s, info


# ---------------------------------------------------------------------------
# Historical panels (real-vig only, zero translated_main_fair)
# ---------------------------------------------------------------------------

def _pmf_over(mu, sd, line):
    mu = np.asarray(mu, float)
    sd = np.asarray(sd, float)
    line = np.asarray(line, float)
    k = np.floor(line)
    out = np.full(len(mu), np.nan)
    for i in range(len(mu)):
        m, s = mu[i], sd[i]
        if not (np.isfinite(m) and np.isfinite(s) and m > 0.02 and s > 0.02):
            continue
        var = s * s
        if var > m * 1.02:
            r = m * m / (var - m)
            p_over = float(nbinom.sf(k[i], r, r / (r + m)))
        else:
            p_over = float(poisson.sf(k[i], m))
        out[i] = p_over
    return out


def load_hist_nba(con):
    q = f"""
    SELECT l.leg_id, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit,
           l.f_mean, l.f_sd, l.f_min_mean, l.f_min_sd, l.f_pct_min24, l.f_pct_min20,
           l.f_prior_over, l.f_rest_days, l.f_b2b, l.f_three_in_four, l.f_travel,
           l.f_tz, l.f_opp_b2b, l.f_pace, l.f_dvp, l.f_blowout_rate, l.f_n_prior,
           l.f_ewm5_stat, l.f_ewm5_usage, l.f_alt_line, l.f_line_vs_modal,
           b.mean_stat, b.sd_stat, b.min_mean, b.min_sd, b.pct_min24, b.pct_min20,
           b.p_min_lt24, b.p_min_lt20, b.prior_over_main, b.rest_days AS b_rest_days,
           b.b2b AS b_b2b, b.three_in_four AS b_three_in_four, b.four_in_six,
           b.travel_miles, b.tz_shift, b.opp_b2b AS b_opp_b2b, b.rest_adv, b.p_pf36,
           b.home, b.nbooks_all, b.open_lead, b.max_span, b.has_move,
           b.prior_hit_yes_1, b.prior_miss_yes_1, b.prior_hit_yes_2, b.prior_hit_yes_3,
           b.z_alt_yes_1, b.z_alt_no_1, b.p_implied_yes_1, b.p_implied_no_1,
           b.alt_line_yes_1, b.alt_line_no_1, b.p_implied_yes_2, b.alt_line_yes_2,
           b.blowout_proxy, b.blowout_sens, b.blowout_rate_prior, b.t_pace, b.ot_pace,
           b.t_net_rtg, b.ot_net_rtg, b.t_blowout_game, b.t_garbage_game,
           b.dvp_posg_pts, b.dvp_posg_reb, b.dvp_posg_ast, b.dvp_posg_tpm,
           b.rating_home, b.rating_away, b.opp_rest_days, b.dvp_stat
    FROM read_parquet('{LEGS}') l
    LEFT JOIN (
        SELECT gid, lower(player) AS player,
               CASE market WHEN 'player_points' THEN 'pts'
                           WHEN 'player_rebounds' THEN 'reb'
                           WHEN 'player_assists' THEN 'ast'
                           WHEN 'player_threes' THEN 'tpm' END AS mk,
               line, mean_stat, sd_stat, min_mean, min_sd, pct_min24, pct_min20,
               p_min_lt24, p_min_lt20, prior_over_main, rest_days, b2b, three_in_four,
               four_in_six, travel_miles, tz_shift, opp_b2b, rest_adv, p_pf36, home,
               nbooks_all, open_lead, max_span, has_move, prior_hit_yes_1,
               prior_miss_yes_1, prior_hit_yes_2, prior_hit_yes_3, z_alt_yes_1,
               z_alt_no_1, p_implied_yes_1, p_implied_no_1, alt_line_yes_1,
               alt_line_no_1, p_implied_yes_2, alt_line_yes_2, blowout_proxy,
               blowout_sens, blowout_rate_prior, t_pace, ot_pace, t_net_rtg, ot_net_rtg,
               t_blowout_game, t_garbage_game, dvp_posg_pts, dvp_posg_reb, dvp_posg_ast,
               dvp_posg_tpm, rating_home, rating_away, opp_rest_days, dvp_stat
        FROM read_parquet('{FS_NBA}')
    ) b ON CAST(l.gid AS VARCHAR)=CAST(b.gid AS VARCHAR) AND lower(l.entity)=b.player
       AND l.market=b.mk AND l.line=b.line
    WHERE l.sport='NBA' AND l.price_source='consensus_main'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    for c in ["line", "ask", "fair", "hit", "f_mean", "f_sd", "f_min_mean", "f_min_sd",
              "f_pct_min24", "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b",
              "f_three_in_four", "f_travel", "f_tz", "f_opp_b2b", "f_pace", "f_dvp",
              "f_blowout_rate", "f_n_prior", "f_ewm5_stat", "f_ewm5_usage", "f_alt_line",
              "f_line_vs_modal", "mean_stat", "sd_stat", "min_mean", "min_sd", "pct_min24",
              "pct_min20", "p_min_lt24", "p_min_lt20", "prior_over_main", "b_rest_days",
              "b_b2b", "b_three_in_four", "four_in_six", "travel_miles", "tz_shift",
              "b_opp_b2b", "rest_adv", "p_pf36", "home", "nbooks_all", "open_lead",
              "max_span", "has_move", "prior_hit_yes_1", "prior_miss_yes_1",
              "prior_hit_yes_2", "prior_hit_yes_3", "z_alt_yes_1", "z_alt_no_1",
              "p_implied_yes_1", "p_implied_no_1", "alt_line_yes_1", "alt_line_no_1",
              "p_implied_yes_2", "alt_line_yes_2", "blowout_proxy", "blowout_sens",
              "blowout_rate_prior", "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg",
              "t_blowout_game", "t_garbage_game", "dvp_posg_pts", "dvp_posg_reb",
              "dvp_posg_ast", "dvp_posg_tpm", "rating_home", "rating_away",
              "opp_rest_days", "dvp_stat"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["fair"].between(1e-6, 1 - 1e-6) & df["ask"].between(1e-6, 1 - 1e-6)]
    df = df.dropna(subset=["fair", "ask", "line", "hit"]).reset_index(drop=True)
    df["y"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    side_up = df["side"].astype(str).str.upper()
    sign = np.where(side_up == "NO", -1.0, 1.0)
    df["side_no"] = (side_up == "NO").astype(float)
    df["logit_mkt"] = logit(df["fair"])
    mean = df["mean_stat"].fillna(df["f_mean"])
    sd = df["sd_stat"].fillna(df["f_sd"])
    df["cushion_hit"] = sign * (mean - df["line"])
    df["z_hit"] = np.where(sd > 1e-6, sign * (mean - df["line"]) / sd, np.nan)
    df["min_cv"] = np.where(df["min_mean"] > 0, df["min_sd"] / df["min_mean"], np.nan)
    df["minrisk_z_hit"] = np.where(df["min_sd"] > 1e-6,
                                   sign * (df["min_mean"] - df["line"]) / df["min_sd"], np.nan)
    df["minrisk_gap"] = df["min_mean"] - mean
    prior_over = df["prior_over_main"].fillna(df["f_prior_over"])
    df["prior_hit"] = np.where(side_up == "NO", 1.0 - prior_over, prior_over)
    df["prior_gap"] = df["prior_hit"] - df["fair"]
    alt_hit_imp = np.where(side_up == "NO", df["p_implied_no_1"], df["p_implied_yes_1"])
    df["alt_implied_hit"] = alt_hit_imp
    df["alt_gap"] = alt_hit_imp - df["fair"]
    df["alt_z"] = np.where(side_up == "NO", df["z_alt_no_1"], df["z_alt_yes_1"])
    den = df["alt_line_yes_2"] - df["alt_line_yes_1"]
    slope_yes = np.where(np.abs(den) > 1e-6,
                         (df["p_implied_yes_2"] - df["p_implied_yes_1"]) / den, np.nan)
    df["ladder_slope"] = sign * slope_yes
    p_over = _pmf_over(mean, sd, df["line"])
    p_hit = np.where(side_up == "NO", 1.0 - p_over, p_over)
    df["logit_pmf"] = logit(p_hit)
    df["logit_pmf_gap"] = df["logit_pmf"] - df["logit_mkt"]
    df["blow_rate"] = df["blowout_rate_prior"].fillna(df["f_blowout_rate"])
    df["blow_z"] = df["blow_rate"] * df["z_hit"]
    df["pace_x_min"] = (df["t_pace"] / 100.0) * (df["min_mean"] / 36.0)
    b2b = df["b_b2b"].fillna(df["f_b2b"])
    tif = df["b_three_in_four"].fillna(df["f_three_in_four"])
    trv = df["travel_miles"].fillna(df["f_travel"])
    df["rest_load"] = 2.0 * b2b.fillna(0) + tif.fillna(0) + trv.fillna(0) / 1000.0
    df["b2b"] = b2b
    df["three_in_four"] = tif
    df["rest_days"] = df["b_rest_days"].fillna(df["f_rest_days"])
    df["ask_gap"] = df["ask"] - df["fair"]
    df["dvp_stat"] = df["dvp_stat"].fillna(df["f_dvp"])
    df["t_pace"] = df["t_pace"].fillna(df["f_pace"])
    df["ewm5_stat"] = df["f_ewm5_stat"]
    df["ewm5_usage"] = df["f_ewm5_usage"]
    df["n_prior"] = df["f_n_prior"].fillna(df["f_n_prior"])
    df["line_vs_modal"] = df["f_line_vs_modal"]
    df["is_pts"] = (df["market"] == "pts").astype(float)
    df["is_reb"] = (df["market"] == "reb").astype(float)
    df["is_ast"] = (df["market"] == "ast").astype(float)
    df["is_tpm"] = (df["market"] == "tpm").astype(float)
    return df


NBA_CANDIDATES = [
    "logit_pmf", "logit_pmf_gap", "cushion_hit", "z_hit", "min_cv", "minrisk_z_hit",
    "minrisk_gap", "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20", "prior_hit",
    "prior_gap", "alt_implied_hit", "alt_gap", "alt_z", "ladder_slope", "blow_z",
    "rest_load", "rest_days", "b2b", "three_in_four", "home", "nbooks_all", "open_lead",
    "max_span", "has_move", "p_pf36", "dvp_stat", "t_pace", "ot_pace", "t_net_rtg",
    "ot_net_rtg", "blowout_proxy", "blowout_sens", "blow_rate", "ewm5_stat", "ewm5_usage",
    "line_vs_modal", "pace_x_min", "is_pts", "is_reb", "is_ast", "is_tpm", "line",
    "side_no", "ask_gap",
]


def load_hist_nhl(con):
    q = f"""
    SELECT l.leg_id, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit,
           l.f_toi, l.f_pp_toi, l.f_pp_share, l.f_shifts, l.f_rate_prior, l.f_rate_prior3,
           l.f_toi_trend, l.f_backup, l.f_close_ml, l.f_close_tot, l.f_team_gf10,
           l.f_team_ga10, l.f_opp_team_gf10, l.f_opp_team_ga10, l.f_rest, l.f_b2b,
           l.f_three_in_four,
           c.pos_D, c.home, c.pp_unit_share_prior, c.pp_unit_prior,
           c.point_rate60_prior, c.point_rate60_prior3, c.sog_rate60_prior,
           c.sog_rate60_prior3, c.goal_rate60_prior, c.assist_rate60_prior, c.ppg_prior,
           c.toi_prior, c.pp_share_prior, c.toi_trend AS c_toi_trend,
           c.pp_share_trend AS c_pp_share_trend, c.pdo10, c.sh10, c.shot_minus_goal,
           c.ppg_for, c.ppg_against, c.travel_km, c.n_prior, c.backup AS c_backup,
           c.b2b AS c_b2b, c.rest AS c_rest, c.three_in_four AS c_three_in_four,
           c.close_p_ml AS c_close_p_ml, c.close_tot AS c_close_tot,
           c.team_gf10 AS c_team_gf10, c.team_ga10 AS c_team_ga10,
           c.opp_team_gf10 AS c_opp_team_gf10, c.opp_team_ga10 AS c_opp_team_ga10
    FROM read_parquet('{LEGS}') l
    LEFT JOIN (
        SELECT gid, lower(player) AS player, market, line, season,
               pos_D, home, pp_unit_share_prior, pp_unit_prior, point_rate60_prior,
               point_rate60_prior3, sog_rate60_prior, sog_rate60_prior3,
               goal_rate60_prior, assist_rate60_prior, ppg_prior, toi_prior,
               pp_share_prior, toi_trend, pp_share_trend, pdo10, sh10, shot_minus_goal,
               ppg_for, ppg_against, travel_km, n_prior, backup, b2b, rest,
               three_in_four, close_p_ml, close_tot, team_gf10, team_ga10,
               opp_team_gf10, opp_team_ga10
        FROM read_parquet('{FS_NHL_C}')
    ) c ON CAST(l.gid AS VARCHAR)=CAST(c.gid AS VARCHAR) AND lower(l.entity)=c.player
       AND l.market=c.market AND l.line=c.line AND l.season=c.season
    WHERE l.sport='NHL' AND l.price_source='book_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    num_cols = [c for c in df.columns if c not in ("leg_id", "season", "date", "gid",
                                                    "entity", "market", "side")]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["fair"].between(1e-6, 1 - 1e-6) & df["ask"].between(1e-6, 1 - 1e-6)]
    df = df.dropna(subset=["fair", "ask", "line", "hit"]).reset_index(drop=True)
    df["y"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    side_up = df["side"].astype(str).str.upper()
    sign = np.where(side_up == "NO", -1.0, 1.0)
    df["side_no"] = (side_up == "NO").astype(float)
    df["logit_mkt"] = logit(df["fair"])
    is_sog = df["market"].str.contains("shot", case=False, na=False)
    rate_prior = np.where(is_sog, df["sog_rate60_prior"], df["point_rate60_prior"])
    rate_prior = np.where(np.isfinite(rate_prior), rate_prior, df["f_rate_prior"])
    rate3 = np.where(is_sog, df["sog_rate60_prior3"], df["point_rate60_prior3"])
    rate3 = np.where(np.isfinite(rate3), rate3, df["f_rate_prior3"])
    toi = df["toi_prior"].fillna(df["f_toi"])
    df["rate_prior"] = rate_prior
    df["rate_prior3"] = rate3
    df["rate_gap"] = rate_prior - rate3
    mu = rate_prior * toi / 60.0
    df["mu"] = mu
    df["cushion_hit"] = sign * (mu - df["line"])
    df["z_hit"] = np.where(mu > 1e-6, sign * (mu - df["line"]) / np.sqrt(np.maximum(mu, 0.25)), np.nan)
    k = np.floor(df["line"].to_numpy(float))
    p_over = np.full(len(df), np.nan)
    for i in range(len(df)):
        m = mu[i]
        if not (np.isfinite(m) and m > 0.02):
            continue
        p_over[i] = float(poisson.sf(k[i], m))
    p_hit = np.where(side_up == "NO", 1.0 - p_over, p_over)
    df["logit_pmf"] = logit(p_hit)
    df["logit_pmf_gap"] = df["logit_pmf"] - df["logit_mkt"]
    toi_prior = df["toi_prior"].fillna(df["f_toi"])
    pp_share = df["pp_share_prior"].fillna(df["f_pp_share"])
    df["toi_load"] = toi_prior * pp_share
    team_gf = df["c_team_gf10"].fillna(df["f_team_gf10"])
    team_ga = df["c_team_ga10"].fillna(df["f_team_ga10"])
    opp_gf = df["c_opp_team_gf10"].fillna(df["f_opp_team_gf10"])
    opp_ga = df["c_opp_team_ga10"].fillna(df["f_opp_team_ga10"])
    df["team_diff"] = (team_gf - team_ga) - (opp_gf - opp_ga)
    df["team_gf10"] = team_gf
    df["team_ga10"] = team_ga
    df["opp_team_gf10"] = opp_gf
    df["opp_team_ga10"] = opp_ga
    df["close_ml"] = df["c_close_p_ml"].fillna(df["f_close_ml"])
    df["close_tot"] = df["c_close_tot"].fillna(df["f_close_tot"])
    df["backup"] = df["c_backup"].fillna(df["f_backup"])
    df["rest"] = df["c_rest"].fillna(df["f_rest"])
    df["b2b"] = df["c_b2b"].fillna(df["f_b2b"])
    df["three_in_four"] = df["c_three_in_four"].fillna(df["f_three_in_four"])
    df["toi_trend"] = df["c_toi_trend"].fillna(df["f_toi_trend"])
    df["pp_share_trend"] = df["c_pp_share_trend"]
    df["pp_share_prior"] = pp_share
    df["toi_prior"] = toi_prior
    df["ask_gap"] = df["ask"] - df["fair"]
    return df


NHL_CANDIDATES = [
    "mu", "cushion_hit", "z_hit", "logit_pmf", "logit_pmf_gap", "toi_load", "team_diff",
    "rate_gap", "rate_prior", "rate_prior3", "pp_unit_share_prior", "pp_unit_prior",
    "ppg_prior", "toi_prior", "pp_share_prior", "toi_trend", "pp_share_trend",
    "goal_rate60_prior", "assist_rate60_prior", "pdo10", "sh10", "shot_minus_goal",
    "ppg_for", "ppg_against", "backup", "rest", "b2b", "three_in_four", "close_ml",
    "close_tot", "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10",
    "travel_km", "home", "pos_D", "line", "side_no", "ask_gap",
]


def load_hist_nfl(con):
    q = f"""
    SELECT l.leg_id, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit,
           l.f_ewm5_stat, l.f_ewm5_usage, l.f_target_share, l.f_wopr,
           l.f_snap, l.f_spread, l.f_total, l.f_implied, l.f_abs_spread, l.f_rest,
           l.f_wind, l.f_temp, l.f_is_qb, l.f_is_rb, l.f_is_wr, l.f_is_te,
           l.f_line_vs_modal, l.f_alt_line, c.route_proxy_ewm5
    FROM read_parquet('{LEGS}') l
    LEFT JOIN (
        SELECT gid, lower(player) AS player, market, line,
               avg(route_proxy_ewm5) AS route_proxy_ewm5
        FROM read_parquet('{FS_NFL_C}')
        GROUP BY 1,2,3,4
    ) c ON CAST(l.gid AS VARCHAR)=CAST(c.gid AS VARCHAR) AND lower(l.entity)=c.player
       AND l.market=c.market AND l.line=c.line
    WHERE l.sport='NFL' AND l.price_source='book_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    for c in df.columns:
        if c not in ("leg_id", "season", "date", "gid", "entity", "market", "side"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["fair"].between(1e-6, 1 - 1e-6) & df["ask"].between(1e-6, 1 - 1e-6)]
    df = df.dropna(subset=["fair", "ask", "line", "hit"]).reset_index(drop=True)
    df["y"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    side_up = df["side"].astype(str).str.upper()
    df["side_no"] = (side_up == "NO").astype(float)
    df["logit_mkt"] = logit(df["fair"])
    df["line_ewm_gap"] = df["line"] - df["f_ewm5_stat"]
    df["ewm5_stat"] = df["f_ewm5_stat"]
    df["ewm5_usage"] = df["f_ewm5_usage"]
    df["usage_gap"] = df["f_ewm5_usage"] - df["f_ewm5_stat"]
    df["target_share"] = df["f_target_share"]
    df["wopr"] = df["f_wopr"]
    df["route"] = pd.to_numeric(df["route_proxy_ewm5"], errors="coerce")
    df["snap"] = df["f_snap"]
    df["route_snap"] = df["route"] * df["f_snap"]
    df["spread"] = df["f_spread"]
    df["total"] = df["f_total"]
    df["implied"] = df["f_implied"]
    df["abs_spread"] = df["f_abs_spread"]
    df["rest"] = df["f_rest"]
    df["rest_short"] = 7.0 - df["f_rest"]
    df["wind"] = df["f_wind"]
    df["temp"] = df["f_temp"]
    df["weather_load"] = (df["f_wind"] ** 2) / 100.0 + np.where(df["f_temp"] < 32, 1.0, 0.0)
    df["is_qb"] = df["f_is_qb"]
    df["is_rb"] = df["f_is_rb"]
    df["is_wr"] = df["f_is_wr"]
    df["is_te"] = df["f_is_te"]
    df["line_vs_modal"] = df["f_line_vs_modal"]
    df["alt_line"] = pd.to_numeric(df["f_alt_line"], errors="coerce")
    df["alt_gap"] = df["alt_line"] - df["line"]
    df["spread_total"] = df["f_abs_spread"] * df["f_total"] / 100.0
    df["implied_vs_spread"] = df["f_implied"] - df["f_total"] / 2.0
    df["ask_gap"] = df["ask"] - df["fair"]
    return df


NFL_CANDIDATES = [
    "line_ewm_gap", "ewm5_stat", "ewm5_usage", "usage_gap", "target_share", "wopr",
    "route", "snap", "route_snap", "spread", "total", "implied", "abs_spread", "rest",
    "rest_short", "wind", "temp", "weather_load", "is_qb", "is_rb", "is_wr", "is_te",
    "line_vs_modal", "spread_total", "implied_vs_spread", "line",
    "side_no", "ask_gap",
]


def load_hist_ncaab(con):
    q = f"""
    SELECT l.leg_id, l.season, l.date, l.gid, l.entity, l.market, l.side, l.line,
           l.ask, l.fair, l.hit, l.f_p_model, l.f_p_market, l.f_early, l.f_min_games,
           l.f_tempo, l.f_pred_tempo, l.f_neutral, l.f_is_conf, l.f_home_games,
           l.f_away_games, l.f_home_cont, l.f_away_cont, l.f_alt_line
    FROM read_parquet('{LEGS}') l
    WHERE l.sport='NCAAB' AND l.price_source='book_game_contract'
      AND l.fair IS NOT NULL AND l.ask IS NOT NULL AND l.hit IS NOT NULL
      AND abs(l.fair - l.ask) > 1e-9
      AND strftime(CAST(l.date AS DATE),'%m-%d') NOT IN ('11-28','11-29')
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    for c in df.columns:
        if c not in ("leg_id", "season", "date", "gid", "entity", "market", "side"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["fair"].between(1e-6, 1 - 1e-6) & df["ask"].between(1e-6, 1 - 1e-6)]
    df = df.dropna(subset=["fair", "ask", "line", "hit"]).reset_index(drop=True)
    df["y"] = df["hit"].astype(float)
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["market"] = df["market"].astype(str)
    side_up = df["side"].astype(str).str.upper()
    df["side_no"] = (side_up == "NO").astype(float)
    df["logit_mkt"] = logit(df["fair"])
    df["line_abs"] = np.abs(df["line"])
    df["ask_gap"] = df["ask"] - df["fair"]
    df["model_gap"] = df["f_p_model"] - df["fair"]
    df["logit_model_gap"] = logit(df["f_p_model"]) - df["logit_mkt"]
    df["tempo_gap"] = np.nan
    df["tempo"] = np.nan
    df["pred_tempo"] = df["f_pred_tempo"]
    df["games_load"] = df["f_home_games"].fillna(0) + df["f_away_games"].fillna(0)
    df["cont_mean"] = 0.5 * (df["f_home_cont"] + df["f_away_cont"])
    df["cont_diff"] = df["f_home_cont"] - df["f_away_cont"]
    df["early"] = df["f_early"]
    df["min_games"] = df["f_min_games"]
    df["neutral"] = df["f_neutral"]
    df["is_conf"] = df["f_is_conf"]
    df["alt_gap"] = df["f_alt_line"] - df["line"]
    df["is_total"] = (df["market"] == "total").astype(float)
    df["is_spread"] = (df["market"] == "spread").astype(float)
    df["is_ml"] = (df["market"] == "moneyline").astype(float)
    return df


NCAAB_CANDIDATES = [
    "logit_model_gap", "model_gap", "pred_tempo", "games_load",
    "cont_mean", "cont_diff", "early", "min_games", "neutral", "is_conf", "alt_gap",
    "line", "line_abs", "side_no", "ask_gap", "is_total", "is_spread", "is_ml",
]


# ---------------------------------------------------------------------------
# F3 real Kalshi panel (ET slate_date, real asks, DNP excluded)
# ---------------------------------------------------------------------------

def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    ticker_meta = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            v = str(r.get("result", "")).lower()
            ticker_meta[tk] = r
            if v in ("yes", "no"):
                res[tk] = v
                counts[v] += 1
            elif v == "scalar":
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    return res, counts, ticker_meta


def audit_f3_coverage(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq643", rd)
    q = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) legs,
           count(DISTINCT t.ticker) tickers,
           count(DISTINCT t.game_key) games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq643 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    """
    g = con.execute(q).fetchdf().to_dict("records")[0]
    q2 = f"""
    SELECT upper(t.sport) sport, count(DISTINCT t.ticker||'|'||t.side) legs,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_fbq643 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    GROUP BY 1 ORDER BY 1
    """
    bys = con.execute(q2).fetchdf().to_dict("records")
    return {
        "global": g,
        "by_sport": bys,
        "gate_15_dates_23k_legs": bool(g["dates"] >= 15 and g["legs"] >= 23000),
    }


def build_f3_panel(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq643", rd)
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_yesno_fbq643 r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
    ),
    snap AS (
      SELECT DISTINCT game_key, upper(sport) AS sport, snapshot_id, snapshot_ts_utc,
             row_number() OVER (PARTITION BY game_key, upper(sport)
                 ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) AS rn
      FROM base
    ),
    picks AS (
      SELECT game_key, sport, snapshot_id, snapshot_ts_utc FROM snap WHERE rn=1
    ),
    snaprows AS (
      SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.line, t.player, t.team,
             t.game_key, t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip, t.bid, t.ask,
             0.5*(t.bid+t.ask) AS mid, t.model_p, t.yes_p_raw, t.main_line_rank,
             t.proj_minutes, t.injury_status, t.game_start_utc, t.volume, t.open_interest,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN picks p ON t.game_key=p.game_key AND upper(t.sport)=p.sport
                  AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0
    )
    SELECT sr.*, r.result
    FROM snaprows sr JOIN res_yesno_fbq643 r USING(ticker)
    """
    df = con.execute(q).fetchdf()
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["series"] = df["series"].astype(str)
    df["y"] = (df["result"].astype(str).str.lower() == df["side"].astype(str).str.lower()).astype(float)
    for c in ["ask", "bid", "mid", "line", "model_p", "minutes_to_tip", "volume", "open_interest"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    df["date"] = df["slate_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["side_no"] = (df["side"] == "no").astype(float)
    df["logit_mkt"] = logit(df["mid"])
    df["ask_gap"] = df["ask"] - df["mid"]
    df = df.dropna(subset=["ask", "bid", "mid"]).reset_index(drop=True)
    return df


def compute_f3_ladder_slope(panel):
    d = panel.copy()
    d["line_f"] = pd.to_numeric(d["line"], errors="coerce")
    d["player"] = d["player"].fillna("").astype(str)
    d["series"] = d["series"].fillna("").astype(str)
    yes = d[d["side"] == "yes"][["snapshot_id", "game_key", "series", "player",
                                 "line_f", "mid"]].rename(columns={"mid": "mid_yes"})
    no = d[d["side"] == "no"][["snapshot_id", "game_key", "series", "player",
                               "line_f", "mid"]].rename(columns={"mid": "mid_no"})
    lv = yes.merge(no, on=["snapshot_id", "game_key", "series", "player", "line_f"], how="outer")
    lv["p_yes"] = np.where(lv["mid_yes"].notna(), lv["mid_yes"], 1.0 - lv["mid_no"])
    lv = lv[lv["p_yes"].notna()].sort_values(
        ["snapshot_id", "game_key", "series", "player", "line_f"])
    grp = lv.groupby(["snapshot_id", "game_key", "series", "player"], sort=False)
    lv["p_prev"] = grp["p_yes"].shift(1)
    lv["l_prev"] = grp["line_f"].shift(1)
    lv["p_next"] = grp["p_yes"].shift(-1)
    lv["l_next"] = grp["line_f"].shift(-1)
    den = (lv["l_next"] - lv["l_prev"]).replace(0, np.nan)
    lv["slope"] = (lv["p_next"] - lv["p_prev"]) / den
    den2 = (lv["line_f"] - lv["l_prev"]).replace(0, np.nan)
    s2 = (lv["p_yes"] - lv["p_prev"]) / den2
    den3 = (lv["l_next"] - lv["line_f"]).replace(0, np.nan)
    s3 = (lv["p_next"] - lv["p_yes"]) / den3
    lv["slope"] = lv["slope"].fillna(s2).fillna(s3).clip(-0.5, 0.5)
    key = lv[["snapshot_id", "game_key", "series", "player", "line_f", "slope"]].drop_duplicates(
        ["snapshot_id", "game_key", "series", "player", "line_f"])
    out = panel.copy()
    out["player"] = out["player"].fillna("").astype(str)
    out["series"] = out["series"].fillna("").astype(str)
    out["line_f"] = pd.to_numeric(out["line"], errors="coerce")
    out = out.merge(key, left_on=["snapshot_id", "game_key", "series", "player", "line_f"],
                    right_on=["snapshot_id", "game_key", "series", "player", "line_f"],
                    how="left", suffixes=("", "_dup"))
    # slope is for YES side; orient by side sign
    out["ladder_slope"] = np.where(out["side"] == "no", -out["slope"], out["slope"])
    return out.drop(columns=["line_f", "slope", "slope_dup"], errors="ignore")


def build_nba_player_prior(con):
    q = f"""
    SELECT player, mk,
           avg(mean_stat) AS mean_stat, avg(sd_stat) AS sd_stat,
           avg(min_mean) AS min_mean, avg(min_sd) AS min_sd,
           avg(pct_min24) AS pct_min24, avg(pct_min20) AS pct_min20,
           avg(p_min_lt24) AS p_min_lt24, avg(p_min_lt20) AS p_min_lt20,
           avg(prior_over_main) AS prior_over_main,
           avg(blowout_rate_prior) AS blow_rate, avg(t_pace) AS t_pace,
           avg(dvp_stat) AS dvp_stat, avg(prior_hit_yes_1) AS prior_hit_yes_1,
           avg(prior_miss_yes_1) AS prior_miss_yes_1, count(*) AS n_prior_rows
    FROM (
      SELECT lower(player) AS player,
             CASE market WHEN 'player_points' THEN 'pts'
                         WHEN 'player_rebounds' THEN 'reb'
                         WHEN 'player_assists' THEN 'ast'
                         WHEN 'player_threes' THEN 'tpm' END AS mk,
             mean_stat, sd_stat, min_mean, min_sd, pct_min24, pct_min20,
             p_min_lt24, p_min_lt20, prior_over_main, blowout_rate_prior, t_pace,
             dvp_stat, prior_hit_yes_1, prior_miss_yes_1
      FROM read_parquet('{FS_NBA}')
      WHERE season='2025-26'
    ) x
    GROUP BY 1, 2
    """
    df = con.execute(q).fetchdf()
    df["player_n"] = df["player"].map(norm_name)
    df["mk"] = df["mk"].astype(str)
    return df.drop(columns=["player"])


def build_nhl_player_prior(con):
    q = f"""
    SELECT lower(player) AS player,
           avg(pp_unit_share_prior) AS pp_unit_share_prior,
           avg(pp_unit_prior) AS pp_unit_prior, avg(ppg_prior) AS ppg_prior,
           avg(toi_prior) AS toi_prior, avg(pp_share_prior) AS pp_share_prior,
           avg(toi_trend) AS toi_trend, avg(pp_share_trend) AS pp_share_trend,
           avg(point_rate60_prior) AS point_rate60_prior,
           avg(point_rate60_prior3) AS point_rate60_prior3,
           avg(goal_rate60_prior) AS goal_rate60_prior,
           avg(assist_rate60_prior) AS assist_rate60_prior,
           avg(pdo10) AS pdo10, avg(sh10) AS sh10,
           avg(shot_minus_goal) AS shot_minus_goal, avg(ppg_for) AS ppg_for,
           avg(ppg_against) AS ppg_against, avg(backup) AS backup,
           avg(rest) AS rest, avg(b2b) AS b2b, avg(three_in_four) AS three_in_four,
           avg(close_p_ml) AS close_ml, avg(close_tot) AS close_tot,
           avg(team_gf10) AS team_gf10, avg(team_ga10) AS team_ga10,
           avg(opp_team_gf10) AS opp_team_gf10, avg(opp_team_ga10) AS opp_team_ga10,
           avg(travel_km) AS travel_km, avg(home) AS home, avg(pos_D) AS pos_D,
           count(*) AS n_prior_rows
    FROM read_parquet('{FS_NHL_C}')
    WHERE season='2025-26' AND market='player_points'
    GROUP BY 1
    """
    df = con.execute(q).fetchdf()
    df["player_n"] = df["player"].map(norm_name)
    return df.drop(columns=["player"])


def add_f3_nba_features(f3, con):
    pri = build_nba_player_prior(con)
    nba = f3[(f3["sport"] == "NBA") & f3["series"].isin(list(SERIES_TO_NBA_MK)) & f3["player"].notna()].copy()
    nba["player_n"] = nba["player"].map(norm_name)
    nba["mk"] = nba["series"].map(SERIES_TO_NBA_MK)
    nba = nba.merge(pri, on=["player_n", "mk"], how="left")
    side_no = nba["side"] == "no"
    sign = np.where(side_no, -1.0, 1.0)
    mean = pd.to_numeric(nba["mean_stat"], errors="coerce")
    sd = pd.to_numeric(nba["sd_stat"], errors="coerce")
    line = pd.to_numeric(nba["line"], errors="coerce")
    nba["cushion_hit"] = sign * (mean - line)
    nba["z_hit"] = np.where(sd > 1e-6, sign * (mean - line) / sd, np.nan)
    nba["min_cv"] = np.where(nba["min_mean"] > 0, nba["min_sd"] / nba["min_mean"], np.nan)
    nba["minrisk_z_hit"] = np.where(nba["min_sd"] > 1e-6,
                                    sign * (nba["min_mean"] - line) / nba["min_sd"], np.nan)
    nba["minrisk_gap"] = nba["min_mean"] - mean
    prior_over = pd.to_numeric(nba["prior_over_main"], errors="coerce")
    nba["prior_hit"] = np.where(side_no, 1.0 - prior_over, prior_over)
    nba["prior_gap"] = nba["prior_hit"] - nba["mid"]
    p_over = _pmf_over(mean, sd, line)
    p_hit = np.where(side_no, 1.0 - p_over, p_over)
    nba["logit_pmf"] = logit(p_hit)
    nba["logit_mkt"] = logit(nba["mid"])
    nba["logit_pmf_gap"] = nba["logit_pmf"] - nba["logit_mkt"]
    nba["blow_z"] = pd.to_numeric(nba["blow_rate"], errors="coerce") * nba["z_hit"]
    nba["pace_x_min"] = (pd.to_numeric(nba["t_pace"], errors="coerce") / 100.0) * (
        pd.to_numeric(nba["min_mean"], errors="coerce") / 36.0)
    nba["rest_load"] = np.nan
    nba["rest_days"] = np.nan
    nba["b2b"] = np.nan
    nba["three_in_four"] = np.nan
    nba["home"] = np.nan
    nba["nbooks_all"] = np.nan
    nba["open_lead"] = np.nan
    nba["max_span"] = np.nan
    nba["has_move"] = np.nan
    nba["p_pf36"] = np.nan
    nba["dvp_stat"] = pd.to_numeric(nba["dvp_stat"], errors="coerce")
    nba["t_pace"] = pd.to_numeric(nba["t_pace"], errors="coerce")
    nba["ot_pace"] = np.nan
    nba["t_net_rtg"] = np.nan
    nba["ot_net_rtg"] = np.nan
    nba["blowout_proxy"] = np.nan
    nba["blowout_sens"] = np.nan
    nba["blow_rate"] = pd.to_numeric(nba["blow_rate"], errors="coerce")
    nba["ewm5_stat"] = np.nan
    nba["ewm5_usage"] = np.nan
    nba["line_vs_modal"] = np.nan
    nba["alt_implied_hit"] = np.nan
    nba["alt_gap"] = np.nan
    nba["alt_z"] = np.nan
    nba["is_pts"] = (nba["mk"] == "pts").astype(float)
    nba["is_reb"] = (nba["mk"] == "reb").astype(float)
    nba["is_ast"] = (nba["mk"] == "ast").astype(float)
    nba["is_tpm"] = (nba["mk"] == "tpm").astype(float)
    nba["line"] = line
    nba["side_no"] = side_no.astype(float)
    nba_total = int(len(nba))
    nba = nba[nba["mean_stat"].notna()].reset_index(drop=True)
    return nba, int(len(nba)), nba_total


def add_f3_nhl_features(f3, con):
    pri = build_nhl_player_prior(con)
    nhl = f3[(f3["sport"] == "NHL") & (f3["series"] == "KXNHLPTS") & f3["player"].notna()].copy()
    nhl["player_n"] = nhl["player"].map(norm_name)
    nhl = nhl.merge(pri, on=["player_n"], how="left")
    side_no = nhl["side"] == "no"
    sign = np.where(side_no, -1.0, 1.0)
    line = pd.to_numeric(nhl["line"], errors="coerce")
    rate_prior = pd.to_numeric(nhl["point_rate60_prior"], errors="coerce")
    rate3 = pd.to_numeric(nhl["point_rate60_prior3"], errors="coerce")
    toi = pd.to_numeric(nhl["toi_prior"], errors="coerce")
    mu = rate_prior * toi / 60.0
    nhl["mu"] = mu
    nhl["cushion_hit"] = sign * (mu - line)
    nhl["z_hit"] = np.where(mu > 1e-6, sign * (mu - line) / np.sqrt(np.maximum(mu, 0.25)), np.nan)
    k = np.floor(line.to_numpy(float))
    p_over = np.full(len(nhl), np.nan)
    mu_arr = mu.to_numpy(float)
    for i in range(len(nhl)):
        m = mu_arr[i]
        if not (np.isfinite(m) and m > 0.02):
            continue
        p_over[i] = float(poisson.sf(k[i], m))
    p_hit = np.where(side_no, 1.0 - p_over, p_over)
    nhl["logit_pmf"] = logit(p_hit)
    nhl["logit_mkt"] = logit(nhl["mid"])
    nhl["logit_pmf_gap"] = nhl["logit_pmf"] - nhl["logit_mkt"]
    nhl["rate_prior"] = rate_prior
    nhl["rate_prior3"] = rate3
    nhl["rate_gap"] = rate_prior - rate3
    nhl["toi_load"] = toi * pd.to_numeric(nhl["pp_share_prior"], errors="coerce")
    team_gf = pd.to_numeric(nhl["team_gf10"], errors="coerce")
    team_ga = pd.to_numeric(nhl["team_ga10"], errors="coerce")
    opp_gf = pd.to_numeric(nhl["opp_team_gf10"], errors="coerce")
    opp_ga = pd.to_numeric(nhl["opp_team_ga10"], errors="coerce")
    nhl["team_diff"] = (team_gf - team_ga) - (opp_gf - opp_ga)
    nhl["line"] = line
    nhl["side_no"] = side_no.astype(float)
    nhl_total = int(len(nhl))
    nhl = nhl[nhl["mu"].notna()].reset_index(drop=True)
    return nhl, int(len(nhl)), nhl_total


# ---------------------------------------------------------------------------
# Historical F1/F2 evaluation
# ---------------------------------------------------------------------------

def eval_historical(panels, tests, out):
    sport_cfg = {
        "NBA": (NBA_CANDIDATES, [("F1", ["2023-24"], "2024-25"),
                                 ("F2", ["2023-24", "2024-25"], "2025-26")]),
        "NHL": (NHL_CANDIDATES, [("F1", ["2023-24"], "2024-25"),
                                 ("F2", ["2023-24", "2024-25"], "2025-26")]),
        "NFL": (NFL_CANDIDATES, [("F1", ["2023-24"], "2024-25"),
                                 ("F2", ["2023-24", "2024-25"], "2025-26")]),
        "NCAAB": (NCAAB_CANDIDATES, [("F1", [], "2024-25"),
                                     ("F2", ["2024-25"], "2025-26")]),
    }
    for sport, (cand, folds) in sport_cfg.items():
        df = panels[sport].copy()
        sd = {
            "rows": int(len(df)),
            "games": int(df["gid"].nunique()) if len(df) else 0,
            "seasons": sorted(df["season"].astype(str).unique().tolist()) if len(df) else [],
            "date_range": [str(df["date"].min()), str(df["date"].max())] if len(df) else None,
            "folds": {},
            "kalshi_mid_available_f1f2": False,
            "kalshi_mid_note": ("Historical 2023-26 real-vig legs carry close fair only; "
                                "quote_time_log Kalshi mid starts 2026-12-03."),
        }
        out["historical"][sport] = sd
        for fname, tr_seasons, te_season in folds:
            if not tr_seasons:
                sd["folds"][fname] = {"available": False,
                                      "reason": "no prior season in local real-vig panel"}
                continue
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            if len(tr) < MIN_N or len(te) < MIN_N:
                sd["folds"][fname] = {"available": False, "reason": "insufficient rows",
                                      "n_train": int(len(tr)), "n_test": int(len(te))}
                continue
            overlap = set(tr["gid"].astype(str)) & set(te["gid"].astype(str))
            if overlap:
                tr = tr[~tr["gid"].astype(str).isin(overlap)].copy()
            fold = {
                "available": True,
                "train_seasons": tr_seasons, "test_season": te_season,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_games": int(tr["gid"].nunique()), "test_games": int(te["gid"].nunique()),
                "gid_overlap": int(len(overlap)),
                "test_dates": int(te["date"].nunique()),
                "test_hit_rate": float(te["y"].mean()),
                "models": {},
            }
            log(f"  hist {sport} {fname}: train={len(tr)} test={len(te)} overlap={len(overlap)}")
            preds, feats, r2s, info = fit_predict_models(
                tr, te, cand, seed=SEED + abs(hash((sport, fname))) % 10000)
            fold["features_used"] = feats
            fold["orth_r2_mean"] = info.get("orth_r2_mean")
            fold["orth_r2_top"] = info.get("orth_r2_top")
            y = te["y"].to_numpy(float)
            base = te["fair"].to_numpy(float)
            gids = te["gid"].astype(str).to_numpy()
            dates = te["date"].astype(str).to_numpy()
            for mname, p in preds.items():
                m = score_pair(y, p, base, gids, dates,
                               seed=SEED + abs(hash((sport, fname, mname))) % 8000)
                fold["models"][mname] = m
                add_test(tests, id=f"HIST|{sport}|{fname}|{mname}|brier",
                         family="hist_f1f2", hypothesis="beats B1_market_close OOS Brier",
                         metric="brier", delta=m["delta_brier"], direction="-",
                         ci_gid=m["ci_brier_gid"], ci_date=m["ci_brier_date"],
                         p_raw=m["p_brier"], n=m["n"],
                         extra={"sport": sport, "fold": fname, "model": mname,
                                "baseline": "B1_market_close",
                                "kalshi_mid_available": False,
                                "delta_ll": m["delta_ll"], "p_ll": m["p_ll"]})
                add_test(tests, id=f"HIST|{sport}|{fname}|{mname}|logloss",
                         family="hist_f1f2", hypothesis="beats B1_market_close OOS log-loss",
                         metric="logloss", delta=m["delta_ll"], direction="-",
                         ci_gid=m["ci_ll_gid"], ci_date=m["ci_ll_date"],
                         p_raw=m["p_ll"], n=m["n"],
                         extra={"sport": sport, "fold": fname, "model": mname,
                                "baseline": "B1_market_close",
                                "kalshi_mid_available": False,
                                "delta_brier": m["delta_brier"], "p_brier": m["p_brier"]})
                log(f"    {sport} {fname} {mname}: n={m['n']} dBrier={m['delta_brier']:+.5f} "
                    f"dLL={m['delta_ll']:+.5f} pB={m['p_brier']:.4f} pL={m['p_ll']:.4f}")
            sd["folds"][fname] = fold


# ---------------------------------------------------------------------------
# F3 evaluation
# ---------------------------------------------------------------------------

def eval_f3(f3, panels, tests, out, con):
    f3_models = out["f3_models"]
    f3_score = out["f3_score"]
    f3_roi = out["f3_roi"]
    f3_pred_frames = out["_f3_pred_frames"]

    # NBA props unified model
    nba_f3, nba_match, nba_total = add_f3_nba_features(f3, con)
    log(f"  F3 NBA props rows={len(nba_f3)} prior_matched={nba_match} total_before_match={nba_total}")
    if len(nba_f3) >= MIN_N:
        tr = panels["NBA"][panels["NBA"]["season"] == "2025-26"].copy()
        te = nba_f3.reset_index(drop=True)
        preds, feats, r2s, info = fit_predict_models(
            tr, te, NBA_CANDIDATES, seed=SEED + 701)
        sp = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_games": int(te["gid"].nunique()),
            "n_dates": int(te["date"].nunique()),
            "date_min": str(te["date"].min()), "date_max": str(te["date"].max()),
            "prior_matched": nba_match, "total_before_match": nba_total,
            "features_used": feats, "orth_r2_mean": info.get("orth_r2_mean"),
            "orth_r2_top": info.get("orth_r2_top"),
            "models": {},
        }
        y = te["y"].to_numpy(float)
        gids = te["gid"].astype(str).to_numpy()
        dates = te["date"].astype(str).to_numpy()
        mid = te["mid"].to_numpy(float)
        ask = te["ask"].to_numpy(float)
        for mname, p in preds.items():
            m_mid = score_pair(y, p, mid, gids, dates, seed=SEED + 710 + len(f3_score))
            m_ask = score_pair(y, p, ask, gids, dates, seed=SEED + 730 + len(f3_score))
            sp["models"][mname] = {
                "vs_Kalshi_mid": m_mid, "vs_B1_real_ask": m_ask,
                "mean_p": float(np.mean(p)), "mean_mid": float(mid.mean()),
                "mean_ask": float(ask.mean()),
            }
            for base_name, mm in [("Kalshi_mid", m_mid), ("B1_real_ask", m_ask)]:
                fam = "f3_score_kalshi_mid" if base_name == "Kalshi_mid" else "f3_score_b1_ask"
                add_test(tests, id=f"F3|NBA|{mname}|{base_name}|brier",
                         family=fam, hypothesis=f"F3 beats {base_name} OOS Brier",
                         metric="brier", delta=mm["delta_brier"], direction="-",
                         ci_gid=mm["ci_brier_gid"], ci_date=mm["ci_brier_date"],
                         p_raw=mm["p_brier"], n=mm["n"],
                         extra={"sport": "NBA", "model": mname, "baseline": base_name,
                                "dates": sp["n_dates"], "dates_ge_15": sp["n_dates"] >= 15,
                                "delta_ll": mm["delta_ll"]})
                add_test(tests, id=f"F3|NBA|{mname}|{base_name}|logloss",
                         family=fam, hypothesis=f"F3 beats {base_name} OOS log-loss",
                         metric="logloss", delta=mm["delta_ll"], direction="-",
                         ci_gid=mm["ci_ll_gid"], ci_date=mm["ci_ll_date"],
                         p_raw=mm["p_ll"], n=mm["n"],
                         extra={"sport": "NBA", "model": mname, "baseline": base_name,
                                "dates": sp["n_dates"], "dates_ge_15": sp["n_dates"] >= 15,
                                "delta_brier": mm["delta_brier"]})
            # taker ROI arms
            fee = fee_arr(ask)
            cost = ask + fee
            for edge_name, edge_thr in [("edge0", 0.0), ("edge1c", 0.01)]:
                mask = (p - cost) >= edge_thr
                n_take = int(mask.sum())
                cell = {"model": mname, "threshold": edge_thr, "n": n_take}
                if n_take >= 30:
                    r = boot_roi(y[mask] - cost[mask], cost[mask], gids[mask], dates[mask],
                                 seed=SEED + 750 + len(f3_roi))
                    cell.update(r)
                    cell["mean_ask"] = float(ask[mask].mean())
                    cell["hit_rate"] = float(y[mask].mean())
                    f3_roi.append({"sport": "NBA", "model": mname, "arm": edge_name, **cell})
                    add_test(tests, id=f"F3_ROI|NBA|{mname}|{edge_name}",
                             family="f3_roi", hypothesis="positive F3 real-ask ceil taker ROI",
                             metric="roi_taker", delta=r["roi"], direction="+",
                             ci_gid=r["ci_roi_gid"], ci_date=r["ci_roi_date"],
                             p_raw=r["p_roi"], n=r["n"],
                             extra={"sport": "NBA", "model": mname, "threshold": edge_thr,
                                    "dates": r["n_dates"], "dates_ge_15": r["n_dates"] >= 15,
                                    "mean_ask": cell["mean_ask"], "hit_rate": cell["hit_rate"]})
                sp.setdefault("roi_arms", []).append(cell)
            # save frame for frozen evaluator (in memory)
            f3_pred_frames.append(te.assign(p_model=p, model_name=mname, sport_key="NBA"))
        f3_models["NBA"] = sp
        f3_score["NBA"] = sp["models"]

    # NHL PTS unified model
    nhl_f3, nhl_match, nhl_total = add_f3_nhl_features(f3, con)
    log(f"  F3 NHL PTS rows={len(nhl_f3)} prior_matched={nhl_match} total_before_match={nhl_total}")
    if len(nhl_f3) >= MIN_N:
        tr = panels["NHL"][(panels["NHL"]["season"] == "2025-26") &
                           (panels["NHL"]["market"] == "player_points")].copy()
        te = nhl_f3.reset_index(drop=True)
        preds, feats, r2s, info = fit_predict_models(
            tr, te, NHL_CANDIDATES, seed=SEED + 801)
        sp = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_games": int(te["gid"].nunique()),
            "n_dates": int(te["date"].nunique()),
            "date_min": str(te["date"].min()), "date_max": str(te["date"].max()),
            "prior_matched": nhl_match, "total_before_match": nhl_total,
            "features_used": feats, "orth_r2_mean": info.get("orth_r2_mean"),
            "orth_r2_top": info.get("orth_r2_top"),
            "models": {}, "roi_arms": [],
        }
        y = te["y"].to_numpy(float)
        gids = te["gid"].astype(str).to_numpy()
        dates = te["date"].astype(str).to_numpy()
        mid = te["mid"].to_numpy(float)
        ask = te["ask"].to_numpy(float)
        for mname, p in preds.items():
            m_mid = score_pair(y, p, mid, gids, dates, seed=SEED + 810 + len(f3_score))
            m_ask = score_pair(y, p, ask, gids, dates, seed=SEED + 830 + len(f3_score))
            sp["models"][mname] = {
                "vs_Kalshi_mid": m_mid, "vs_B1_real_ask": m_ask,
                "mean_p": float(np.mean(p)), "mean_mid": float(mid.mean()),
                "mean_ask": float(ask.mean()),
            }
            for base_name, mm in [("Kalshi_mid", m_mid), ("B1_real_ask", m_ask)]:
                fam = "f3_score_kalshi_mid" if base_name == "Kalshi_mid" else "f3_score_b1_ask"
                add_test(tests, id=f"F3|NHL|{mname}|{base_name}|brier",
                         family=fam, hypothesis=f"F3 beats {base_name} OOS Brier",
                         metric="brier", delta=mm["delta_brier"], direction="-",
                         ci_gid=mm["ci_brier_gid"], ci_date=mm["ci_brier_date"],
                         p_raw=mm["p_brier"], n=mm["n"],
                         extra={"sport": "NHL", "model": mname, "baseline": base_name,
                                "dates": sp["n_dates"], "dates_ge_15": sp["n_dates"] >= 15,
                                "delta_ll": mm["delta_ll"]})
                add_test(tests, id=f"F3|NHL|{mname}|{base_name}|logloss",
                         family=fam, hypothesis=f"F3 beats {base_name} OOS log-loss",
                         metric="logloss", delta=mm["delta_ll"], direction="-",
                         ci_gid=mm["ci_ll_gid"], ci_date=mm["ci_ll_date"],
                         p_raw=mm["p_ll"], n=mm["n"],
                         extra={"sport": "NHL", "model": mname, "baseline": base_name,
                                "dates": sp["n_dates"], "dates_ge_15": sp["n_dates"] >= 15,
                                "delta_brier": mm["delta_brier"]})
            fee = fee_arr(ask)
            cost = ask + fee
            for edge_name, edge_thr in [("edge0", 0.0), ("edge1c", 0.01)]:
                mask = (p - cost) >= edge_thr
                n_take = int(mask.sum())
                cell = {"model": mname, "threshold": edge_thr, "n": n_take}
                if n_take >= 30:
                    r = boot_roi(y[mask] - cost[mask], cost[mask], gids[mask], dates[mask],
                                 seed=SEED + 850 + len(f3_roi))
                    cell.update(r)
                    cell["mean_ask"] = float(ask[mask].mean())
                    cell["hit_rate"] = float(y[mask].mean())
                    f3_roi.append({"sport": "NHL", "model": mname, "arm": edge_name, **cell})
                    add_test(tests, id=f"F3_ROI|NHL|{mname}|{edge_name}",
                             family="f3_roi", hypothesis="positive F3 real-ask ceil taker ROI",
                             metric="roi_taker", delta=r["roi"], direction="+",
                             ci_gid=r["ci_roi_gid"], ci_date=r["ci_roi_date"],
                             p_raw=r["p_roi"], n=r["n"],
                             extra={"sport": "NHL", "model": mname, "threshold": edge_thr,
                                    "dates": r["n_dates"], "dates_ge_15": r["n_dates"] >= 15,
                                    "mean_ask": cell["mean_ask"], "hit_rate": cell["hit_rate"]})
                sp["roi_arms"].append(cell)
            f3_pred_frames.append(te.assign(p_model=p, model_name=mname, sport_key="NHL"))
        f3_models["NHL"] = sp
        f3_score["NHL"] = sp["models"]

    # F3 quote-only coverage summary for NCAAB/NFL (no matched historical feature model)
    out["f3_coverage_by_sport"] = []
    for sp_name in ["NBA", "NHL", "NCAAB", "NFL"]:
        sub = f3[f3["sport"] == sp_name]
        out["f3_coverage_by_sport"].append({
            "sport": sp_name, "rows": int(len(sub)), "games": int(sub["gid"].nunique()),
            "dates": int(sub["date"].nunique()),
            "series": int(sub["series"].nunique()),
        })


# ---------------------------------------------------------------------------
# Maker adverse-selection simulation (diagnostic only: 10 shadow dates < 15)
# ---------------------------------------------------------------------------

def run_maker_sim():
    res = {"available": False}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim_fbq643", str(MAKER_SIM_PY))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        dates = sorted(sh["slate_date"].astype(str).unique().tolist())
        nba = sh[sh["series"].isin(NBA_STD_SERIES)].copy()
        arms = []
        for scope, frame in [("ALL", sh), ("NBA_PROPS", nba)]:
            for band_name, lo, hi in [("ALL", 0.0, 1.0), ("35_95", 0.35, 0.95),
                                      ("80_95", 0.80, 0.95), ("05_20", 0.05, 0.20)]:
                sub = frame[(frame["ask"] >= lo - 1e-9) & (frame["ask"] <= hi + 1e-9)].copy()
                if len(sub) < 30:
                    continue
                for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                               ("bid1c", "L_1c", "fill_1c")]:
                    st = ms.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                                       seed=SEED + len(arms) * 23, include_date=True)
                    if st is None:
                        continue
                    pt = st.get("point", {})
                    bg = st.get("ci_gid", {}) or {}
                    bd = st.get("ci_date", {}) or {}
                    arms.append({
                        "arm": f"SHADOW|{scope}|{band_name}|{tag}",
                        "scope": scope, "band": band_name, "limit": tag,
                        "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                        "fill_rate": pt.get("fill_rate"),
                        "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                        "adverse_vs_all": pt.get("adverse_vs_all"),
                        "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                        "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                        "roi_fill_ceil": pt.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                        "p_roi_fill_pos": bg.get("p_roi_fill_pos"),
                        "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                    })
        res = {
            "available": True,
            "shadow_cache_rows": int(len(sh)),
            "n_shadow_dates": len(dates),
            "shadow_dates": dates,
            "date_min": dates[0] if dates else None,
            "date_max": dates[-1] if dates else None,
            "nba_props_rows": int(len(nba)),
            "arms": arms,
            "maker_claim_allowed": False,
            "diagnostic_only_lt15_dates": len(dates) < 15,
            "note": ("shadow_sim.parquet covers 10 ET dates (<15); maker fill-conditional "
                     "adverse-selection results are diagnostic only and cannot certify a "
                     "maker ROI/EDGE claim."),
        }
    except Exception as e:
        res["error"] = str(e)
    return res


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp files only, deleted after)
# ---------------------------------------------------------------------------

def run_frozen_eval(f3_pred_frames):
    fsum = {"ran": False}
    blind = None
    try:
        WORK.mkdir(exist_ok=True)
        # primary slice: F3 NBA props ORTH_LGBM all matched rows (nearest T-60)
        cand = [d for d in f3_pred_frames if d["sport_key"].iloc[0] == "NBA" and
                d["model_name"].iloc[0] == "ORTH_LGBM"]
        if not cand:
            return fsum, blind
        te = cand[-1].copy()
        te = te[np.isfinite(te["p_model"]) & (te["p_model"] > 0) & (te["p_model"] < 1) &
                np.isfinite(te["ask"]) & (te["ask"] > 0) & (te["ask"] < 1)].copy()
        if len(te) < 50:
            fsum["reason"] = "primary slice <50"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": te["y"].astype(int).to_numpy(),
            "p_market": te["ask"].astype(float).to_numpy(),
            "p_model": te["p_model"].astype(float).to_numpy(),
            "date": te["date"].astype(str).to_numpy(),
            "gid": te["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": te["ticker"].astype(str).to_numpy(),
            "series": te["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "fbq643_f3_primary_preds.csv"
        outj = WORK / "fbq643_frozen_eval.json"
        pdf.to_csv(tmp_csv, index=False)
        variant = "F3_NBA_PROPS_ORTH_LGBM_T60"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq643_double_ml_orth", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj), "--bootstrap", str(B_BOOT)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        fsum = {"ran": True, "primary_slice": "F3 NBA props ORTH_LGBM nearest-T60 all sides",
                "n": int(len(pdf)), "dates": int(te["date"].nunique()),
                "games": int(te["gid"].nunique()),
                "frozen_eval_returncode": int(r.returncode)}
        if outj.exists():
            raw = json.loads(outj.read_text())
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "log_loss", "brier_market", "brier_skill_vs_market",
                    "ece_10bin", "roi_post_fee", "roi_post_fee_boot95_cluster",
                    "p_value_roi_post_fee_le0", "hit_rate",
                    "date_min", "date_max"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if met.get(k) is not None}
            cpath = WORK / "fbq643_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "code": br.returncode,
                    "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
            except Exception:
                bj = {"result": "UNPARSED", "code": br.returncode}
            for k in list(bj.keys()):
                if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                    bj.pop(k, None)
            blind = bj
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        try:
            if WORK.exists():
                for p in WORK.iterdir():
                    try:
                        p.unlink()
                    except Exception:
                        pass
                WORK.rmdir()
        except Exception:
            pass
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


def append_master_summary(summary_text):
    with open(MASTER, "a") as fh:
        fh.write("\n" + summary_text.rstrip() + "\n")


def build_markdown(o):
    g = o.get("gates", {})
    lines = []
    lines.append("# FBQ-643 — Double-ML Orthogonalized Residual Boosting Over logit(B1_market_close)")
    lines.append("")
    lines.append(f"**Verdict: {g.get('verdict')}** (EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')})")
    lines.append("")
    lines.append("Research-only offline study. Zero live wiring. Every candidate feature is orthogonalized "
                 "against logit(market) on the training fold only before fitting ORTH_RIDGE / ORTH_LGBM / "
                 "ORTH_MLP; RAW_LGBM is an un-orthogonalized ablation. B=2000 game- and ET-date-clustered "
                 "bootstrap CIs; BH and Holm multiplicity correction across all formal cells.")
    lines.append("")
    lines.append("## 1. Coverage & guardrail audit")
    cov = o.get("coverage", {})
    hist = o.get("historical", {})
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        sd = hist.get(sp, {})
        lines.append(f"- **{sp} historical real-vig rows**: {sd.get('rows'):,}, games={sd.get('games')}, "
                     f"seasons={sd.get('seasons')}, dates={sd.get('date_range')}.")
    lines.append(f"- `translated_main_fair` rows used in any formal F1/F2 claim: **0** "
                 f"(audited rows present in legs: NBA {cov.get('translated_main_fair_rows_audited', 0):,}, "
                 f"all excluded). NBA uses real-vig `consensus_main`; NHL/NFL use real-vig `book_contract`; "
                 f"NCAAB uses real-vig `book_game_contract`.")
    lines.append(f"- Historical Kalshi mid availability: **{hist.get('NBA', {}).get('kalshi_mid_available_f1f2')}** "
                 f"(quote_time_log starts 2026-12-03; F1/F2 carry close fair only).")
    f3c = cov.get("f3_quote_time_log", {}).get("global", {})
    lines.append(f"- F3 Dec-2026 `quote_time_log` + `results.jsonl` real Kalshi bids/asks "
                 f"(spread<=0.05, pregame, valid, ET `slate_date`): **{f3c.get('legs'):,} ticker-sides**, "
                 f"{f3c.get('tickers'):,} tickers, {f3c.get('games'):,} games, **{f3c.get('dates')} ET dates** "
                 f"({f3c.get('date_min')}..{f3c.get('date_max')}). Gate >=15 dates & >=23k legs: "
                 f"**{cov.get('f3_quote_time_log', {}).get('gate_15_dates_23k_legs')}**.")
    f3p = o.get("f3_panel", {})
    lines.append(f"- F3 nearest-T-60 panel: {f3p.get('rows', 0):,} rows, {f3p.get('games')} games, "
                 f"{f3p.get('dates')} ET dates; by sport {f3p.get('by_sport')}. "
                 f"Scalar/DNP excluded: results `scalar`={cov.get('results_counts', {}).get('scalar')}, "
                 f"`results_scalar_sv` rows={cov.get('scalar_dnp', {}).get('results_scalar_sv_rows')}. "
                 f"ET conversion from UTC timestamps; Nov 28-29 excluded.")
    lines.append(f"- Leakage audit (FBQ-077 provenance): NFL `f_route` (same-game snap_pct * team_pass_rate) "
                 f"excluded and replaced by prior `route_proxy_ewm5`; NCAAB `f_tempo` (same-game) excluded and "
                 f"replaced by pregame `f_pred_tempo`; zero same-game features used in any model.")
    lines.append(f"- `odds_hist.db` read-only audit: opened `?mode=ro` only; tables events/prop_lines "
                 f"are sportsbook prop lines (2023-09..2026-10), not Kalshi mid; no writes.")
    lines.append("")
    lines.append("## 2. Double-ML orthogonalization audit")
    lines.append("| Sport | Fold | Features | Mean R2 X_j ~ poly(logit_mkt) | Top collinear features (R2) |")
    lines.append("|---|---|---:|---:|---|")
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in hist.get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            top = fd.get("orth_r2_top") or []
            tops = ", ".join(f"{k}({v:.2f})" for k, v in top[:1] if v is not None)
            top3 = ", ".join(f"{k}({v:.2f})" for k, v in top[:3])
            lines.append(f"| {sp} | {fname} | {len(fd.get('features_used', []))} | "
                         f"{fd.get('orth_r2_mean', 0):.3f} | {top3} |")
    for sp in ["NBA", "NHL"]:
        fm = o.get("f3_models", {}).get(sp, {})
        if fm:
            top = fm.get("orth_r2_top") or []
            top3 = ", ".join(f"{k}({v:.2f})" for k, v in top[:3])
            lines.append(f"| {sp} | F3_train25-26 | {len(fm.get('features_used', []))} | "
                         f"{fm.get('orth_r2_mean', 0):.3f} | {top3} |")
    lines.append("")
    lines.append("## 3. Historical F1/F2 OOS vs B1_market_close (real-vig close)")
    lines.append("| Sport | Fold | Model | n | Brier delta | LL delta | Brier CI (gid / date) | LL CI (gid / date) | p_Brier | p_LL | q_BH(Brier) |")
    lines.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in hist.get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for mname, m in fd.get("models", {}).items():
                cg = m.get("ci_brier_gid") or [None, None]
                cd = m.get("ci_brier_date") or [None, None]
                lg = m.get("ci_ll_gid") or [None, None]
                ld = m.get("ci_ll_date") or [None, None]
                qb = None
                for t in o.get("formal_tests", []):
                    if t.get("id") == f"HIST|{sp}|{fname}|{mname}|brier":
                        qb = t.get("q_bh")
                lines.append(f"| {sp} | {fname} | {mname} | {m.get('n')} | "
                             f"{m.get('delta_brier'):+.5f} | {m.get('delta_ll'):+.5f} | "
                             f"[{cg[0]:+.5f},{cg[1]:+.5f}] / [{cd[0]:+.5f},{cd[1]:+.5f}] | "
                             f"[{lg[0]:+.5f},{lg[1]:+.5f}] / [{ld[0]:+.5f},{ld[1]:+.5f}] | "
                             f"{m.get('p_brier'):.4f} | {m.get('p_ll'):.4f} | "
                             f"{qb if qb is not None else 'n/a'} |")
    lines.append("")
    lines.append("Negative deltas mean the model beats B1_market_close. NCAAB F1 is not estimable "
                 "(no 2023-24 real-vig NCAAB panel). NFL local real-vig market closes cover 2023-2025 "
                 "three seasons (2020-2022 prop market closes are absent locally), so NFL uses the full "
                 "available multi-season chronological expanding WF F1/F2.")
    lines.append("")
    lines.append("## 4. F3 Dec-2026 real Kalshi asks (nearest T-60, ET slate_date)")
    lines.append("| Sport | Model | n | dates | vs Kalshi mid dBrier (CI) | vs Kalshi mid dLL (CI) | p_Brier | p_LL | vs B1 real ask dBrier (CI) | vs B1 real ask dLL (CI) |")
    lines.append("|---|---|---:|---:|---|---|---:|---:|---|---|")
    for sp in ["NBA", "NHL"]:
        fm = o.get("f3_models", {}).get(sp, {})
        for mname, mm in fm.get("models", {}).items():
            km = mm["vs_Kalshi_mid"]
            ka = mm["vs_B1_real_ask"]
            lines.append(f"| {sp} | {mname} | {km.get('n')} | {fm.get('n_dates')} | "
                         f"{km['delta_brier']:+.5f} ({km['ci_brier_date'][0]:+.5f},{km['ci_brier_date'][1]:+.5f}) | "
                         f"{km['delta_ll']:+.5f} ({km['ci_ll_date'][0]:+.5f},{km['ci_ll_date'][1]:+.5f}) | "
                         f"{km['p_brier']:.4f} | {km['p_ll']:.4f} | "
                         f"{ka['delta_brier']:+.5f} ({ka['ci_brier_date'][0]:+.5f},{ka['ci_brier_date'][1]:+.5f}) | "
                         f"{ka['delta_ll']:+.5f} ({ka['ci_ll_date'][0]:+.5f},{ka['ci_ll_date'][1]:+.5f}) |")
    lines.append("")
    lines.append("## 5. F3 real-ask taker ROI arms (exact ceil fees; H29 1.0854 RFQ cut N/A for singles)")
    lines.append("| Sport | Model | Arm | n | dates | mean ask | hit | ROI | ROI CI (gid / date) | p_ROI |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in o.get("f3_roi", []):
        if r.get("roi") is None:
            lines.append(f"| {r['sport']} | {r['model']} | {r['arm']} | {r.get('n')} | - | - | - | n<30 | - | - |")
            continue
        cg = r.get("ci_roi_gid") or [None, None]
        cd = r.get("ci_roi_date") or [None, None]
        lines.append(f"| {r['sport']} | {r['model']} | {r['arm']} | {r['n']} | {r['n_dates']} | "
                     f"{r.get('mean_ask', 0):.4f} | {r.get('hit_rate', 0):.4f} | {r['roi']:+.5f} | "
                     f"[{cg[0]:+.4f},{cg[1]:+.4f}] / [{cd[0]:+.4f},{cd[1]:+.4f}] | {r.get('p_roi', 0):.4f} |")
    lines.append("")
    lines.append("## 6. Maker adverse-selection simulation (diagnostic only: 10 shadow dates < 15)")
    ms = o.get("maker_sim", {})
    lines.append(f"- shadow_sim.parquet rows={ms.get('shadow_cache_rows')}, dates={ms.get('n_shadow_dates')} "
                 f"({ms.get('date_min')}..{ms.get('date_max')}), NBA props rows={ms.get('nba_props_rows')}; "
                 f"maker_claim_allowed={ms.get('maker_claim_allowed')} (10 < 15 existing shadow dates). "
                 f"Ran via `maker_fill_simulator.py` (strict min ask <= L at bid and bid+1c).")
    lines.append("| Arm | n | n_fill | fill rate | y_all | y_fill | adverse_vs_all | ROI fill ceil [date CI] |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for a in ms.get("arms", []):
        ci = a.get("roi_fill_ceil_ci_date") or [None, None]
        lines.append(f"| {a['arm'].replace('|','/')} | {a.get('n')} | {a.get('n_fill')} | {a.get('fill_rate', 0):.3f} | "
                     f"{a.get('y_all', 0):.3f} | {a.get('y_fill', 0):.3f} | "
                     f"{a.get('adverse_vs_all', 0):+.4f} | "
                     f"{a.get('roi_fill_ceil', 0):+.4f} [{ci[0] if ci[0] is not None else 0:+.4f},"
                     f"{ci[1] if ci[1] is not None else 0:+.4f}] |")
    lines.append("")
    lines.append("## 7. Multiplicity, gates & verdict")
    mult = o.get("multiplicity", {})
    lines.append(f"- Formal tests: {mult.get('n_tests')} (p available {mult.get('n_tested')}); "
                 f"pass BH q<=0.05 with direction+CI: {mult.get('n_pass_bh')}; pass Holm: {mult.get('n_pass_holm')}.")
    lines.append(f"- **Verdict: {g.get('verdict')}** (EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')}).")
    for r in g.get("reasons", []):
        lines.append(f"  - {r}")
    lines.append("")
    lines.append("## 8. Frozen evaluator / blind recompute")
    fe = o.get("frozen_evaluator", {})
    bl = o.get("blind_recompute") or {}
    bl_sum = {k: bl.get(k) for k in ("result", "reproduction_ok", "promotion_edge", "n_recomputed") if k in bl}
    lines.append(f"- Primary F3 slice: {fe.get('primary_slice')}, n={fe.get('n')}, dates={fe.get('dates')}. "
                 f"frozen_evaluator ran={fe.get('ran')}, rc={fe.get('frozen_eval_returncode')}; "
                 f"metrics={json.dumps(sanitize(fe.get('metrics', {})))}; "
                 f"blind_recompute reproduction check={json.dumps(sanitize(bl_sum))} "
                 f"(reproduction check only; not an EDGE promotion).")
    lines.append("")
    lines.append("## Output files")
    lines.append(f"- `research/freebuff_runs/{STEM}.py`")
    lines.append(f"- `research/freebuff_runs/{STEM}.json`")
    lines.append(f"- `research/freebuff_runs/{STEM}.md`")
    lines.append("")
    lines.append("Intermediate prediction dumps were deleted; only compact JSON/MD/script remain. "
                 "No SQLite writes, no live wiring, no API calls, no bets, no secrets printed, no git push.")
    return "\n".join(lines) + "\n"


def main():
    log(f"starting {STUDY}")
    # NO-OVERWRITE GUARD
    for p in [OUT_JSON, OUT_MD, HERE / (STEM + ".py")]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")
    con = duckdb.connect()
    con.execute("set threads=2")
    con.execute("set memory_limit='2GB'")

    res_map, res_counts, ticker_meta = load_results_map()
    log(f"results map: {res_counts}")
    f3_cov = audit_f3_coverage(con, res_map)
    log(f"F3 coverage: {f3_cov['global']} gate={f3_cov['gate_15_dates_23k_legs']}")

    # scalar / DNP audit
    scalar_info = {"results_scalar_rows": res_counts.get("scalar", 0)}
    try:
        sv = [json.loads(l) for l in open(RESULTS_SV) if l.strip()]
        scalar_info["results_scalar_sv_rows"] = len(sv)
        scalar_info["dnp_confirmed"] = sum(
            1 for r in sv if "dnp" in json.dumps(r).lower() or "did not play" in json.dumps(r).lower())
    except Exception as e:
        scalar_info["err"] = str(e)

    # audit translated_main_fair rows
    tmf_n = 0
    try:
        tmf_n = int(con.execute(
            f"select count(*) from read_parquet('{LEGS}') where price_source='translated_main_fair'"
        ).fetchone()[0])
    except Exception:
        pass

    # historical panels
    panels = {
        "NBA": load_hist_nba(con),
        "NHL": load_hist_nhl(con),
        "NFL": load_hist_nfl(con),
        "NCAAB": load_hist_ncaab(con),
    }
    for sp, df in panels.items():
        log(f"hist {sp}: rows={len(df)} seasons={sorted(df['season'].unique()) if len(df) else []}")

    tests = []
    out = {
        "study_id": STUDY,
        "coverage": {
            "results_counts": res_counts,
            "scalar_dnp": scalar_info,
            "translated_main_fair_rows_audited": int(tmf_n),
            "translated_main_fair_rows_used": 0,
            "leakage_audit": {
                "source": "fbq077_leak_free_offset_gbdt_rescore.py SAME_GAME_PROVENANCE",
                "nfl_f_route_same_game": "excluded; replaced by prior route_proxy_ewm5 from fs_nfl_contracts_features",
                "ncaab_f_tempo_same_game": "excluded; replaced by pregame f_pred_tempo",
                "same_game_features_used": 0,
            },
            "f3_quote_time_log": f3_cov,
        },
        "historical": {},
        "f3_models": {},
        "f3_score": {},
        "f3_roi": [],
        "_f3_pred_frames": [],
    }

    eval_historical(panels, tests, out)
    log("historical models done")

    # F3 panel
    f3 = build_f3_panel(con, res_map)
    f3 = compute_f3_ladder_slope(f3)
    f3["date"] = f3["date"].astype(str)
    f3["gid"] = f3["gid"].astype(str)
    out["f3_panel"] = {
        "rows": int(len(f3)), "games": int(f3["gid"].nunique()),
        "dates": int(f3["date"].nunique()),
        "by_sport": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
        "series_count": int(f3["series"].nunique()),
    }
    log(f"F3 T-60 panel: {out['f3_panel']}")

    eval_f3(f3, panels, tests, out, con)
    f3_pred_frames = out.pop("_f3_pred_frames")

    # maker simulation
    maker = run_maker_sim()
    out["maker_sim"] = maker

    # frozen evaluator
    fe, blind = run_frozen_eval(f3_pred_frames)
    out["frozen_evaluator"] = fe
    out["blind_recompute"] = blind

    # multiplicity + gates
    apply_multiplicity(tests)
    out["formal_tests"] = tests
    valid = [t for t in tests if t.get("p_raw") is not None and np.isfinite(float(t["p_raw"]))]
    out["multiplicity"] = {
        "n_tests": len(tests),
        "n_tested": len(valid),
        "n_pass_bh": sum(1 for t in valid if t.get("pass_bh")),
        "n_pass_holm": sum(1 for t in valid if t.get("pass_holm")),
        "families": sorted(set(t.get("family", "") for t in tests)),
    }

    # helper gate checks
    def hist_model_beats_b1(sp, fold, model):
        b = next((t for t in valid if t.get("id") == f"HIST|{sp}|{fold}|{model}|brier"), None)
        l = next((t for t in valid if t.get("id") == f"HIST|{sp}|{fold}|{model}|logloss"), None)
        return bool(b and l and b.get("pass_bh") and l.get("pass_bh"))

    hist_b1_pass = {}
    hist_b1_any = False
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for mname in fd.get("models", {}):
                if mname.startswith("ORTH_") and hist_model_beats_b1(sp, fname, mname):
                    hist_b1_pass[f"{sp}|{fname}|{mname}"] = True
                    hist_b1_any = True
    # F3 score vs Kalshi mid both metrics pass
    f3_mid_pass = []
    for sp in ["NBA", "NHL"]:
        for mname in out["f3_models"].get(sp, {}).get("models", {}):
            b = next((t for t in valid if t.get("id") == f"F3|{sp}|{mname}|Kalshi_mid|brier"), None)
            l = next((t for t in valid if t.get("id") == f"F3|{sp}|{mname}|Kalshi_mid|logloss"), None)
            if b and l and b.get("pass_bh") and l.get("pass_bh"):
                f3_mid_pass.append(f"{sp}|{mname}")
    f3_roi_pass = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh") and
                   (t.get("extra", {}).get("dates", 0) or 0) >= 15]
    f3_roi_pass_any_dates = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh")]

    # strict dual-baseline on F1/F2 requires historical Kalshi mid, which does not exist locally
    hist_dual_ok = False
    strict_f1f2 = bool(hist_dual_ok and hist_b1_any)
    # maker adverse-selection reduction cannot be certified (10 dates < 15)
    maker_as_pass = bool(maker.get("maker_claim_allowed") and
                         any(a.get("adverse_vs_all") is not None and a["adverse_vs_all"] > 0
                             for a in maker.get("arms", [])))
    edge = bool(strict_f1f2 and len(f3_roi_pass) > 0)
    deployable_fix = bool(strict_f1f2 and (len(f3_mid_pass) > 0 or maker_as_pass))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    gates = {
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable_fix,
        "NO_EDGE": verdict == "NO EDGE",
        "verdict": verdict,
        "hist_kalshi_mid_available_f1f2": False,
        "strict_f1f2_dual_baseline_certifiable": hist_dual_ok,
        "hist_b1_beats_any_orth_bh": bool(hist_b1_any),
        "hist_b1_beats_cells": sorted(hist_b1_pass.keys()),
        "f3_score_beats_kalshi_mid_bh": f3_mid_pass,
        "f3_roi_pass_bh_ge15dates": len(f3_roi_pass),
        "f3_roi_pass_bh_any_dates": len(f3_roi_pass_any_dates),
        "maker_claim_allowed": bool(maker.get("maker_claim_allowed")),
        "maker_as_reduction_pass": maker_as_pass,
        "f3_coverage_gate": bool(f3_cov.get("gate_15_dates_23k_legs")),
        "reasons": [
            ("Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be certified: "
             "local historical 2023-26 real-vig legs carry close fair only; Kalshi quote_time_log starts "
             "2026-12-03. This is the same structural gap as FBQ-596/598/600/619/626/629/631."),
            (f"Against B1_market_close alone, orth models with BH q<=0.05 on both Brier and log-loss: "
             f"{sorted(hist_b1_pass.keys()) if hist_b1_pass else 'none'}."),
            (f"F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): "
             f"{f3_mid_pass if f3_mid_pass else 'none'}; F3 taker ROI pass BH with 15+ ET dates: "
             f"{len(f3_roi_pass)}; any dates: {len(f3_roi_pass_any_dates)}."),
            (f"Maker fill-conditional simulation diagnostic only: shadow_sim covers 10 ET dates (<15), "
             f"maker_claim_allowed={maker.get('maker_claim_allowed')}; adverse-selection pricing "
             f"diagnostic is reported separately."),
        ],
    }
    out["gates"] = gates
    # remove bulky feature lists? keep compact
    del f3_pred_frames
    log(f"GATES: {gates['verdict']} | n_tests={len(tests)} pass_bh={out['multiplicity']['n_pass_bh']}")

    # write JSON and MD
    OUT_JSON.write_text(json.dumps(sanitize(out), indent=2))
    OUT_MD.write_text(build_markdown(out))
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

    # 5-line MASTER_FINDINGS summary
    best_hist = None
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for mname, m in fd.get("models", {}).items():
                if best_hist is None or m["delta_brier"] < best_hist[2]:
                    best_hist = (f"{sp}|{fname}|{mname}", m["delta_brier"], m["delta_ll"],
                                 m["p_brier"], m["p_ll"])
    best_f3_mid = None
    for sp in ["NBA", "NHL"]:
        for mname, mm in out["f3_models"].get(sp, {}).get("models", {}).items():
            km = mm["vs_Kalshi_mid"]
            if best_f3_mid is None or km["delta_brier"] < best_f3_mid[2]:
                best_f3_mid = (f"{sp}|{mname}", km["delta_brier"], km["delta_ll"],
                               km["p_brier"], km["p_ll"])
    bh = out["multiplicity"]["n_pass_bh"]
    hm = out["multiplicity"]["n_pass_holm"]
    f3c = f3_cov.get("global", {})
    summary = []
    summary.append("<!-- FBQ-643 verified summary -->")
    summary.append(
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); Double-ML orthogonalized "
        f"residual models (ORTH_RIDGE/ORTH_LGBM/ORTH_MLP) plus RAW_LGBM ablation tested across NBA/NHL/NFL/NCAAB "
        f"F1/F2 and F3; strict dual-baseline F1/F2 pass=False because historical Kalshi mid is absent locally; "
        f"formal tests={len(tests)}, BH<=0.05={bh}, Holm<=0.05={hm}.")
    summary.append(
        f"2. **Coverage:** F1/F2 real-vig rows NBA={len(panels['NBA'])}, NHL={len(panels['NHL'])}, "
        f"NFL={len(panels['NFL'])}, NCAAB={len(panels['NCAAB'])}; translated_main_fair used=0 (audited {int(tmf_n)}); "
        f"F3 real Kalshi legs={f3c.get('legs'):,} across {f3c.get('dates')} ET dates "
        f"(gate15/23k={f3_cov['gate_15_dates_23k_legs']}); T-60 panel rows={out['f3_panel']['rows']:,}; "
        f"scalar/DNP excluded={scalar_info.get('results_scalar_rows')}.")
    summary.append(
        f"3. **Historical vs B1_market_close (best OOS cell):** {best_hist[0]} dBrier={best_hist[1]:+.5f}, "
        f"dLL={best_hist[2]:+.5f}, pBrier={best_hist[3]:.4f}, pLL={best_hist[4]:.4f}; orth models passing BH "
        f"on both metrics={sorted(hist_b1_pass.keys()) if hist_b1_pass else 'none'}; NCAAB F1 not estimable; "
        f"NFL uses 2023-2025 available real-vig seasons (2020-22 market closes absent locally).")
    if best_f3_mid:
        summary.append(
            f"4. **F3 real Kalshi vs mid (best OOS cell):** {best_f3_mid[0]} dBrier={best_f3_mid[1]:+.5f}, "
            f"dLL={best_f3_mid[2]:+.5f}, pBrier={best_f3_mid[3]:.4f}, pLL={best_f3_mid[4]:.4f}; "
            f"F3 mid BH pass={f3_mid_pass if f3_mid_pass else 'none'}; taker ROI arms={len(out['f3_roi'])}, "
            f"BH pass (15+ dates)={len(f3_roi_pass)} (any dates {len(f3_roi_pass_any_dates)}); maker sim "
            f"diagnostic only (10 shadow dates <15, maker_claim_allowed=False).")
    else:
        summary.append("4. **F3 real Kalshi:** no F3 unified model rows estimable.")
    summary.append(
        f"5. **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.py/.json/.md`; B=2000 gid/ET-date clustered "
        f"bootstrap, exact ceil taker fees, H29 1.0854 RFQ cut N/A for singles; frozen_evaluator ran={fe.get('ran')} "
        f"n={fe.get('n')}; blind_recompute_result={(blind or {}).get('result')} (reproduction check only); "
        f"intermediate pred dumps deleted; "
        f"read-only SQLite only (odds_hist.db ?mode=ro audit), zero live wiring/bets/API/secrets/git push.")
    append_master_summary("\n".join(summary))
    log("appended 5-line summary to MASTER_FINDINGS.md")
    log("done")


if __name__ == "__main__":
    main()
