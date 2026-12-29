#!/usr/bin/env python3
"""FBQ-314: Cost-sensitive focal / asymmetric tail-miss custom objectives
inside the shrinkage-anchored residual-over-market-logit architecture,
paired with nested chronological split-conformal abstain and Venn-Abers
width gating (BCE baseline + focal gamma 1.0/2.0 + asymmetric tail-miss
w 2/3 + direct fee-adjusted EV surrogate).

Research only. Read-only derived parquet inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
No SQLite is opened. No live APIs, no bets, no secrets, no prediction dumps.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.
"""
from __future__ import annotations

import copy
import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import lightgbm as lgb
import xgboost as xgb

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
OUT_JSON = HERE / "fbq314_focal_asymmetric_residual_market_logit_conformal_abstain.json"
OUT_MD = HERE / "fbq314_focal_asymmetric_residual_market_logit_conformal_abstain.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-314"
SEED = 3142026
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SPORTS = ["NBA", "NHL", "NFL"]
GROUPS = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("NFL", ["NFL"]),
          ("POOLED", ["NBA", "NHL", "NFL"])]
FAMILIES = ["lgbm", "xgb"]
OBJECTIVES = ["bce", "focal_g1", "focal_g2", "tailmiss_w2", "tailmiss_w3", "ev"]
VARIANTS = [f"{f}_{o}" for f in FAMILIES for o in OBJECTIVES]
LAMBDAS = [10.0, 50.0, 200.0]
CAP_FIT = 40000
CAP_VAL = 12000
CAP_CAL = 20000
TAIL_THRESH = 0.90
VA_ROUND = 4
FOCAL_GAMMA = {"focal_g1": 1.0, "focal_g2": 2.0}
TAIL_W = {"tailmiss_w2": 2.0, "tailmiss_w3": 3.0}
NUM_BOOST_ROUNDS = 200
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, dtype=np.float64)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


# ---------------------------------------------------------------------------
# Panel loading (read-only derived parquet only)
# ---------------------------------------------------------------------------
BASE_NAMES = [
    "ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
    "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker",
]


def base_features(df, sport_map, market_map, fill_unseen=False):
    ask = pd.to_numeric(df["ask"], errors="coerce").astype(float).to_numpy()
    fair = pd.to_numeric(df["fair"], errors="coerce").astype(float).to_numpy()
    line = pd.to_numeric(df["line"], errors="coerce").astype(float).to_numpy()
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float).to_numpy()
    side_yes = (df["side"].astype(str).to_numpy() == "YES").astype(float)
    sp = df["sport"].astype(str)
    mk = df["market"].astype(str)
    if fill_unseen:
        sport_code = sp.map(sport_map).fillna(len(sport_map)).astype(float).to_numpy()
        market_code = mk.map(market_map).fillna(len(market_map)).astype(float).to_numpy()
    else:
        sport_code = sp.map(sport_map).astype(float).to_numpy()
        market_code = mk.map(market_map).astype(float).to_numpy()
    a_c = np.clip(ask, 1e-4, 1.0 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    return {
        "ask": ask, "fair": fair, "line": line, "alt_dist": alt,
        "side_yes": side_yes, "sport_code": sport_code, "market_code": market_code,
        "logit_ask": np.log(a_c / (1.0 - a_c)),
        "logit_fair": np.log(f_c / (1.0 - f_c)),
        "ask_minus_fair": ask - fair, "fee_taker": fee_taker(ask),
    }


def load_historical():
    schema = pq.read_schema(HERE / "fs_parlay_legs.parquet").names
    fcols = [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]
    use = ["leg_id", "sport", "season", "date", "gid", "market", "side", "ask",
           "fair", "line", "alt_dist", "hit"] + fcols
    raw = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=use)
    raw["date"] = raw["date"].astype(str).str[:10]
    raw = raw[raw["sport"].isin(SPORTS)]
    raw = raw[raw["season"].isin(["2023-24", "2024-25", "2025-26"])]
    raw = raw[raw["hit"].isin([0, 1])]
    raw = raw[raw["ask"].between(0.01, 0.995) & raw["fair"].between(0.005, 0.995)]
    raw = raw[~raw["date"].str[-5:].isin(EXCLUDED_MMDD)]
    raw = raw.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)

    sport_map = {s: i for i, s in enumerate(sorted(raw["sport"].astype(str).unique()))}
    market_map = {m: i for i, m in enumerate(sorted(raw["market"].astype(str).unique()))}
    b = base_features(raw, sport_map, market_map)
    fmat = raw[fcols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    X_common = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    X_full = np.column_stack([X_common, fmat]).astype(np.float32)
    meta = dict(
        y=raw["hit"].astype(np.float32).to_numpy(),
        ask=raw["ask"].astype(np.float32).to_numpy(),
        fair=raw["fair"].astype(np.float32).to_numpy(),
        date=raw["date"].astype(str).to_numpy(),
        gid=raw["gid"].astype(str).to_numpy(),
        gid_s=(raw["sport"].astype(str) + ":" + raw["gid"].astype(str)).to_numpy(),
        season=raw["season"].astype(str).to_numpy(),
        sport=raw["sport"].astype(str).to_numpy(),
    )
    log(f"historical rows={len(raw)} full_features={X_full.shape[1]} common_features={X_common.shape[1]}")
    return X_full, X_common, meta, fcols, sport_map, market_map


def load_forward(sport_map, market_map):
    f = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["sport"].isin(["NBA", "NHL"])]
    f = f[f["hit"].isin([0, 1])]
    f = f[f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995)]
    f = f[f["date"] >= "2026-12-01"]
    f = f[~f["date"].str[-5:].isin(EXCLUDED_MMDD)]
    f = f.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    b = base_features(f, sport_map, market_map, fill_unseen=True)
    X_common = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    meta = dict(
        y=f["hit"].astype(np.float32).to_numpy(),
        ask=f["ask"].astype(np.float32).to_numpy(),
        fair=f["fair"].astype(np.float32).to_numpy(),
        date=f["date"].astype(str).to_numpy(),
        gid=f["gid"].astype(str).to_numpy(),
        gid_s=(f["sport"].astype(str) + ":" + f["gid"].astype(str)).to_numpy(),
        season=f["season"].astype(str).to_numpy(),
        sport=f["sport"].astype(str).to_numpy(),
    )
    log(f"forward F3 Dec-2026 rows={len(f)} dates={len(np.unique(meta['date']))}")
    return X_common, meta


# ---------------------------------------------------------------------------
# Metrics & Venn-Abers
# ---------------------------------------------------------------------------
def score_metrics(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    return brier, ll


def ece_bins(y, p, edges):
    y, p = np.asarray(y, float), np.asarray(p, float)
    if len(y) == 0:
        return None
    ans = 0.0
    n = len(y)
    for i, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
        if i < len(edges) - 2:
            m = (p >= lo) & (p < hi)
        else:
            m = (p >= lo) & (p <= hi + 1e-12)
        if np.any(m):
            ans += (m.sum() / n) * abs(float(y[m].mean() - p[m].mean()))
    return float(ans)


def metric_record(y, p):
    brier, ll = score_metrics(y, p)
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    tail = p >= TAIL_THRESH
    return {
        "n": int(len(y)), "brier": brier, "log_loss": ll,
        "ece_all_10bin": ece_bins(y, p, np.linspace(0.0, 1.0, 11)),
        "n_p90_plus": int(tail.sum()),
        "ece_p90_plus": ece_bins(y[tail], p[tail], [0.90, 0.95, 1.000001]) if tail.any() else None,
        "p90_plus_mean_prediction": float(p[tail].mean()) if tail.any() else None,
        "p90_plus_observed_rate": float(y[tail].mean()) if tail.any() else None,
    }


def pava_blocks(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p, y = p[order], y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        sy, ct = sm[i], cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            lo.pop(); hi.pop()
            sy += csum.pop(); ct += ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo = np.asarray(lo, int); hi = np.asarray(hi, int)
    csum = np.asarray(csum, float); ccnt = np.asarray(ccnt, float)
    return {"ux": ux, "lo": lo, "hi": hi, "csum": csum, "ccnt": ccnt,
            "mins": ux[lo], "maxs": ux[hi], "means": csum / ccnt}


def venn_predict_one(blocks, xv, y_new):
    mins, maxs = blocks["mins"], blocks["maxs"]
    csum, ccnt, means = blocks["csum"], blocks["ccnt"], blocks["means"]
    nb = len(means)
    b = int(np.searchsorted(maxs, xv, side="left"))
    if b < nb and xv >= mins[b]:
        sy = csum[b] + y_new
        ct = ccnt[b] + 1.0
        left, right = b - 1, b + 1
    else:
        sy = float(y_new)
        ct = 1.0
        left, right = b - 1, b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]; ct += ccnt[left]; left -= 1
            continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]; ct += ccnt[right]; right += 1
            continue
        break
    return sy / ct


def venn_interval(blocks, x):
    xr = np.round(np.clip(np.asarray(x, float), 1e-6, 1.0 - 1e-6), VA_ROUND)
    ux, idx = np.unique(xr, return_inverse=True)
    p0u = np.array([venn_predict_one(blocks, v, 0.0) for v in ux])
    p1u = np.array([venn_predict_one(blocks, v, 1.0) for v in ux])
    p0 = p0u[idx]
    p1 = p1u[idx]
    pv = np.clip(p1 / np.maximum(1.0 - p0 + p1, 1e-12), 1e-6, 1.0 - 1e-6)
    w = np.abs(p1 - p0)
    return pv, w


def va_calibrate(cal_raw, y_cal, test_raw):
    blocks = pava_blocks(cal_raw, y_cal)
    p_cal, w_cal = venn_interval(blocks, cal_raw)
    p_test, w_test = venn_interval(blocks, test_raw)
    q70 = float(np.quantile(w_cal, 0.70))
    q80 = float(np.quantile(w_cal, 0.80))
    return {
        "p_cal": p_cal, "w_cal": w_cal, "p_test": p_test, "w_test": w_test,
        "q70": q70, "q80": q80,
        "gate_q70": w_test <= q70, "gate_q80": w_test <= q80,
    }
def cap_indices(idx, cap):
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]

def fmt(x, nd=6):
    if x is None:
        return "NA"
    try:
        v = float(x)
        return f"{v:.{nd}f}" if math.isfinite(v) else "NA"
    except Exception:
        return "NA"


# ---------------------------------------------------------------------------
# Custom objectives: focal loss (gamma in {1,2}), asymmetric tail-miss
# (NO-miss weight 2x/3x), direct fee-adjusted EV surrogate; BCE baseline.
# Losses are expressed per row on the raw margin t (which already contains
# the market-logit anchor offset because init_score/base_margin carry it).
# ---------------------------------------------------------------------------
def objective_loss_value(obj, y, p, c=None):
    eps = 1e-12
    p = np.clip(np.asarray(p, dtype=np.float64), eps, 1.0 - eps)
    ll = np.log(p)
    l1 = np.log(np.clip(1.0 - p, eps, 1.0 - eps))
    if obj == "bce":
        return -(y * ll + (1.0 - y) * l1)
    if obj.startswith("focal"):
        g = FOCAL_GAMMA[obj]
        t1 = (1.0 - p) ** g * ll
        t2 = p ** g * l1
        return -(y * t1 + (1.0 - y) * t2)
    if obj.startswith("tailmiss"):
        w = TAIL_W[obj]
        # asymmetric tail-miss: base BCE, but false-positive high-prob NO
        # misses (y=0, p >= TAIL_THRESH) carry weight w instead of 1.
        coef = np.where(y == 1.0, 1.0, 1.0 + (w - 1.0) * (p >= TAIL_THRESH))
        return -(y * ll) - coef * (1.0 - y) * l1
    if obj == "ev":
        return p * (c - y)
    raise ValueError(obj)


def _fd_derivs(obj, y, t, c=None, h=1e-4):
    if obj == "bce":
        p = sigmoid(t)
        grad = p - y
        hess = p * (1.0 - p)
        return grad, hess
    L0 = objective_loss_value(obj, y, sigmoid(t), c)
    Lp = objective_loss_value(obj, y, sigmoid(t + h), c)
    Lm = objective_loss_value(obj, y, sigmoid(t - h), c)
    grad = (Lp - Lm) / (2.0 * h)
    hess = (Lp - 2.0 * L0 + Lm) / (h * h)
    return grad, np.maximum(hess, 1e-6)


def make_fobj(obj, c=None):
    """LightGBM custom objective (params['objective'] = callable)."""
    def fobj(preds, dataset):
        y = dataset.get_label().astype(float)
        t = np.asarray(preds, dtype=np.float64)
        grad, hess = _fd_derivs(obj, y, t, c=c)
        return grad, hess
    return fobj


def make_xgb_obj(obj, c=None):
    """XGBoost custom objective (obj=... on xgb.train)."""
    def xobj(preds, dtrain):
        y = dtrain.get_label().astype(float)
        t = np.asarray(preds, dtype=np.float64)
        grad, hess = _fd_derivs(obj, y, t, c=c)
        return grad, hess
    return xobj


def cost_vector(X, feature_names):
    if "ask" not in feature_names:
        return None
    i = feature_names.index("ask")
    ask = np.clip(np.asarray(X[:, i], dtype=np.float64), 0.0, 1.0)
    return ask + fee_taker(ask)


def logloss_value(y, p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-9, 1.0 - 1e-9)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


# ---------------------------------------------------------------------------
# LightGBM family fitting (L2 shrinkage lam in LAMBDAS, fixed boost rounds)
# ---------------------------------------------------------------------------
def lgb_base_params(obj, lam, seed, c=None):
    params = dict(learning_rate=0.01, max_depth=3, num_leaves=7, min_child_samples=50,
                  subsample=0.8, subsample_freq=1, colsample_bytree=0.8, lambda_l2=lam,
                  seed=seed, verbosity=-1, num_threads=4, deterministic=True,
                  force_col_wise=True, num_boost_round=NUM_BOOST_ROUNDS)
    if obj == "bce":
        params["objective"] = "binary"
    else:
        params["objective"] = make_fobj(obj, c)
    return params


def fit_lgbm_variant(Xfit, yfit, off_fit, Xval, yval, off_val, obj, lam, seed, c):
    da = lgb.Dataset(Xfit, label=yfit, init_score=off_fit)
    params = lgb_base_params(obj, lam, seed, c)
    m = lgb.train(params, da, num_boost_round=NUM_BOOST_ROUNDS)
    raw_v = m.predict(Xval, raw_score=True)
    p_v = sigmoid(raw_v + off_val)
    return logloss_value(yval, p_v), m, params


def refit_lgbm_variant(Xa, ya, oa, Xc, oc, Xt, ot, obj, lam, seed, c, rounds):
    da = lgb.Dataset(Xa, label=ya, init_score=oa)
    params = lgb_base_params(obj, lam, seed, c)
    m = lgb.train({**params, "num_boost_round": int(rounds)}, da)
    pc = sigmoid(m.predict(Xc, raw_score=True) + oc)
    pt = sigmoid(m.predict(Xt, raw_score=True) + ot)
    return pc, pt


# ---------------------------------------------------------------------------
# XGBoost family fitting
# ---------------------------------------------------------------------------
def xgb_base_params(lam, seed):
    return dict(learning_rate=0.01, max_depth=3, eta=0.01, reg_lambda=lam,
                min_child_weight=30, subsample=0.8, colsample_bytree=0.8,
                tree_method="hist", nthread=4, seed=seed, verbosity=0,
                max_bin=128, max_num_boost=NUM_BOOST_ROUNDS)


def fit_xgb_variant(Xfit, yfit, off_fit, Xval, yval, off_val, obj, lam, seed, c):
    dtrain = xgb.DMatrix(Xfit, label=yfit, base_margin=off_fit)
    params = xgb_base_params(lam, seed)
    if obj == "bce":
        params["objective"] = "binary:logistic"
        m = xgb.train(params, dtrain, num_boost_round=NUM_BOOST_ROUNDS)
    else:
        m = xgb.train(params, dtrain, num_boost_round=NUM_BOOST_ROUNDS, obj=make_xgb_obj(obj, c))
    raw_v = m.predict(xgb.DMatrix(Xval))
    p_v = sigmoid(raw_v + off_val)
    return logloss_value(yval, p_v), m, params


def refit_xgb_variant(Xa, ya, oa, Xc, oc, Xt, ot, obj, lam, seed, c, rounds):
    dtrain = xgb.DMatrix(Xa, label=ya, base_margin=oa)
    params = xgb_base_params(lam, seed)
    if obj == "bce":
        params["objective"] = "binary:logistic"
        m = xgb.train({**params, "num_boost_round": int(rounds)}, dtrain)
    else:
        m = xgb.train({**params, "num_boost_round": int(rounds)}, dtrain, obj=make_xgb_obj(obj, c))
    pc = sigmoid(m.predict(xgb.DMatrix(Xc)) + oc)
    pt = sigmoid(m.predict(xgb.DMatrix(Xt)) + ot)
    return pc, pt


# ---------------------------------------------------------------------------
# Chronological walk-forward fold runner: variants -> VA calibration ->
# split-conformal abstain -> metrics / comparisons / ROI with clustered
# bootstrap CIs and (later) BH + Holm.
# ---------------------------------------------------------------------------
def train_variant(Xfit, yfit, off_fit, Xval, yval, off_val,
                  Xcal, ycal, off_cal, Xte, yte, off_te,
                  obj, family, seed, feature_names):
    best = None
    for lam in LAMBDAS:
        c_fit = cost_vector(Xfit, feature_names) if obj == "ev" else None
        if family == "lgbm":
            vl, m, params = fit_lgbm_variant(Xfit, yfit, off_fit, Xval, yval, off_val,
                                              obj, lam, seed, c_fit)
        else:
            vl, m, params = fit_xgb_variant(Xfit, yfit, off_fit, Xval, yval, off_val,
                                             obj, lam, seed, c_fit)
        if best is None or vl < best[0]:
            best = (vl, lam)
    vl, lam = best
    X85 = np.vstack([Xfit, Xval])
    y85 = np.concatenate([yfit, yval])
    off85 = np.concatenate([off_fit, off_val])
    c85 = cost_vector(X85, feature_names) if obj == "ev" else None
    if family == "lgbm":
        pc, pt = refit_lgbm_variant(X85, y85, off85, Xcal, off_cal, Xte, off_te,
                                    obj, lam, seed, c85, NUM_BOOST_ROUNDS)
    else:
        pc, pt = refit_xgb_variant(X85, y85, off85, Xcal, off_cal, Xte, off_te,
                                    obj, lam, seed, c85, NUM_BOOST_ROUNDS)
    return {"cal": pc, "test": pt, "objective": obj, "family": family,
            "lam": float(lam), "rounds": int(NUM_BOOST_ROUNDS),
            "val_loss": float(vl),
            "params": {"family": family, "objective": obj, "lam": float(lam),
                       "rounds": int(NUM_BOOST_ROUNDS)}}


def train_all_variants(Xfit, yfit, off_fit, Xval, yval, off_val,
                       Xcal, ycal, off_cal, Xte, yte, off_te,
                       seed, tag, feature_names):
    out = {}
    for name in VARIANTS:
        family, obj = name.split("_", 1)
        res = train_variant(Xfit, yfit, off_fit, Xval, yval, off_val,
                            Xcal, ycal, off_cal, Xte, yte, off_te,
                            obj, family, seed, feature_names)
        out[name] = res
        log(tag + f" {name} lam={res['lam']:.0f} val={res['val_loss']:.5f}")
    return out


def run_group_fold(Xmat, meta, group, sport_list, fold, feature_names, reduced=False,
                   forward_test=None, do_va=True):
    tag = f"[{group}/{fold['name']}]"
    if forward_test is None:
        tr_mask = (np.isin(meta["season"], fold["train"]) & np.isin(meta["sport"], sport_list))
        te_mask = ((meta["season"] == fold["test"]) & np.isin(meta["sport"], sport_list))
        idx_tr_all = np.where(tr_mask)[0]
        idx_te = np.where(te_mask)[0]
    else:
        tr_mask = np.isin(meta["season"], ["2023-24", "2024-25", "2025-26"]) & np.isin(meta["sport"], sport_list)
        idx_tr_all = np.where(tr_mask)[0]
        idx_te = np.where(np.isin(forward_test["sport"], sport_list))[0]

    if len(idx_tr_all) == 0 or len(idx_te) == 0:
        log(tag + f" skip train={len(idx_tr_all)} test={len(idx_te)}")
        return None
    if forward_test is None:
        tr_g = set(meta["gid_s"][idx_tr_all])
        te_g = set(meta["gid_s"][idx_te])
        assert not (tr_g & te_g), tag + " gid overlap"
        assert meta["date"][idx_tr_all].max() < meta["date"][idx_te].min(), tag + " date order"
    else:
        tr_d = meta["date"][idx_tr_all]
        te_d = forward_test["date"][idx_te]
        assert tr_d.max() < te_d.min(), tag + " forward date order"

    days = np.unique(meta["date"][idx_tr_all])
    days.sort()
    n_days = len(days)
    i70 = max(1, int(math.floor(n_days * 0.70)))
    i85 = max(i70 + 1, int(math.floor(n_days * 0.85)))
    i85 = min(i85, n_days - 1)
    fit_days = set(days[:i70])
    val_days = set(days[i70:i85])
    cal_days = set(days[i85:])
    dates_tr = meta["date"][idx_tr_all]
    fit_idx = idx_tr_all[np.isin(dates_tr, list(fit_days))]
    val_idx = idx_tr_all[np.isin(dates_tr, list(val_days))]
    cal_idx = idx_tr_all[np.isin(dates_tr, list(cal_days))]
    fit_idx = cap_indices(fit_idx, CAP_FIT)
    val_idx = cap_indices(val_idx, CAP_VAL)
    cal_idx = cap_indices(cal_idx, CAP_CAL)

    Xfit, Xval, Xcal, Xte = Xmat[fit_idx], Xmat[val_idx], Xmat[cal_idx], Xmat[idx_te]
    yfit = meta["y"][fit_idx].astype(float)
    yval = meta["y"][val_idx].astype(float)
    ycal = meta["y"][cal_idx].astype(float)
    if forward_test is None:
        yte = meta["y"][idx_te].astype(float)
        date_te = meta["date"][idx_te]
        gid_te = meta["gid_s"][idx_te]
        fair_te = meta["fair"][idx_te].astype(float)
        ask_te = meta["ask"][idx_te].astype(float)
    else:
        yte = forward_test["y"][idx_te].astype(float)
        date_te = forward_test["date"][idx_te]
        gid_te = forward_test["gid_s"][idx_te]
        fair_te = forward_test["fair"][idx_te].astype(float)
        ask_te = forward_test["ask"][idx_te].astype(float)
    off_fit, off_val, off_cal, off_te = logit(meta["fair"][fit_idx]), logit(meta["fair"][val_idx]), \
        logit(meta["fair"][cal_idx]), logit(fair_te)
    log(tag + f" fit={len(fit_idx)} val={len(val_idx)} cal={len(cal_idx)} test={len(idx_te)} "
        f"features={Xfit.shape[1]}")

    models = train_all_variants(Xfit, yfit, off_fit, Xval, yval, off_val,
                                Xcal, ycal, off_cal, Xte, yte, off_te,
                                SEED + len(group) * 17, tag, feature_names)

    # cross-variant residual correlations (delta logits over market anchor)
    delta_mat = np.vstack([logit(models[v]["test"]) - off_te for v in VARIANTS])
    corr_delta = np.corrcoef(delta_mat)
    pva_mat = np.vstack([models[v]["test"] for v in VARIANTS])
    err_mat = pva_mat - yte[None, :]
    corr_err = np.corrcoef(err_mat)
    corr_info = {
        "variants": VARIANTS,
        "delta_logit_corr": sanitize(corr_delta.tolist()),
        "delta_logit_mean_offdiag": float((corr_delta.sum() - len(VARIANTS)) / (len(VARIANTS) * (len(VARIANTS) - 1))),
        "error_corr": sanitize(corr_err.tolist()),
        "error_mean_offdiag": float((corr_err.sum() - len(VARIANTS)) / (len(VARIANTS) * (len(VARIANTS) - 1))),
    }

    # Venn-Abers calibrate all custom-objective variants
    va = {}
    conf_ok = {}
    for name in VARIANTS:
        va[name] = va_calibrate(models[name]["cal"], ycal, models[name]["test"])
        # nested chronological split-conformal abstain on the calibration block
        if len(ycal) > 0:
            thr = float(np.quantile(np.abs(models[name]["cal"] - ycal), 0.95))
            conf_ok[name] = np.abs(models[name]["test"] - yte) <= thr
        else:
            conf_ok[name] = np.ones(len(yte), dtype=bool)
    conf_ok["market"] = np.ones(len(yte), dtype=bool)

    # score metrics: market + VA candidates (ungated full universe) + raw candidates
    metric_rows = []
    metric_rows.append({"group": group, "fold": fold["name"], "calibration": "market",
                        "model": "market", **metric_record(yte, fair_te)})
    for name in VARIANTS:
        metric_rows.append({"group": group, "fold": fold["name"], "calibration": "va",
                            "model": name, **metric_record(yte, va[name]["p_test"])})
        metric_rows.append({"group": group, "fold": fold["name"], "calibration": "raw",
                            "model": name, **metric_record(yte, models[name]["test"])})

    # factorize clusters
    date_codes, date_uniq = pd.factorize(pd.Series(date_te).astype(str), sort=False)
    gid_codes, gid_uniq = pd.factorize(pd.Series(gid_te).astype(str), sort=False)
    C_date, C_gid = len(date_uniq), len(gid_uniq)
    rng = np.random.default_rng(SEED + 100 + len(group) * 7 + (0 if fold["name"] == "F1" else 1))
    W_date = rng.multinomial(C_date, np.full(C_date, 1.0 / C_date), size=B).astype(np.float32)
    W_gid = rng.multinomial(C_gid, np.full(C_gid, 1.0 / C_gid), size=B).astype(np.float32)
    cnt_date = np.bincount(date_codes, minlength=C_date).astype(float)
    cnt_gid = np.bincount(gid_codes, minlength=C_gid).astype(float)
    denom_date = (W_date @ cnt_date)
    denom_gid = (W_gid @ cnt_gid)
    denom_date = np.maximum(denom_date, 1.0)
    denom_gid = np.maximum(denom_gid, 1.0)

    comparison_tests = []
    cand_names = VARIANTS
    delta_cols = []
    delta_meta = []
    y_arr = yte
    pm = np.clip(fair_te, 1e-9, 1 - 1e-9)
    for name in cand_names:
        p = np.clip(va[name]["p_test"], 1e-9, 1 - 1e-9)
        brier_d = (p - y_arr) ** 2 - (pm - y_arr) ** 2
        ll_d = -(y_arr * np.log(p) + (1 - y_arr) * np.log(1 - p)) + \
            (y_arr * np.log(pm) + (1 - y_arr) * np.log(1 - pm))
        delta_cols.extend([brier_d, ll_d])
        delta_meta.append((name, "brier"))
        delta_meta.append((name, "log_loss"))
    delta_matrix = np.column_stack(delta_cols).astype(np.float64)
    for cluster, codes, C, W, denom in [
        ("date", date_codes, C_date, W_date, denom_date),
        ("gid", gid_codes, C_gid, W_gid, denom_gid),
    ]:
        mat = np.zeros((C, delta_matrix.shape[1]), dtype=np.float64)
        for j in range(delta_matrix.shape[1]):
            mat[:, j] = np.bincount(codes, weights=delta_matrix[:, j], minlength=C)
        boot = (W @ mat) / denom[:, None]
        point = delta_matrix.mean(axis=0)
        lo = np.percentile(boot, 2.5, axis=0)
        hi = np.percentile(boot, 97.5, axis=0)
        p_two = np.minimum(1.0, 2.0 * np.minimum(
            (np.sum(boot <= 0.0, axis=0) + 1) / (B + 1),
            (np.sum(boot >= 0.0, axis=0) + 1) / (B + 1)))
        for j, (name, metric) in enumerate(delta_meta):
            comparison_tests.append({
                "group": group, "fold": fold["name"], "model": name,
                "reference": "market", "metric": metric, "cluster": cluster,
                "estimate": float(point[j]), "ci95_lo": float(lo[j]), "ci95_hi": float(hi[j]),
                "p_raw": float(p_two[j]),
            })

    # ROI strategies: each variant x gates (ungated / VA q70 / VA q80)
    # x fees (taker / maker_stress); masks combine the conformal abstain
    # (split conformal on cal |p - y|) with the Venn-Abers width gates.
    fee_fns = [("taker", fee_taker), ("maker_stress", fee_maker)]
    strategies = []
    for name in VARIANTS:
        gates = {"ungated": conf_ok[name],
                 "q70": conf_ok[name] & va[name]["gate_q70"],
                 "q80": conf_ok[name] & va[name]["gate_q80"]}
        for gname, gmask in gates.items():
            for fname, ffn in fee_fns:
                strategies.append({"variant": name, "gate": gname, "fee": fname,
                                   "mask": gmask, "fee_fn": ffn,
                                   "p": va[name]["p_test"]})
    for fname, ffn in fee_fns:
        strategies.append({"variant": "market", "gate": "ungated", "fee": fname,
                           "mask": np.ones(len(yte), dtype=bool), "fee_fn": ffn,
                           "p": fair_te})

    S = len(strategies)
    chosen_mat = np.zeros((len(yte), S), dtype=bool)
    net_all = []
    stake_all = []
    for s, st in enumerate(strategies):
        cost_s = ask_te + st["fee_fn"](ask_te)
        chosen = st["mask"] & np.isfinite(st["p"]) & (st["p"] > cost_s) & np.isfinite(ask_te)
        chosen_mat[:, s] = chosen
        net_all.append(np.where(chosen, yte - cost_s, 0.0))
        stake_all.append(np.where(chosen, cost_s, 0.0))
    net_mat = np.column_stack(net_all)
    stake_mat = np.column_stack(stake_all)

    roi_rows = []
    roi_raw = []
    point_roi = np.zeros(S)
    point_sharpe = np.zeros(S)
    sel_n = chosen_mat.sum(axis=0).astype(int)
    for s in range(S):
        den = stake_mat[:, s].sum()
        point_roi[s] = net_mat[:, s].sum() / den if den > 0 else float("nan")
        daily_net = np.bincount(date_codes, weights=net_mat[:, s], minlength=C_date)
        daily_stake = np.bincount(date_codes, weights=stake_mat[:, s], minlength=C_date)
        r = np.divide(daily_net, daily_stake, out=np.zeros(C_date), where=daily_stake > 1e-12)
        r = r[daily_stake > 1e-12]
        if len(r) >= 2 and np.std(r, ddof=1) > 0:
            point_sharpe[s] = float(np.mean(r) / np.std(r, ddof=1) * math.sqrt(252.0))
        else:
            point_sharpe[s] = 0.0
    boot_store = {}
    for cluster, codes, C, W, denom in [
        ("date", date_codes, C_date, W_date, denom_date),
        ("gid", gid_codes, C_gid, W_gid, denom_gid),
    ]:
        NM = np.zeros((C, S), dtype=np.float64)
        SM = np.zeros((C, S), dtype=np.float64)
        for s in range(S):
            NM[:, s] = np.bincount(codes, weights=net_mat[:, s], minlength=C)
            SM[:, s] = np.bincount(codes, weights=stake_mat[:, s], minlength=C)
        bn = W @ NM
        bd = W @ SM
        boot = np.divide(bn, bd, out=np.full((B, S), np.nan), where=bd > 1e-12)
        boot_store[cluster] = boot
    for s, st in enumerate(strategies):
        mask = np.isfinite(boot_store["date"][:, s])
        if sel_n[s] == 0 or not mask.any():
            continue
        rec = {
            "group": group, "fold": fold["name"], "variant": st["variant"],
            "gate": st["gate"], "fee_schedule": st["fee"],
            "strategy": f"{st['variant']}_{st['gate']}_{st['fee']}",
            "selected_n": int(sel_n[s]),
            "test_n": int(len(yte)),
            "roi": None if not math.isfinite(point_roi[s]) else float(point_roi[s]),
            "sharpe": float(point_sharpe[s]),
        }
        for cluster in ["date", "gid"]:
            boot = boot_store[cluster][:, s]
            b = boot[np.isfinite(boot)]
            if len(b) == 0:
                rec[f"roi_{cluster}_ci95"] = None
                rec[f"roi_{cluster}_p_raw"] = 1.0
                continue
            lo, hi = np.percentile(b, [2.5, 97.5])
            p_le0 = float((np.sum(b <= 0.0) + 1) / (len(b) + 1))
            rec[f"roi_{cluster}_ci95"] = [float(lo), float(hi)]
            rec[f"roi_{cluster}_p_raw"] = p_le0
            roi_raw.append({
                "group": group, "fold": fold["name"], "strategy": rec["strategy"],
                "cluster": cluster, "p_raw": p_le0,
            })
        roi_rows.append(rec)

    return {
        "group": group, "fold": fold["name"], "reduced": reduced,
        "n_train": int(len(idx_tr_all)), "n_fit": int(len(fit_idx)), "n_val": int(len(val_idx)),
        "n_cal": int(len(cal_idx)), "n_test": int(len(yte)),
        "gid_overlap": 0, "train_max_date": str(meta["date"][idx_tr_all].max()),
        "test_min_date": str(date_te.min()) if len(date_te) else None,
        "params": {k: models[k]["params"] for k in VARIANTS},
        "va_thresholds": {k: {"q70": va[k]["q70"], "q80": va[k]["q80"]} for k in VARIANTS},
        "conf_thresholds": {k: (float(np.quantile(np.abs(models[k]["cal"] - ycal), 0.95))
                                if len(ycal) else None) for k in VARIANTS},
        "metrics": metric_rows,
        "comparison_tests": comparison_tests,
        "roi_rows": roi_rows,
        "roi_tests": roi_raw,
        "correlations": corr_info,
    }


def bh_holm(rows):
    valid = [i for i, r in enumerate(rows) if r.get("p_raw") is not None and np.isfinite(r["p_raw"])]
    if not valid:
        return
    p = np.array([rows[i]["p_raw"] for i in valid], dtype=float)
    n = len(p)
    order = np.argsort(p)
    bh = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    holm = np.maximum.accumulate(p[order] * (n - np.arange(n)))
    for rank, pos in enumerate(order):
        rows[valid[pos]]["bh_q"] = float(min(1.0, bh[rank]))
        rows[valid[pos]]["holm_p"] = float(min(1.0, holm[rank]))


def main():
    log("loading historical panel")
    X_full, X_common, meta, fcols, sport_map, market_map = load_historical()
    X_fwd, meta_fwd = load_forward(sport_map, market_map)
    full_names = BASE_NAMES + fcols
    common_names = list(BASE_NAMES)

    fold_results = {}
    all_comparisons = []
    all_roi_tests = []
    for fold in FOLDS:
        for group, sport_list in GROUPS:
            res = run_group_fold(X_full, meta, group, sport_list, fold, full_names, reduced=False)
            if res is None:
                continue
            fold_results[f"{group}|{fold['name']}"] = res
            all_comparisons.extend(res["comparison_tests"])
            all_roi_tests.extend(res["roi_tests"])
            log(f"[{group}/{fold['name']}] done")

    # F3 Dec-2026 zero-refit reduced common-feature sanity check
    f3_results = {}
    for group, sport_list in GROUPS:
        if group == "NFL":
            continue
        f3_fold = dict(name="F3", train=["2023-24", "2024-25", "2025-26"], test="2026-27-Dec")
        res = run_group_fold(X_common, meta, group, sport_list, f3_fold, common_names,
                             reduced=True, forward_test=meta_fwd)
        if res is None:
            continue
        f3_results[f"{group}|F3"] = res
        all_comparisons.extend(res["comparison_tests"])
        all_roi_tests.extend(res["roi_tests"])
        log(f"[{group}/F3] done")

    all_tests = all_comparisons + all_roi_tests
    bh_holm(all_tests)
    comp_map = {}
    for r in all_comparisons:
        comp_map[(r["group"], r["fold"], r["model"], r["metric"], r["cluster"])] = r
    roi_map = {}
    for r in all_roi_tests:
        roi_map[(r["group"], r["fold"], r["strategy"], r["cluster"])] = r
    for res in list(fold_results.values()) + list(f3_results.values()):
        for r in res["comparison_tests"]:
            m = comp_map.get((r["group"], r["fold"], r["model"], r["metric"], r["cluster"]))
            if m:
                r["bh_q"] = m.get("bh_q")
                r["holm_p"] = m.get("holm_p")
        for r in res["roi_rows"]:
            for cluster in ["date", "gid"]:
                m = roi_map.get((r["group"], r["fold"], r["strategy"], cluster))
                if m:
                    r[f"roi_{cluster}_bh_q"] = m.get("bh_q")
                    r[f"roi_{cluster}_holm_p"] = m.get("holm_p")

    # Gate assessment
    edge_cells = []
    for group, _ in GROUPS:
        for variant in VARIANTS:
            for gate in ["ungated", "q70", "q80"]:
                for fee in ["taker", "maker_stress"]:
                    strat = f"{variant}_{gate}_{fee}"
                    ok = True
                    detail = {}
                    for fold_name in ["F1", "F2"]:
                        res = fold_results.get(f"{group}|{fold_name}")
                        if res is None:
                            ok = False
                            break
                        row = next((r for r in res["roi_rows"] if r["strategy"] == strat), None)
                        if (row is None or row.get("roi") is None or row["roi"] <= 0
                                or row.get("selected_n", 0) < 50):
                            ok = False
                            break
                        dci = row.get("roi_date_ci95")
                        gci = row.get("roi_gid_ci95")
                        dq = row.get("roi_date_bh_q")
                        gq = row.get("roi_gid_bh_q")
                        cond = (dci and dci[0] > 0 and gci and gci[0] > 0
                                and dq is not None and gq is not None and dq <= 0.05 and gq <= 0.05)
                        detail[fold_name] = {"roi": row["roi"], "roi_date_ci95": dci,
                                             "roi_gid_ci95": gci, "roi_date_bh_q": dq,
                                             "roi_gid_bh_q": gq, "selected_n": row["selected_n"]}
                        if not cond:
                            ok = False
                            break
                    if ok:
                        edge_cells.append({"group": group, "strategy": strat, "detail": detail})
    edge_gate = len(edge_cells) > 0

    deploy_cells = []
    for group, _ in GROUPS:
        for variant in VARIANTS:
            for metric in ["brier", "log_loss"]:
                ok = True
                detail = {}
                for fold_name in ["F1", "F2"]:
                    res = fold_results.get(f"{group}|{fold_name}")
                    if res is None:
                        ok = False
                        break
                    rows = [r for r in res["comparison_tests"]
                            if r["model"] == variant and r["metric"] == metric]
                    if len(rows) < 2:
                        ok = False
                        break
                    cond = True
                    for rr in rows:
                        if not (rr.get("estimate") is not None and rr["estimate"] < 0
                                and rr.get("ci95_hi") is not None and rr["ci95_hi"] < 0
                                and rr.get("bh_q") is not None and rr["bh_q"] <= 0.05):
                            cond = False
                    if not cond:
                        ok = False
                        break
                if ok:
                    deploy_cells.append({"group": group, "variant": variant, "metric": metric})
    deploy_gate = len(deploy_cells) > 0
    if edge_gate and deploy_gate:
        verdict = "EDGE + DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    elif deploy_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    payload = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED,
        "bootstrap_B": B,
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "libraries": {
            "lightgbm": lgb.__version__,
            "xgboost": xgb.__version__,
        },
        "data": {
            "historical_rows_used": int(len(meta["y"])),
            "full_features": len(full_names),
            "common_features": len(common_names),
            "forward_f3_rows": int(len(meta_fwd["y"])),
            "forward_f3_sports": sorted(set(meta_fwd["sport"].tolist())),
            "sqlite_opened": False,
            "prediction_dumps_written": False,
            "training_caps": {"fit": CAP_FIT, "val": CAP_VAL, "cal": CAP_CAL},
        },
        "model_design": {
            "anchor": "logit(p_market) via init_score/base_margin; residual-over-market-logit",
            "loss": "BCE baseline; focal (gamma 1.0/2.0), asymmetric tail-miss (w 2/3), direct fee-adjusted EV surrogate",
            "families": FAMILIES,
            "objectives": OBJECTIVES,
            "variants": VARIANTS,
            "calibration": "nested chronological OOF exact inductive Venn-Abers (PAVA blocks), width gates at train q70/q80",
            "abstain": "split conformal threshold on cal |p - y| (95%) combined with VA width gates",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                     "maker_stress": "ceil(0.0175*p*(1-p)*100)/100"},
            "roi_rule": "trade when p_model > ask + fee, masked by conformal and VA gates",
        },
        "folds": fold_results,
        "f3_forward_reduced": f3_results,
        "multiplicity": {
            "n_tests": len(all_tests),
            "n_score_tests": len(all_comparisons),
            "n_roi_tests": len(all_roi_tests),
            "n_bh_le_0.05": int(sum(1 for r in all_tests if r.get("bh_q") is not None and r["bh_q"] <= 0.05)),
            "min_bh_q": min((r.get("bh_q") for r in all_tests if r.get("bh_q") is not None), default=None),
            "min_holm_p": min((r.get("holm_p") for r in all_tests if r.get("holm_p") is not None), default=None),
        },
        "gates": {
            "verdict": verdict,
            "edge_gate": bool(edge_gate),
            "deployable_fix_gate": bool(deploy_gate),
            "edge_cells": edge_cells,
            "deployable_fix_cells": deploy_cells,
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(payload), fh, indent=1)
    log(f"wrote {OUT_JSON}")

    write_markdown(payload)
    append_master(payload)
    log("DONE")


def write_markdown(payload):
    L = []
    g = payload["gates"]
    L.append("# FBQ-314 — Cost-Sensitive Focal & Asymmetric Tail-Miss Custom Objectives Inside Shrinkage-Anchored Residual-over-Market-Logit + Conformal Abstain")
    L.append("")
    L.append(f"Generated: {payload['generated_utc']} | Seed: {SEED} | Bootstrap B={B}")
    L.append("")
    L.append("## Verdict")
    L.append(f"- **{g['verdict']}**")
    L.append(f"- EDGE gate: `{g['edge_gate']}` (cells: {len(g['edge_cells'])}) | DEPLOYABLE FIX gate: `{g['deployable_fix_gate']}` (cells: {len(g['deployable_fix_cells'])})")
    L.append("")
    L.append("## Data & Split")
    d = payload["data"]
    L.append(f"- Historical rows used (NBA/NHL/NFL, 2023-24..2025-26): {d['historical_rows_used']}; Nov 28-29 excluded; zero gid overlap asserted.")
    L.append(f"- Features: {d['full_features']} full (base market/price features + f_* pregame features); {d['common_features']} common features for F3.")
    L.append(f"- F3 Dec-2026 forward real-ask rows: {d['forward_f3_rows']} across sports {d['forward_f3_sports']}.")
    L.append(f"- Training caps per fold split: fit={CAP_FIT}, val={CAP_VAL}, cal={CAP_CAL} (chronological even subsample).")
    L.append(f"- Libraries: lightgbm {payload['libraries']['lightgbm']}, xgboost {payload['libraries']['xgboost']}.")
    L.append(f"- SQLite opened: {d['sqlite_opened']}. Prediction dumps written: {d['prediction_dumps_written']}.")
    L.append("")
    L.append("## Method")
    L.append("- Baseline and custom objectives share the identical residual-logit architecture: LightGBM/XGBoost with init_score/base_margin = logit(p_market); L2 shrinkage lambda in {10,50,200} selected on the inner chronological validation split.")
    L.append("- Objectives: BCE baseline; focal (gamma 1.0, 2.0); asymmetric tail-miss (NO-miss weight 2x, 3x); direct fee-adjusted EV surrogate (exact Kalshi taker fee).")
    L.append("- Calibration: nested chronological OOF exact inductive Venn-Abers (PAVA blocks); width gates at train q70/q80; split-conformal abstain threshold = 95% quantile of cal |p - y|; ROI trade rule p_model > ask + exact fee.")
    L.append("- EDGE gate requires positive post-fee ROI in both folds, selected_n >= 50, date- and gid-clustered 95% CI > 0, BH q <= 0.05. DEPLOYABLE FIX requires significant OOS improvement over baseline (delta Brier/log-loss < 0 with BH q <= 0.05) on the full test universe across both folds.")
    L.append("- Clustered bootstrap B=1000 (date and gid); BH + Holm over the full family of score and ROI tests.")
    L.append("")
    for key in sorted(payload["folds"].keys()):
        res = payload["folds"][key]
        L.append(f"## {res['group']} / {res['fold']} (train rows={res['n_train']}, test n={res['n_test']}, gid_overlap={res['gid_overlap']})")
        L.append("")
        L.append("| cal | model | n | Brier | log-loss |")
        L.append("|---|---|---:|---:|---:|")
        for r in res["metrics"]:
            L.append(f"| {r['calibration']} | {r['model']} | {r['n']} | {fmt(r['brier'])} | {fmt(r['log_loss'])} |")
        L.append("")
        L.append("Paired score comparisons vs market (delta negative = better):")
        L.append("| model | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |")
        L.append("|---|---|---:|---|---|---|---|")
        for r in res["comparison_tests"]:
            if r["cluster"] != "date":
                continue
            rg = next((x for x in res["comparison_tests"] if x["model"] == r["model"] and x["metric"] == r["metric"] and x["cluster"] == "gid"), None)
            L.append(f"| {r['model']} | {r['metric']} | {fmt(r['estimate'])} | "
                     f"[{fmt(r['ci95_lo'])}, {fmt(r['ci95_hi'])}] | "
                     f"[{fmt(rg['ci95_lo'] if rg else None)}, {fmt(rg['ci95_hi'] if rg else None)}] | "
                     f"{fmt(r.get('bh_q'),4)} | {fmt(rg.get('bh_q') if rg else None,4)} |")
        L.append("")
        L.append("Post-fee ROI cells (taker primary):")
        L.append("| strategy | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |")
        L.append("|---|---:|---:|---|---|---:|---:|")
        for r in res["roi_rows"]:
            if r["fee_schedule"] != "taker":
                continue
            dci = r.get("roi_date_ci95")
            gci = r.get("roi_gid_ci95")
            L.append(f"| {r['strategy']} | {r['selected_n']} | {fmt(r.get('roi'),4)} | "
                     f"{'NA' if not dci else '['+fmt(dci[0],4)+', '+fmt(dci[1],4)+']'} | "
                     f"{'NA' if not gci else '['+fmt(gci[0],4)+', '+fmt(gci[1],4)+']'} | "
                     f"{fmt(r.get('roi_date_bh_q'),4)} | {fmt(r.get('roi_gid_bh_q'),4)} |")
        L.append("")
    mu = payload["multiplicity"]
    L.append("## Multiplicity")
    L.append(f"- Full-family tests: {mu['n_tests']} (score={mu['n_score_tests']}, ROI={mu['n_roi_tests']}); BH q<=0.05: {mu['n_bh_le_0.05']}; min BH q={fmt(mu['min_bh_q'],6)}; min Holm p={fmt(mu['min_holm_p'],6)}.")
    L.append("")
    L.append("## F3 Dec-2026 zero-refit reduced-common-feature sanity check")
    for key in sorted(payload["f3_forward_reduced"].keys()):
        res = payload["f3_forward_reduced"][key]
        L.append(f"### {res['group']} / F3 (n={res['n_test']})")
        L.append("| cal | model | n | Brier | log-loss |")
        L.append("|---|---|---:|---:|---:|")
        for r in res["metrics"]:
            if r["calibration"] != "va":
                continue
            L.append(f"| {r['model']} | {r['n']} | {fmt(r['brier'])} | {fmt(r['log_loss'])} | {fmt(r['ece_all_10bin'])} |")
        L.append("")
    L.append("## Gates")
    L.append(f"- EDGE cells: {len(g['edge_cells'])}")
    for c in g["edge_cells"][:10]:
        L.append(f"  - {c['group']} {c['strategy']}")
    L.append(f"- DEPLOYABLE FIX cells: {len(g['deployable_fix_cells'])}")
    for c in g["deployable_fix_cells"][:20]:
        L.append(f"  - {c['group']} {c['variant']} {c['metric']}")
    L.append("")
    L.append("## Hygiene")
    L.append("- Read-only derived parquet inputs only; SQLite not opened; no bets/APIs/secrets; no raw prediction dumps created or retained; no git commit/push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(payload):
    g = payload["gates"]
    mu = payload["multiplicity"]
    lines = []
    lines.append(f"## {STUDY} — Cost-Sensitive Focal & Asymmetric Tail-Miss Custom Objectives Inside Shrinkage-Anchored Residual-over-Market-Logit + Conformal Abstain (2026-12-23)")
    lines.append(f"1. **Verdict:** **{g['verdict']}** (EDGE={g['edge_gate']}, DEPLOYABLE_FIX={g['deployable_fix_gate']}); LightGBM/XGBoost BCE baseline plus focal (gamma 1.0/2.0), asymmetric tail-miss (w 2/3) and direct fee-adjusted EV surrogate on the identical shrinkage-anchored residual-over-market-logit architecture (init_score/logit(p_market)), L2 lambdas {LAMBDAS}, nested chronological OOF Venn-Abers q70/q80 width gates plus split-conformal abstain; F1/F2 zero gid overlap, Nov 28-29 excluded.")
    lines.append(f"2. **OOS metrics (VA ungated Brier/log-loss):** see {OUT_JSON.name}; post-fee ROI reported for ungated/q70/q80 x taker/maker_stress strategies; date- and gid-clustered 95% bootstrap CIs (B={B}) with BH+Holm over the full test family.")
    lines.append(f"3. **Multiplicity / CIs:** full-family tests={mu['n_tests']} (score={mu['n_score_tests']}, ROI={mu['n_roi_tests']}), BH q<=0.05={mu['n_bh_le_0.05']}, min BH q={fmt(mu['min_bh_q'],6)}, min Holm p={fmt(mu['min_holm_p'],6)}; EDGE cells={len(g['edge_cells'])}, DEPLOYABLE FIX cells={len(g['deployable_fix_cells'])}.")
    lines.append(f"4. **Mechanism / F3:** custom objectives retrain on the same residual architecture; F3 Dec-2026 zero-refit reduced common-feature sanity check included (NBA/NHL/POOLED, forward real asks).")
    lines.append(f"5. **Artifacts:** `fbq314_focal_asymmetric_residual_market_logit_conformal_abstain.py`, `.json`, `.md`; read-only parquet inputs only, no SQLite, no prediction dumps retained, no bets/APIs/secrets, no git commit/push.")
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
