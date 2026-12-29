#!/usr/bin/env python3
"""FBQ-316: Monotonic-constrained GBDT vs distributional quantile-GBDT
residual-over-market-logit and 5-way calibrator shootout (Temperature, Platt,
Beta, Isotonic, Inductive Venn-Abers).

Research only. Read-only derived parquet inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
No SQLite is opened. No live APIs, no bets, no secrets, no raw prediction dumps.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import lightgbm as lgb
from scipy.optimize import minimize, minimize_scalar
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-316"
SEED = 3162026
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SPORTS = ["NBA", "NHL", "NFL"]
GROUPS = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("NFL", ["NFL"]),
          ("POOLED", ["NBA", "NHL", "NFL"])]
MODELS = ["m1_unconstrained_lgbm", "m2_monotonic_lgbm", "m3_quantile_gbdt"]
CALIBRATORS = ["temperature", "platt", "beta", "isotonic", "venn_abers"]
BANDS = ["all", "p>=0.80", "p<=0.20", "0.40-0.60"]
FEES = ["taker", "maker_stress"]
LAMBDAS = [10.0, 100.0]
ALPHAS = [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95]
CAP_FIT = 40000
CAP_VAL = 12000
CAP_CAL = 25000
VA_ROUND = 4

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


FEE_FN = {"taker": fee_taker, "maker_stress": fee_maker}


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
           "fair", "line", "alt_dist", "hit", "actual"] + fcols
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
        actual=pd.to_numeric(raw["actual"], errors="coerce").astype(np.float32).to_numpy(),
        ask=raw["ask"].astype(np.float32).to_numpy(),
        fair=raw["fair"].astype(np.float32).to_numpy(),
        line=raw["line"].astype(np.float32).to_numpy(),
        side_yes=b["side_yes"].astype(np.float32),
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
        actual=np.full(len(f), np.nan, dtype=np.float32),
        ask=f["ask"].astype(np.float32).to_numpy(),
        fair=f["fair"].astype(np.float32).to_numpy(),
        line=f["line"].astype(np.float32).to_numpy(),
        side_yes=b["side_yes"].astype(np.float32),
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
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    if len(y) == 0:
        return {"n": 0, "brier": None, "log_loss": None, "ece_10bin": None,
                "mean_prediction": None, "observed_rate": None}
    brier, ll = score_metrics(y, p)
    return {
        "n": int(len(y)), "brier": brier, "log_loss": ll,
        "ece_10bin": ece_bins(y, p, np.linspace(0.0, 1.0, 11)),
        "mean_prediction": float(p.mean()), "observed_rate": float(y.mean()),
    }


def band_mask(p, band):
    p = np.asarray(p, float)
    if band == "all":
        return np.ones(len(p), dtype=bool)
    if band == "p>=0.80":
        return p >= 0.80
    if band == "p<=0.20":
        return p <= 0.20
    if band == "0.40-0.60":
        return (p >= 0.40) & (p <= 0.60)
    raise ValueError(band)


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


# ---------------------------------------------------------------------------
# 5-way calibrators (all fit on the chronological calibration split only)
# ---------------------------------------------------------------------------
def _nll(p, y):
    p = np.clip(p, 1e-9, 1.0 - 1e-9)
    return -float(np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def calibrate_temperature(raw_cal, y_cal, raw_test_list):
    z_cal = logit(raw_cal)
    y_cal = np.asarray(y_cal, float)

    def obj(a):
        return _nll(sigmoid(a * z_cal), y_cal)

    res = minimize_scalar(obj, bounds=(0.05, 20.0), method="bounded")
    a = float(res.x)
    out = [sigmoid(a * logit(rt)) for rt in raw_test_list]
    return out, {"a": a, "temperature": 1.0 / max(a, 1e-9)}


def calibrate_platt(raw_cal, y_cal, raw_test_list):
    z_cal = logit(raw_cal)
    y_cal = np.asarray(y_cal, float)

    def obj(theta):
        a, b = theta
        return _nll(sigmoid(a * z_cal + b), y_cal)

    res = minimize(obj, x0=np.array([1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.01, 20.0), (-20.0, 20.0)])
    a, b = float(res.x[0]), float(res.x[1])
    out = [sigmoid(a * logit(rt) + b) for rt in raw_test_list]
    return out, {"a": a, "b": b}


def calibrate_beta(raw_cal, y_cal, raw_test_list):
    p_cal = np.clip(np.asarray(raw_cal, float), 1e-6, 1.0 - 1e-6)
    y_cal = np.asarray(y_cal, float)
    lp = np.log(p_cal)
    lq = np.log(1.0 - p_cal)

    def obj(theta):
        a, b, c = theta
        return _nll(sigmoid(a * lp + b * lq + c), y_cal) + 1e-4 * (a * a + b * b)

    res = minimize(obj, x0=np.array([1.0, 1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.0, 30.0), (0.0, 30.0), (-30.0, 30.0)])
    a, b, c = map(float, res.x)
    out = []
    for rt in raw_test_list:
        pt = np.clip(np.asarray(rt, float), 1e-6, 1.0 - 1e-6)
        out.append(sigmoid(a * np.log(pt) + b * np.log(1.0 - pt) + c))
    return out, {"a": a, "b": b, "c": c}


def calibrate_isotonic(raw_cal, y_cal, raw_test_list):
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip")
    iso.fit(np.asarray(raw_cal, float), np.asarray(y_cal, float))
    out = [iso.predict(np.clip(np.asarray(rt, float), 0.0, 1.0)) for rt in raw_test_list]
    return out, {}


def calibrate_venn_abers(raw_cal, y_cal, raw_test_list):
    blocks = pava_blocks(raw_cal, y_cal)
    out = []
    for rt in raw_test_list:
        pv, _ = venn_interval(blocks, rt)
        out.append(pv)
    return out, {}


CAL_FN = {
    "temperature": calibrate_temperature,
    "platt": calibrate_platt,
    "beta": calibrate_beta,
    "isotonic": calibrate_isotonic,
    "venn_abers": calibrate_venn_abers,
}


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def lgb_params(lam, seed, monotone=None, quantile_alpha=None):
    p = dict(objective="binary", metric="binary_logloss", learning_rate=0.02,
             max_depth=3, num_leaves=7, min_child_samples=50,
             subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
             lambda_l2=lam, seed=seed, verbosity=-1, num_threads=4,
             deterministic=True, force_col_wise=True)
    if quantile_alpha is not None:
        p.update(objective="quantile", alpha=float(quantile_alpha),
                 metric="quantile", learning_rate=0.05, num_leaves=7,
                 max_depth=3)
    if monotone is not None:
        p["monotone_constraints"] = list(int(v) for v in monotone)
    return p


def fit_tune_lgbm(Xfit, yfit, offit, Xval, yval, offval, mono, seed, tag):
    best = None
    for lam in LAMBDAS:
        params = lgb_params(lam, seed, monotone=mono)
        da = lgb.Dataset(Xfit, label=yfit, init_score=offit)
        dv = lgb.Dataset(Xval, label=yval, init_score=offval, reference=da)
        m = lgb.train(params, da, num_boost_round=300, valid_sets=[dv],
                      callbacks=[lgb.early_stopping(20, verbose=False)])
        rounds = max(1, int(m.best_iteration) + 1)
        pv = sigmoid(offval + m.predict(Xval, raw_score=True))
        vl = _nll(pv, yval)
        if best is None or vl < best[0]:
            best = (vl, lam, rounds, params)
    return best


def refit_predict_lgbm(Xa, ya, oa, Xc, oc, Xt, ot, params, rounds, seed):
    da = lgb.Dataset(Xa, label=ya, init_score=oa)
    m = lgb.train({**params, "seed": seed}, da, num_boost_round=int(rounds))
    pc = sigmoid(oc + m.predict(Xc, raw_score=True))
    pt = sigmoid(ot + m.predict(Xt, raw_score=True))
    return np.clip(pc, 1e-6, 1.0 - 1e-6), np.clip(pt, 1e-6, 1.0 - 1e-6)


def quantile_mat(model_list, X):
    cols = []
    for m in model_list:
        cols.append(m.predict(X))
    q = np.column_stack(cols).astype(np.float64)
    return np.maximum.accumulate(q, axis=1)


def quantiles_to_prob(qmat, line, side_yes):
    # qmat columns correspond to ALPHAS; cdf = P(X <= line), linear interp between quantiles.
    line = np.asarray(line, float)
    n = qmat.shape[0]
    A = qmat.shape[1]
    alphas = np.asarray(ALPHAS, float)
    cdf = np.zeros(n, dtype=np.float64)
    below = line <= qmat[:, 0]
    above = line >= qmat[:, -1]
    cdf[below] = 0.0
    cdf[above] = 1.0
    for j in range(A - 1):
        lo = qmat[:, j]
        hi = qmat[:, j + 1]
        m = (~below) & (~above) & (line >= lo) & (line <= hi)
        span = np.maximum(hi - lo, 1e-9)
        frac = np.clip((line - lo) / span, 0.0, 1.0)
        cdf[m] = alphas[j] + (alphas[j + 1] - alphas[j]) * frac[m]
    p_yes = 1.0 - cdf
    p = np.where(side_yes.astype(bool), p_yes, cdf)
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def fit_predict_quantile_model(Xfit, yfit, afit, Xval, yval, aval, Xcal, acal, line_cal,
                               Xte, line_te, side_cal, side_te, seed):
    # rows for quantile fit need finite actual
    mf = np.isfinite(afit)
    mv = np.isfinite(aval)
    mc = np.isfinite(acal)
    models = []
    params_info = []
    for alpha in ALPHAS:
        params = lgb_params(10.0, seed, quantile_alpha=alpha)
        p = dict(params)
        p["objective"] = "quantile"
        p["alpha"] = float(alpha)
        p["metric"] = "quantile"
        da = lgb.Dataset(Xfit[mf], label=afit[mf])
        dv = lgb.Dataset(Xval[mv], label=aval[mv], reference=da)
        m = lgb.train(p, da, num_boost_round=200, valid_sets=[dv],
                      callbacks=[lgb.early_stopping(15, verbose=False)])
        rounds = max(1, int(m.best_iteration) + 1)
        # refit on fit+val
        Xa = np.vstack([Xfit[mf], Xval[mv]])
        ya = np.concatenate([afit[mf], aval[mv]])
        m_ref = lgb.train(p, lgb.Dataset(Xa, label=ya), num_boost_round=rounds)
        models.append(m_ref)
        params_info.append({"alpha": float(alpha), "rounds": int(rounds)})
    qc = quantile_mat(models, Xcal)
    qt = quantile_mat(models, Xte)
    pc = quantiles_to_prob(qc, line_cal, side_cal)
    pt = quantiles_to_prob(qt, line_te, side_te)
    return np.clip(pc, 1e-6, 1.0 - 1e-6), np.clip(pt, 1e-6, 1.0 - 1e-6), params_info


# ---------------------------------------------------------------------------
# Run one group x fold
# ---------------------------------------------------------------------------
def cap_indices(idx, cap):
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]


def run_group_fold(Xmat, meta, group, sport_list, fold, feature_names,
                   forward_test=None, full_features=True):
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
        yte = meta["y"][idx_te].astype(float)
        date_te = meta["date"][idx_te]
        gid_te = meta["gid_s"][idx_te]
        fair_te = meta["fair"][idx_te].astype(float)
        ask_te = meta["ask"][idx_te].astype(float)
        line_te = meta["line"][idx_te].astype(float)
        side_te = meta["side_yes"][idx_te].astype(float)
        actual_te = meta["actual"][idx_te].astype(float)
    else:
        tr_d = meta["date"][idx_tr_all]
        te_d = forward_test["date"][idx_te]
        assert tr_d.max() < te_d.min(), tag + " forward date order"
        yte = forward_test["y"][idx_te].astype(float)
        date_te = forward_test["date"][idx_te]
        gid_te = forward_test["gid_s"][idx_te]
        fair_te = forward_test["fair"][idx_te].astype(float)
        ask_te = forward_test["ask"][idx_te].astype(float)
        line_te = forward_test["line"][idx_te].astype(float)
        side_te = forward_test["side_yes"][idx_te].astype(float)
        actual_te = forward_test["actual"][idx_te].astype(float)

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
    fit_idx = cap_indices(idx_tr_all[np.isin(dates_tr, list(fit_days))], CAP_FIT)
    val_idx = cap_indices(idx_tr_all[np.isin(dates_tr, list(val_days))], CAP_VAL)
    cal_idx = cap_indices(idx_tr_all[np.isin(dates_tr, list(cal_days))], CAP_CAL)

    Xfit, Xval, Xcal, Xte = Xmat[fit_idx], Xmat[val_idx], Xmat[cal_idx], Xmat[idx_te]
    yfit = meta["y"][fit_idx].astype(float)
    yval = meta["y"][val_idx].astype(float)
    ycal = meta["y"][cal_idx].astype(float)
    off_fit = logit(meta["fair"][fit_idx])
    off_val = logit(meta["fair"][val_idx])
    off_cal = logit(meta["fair"][cal_idx])
    off_te = logit(fair_te)
    afit = meta["actual"][fit_idx].astype(float)
    aval = meta["actual"][val_idx].astype(float)
    acal = meta["actual"][cal_idx].astype(float)
    side_cal = meta["side_yes"][cal_idx].astype(float)
    line_cal = meta["line"][cal_idx].astype(float)
    log(tag + f" fit={len(fit_idx)} val={len(val_idx)} cal={len(cal_idx)} test={len(idx_te)} "
        f"features={Xfit.shape[1]}")

    # Monotone constraint vector on available feature columns
    mono = np.zeros(len(feature_names), dtype=int)
    name_to_idx = {n: i for i, n in enumerate(feature_names)}
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in name_to_idx:
            mono[name_to_idx[nm]] = 1
    log(tag + f" mono constrained features={[feature_names[i] for i in np.where(mono != 0)[0]]}")

    models = {}

    # M1 unconstrained residual LightGBM (market-logit offset)
    vl, lam, rounds, params = fit_tune_lgbm(Xfit, yfit, off_fit, Xval, yval, off_val,
                                            None, SEED + 11, tag)
    X85 = np.vstack([Xfit, Xval])
    y85 = np.concatenate([yfit, yval])
    o85 = np.concatenate([off_fit, off_val])
    pc, pt = refit_predict_lgbm(X85, y85, o85, Xcal, off_cal, Xte, off_te, params, rounds, SEED + 11)
    models["m1_unconstrained_lgbm"] = {"cal": pc, "test": pt,
                                       "params": {"lam": lam, "rounds": int(rounds), "val_loss": vl}}
    log(tag + f" m1 lam={lam} rounds={rounds} val={vl:.5f}")

    # M2 monotonic-constrained residual LightGBM
    vl, lam, rounds, params = fit_tune_lgbm(Xfit, yfit, off_fit, Xval, yval, off_val,
                                            mono, SEED + 23, tag)
    pc, pt = refit_predict_lgbm(X85, y85, o85, Xcal, off_cal, Xte, off_te, params, rounds, SEED + 23)
    models["m2_monotonic_lgbm"] = {"cal": pc, "test": pt,
                                   "params": {"lam": lam, "rounds": int(rounds), "val_loss": vl}}
    log(tag + f" m2 mono lam={lam} rounds={rounds} val={vl:.5f}")

    # M3 distributional quantile GBDT
    pc, pt, qp = fit_predict_quantile_model(Xfit, yfit, afit, Xval, yval, aval,
                                            Xcal, acal, line_cal, Xte, line_te,
                                            side_cal, side_te, SEED + 37)
    models["m3_quantile_gbdt"] = {"cal": pc, "test": pt, "params": {"quantiles": qp}}
    log(tag + " m3 quantile done")

    # 5 calibrators per model, fit on cal split only
    calibrated = {}
    cal_params = {}
    for mname in MODELS:
        raw_cal = models[mname]["cal"]
        raw_te = models[mname]["test"]
        calibrated[mname] = {}
        cal_params[mname] = {}
        for cname in CALIBRATORS:
            outs, info = CAL_FN[cname](raw_cal, ycal, [raw_te])
            calibrated[mname][cname] = np.clip(np.asarray(outs[0], float), 1e-6, 1.0 - 1e-6)
            cal_params[mname][cname] = info
    log(tag + " calibrators done")

    # ---------- metrics & score comparisons ----------
    metric_rows = []
    comparison_tests = []
    # market baseline metrics per market-defined band
    for band in BANDS:
        mkt_mask = band_mask(fair_te, band)
        metric_rows.append({"group": group, "fold": fold["name"], "model": "market",
                            "calibration": "market", "band": band,
                            **metric_record(yte[mkt_mask], fair_te[mkt_mask])})
    for mname in MODELS:
        for cname in CALIBRATORS:
            p = calibrated[mname][cname]
            for band in BANDS:
                bm = band_mask(p, band)
                metric_rows.append({"group": group, "fold": fold["name"], "model": mname,
                                    "calibration": cname, "band": band,
                                    **metric_record(yte[bm], p[bm])})

    # cluster factorize
    date_codes, date_uniq = pd.factorize(pd.Series(date_te).astype(str), sort=False)
    gid_codes, gid_uniq = pd.factorize(pd.Series(gid_te).astype(str), sort=False)
    C_date, C_gid = len(date_uniq), len(gid_uniq)
    rng = np.random.default_rng(SEED + 100 + len(group) * 7 + (0 if fold["name"] in ("F1", "F3") else 1))
    W_date = rng.multinomial(C_date, np.full(C_date, 1.0 / C_date), size=B).astype(np.float32)
    W_gid = rng.multinomial(C_gid, np.full(C_gid, 1.0 / C_gid), size=B).astype(np.float32)
    cnt_date = np.bincount(date_codes, minlength=C_date).astype(float)
    cnt_gid = np.bincount(gid_codes, minlength=C_gid).astype(float)
    denom_date = np.maximum(W_date @ cnt_date, 1.0)
    denom_gid = np.maximum(W_gid @ cnt_gid, 1.0)

    # Build per-cell cluster-sum matrices for batched bootstrap
    score_cells = []  # dicts: model, calibration, band, metric, cluster, point, boot
    roi_cells = []    # dicts: model, calibration, band, fee, cluster, point, boot, selected_n

    pm = np.clip(fair_te, 1e-9, 1.0 - 1e-9)
    y_arr = yte

    def collect_score(cluster_name, codes, C):
        # compute cluster sums for all (model, cal, band, metric)
        meta_list = []
        sums = []
        dcounts = []
        for mname in MODELS:
            for cname in CALIBRATORS:
                p = calibrated[mname][cname]
                for band in BANDS:
                    bm = band_mask(p, band)
                    if bm.sum() == 0:
                        continue
                    d_brier = ((p[bm] - y_arr[bm]) ** 2 - (pm[bm] - y_arr[bm]) ** 2)
                    d_ll = (-(y_arr[bm] * np.log(np.clip(p[bm], 1e-9, 1)) +
                              (1 - y_arr[bm]) * np.log(np.clip(1 - p[bm], 1e-9, 1))) -
                            -(y_arr[bm] * np.log(pm[bm]) + (1 - y_arr[bm]) * np.log(1 - pm[bm])))
                    for met, dvec in [("brier", d_brier), ("log_loss", d_ll)]:
                        cs = np.bincount(codes[bm], weights=dvec, minlength=C)
                        cc = np.bincount(codes[bm], minlength=C).astype(float)
                        sums.append(cs)
                        dcounts.append(cc)
                        meta_list.append((mname, cname, band, met))
        S = np.column_stack(sums) if sums else np.zeros((C, 0))
        D = np.column_stack(dcounts) if dcounts else np.zeros((C, 0))
        if S.shape[1] == 0:
            return []
        W = W_date if cluster_name == "date" else W_gid
        denom_w = W @ D
        boot = np.divide(W @ S, denom_w, out=np.full((B, S.shape[1]), np.nan),
                         where=denom_w > 1e-12)
        point = S.sum(0) / np.maximum(D.sum(0), 1e-12)
        out = []
        for j, (mname, cname, band, met) in enumerate(meta_list):
            b = boot[:, j]
            b = b[np.isfinite(b)]
            if len(b) == 0:
                continue
            lo, hi = np.percentile(b, [2.5, 97.5])
            p_two = float(min(1.0, 2.0 * min((np.sum(b <= 0.0) + 1) / (len(b) + 1),
                                             (np.sum(b >= 0.0) + 1) / (len(b) + 1))))
            out.append({
                "group": group, "fold": fold["name"], "model": mname,
                "calibration": cname, "band": band, "metric": met,
                "reference": "market_fair_same_rows", "cluster": cluster_name,
                "estimate": float(point[j]), "ci95_lo": float(lo), "ci95_hi": float(hi),
                "p_raw": p_two,
            })
        return out

    for cluster_name, codes, C in [("date", date_codes, C_date), ("gid", gid_codes, C_gid)]:
        comparison_tests.extend(collect_score(cluster_name, codes, C))

    def collect_roi(cluster_name, codes, C):
        W = W_date if cluster_name == "date" else W_gid
        meta_list = []
        nets = []
        stakes = []
        selns = []
        # strategies: all 15 model-cal + market baseline
        strat_list = [(m, c) for m in MODELS for c in CALIBRATORS] + [("market", "market")]
        for mname, cname in strat_list:
            p = fair_te if mname == "market" else calibrated[mname][cname]
            pmask_base = band_mask(p, "all")
            for band in BANDS:
                bmask = band_mask(p, band) if mname != "market" else band_mask(fair_te, band)
                for fee_name in FEES:
                    cost = ask_te + FEE_FN[fee_name](ask_te)
                    chosen = bmask & np.isfinite(p) & (p > cost) & np.isfinite(ask_te)
                    if chosen.sum() == 0:
                        continue
                    net = np.where(chosen, y_arr - cost, 0.0)
                    stake = np.where(chosen, cost, 0.0)
                    cn = np.bincount(codes, weights=net, minlength=C)
                    cst = np.bincount(codes, weights=stake, minlength=C)
                    nets.append(cn)
                    stakes.append(cst)
                    selns.append(int(chosen.sum()))
                    meta_list.append((mname, cname, band, fee_name))
        if not nets:
            return []
        NM = np.column_stack(nets)
        SM = np.column_stack(stakes)
        bn = W @ NM
        bd = W @ SM
        boot = np.divide(bn, bd, out=np.full((B, NM.shape[1]), np.nan), where=bd > 1e-12)
        point = NM.sum(0) / np.maximum(SM.sum(0), 1e-12)
        out = []
        for j, (mname, cname, band, fee_name) in enumerate(meta_list):
            b = boot[:, j]
            b = b[np.isfinite(b)]
            if len(b) == 0:
                continue
            lo, hi = np.percentile(b, [2.5, 97.5])
            p_le0 = float((np.sum(b <= 0.0) + 1) / (len(b) + 1))
            out.append({
                "group": group, "fold": fold["name"], "model": mname,
                "calibration": cname, "band": band, "fee_schedule": fee_name,
                "cluster": cluster_name, "selected_n": int(selns[j]), "test_n": int(len(yte)),
                "roi": float(point[j]), "ci95_lo": float(lo), "ci95_hi": float(hi),
                "p_raw": p_le0,
            })
        return out

    roi_rows = []
    for cluster_name, codes, C in [("date", date_codes, C_date), ("gid", gid_codes, C_gid)]:
        roi_rows.extend(collect_roi(cluster_name, codes, C))

    return {
        "group": group, "fold": fold["name"],
        "n_train": int(len(idx_tr_all)), "n_fit": int(len(fit_idx)),
        "n_val": int(len(val_idx)), "n_cal": int(len(cal_idx)), "n_test": int(len(yte)),
        "gid_overlap": 0, "train_max_date": str(meta["date"][idx_tr_all].max()),
        "test_min_date": str(date_te.min()) if len(date_te) else None,
        "params": {m: models[m]["params"] for m in MODELS},
        "calibrator_params": cal_params,
        "metrics": metric_rows,
        "comparison_tests": comparison_tests,
        "roi_tests": roi_rows,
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


def fmt(x, nd=6):
    if x is None:
        return "NA"
    try:
        v = float(x)
        return f"{v:.{nd}f}" if math.isfinite(v) else "NA"
    except Exception:
        return "NA"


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
            res = run_group_fold(X_full, meta, group, sport_list, fold, full_names,
                                 forward_test=None, full_features=True)
            if res is None:
                continue
            fold_results[f"{group}|{fold['name']}"] = res
            all_comparisons.extend(res["comparison_tests"])
            all_roi_tests.extend(res["roi_tests"])
            log(f"[{group}/{fold['name']}] done")

    f3_results = {}
    for group, sport_list in GROUPS:
        if group == "NFL":
            continue
        f3_fold = dict(name="F3", train=["2023-24", "2024-25", "2025-26"], test="2026-27-Dec")
        res = run_group_fold(X_common, meta, group, sport_list, f3_fold, common_names,
                             forward_test=meta_fwd, full_features=False)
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
        comp_map[(r["group"], r["fold"], r["model"], r["calibration"], r["band"], r["metric"], r["cluster"])] = r
    roi_map = {}
    for r in all_roi_tests:
        roi_map[(r["group"], r["fold"], r["model"], r["calibration"], r["band"], r["fee_schedule"], r["cluster"])] = r
    for res in list(fold_results.values()) + list(f3_results.values()):
        for r in res["comparison_tests"]:
            key = (r["group"], r["fold"], r["model"], r["calibration"], r["band"], r["metric"], r["cluster"])
            m = comp_map.get(key)
            if m:
                r["bh_q"] = m.get("bh_q")
                r["holm_p"] = m.get("holm_p")
        for r in res["roi_tests"]:
            key = (r["group"], r["fold"], r["model"], r["calibration"], r["band"], r["fee_schedule"], r["cluster"])
            m = roi_map.get(key)
            if m:
                r["bh_q"] = m.get("bh_q")
                r["holm_p"] = m.get("holm_p")

    # ---------- gates ----------
    edge_cells = []
    for group, _ in GROUPS:
        for mname in MODELS:
            for cname in CALIBRATORS:
                for band in BANDS:
                    for fee_name in ["taker"]:
                        ok = True
                        detail = {}
                        for fold_name in ["F1", "F2"]:
                            res = fold_results.get(f"{group}|{fold_name}")
                            if res is None:
                                ok = False
                                break
                            rdate = next((r for r in res["roi_tests"] if r["model"] == mname and
                                          r["calibration"] == cname and r["band"] == band and
                                          r["fee_schedule"] == fee_name and r["cluster"] == "date"), None)
                            rgid = next((r for r in res["roi_tests"] if r["model"] == mname and
                                         r["calibration"] == cname and r["band"] == band and
                                         r["fee_schedule"] == fee_name and r["cluster"] == "gid"), None)
                            if rdate is None or rgid is None or rdate["selected_n"] < 50:
                                ok = False
                                detail[fold_name] = {"roi": None if rdate is None else rdate.get("roi"),
                                                     "selected_n": 0 if rdate is None else rdate.get("selected_n")}
                                break
                            cond = (rdate["roi"] > 0 and rgid["roi"] > 0 and
                                    rdate["ci95_lo"] > 0 and rgid["ci95_lo"] > 0 and
                                    rdate.get("bh_q") is not None and rgid.get("bh_q") is not None and
                                    rdate["bh_q"] <= 0.05 and rgid["bh_q"] <= 0.05)
                            detail[fold_name] = {
                                "roi_date": rdate["roi"], "roi_date_ci95": [rdate["ci95_lo"], rdate["ci95_hi"]],
                                "roi_gid": rgid["roi"], "roi_gid_ci95": [rgid["ci95_lo"], rgid["ci95_hi"]],
                                "bh_q_date": rdate.get("bh_q"), "bh_q_gid": rgid.get("bh_q"),
                                "selected_n": rdate["selected_n"],
                            }
                            if not cond:
                                ok = False
                                break
                        if ok:
                            edge_cells.append({"group": group, "model": mname, "calibration": cname,
                                               "band": band, "fee_schedule": fee_name, "detail": detail})
    edge_gate = len(edge_cells) > 0

    deploy_cells = []
    for group, _ in GROUPS:
        for mname in MODELS:
            for cname in CALIBRATORS:
                for metric in ["brier", "log_loss"]:
                    ok = True
                    detail = {}
                    for fold_name in ["F1", "F2"]:
                        res = fold_results.get(f"{group}|{fold_name}")
                        if res is None:
                            ok = False
                            break
                        rows = [r for r in res["comparison_tests"]
                                if r["model"] == mname and r["calibration"] == cname and
                                r["band"] == "all" and r["metric"] == metric]
                        if len(rows) < 2:
                            ok = False
                            break
                        for rr in rows:
                            if not (rr.get("estimate") is not None and rr["estimate"] < 0 and
                                    rr.get("ci95_hi") is not None and rr["ci95_hi"] < 0 and
                                    rr.get("bh_q") is not None and rr["bh_q"] <= 0.05):
                                ok = False
                            detail[f"{fold_name}_{rr['cluster']}"] = {
                                "estimate": rr.get("estimate"),
                                "ci95": [rr.get("ci95_lo"), rr.get("ci95_hi")],
                                "bh_q": rr.get("bh_q"),
                            }
                        if not ok:
                            break
                    if ok:
                        deploy_cells.append({"group": group, "model": mname, "calibration": cname,
                                             "metric": metric, "detail": detail})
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
        "libraries": {"lightgbm": lgb.__version__},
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
            "M1": "unconstrained LightGBM residual anchored on logit(market fair) via init_score; L2 tuned {10,100}",
            "M2": "monotonic-constrained LightGBM residual with monotone_constraints (+1) on logit_fair, f_z, alt_dist where present",
            "M3": "distributional quantile-GBDT: 7 LightGBM quantile models (alpha=0.05..0.95) predicting stat actual, mapped to P(X>=line) by linear CDF interpolation",
            "calibrators": {
                "temperature": "single slope a on logit(p), sigmoid(a*logit(p))",
                "platt": "logistic regression sigmoid(a*logit(p)+b)",
                "beta": "sigmoid(a*log(p)+b*log(1-p)+c), a,b>=0",
                "isotonic": "sklearn IsotonicRegression(increasing=True)",
                "venn_abers": "inductive Venn-Abers via PAVA multiplicative blocks",
            },
            "bands": BANDS,
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                     "maker_stress": "ceil(0.0175*p*(1-p)*100)/100"},
            "roi_rule": "trade within band when p_model > ask + fee",
            "folds": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 zero-refit Dec 2026 real ask (NBA/NHL/POOLED, common features)",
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
    L.append("# FBQ-316 — Monotonic-Constrained GBDT vs Distributional Quantile-GBDT Residual-over-Market-Logit & 5-Way Calibrator Shootout")
    L.append("")
    L.append(f"Generated: {payload['generated_utc']} | Seed: {SEED} | Bootstrap B={B}")
    L.append("")
    L.append("## Verdict")
    g = payload["gates"]
    L.append(f"- **{g['verdict']}**")
    L.append(f"- EDGE gate: `{g['edge_gate']}` (cells: {len(g['edge_cells'])}) | DEPLOYABLE FIX gate: `{g['deployable_fix_gate']}` (cells: {len(g['deployable_fix_cells'])})")
    L.append("")
    L.append("## Data & Split")
    d = payload["data"]
    L.append(f"- Historical rows used (NBA/NHL/NFL, 2023-24..2025-26): {d['historical_rows_used']}; Nov 28-29 excluded; zero gid overlap asserted.")
    L.append(f"- Features: {d['full_features']} full (base market/price features + f_* pregame features, excluding f_p_model/f_p_market); {d['common_features']} common features for F3.")
    L.append(f"- F3 Dec-2026 forward real-ask rows: {d['forward_f3_rows']} across sports {d['forward_f3_sports']}.")
    L.append(f"- Training caps per fold split: fit={CAP_FIT}, val={CAP_VAL}, cal={CAP_CAL} (chronological even subsample).")
    L.append(f"- SQLite opened: {d['sqlite_opened']}. Prediction dumps written: {d['prediction_dumps_written']}.")
    L.append("")
    L.append("## Method")
    L.append("- M1: unconstrained LightGBM with exact logit(p_market) offset (init_score); tuned L2 in {10, 100} on an inner chronological validation split.")
    L.append("- M2: same backbone with LightGBM `monotone_constraints` (+1) on `logit_fair`, `f_z`, `alt_dist` (raw f_z available only in full-feature folds; F3 common features constrain logit_fair and alt_dist).")
    L.append("- M3: distributional quantile-GBDT: 7 LightGBM quantile models (alpha=0.05,0.10,0.25,0.50,0.75,0.90,0.95) predict the conditional stat distribution (`actual`); quantiles are interpolated into a CDF and mapped to P(X>=line) per side.")
    L.append("- All 3 models are wrapped in 5 strictly out-of-fold chronological calibrators fit only on the last 15% of train dates: Temperature, Platt, Beta, Isotonic, Inductive Venn-Abers.")
    L.append("- Bands: pooled (`all`) and predicted-probability bands `p>=0.80`, `p<=0.20`, `0.40-0.60`; metrics are OOS log-loss, Brier, ECE; ROI uses trade rule p_model > ask + exact fee.")
    L.append("- Fees: taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100.")
    L.append("- Paired date- and gid-clustered 95% percentile bootstrap (B=1000) for score deltas vs market on the same rows and for ROI; BH + Holm over the full family of score and ROI hypotheses.")
    L.append("- EDGE gate: positive post-fee ROI in both F1 & F2 with selected_n>=50, date- and gid-clustered 95% CI > 0, and BH q<=0.05. DEPLOYABLE FIX gate: significant OOS improvement over market baseline on full test universe in both folds (estimate<0, CI hi<0, BH q<=0.05) for both metrics and both clusters.")
    L.append("")

    for key in sorted(payload["folds"].keys()):
        res = payload["folds"][key]
        L.append(f"## {res['group']} / {res['fold']} (train rows={res['n_train']}, test n={res['n_test']}, gid_overlap={res['gid_overlap']})")
        L.append("")
        L.append("Metrics by model x calibrator x band (OOS):")
        L.append("| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |")
        L.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
        for r in res["metrics"]:
            if r["n"] == 0:
                continue
            L.append(f"| {r['model']} | {r['calibration']} | {r['band']} | {r['n']} | {fmt(r['brier'])} | "
                     f"{fmt(r['log_loss'])} | {fmt(r['ece_10bin'])} | {fmt(r['mean_prediction'],4)} | {fmt(r['observed_rate'],4)} |")
        L.append("")
        L.append("Paired score comparisons vs market (negative = better; all band, date cluster):")
        L.append("| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |")
        L.append("|---|---|---|---:|---|---|---:|---:|")
        for mname in MODELS:
            for cname in CALIBRATORS:
                for metric in ["brier", "log_loss"]:
                    rd = next((r for r in res["comparison_tests"] if r["model"] == mname and r["calibration"] == cname and r["band"] == "all" and r["metric"] == metric and r["cluster"] == "date"), None)
                    rg = next((r for r in res["comparison_tests"] if r["model"] == mname and r["calibration"] == cname and r["band"] == "all" and r["metric"] == metric and r["cluster"] == "gid"), None)
                    if rd is None:
                        continue
                    L.append(f"| {mname} | {cname} | {metric} | {fmt(rd['estimate'])} | "
                             f"[{fmt(rd['ci95_lo'])}, {fmt(rd['ci95_hi'])}] | "
                             f"[{fmt(rg['ci95_lo'] if rg else None)}, {fmt(rg['ci95_hi'] if rg else None)}] | "
                             f"{fmt(rd.get('bh_q'),4)} | {fmt(rg.get('bh_q') if rg else None,4)} |")
        L.append("")
        L.append("Post-fee ROI cells (taker primary; maker stress in JSON):")
        L.append("| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |")
        L.append("|---|---|---|---:|---:|---|---|---:|---:|")
        for r in res["roi_tests"]:
            if r["fee_schedule"] != "taker" or r["cluster"] != "date":
                continue
            rg = next((x for x in res["roi_tests"] if x["model"] == r["model"] and x["calibration"] == r["calibration"] and x["band"] == r["band"] and x["fee_schedule"] == r["fee_schedule"] and x["cluster"] == "gid"), None)
            L.append(f"| {r['model']} | {r['calibration']} | {r['band']} | {r['selected_n']} | {fmt(r['roi'],4)} | "
                     f"[{fmt(r['ci95_lo'],4)}, {fmt(r['ci95_hi'],4)}] | "
                     f"[{fmt(rg['ci95_lo'] if rg else None,4)}, {fmt(rg['ci95_hi'] if rg else None,4)}] | "
                     f"{fmt(r.get('bh_q'),4)} | {fmt(rg.get('bh_q') if rg else None,4)} |")
        L.append("")

    mu = payload["multiplicity"]
    L.append("## Multiplicity")
    L.append(f"- Full-family tests: {mu['n_tests']} (score={mu['n_score_tests']}, ROI={mu['n_roi_tests']}); BH q<=0.05: {mu['n_bh_le_0.05']}; min BH q={fmt(mu['min_bh_q'],6)}; min Holm p={fmt(mu['min_holm_p'],6)}.")
    L.append("")
    L.append("## F3 Dec-2026 zero-refit real-ask sanity check")
    for key in sorted(payload["f3_forward_reduced"].keys()):
        res = payload["f3_forward_reduced"][key]
        L.append(f"### {res['group']} / F3 (n={res['n_test']})")
        L.append("| model | cal | band | n | Brier | log-loss | ECE10 |")
        L.append("|---|---|---|---:|---:|---:|---:|")
        for r in res["metrics"]:
            if r["model"] == "market" or r["n"] == 0:
                continue
            if r["band"] != "all":
                continue
            L.append(f"| {r['model']} | {r['calibration']} | {r['band']} | {r['n']} | {fmt(r['brier'])} | {fmt(r['log_loss'])} | {fmt(r['ece_10bin'])} |")
        L.append("")
        L.append("Post-fee ROI (taker, date cluster):")
        L.append("| model | cal | band | n sel | ROI | date 95% CI |")
        L.append("|---|---|---|---:|---:|---|")
        for r in res["roi_tests"]:
            if r["fee_schedule"] != "taker" or r["cluster"] != "date" or r["model"] == "market":
                continue
            L.append(f"| {r['model']} | {r['calibration']} | {r['band']} | {r['selected_n']} | {fmt(r['roi'],4)} | "
                     f"[{fmt(r['ci95_lo'],4)}, {fmt(r['ci95_hi'],4)}] |")
        L.append("")
    L.append("## Gates")
    L.append(f"- EDGE cells: {len(g['edge_cells'])}")
    for c in g["edge_cells"][:10]:
        L.append(f"  - {c['group']} {c['model']} {c['calibration']} {c['band']} {c['fee_schedule']}")
    L.append(f"- DEPLOYABLE FIX cells: {len(g['deployable_fix_cells'])}")
    for c in g["deployable_fix_cells"][:20]:
        L.append(f"  - {c['group']} {c['model']} {c['calibration']} {c['metric']}")
    L.append("")
    L.append("## Hygiene")
    L.append("- Read-only derived parquet inputs only; SQLite not opened; no bets/APIs/secrets; no raw prediction dumps created or retained; no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(payload):
    g = payload["gates"]
    mu = payload["multiplicity"]
    f1 = payload["folds"].get("POOLED|F1")
    f2 = payload["folds"].get("POOLED|F2")

    def getm(res, model, metric, cal="venn_abers", band="all"):
        if res is None:
            return None
        if model == "market":
            cal = "market"
        r = next((x for x in res["metrics"] if x["model"] == model and x["calibration"] == cal and x["band"] == band), None)
        return r.get(metric) if r else None

    lines = []
    lines.append(f"## {STUDY} — Monotonic/Quantile GBDT residual-over-market-logit + 5-way calibrator shootout (2026-12-23)")
    lines.append(f"1. **Verdict:** **{g['verdict']}** (EDGE={g['edge_gate']}, DEPLOYABLE_FIX={g['deployable_fix_gate']}); 3 models (M1 unconstrained LGBM, M2 monotonic LGBM on logit_fair/f_z/alt_dist, M3 quantile-GBDT distributional) x 5 chronological calibrators (Temperature, Platt, Beta, Isotonic, Venn-Abers); F1/F2 zero gid overlap, Nov 28-29 excluded.")
    lines.append(f"2. **OOS metrics (POOLED all-band Brier/log-loss):** market {fmt(getm(f1,'market','brier'),4)}/{fmt(getm(f1,'market','log_loss'),4)} F1, {fmt(getm(f2,'market','brier'),4)}/{fmt(getm(f2,'market','log_loss'),4)} F2; M1 VA {fmt(getm(f1,'m1_unconstrained_lgbm','brier'),4)}/{fmt(getm(f1,'m1_unconstrained_lgbm','log_loss'),4)} F1, {fmt(getm(f2,'m1_unconstrained_lgbm','brier'),4)}/{fmt(getm(f2,'m1_unconstrained_lgbm','log_loss'),4)} F2; M2 VA {fmt(getm(f1,'m2_monotonic_lgbm','brier'),4)}/{fmt(getm(f1,'m2_monotonic_lgbm','log_loss'),4)} F1, {fmt(getm(f2,'m2_monotonic_lgbm','brier'),4)}/{fmt(getm(f2,'m2_monotonic_lgbm','log_loss'),4)} F2; M3 VA {fmt(getm(f1,'m3_quantile_gbdt','brier'),4)}/{fmt(getm(f1,'m3_quantile_gbdt','log_loss'),4)} F1, {fmt(getm(f2,'m3_quantile_gbdt','brier'),4)}/{fmt(getm(f2,'m3_quantile_gbdt','log_loss'),4)} F2.")
    lines.append(f"3. **Multiplicity / CIs:** B=1000 paired date- and gid-clustered bootstrap; full-family BH+Holm over {mu['n_tests']} tests (score={mu['n_score_tests']}, ROI={mu['n_roi_tests']}), BH q<=0.05={mu['n_bh_le_0.05']}, min BH q={fmt(mu['min_bh_q'],6)}, min Holm p={fmt(mu['min_holm_p'],6)}; EDGE cells={len(g['edge_cells'])}, DEPLOYABLE FIX cells={len(g['deployable_fix_cells'])}.")
    lines.append("4. **Mechanism / F3:** monotone constraints and quantile-CDF mapping are compared head-to-head on the same market-logit residual backbone; tail-band (p>=0.80, p<=0.20, 0.40-0.60) log-loss/Brier/ECE and post-fee taker/maker ROI reported in JSON; F3 Dec-2026 zero-refit real-ask sanity check included (NBA/NHL/POOLED).")
    lines.append("5. **Artifacts:** `fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.py`, `.json`, `.md`; read-only parquet inputs only, no SQLite, no prediction dumps retained, no bets/APIs/secrets, no git commit/push.")
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
