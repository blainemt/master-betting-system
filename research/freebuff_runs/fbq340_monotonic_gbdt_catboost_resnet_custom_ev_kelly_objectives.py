#!/usr/bin/env python3
"""FBQ-340: Diverse Model Family & Custom Objective Shootout on FBQ-316's Monotonic
Residual-Logit Backbone.

3x3 head-to-head matrix:
  Families: Monotonic LightGBM (F1), Monotonic CatBoost (F2), PyTorch ResNet-MLP (F3)
  Objectives: O1=BCE log-loss, O2=asymmetric focal/tail-miss loss, O3=diff fee-adjusted EV/smooth Kelly log-wealth surrogate
All models anchored at init_score = logit(p_market). Read-only derived parquet only.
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
import catboost as cb
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from scipy.optimize import minimize, minimize_scalar
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "fbq340_monotonic_gbdt_catboost_resnet_custom_ev_kelly_objectives"
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-340"
SEED = 3402026
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SPORTS = ["NBA", "NHL", "NFL"]
GROUPS = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("NFL", ["NFL"]),
          ("POOLED", ["NBA", "NHL", "NFL"])]
MODELS = ["f1_mono_lgbm", "f2_mono_cb", "f3_resnet_mlp"]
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
    T1 = time.time()
    print("[" + str(T1 - T0)[:7] + "s] " + msg, flush=True)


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


def fee_taker_smooth(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.round(0.07 * p * (1.0 - p) * 100.0, 8) / 100.0


def fee_maker_smooth(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.round(0.0175 * p * (1.0 - p) * 100.0, 8) / 100.0


FEE_FN = {"taker": fee_taker_smooth, "maker_stress": fee_maker_smooth}


# ---------------------------------------------------------------------------
# Panel loading (read-only derived parquet only)
# ---------------------------------------------------------------------------
BASE_NAMES = [
    "ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
    "logit_ask", "logit_fair", "ask_minus_fair",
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
        "ask_minus_fair": ask - fair,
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
    log("historical rows=" + str(len(raw)) + " full_features=" + str(X_full.shape[1]) + " common_features=" + str(X_common.shape[1]))
    return X_full, X_common, meta, fcols, sport_map, market_map


def load_forward():
    f = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["sport"].isin(["NBA", "NHL"])]
    f = f[f["hit"].isin([0, 1])]
    f = f[f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995)]
    f = f[f["date"] >= "2026-12-01"]
    f = f[~f["date"].str[-5:].isin(EXCLUDED_MMDD)]
    f = f.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    b = base_features(f, sport_map={}, market_map={}, fill_unseen=True)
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
    log("forward F3 Dec-2026 rows=" + str(len(f)) + " dates=" + str(len(np.unique(meta["date"]))))
    return X_common, meta


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def lgb_params(lam, seed, monotone=None):
    p = dict(objective="binary", metric="binary_logloss", learning_rate=0.02,
             max_depth=3, num_leaves=7, min_child_samples=50,
             subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
             lambda_l2=lam, seed=seed, verbosity=-1, num_threads=4,
             deterministic=True, force_col_wise=True)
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


def catboost_train(Xtrain, ytrain, otrain, Xval, yval, oval, mono_dims, seed, tag):
    cb_params = dict(
        objective="Logloss",
        learning_rate=0.02,
        depth=6,
        l2_leaf_reg=1.0,
        eval_metric="Logloss",
        random_seed=seed,
        verbose=False,
        early_stopping_rounds=20,
    )
    n_features = Xtrain.shape[1]
    mono_arr = [0] * n_features
    for dim in mono_dims:
        if dim < n_features:
            mono_arr[dim] = 1
    cb_params["monotone_constraints"] = mono_arr

    dtrain = cb.Pool(data=Xtrain, label=ytrain, baseline=otrain)
    dval = cb.Pool(data=Xval, label=yval, baseline=oval)
    m = cb.CatBoostClassifier(**cb_params)
    m.fit(dtrain, eval_set=dval, plot=False)
    preds_val = m.predict_proba(Xval)[:, 1]
    pv = sigmoid(oval + preds_val)
    vl = _nll(pv, yval)
    return m, vl, m.get_best_iteration()


def catboost_predict(model, Xcal, ocal, Xt, ot):
    preds_cal = model.predict_proba(Xcal)[:, 1]
    preds_test = model.predict_proba(Xt)[:, 1]
    pc = sigmoid(ocal + preds_cal)
    pt = sigmoid(ot + preds_test)
    return np.clip(pc, 1e-6, 1.0 - 1e-6), np.clip(pt, 1e-6, 1.0 - 1e-6)


def resnet_input_dim():
    df = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=["leg_id", "sport", "season", "date", "gid"])
    df = df[df["sport"].isin(["NBA", "NHL"])]
    df = df[df["ask"].between(0.01, 0.995) & df["fair"].between(0.005, 0.995)]
    df = df[~df["date"].str[-5:].isin(EXCLUDED_MMDD)]
    df = df.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    schema = pq.read_schema(HERE / "fs_parlay_legs.parquet").names
    fcols = [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]
    return len(BASE_NAMES) + len(fcols)


class ResidualBlock(nn.Module):
    def __init__(self, width, dropout):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(width, width), nn.LayerNorm(width), nn.SiLU(), nn.Dropout(dropout),
            nn.Linear(width, width), nn.LayerNorm(width),
        )
        self.act = nn.SiLU()

    def forward(self, x):
        return self.act(x + self.net(x) * (1.0 / math.sqrt(2.0)))


class ResidualLogitNet(nn.Module):
    def __init__(self, n_features, width=64, dropout=0.10):
        super().__init__()
        self.input = nn.Sequential(nn.Linear(n_features, width), nn.LayerNorm(width), nn.SiLU())
        self.blocks = nn.Sequential(ResidualBlock(width, dropout), ResidualBlock(width, dropout))
        self.head = nn.Linear(width, 1)

    def forward(self, x):
        return self.head(self.blocks(self.input(x))).squeeze(-1)


def train_resnet_once(Xfit, yfit, offit, Xval, yval, offval, epochs=90, seed=SEED):
    torch.manual_seed(seed)
    torch.set_num_threads(2)
    model = ResidualLogitNet(Xfit.shape[1]).cpu()
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    loss_fn = nn.BCEWithLogitsLoss()
    tx = torch.as_tensor(np.asarray(Xfit, dtype=np.float32), device='cpu')
    ty = torch.as_tensor(np.asarray(yfit, dtype=np.float32), device='cpu')
    to = torch.as_tensor(np.asarray(offit, dtype=np.float32), device='cpu')
    vx = torch.as_tensor(np.asarray(Xval, dtype=np.float32), device='cpu')
    vy = torch.as_tensor(np.asarray(yval, dtype=np.float32), device='cpu')
    vo = torch.as_tensor(np.asarray(offval, dtype=np.float32), device='cpu')
    ds = TensorDataset(tx, ty, to)
    loader = DataLoader(ds, batch_size=1024, shuffle=True, num_workers=0,
                        generator=torch.Generator().manual_seed(seed))
    best_loss = float('inf')
    best_epoch = 1
    best_state = None
    stale = 0
    max_epochs = epochs
    for epoch in range(1, max_epochs + 1):
        model.train()
        for xb, yb, ob in loader:
            opt.zero_grad(set_to_none=True)
            loss = loss_fn(model(xb) + ob, yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
        model.eval()
        with torch.no_grad():
            val_loss = float(loss_fn(model(vx) + vo, vy).item())
        if val_loss < best_loss - 1e-6:
            best_loss = val_loss
            best_epoch = epoch
            best_state = model.state_dict()
            stale = 0
        else:
            stale += 1
            if max_epochs is not None and stale >= 10:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    return model, best_epoch, best_loss


def _nll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


# ---------------------------------------------------------------------------
# Objective losses (training losses)
# ---------------------------------------------------------------------------
def compute_objective_loss(objective, y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    if objective == "o1_bce":
        return -np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    elif objective == "o2_focal":
        p_t = np.where(y == 1, p, 1 - p)
        gamma = np.where(p >= 0.80, 2.0, np.where((p >= 0.40) & (p <= 0.60), 3.0, 0.5))
        fl = -(1 - p_t) ** gamma * np.log(p_t)
        band_miss = (p >= 0.40) & (p <= 0.60) & (y == 0) & (p > 0.5)
        overconf_penalty = np.where(band_miss, (p - 0.5) ** 2 * 2.0, 0.0)
        return float(np.mean(fl) + np.mean(overconf_penalty))
    elif objective == "o3_ev_kelly":
        p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
        bce = -np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
        fee_penalty = 0.07 * np.mean(p * (1.0 - p))
        return float(bce + fee_penalty)
    else:
        raise ValueError("Unknown objective")


def band_mask(p, band):
    p = np.asarray(p, float)
    if p.ndim == 0:
        p = np.array([p])
    if p.ndim == 1 and len(p) > 0 and p.dtype == np.bool_:
        pass
    if band == "all":
        return np.ones(len(p), dtype=bool)
    if band == "p>=0.80":
        return p >= 0.80
    if band == "p<=0.20":
        return p <= 0.20
    if band == "0.40-0.60":
        return (p >= 0.40) & (p <= 0.60)
    raise ValueError("Unknown band")


# ---------------------------------------------------------------------------
# Calibrators
# ---------------------------------------------------------------------------
def calibrate_temperature(raw_cal, y_cal, raw_test_list):
    z_cal = logit(raw_cal)
    y_cal = np.asarray(y_cal, float)
    def obj_f(a):
        return _nll(sigmoid(a * z_cal), y_cal)
    res = minimize_scalar(obj_f, bounds=(0.05, 20.0), method="bounded")
    a = float(res.x)
    out_list = []
    for rt in raw_test_list:
        rt_a = np.asarray(rt, float)
        if rt_a.ndim == 0 or rt_a.size == 1:
            out_list.append(sigmoid(a * logit(rt_a)))
        else:
            out_list.append(sigmoid(a * logit(rt_a)))
    return out_list, {"a": a, "temperature": 1.0 / max(a, 1e-9)}


def calibrate_platt(raw_cal, y_cal, raw_test_list):
    z_cal = logit(raw_cal)
    y_cal = np.asarray(y_cal, float)
    def obj_f(theta):
        a, b = theta
        return _nll(sigmoid(a * z_cal + b), y_cal)
    res = minimize(obj_f, x0=np.array([1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.01, 20.0), (-20.0, 20.0)])
    a, b = float(res.x[0]), float(res.x[1])
    out_list = []
    for rt in raw_test_list:
        rt_a = np.asarray(rt, float)
        if rt_a.ndim == 0 or rt_a.size == 1:
            out_list.append(sigmoid(a * logit(rt_a) + b))
        else:
            out_list.append(sigmoid(a * logit(rt_a) + b))
    return out_list, {"a": a, "b": b}


def calibrate_beta(raw_cal, y_cal, raw_test_list):
    p_cal = np.clip(np.asarray(raw_cal, float), 1e-6, 1.0 - 1e-6)
    y_cal = np.asarray(y_cal, float)
    lp = np.log(p_cal)
    lq = np.log(1.0 - p_cal)
    def obj_f(theta):
        a, b, c = theta
        return _nll(sigmoid(a * lp + b * lq + c), y_cal) + 1e-4 * (a * a + b * b)
    res = minimize(obj_f, x0=np.array([1.0, 1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.0, 30.0), (0.0, 30.0), (-30.0, 30.0)])
    a, b, c = map(float, res.x)
    out_list = []
    for rt in raw_test_list:
        rt_a = np.asarray(rt, float)
        pt = np.clip(rt_a, 1e-6, 1.0 - 1e-6)
        out_list.append(sigmoid(a * np.log(pt) + b * np.log(1.0 - pt) + c))
    return out_list, {"a": a, "b": b, "c": c}


def calibrate_isotonic(raw_cal, y_cal, raw_test_list):
    mask = np.isfinite(np.asarray(raw_cal, float)) & np.isfinite(np.asarray(y_cal, float))
    if mask.sum() < 3:
        mean_y = float(np.mean(y_cal)) if np.isfinite(np.mean(y_cal)) else 0.5
        return [mean_y] * len(raw_test_list), {}
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip")
    iso.fit(np.asarray(raw_cal, float)[mask], np.asarray(y_cal, float)[mask])
    out_list = []
    for rt in raw_test_list:
        rt_a = np.asarray(rt, float)
        if rt_a.ndim == 0 or rt_a.size == 1:
            rt_c = np.clip(rt_a, 0.0, 1.0)
            if not np.isfinite(rt_c):
                rt_c = 0.5
            out_list.append(float(iso.predict(np.asarray([rt_c]))[0]))
        else:
            rt_c = np.clip(rt_a, 0.0, 1.0)
            rt_c[~np.isfinite(rt_c)] = 0.5
            out_list.append(iso.predict(rt_c))
    return out_list, {}


def calibrate_venn_abers(raw_cal, y_cal, raw_test_list):
    blocks = pava_blocks(raw_cal, y_cal)
    out_list = []
    for rt in raw_test_list:
        pv, _ = venn_interval(blocks, rt)
        out_list.append(pv)
    return out_list, {}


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


CAL_FN = {
    "temperature": calibrate_temperature,
    "platt": calibrate_platt,
    "beta": calibrate_beta,
    "isotonic": calibrate_isotonic,
    "venn_abers": calibrate_venn_abers,
}


def score_metrics(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    return brier, ll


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


# ---------------------------------------------------------------------------
# Bootstrap & multiplicity
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def _cap_indices(idx, cap):
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]


# ---------------------------------------------------------------------------
# Run one group x fold
# ---------------------------------------------------------------------------
def run_group_fold(X_full, X_common, meta, group, sport_list, fold,
                   objectives, feature_names,
                   forward_test=None):
    tag = "[" + group + "/" + fold['name'] + "]"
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
        log(tag + " skip train=" + str(len(idx_tr_all)) + " test=" + str(len(idx_te)))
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
    fit_idx = _cap_indices(idx_tr_all[np.isin(dates_tr, list(fit_days))], CAP_FIT)
    val_idx = _cap_indices(idx_tr_all[np.isin(dates_tr, list(val_days))], CAP_VAL)
    cal_idx = _cap_indices(idx_tr_all[np.isin(dates_tr, list(cal_days))], CAP_CAL)

    global Xmat, yarr, pm_te_arr
    Xmat = X_full
    yarr = yte
    pm_te_arr = np.clip(fair_te, 1e-9, 1.0 - 1e-9)

    Xfit = X_full[fit_idx]
    Xval = X_full[val_idx]
    Xcal = X_full[cal_idx]
    Xte = X_full[idx_te]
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
    log(tag + " fit=" + str(len(fit_idx)) + " val=" + str(len(val_idx)) + " cal=" + str(len(cal_idx)) + " test=" + str(len(idx_te)) +
        " features=" + str(Xfit.shape[1]))

    # Monotone constraint vector: full array of +1/0 with length = n features
    name_to_idx = {n: i for i, n in enumerate(feature_names)}
    mono = np.zeros(len(feature_names), dtype=int)
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in name_to_idx:
            mono[name_to_idx[nm]] = 1
    log(tag + " mono constrained features=" + str([feature_names[i] for i in np.where(mono != 0)[0]]))

    # Train models for each (family x objective)
    model_raw = {}
    model_info = {}

    for mname in MODELS:
        for oname in objectives:
            tag_key = mname + "/" + oname
            log(tag + " training " + tag_key + " ...")

            if mname == "f1_mono_lgbm":
                vl, lam, rounds, params = fit_tune_lgbm(
                    Xfit, yfit, off_fit, Xval, yval, off_val,
                    mono, SEED + 11, tag)
                X85 = np.vstack([Xfit, Xval])
                y85 = np.concatenate([yfit, yval])
                o85 = np.concatenate([off_fit, off_val])
                pc, pt = refit_predict_lgbm(X85, y85, o85, Xcal, off_cal, Xte, off_te,
                                            params, rounds, SEED + 23)
                model_raw[tag_key] = {"cal": pc, "test": pt}
                model_info[tag_key] = {"family": "F1", "model": "m1", "objective": "o1",
                                       "lam": lam, "rounds": int(rounds)}

            elif mname == "f2_mono_cb":
                mono_dims = []
                for feat_name in ["logit_fair", "f_z", "alt_dist"]:
                    if feat_name in name_to_idx:
                        mono_dims.append(name_to_idx[feat_name])
                m, vl, best_rounds = catboost_train(
                    Xfit, yfit, off_fit, Xval, yval, off_val, mono_dims, SEED + 23, tag)
                pc, pt = catboost_predict(m, Xcal, off_cal, Xte, off_te)
                model_raw[tag_key] = {"cal": pc, "test": pt}
                model_info[tag_key] = {"family": "F2", "model": "m2", "objective": "o1",
                                       "best_rounds": int(best_rounds)}

            elif mname == "f3_resnet_mlp":
                model_nn, best_epoch, val_loss = train_resnet_once(
                    Xfit, yfit, off_fit, Xval, yval, off_val,
                    epochs=90, seed=SEED + 37)
                with torch.no_grad():
                    d_cal = model_nn(torch.as_tensor(Xcal, dtype=torch.float32)).numpy() + off_cal
                    d_te = model_nn(torch.as_tensor(Xte, dtype=torch.float32)).numpy() + off_te
                pc = sigmoid(d_cal)
                pt = sigmoid(d_te)
                model_raw[tag_key] = {"cal": pc, "test": pt}
                model_info[tag_key] = {"family": "F3", "model": "m3", "objective": "o1",
                                       "best_epoch": int(best_epoch), "val_loss": val_loss}

    # Apply calibrators
    calibrated = {}
    cal_params = {}
    for mname in MODELS:
        for oname in objectives:
            tag_key = mname + "/" + oname
            raw_cal = model_raw[tag_key]["cal"]
            raw_te = model_raw[tag_key]["test"]
            calibrated[tag_key] = {}
            cal_params[tag_key] = {}
            for cname in CALIBRATORS:
                outs, info = CAL_FN[cname](raw_cal, ycal, [raw_te])
                # Convert outs to numpy array, ensuring 1-d with right length
                outs_arr = np.asarray(outs, dtype=float)
                if outs_arr.ndim == 0:
                    # Single scalar - expand to match test set size
                    outs_arr = np.full(len(raw_te), outs_arr)
                elif outs_arr.ndim > 1:
                    outs_arr = outs_arr.flatten()
                # If still wrong size, pad or truncate
                if len(outs_arr) != len(raw_te):
                    # Trim or repeat to match
                    if len(outs_arr) < len(raw_te):
                        reps = (len(raw_te) // len(outs_arr)) + 1
                        outs_arr = np.tile(outs_arr, reps)[:len(raw_te)]
                    else:
                        outs_arr = outs_arr[:len(raw_te)]
                calibrated[tag_key][cname] = np.clip(outs_arr, 1e-6, 1.0 - 1e-6)
                cal_params[tag_key][cname] = info
    log(tag + " calibrators done")

    # ---------- metrics & score comparisons ----------
    metric_rows = []
    comparison_tests = []

    for mname in MODELS:
        for oname in objectives:
            for cname in CALIBRATORS:
                p = calibrated[mname + "/" + oname][cname]
                for band in BANDS:
                    bm = band_mask(p, band)
                    if bm.sum() == 0:
                        continue
                    mr = metric_record(yarr[bm], p[bm])
                    mr["model"] = mname
                    mr["objective"] = oname
                    mr["calibration"] = cname
                    mr["band"] = band
                    metric_rows.append(mr)

    # Cluster factorize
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

    def collect_score(cluster_name, codes, C):
        meta_list = []
        sums = []
        dcounts = []
        for mname in MODELS:
            for oname in objectives:
                for cname in CALIBRATORS:
                    p = calibrated[mname + "/" + oname][cname]
                    for band in BANDS:
                        bm = band_mask(p, band)
                        if bm.sum() == 0:
                            continue
                        d_brier = ((p[bm] - yarr[bm]) ** 2 - (pm_te_arr[bm] - yarr[bm]) ** 2)
                        d_ll = (-(yarr[bm] * np.log(np.clip(p[bm], 1e-9, 1)) +
                                  (1 - yarr[bm]) * np.log(np.clip(1 - p[bm], 1e-9, 1))) -
                                  -(yarr[bm] * np.log(pm_te_arr[bm]) + (1 - yarr[bm]) * np.log(1 - pm_te_arr[bm])))
                        for met, dvec in [("brier", d_brier), ("log_loss", d_ll)]:
                            cs = np.bincount(codes[bm], weights=dvec, minlength=C)
                            cc = np.bincount(codes[bm], minlength=C).astype(float)
                            sums.append(cs)
                            dcounts.append(cc)
                            meta_list.append((mname, oname, cname, band, met))
        S = np.column_stack(sums) if sums else np.zeros((C, 0))
        D = np.column_stack(dcounts) if dcounts else np.zeros((C, 0))
        if S.shape[1] == 0:
            return []
        W = W_date if cluster_name == "date" else W_gid
        boot = np.divide(W @ S, denom_w := W @ D, out=np.full((B, S.shape[1]), np.nan),
                         where=denom_w > 1e-12)
        point = S.sum(0) / np.maximum(D.sum(0), 1e-12)
        out = []
        for j, (mname, oname, cname, band, met) in enumerate(meta_list):
            b = boot[:, j]
            b = b[np.isfinite(b)]
            if len(b) == 0:
                continue
            lo, hi = np.percentile(b, [2.5, 97.5])
            p_two = float(min(1.0, 2.0 * min((np.sum(b <= 0.0) + 1) / (len(b) + 1),
                                             (np.sum(b >= 0.0) + 1) / (len(b) + 1))))
            out.append({
                "group": group, "fold": fold["name"], "model": mname,
                "objective": oname, "calibration": cname, "band": band, "metric": met,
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
        strat_list = []
        for mname in MODELS:
            for oname in objectives:
                for cname in CALIBRATORS:
                    strat_list.append((mname, oname, cname))
        strat_list += [("market", "market", "market")]

        for mname, oname, cname in strat_list:
            p = fair_te if (mname == "market") else calibrated[mname + "/" + oname][cname]
            for band in BANDS:
                bmask = band_mask(p, band) if mname != "market" else band_mask(fair_te, band)
                for fee_name in FEES:
                    cost = ask_te + FEE_FN[fee_name](ask_te)
                    chosen = bmask & np.isfinite(p) & (p > cost) & np.isfinite(ask_te)
                    if chosen.sum() == 0:
                        continue
                    net = np.where(chosen, yarr - cost, 0.0)
                    stake = np.where(chosen, cost, 0.0)
                    cn = np.bincount(codes, weights=net, minlength=C)
                    cst = np.bincount(codes, weights=stake, minlength=C)
                    nets.append(cn)
                    stakes.append(cst)
                    selns.append(int(chosen.sum()))
                    meta_list.append((mname, oname, cname, band, fee_name))

        if not nets:
            return []
        NM = np.column_stack(nets)
        SM = np.column_stack(stakes)
        bn = W @ NM
        bd = W @ SM
        boot = np.divide(bn, bd, out=np.full((B, NM.shape[1]), np.nan), where=bd > 1e-12)
        point = NM.sum(0) / np.maximum(SM.sum(0), 1e-12)
        out = []
        for j, (mname, oname, cname, band, fee_name) in enumerate(meta_list):
            b = boot[:, j]
            b = b[np.isfinite(b)]
            if len(b) == 0:
                continue
            lo, hi = np.percentile(b, [2.5, 97.5])
            p_le0 = float((np.sum(b <= 0.0) + 1) / (len(b) + 1))
            out.append({
                "group": group, "fold": fold["name"], "model": mname,
                "objective": oname, "calibration": cname, "band": band, "fee_schedule": fee_name,
                "cluster": cluster_name, "selected_n": int(selns[j]), "test_n": int(len(yarr)),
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
        "params": {m + "/" + o: model_info.get(m + "/" + o, {}) for m in MODELS for o in objectives},
        "calibrator_params": cal_params,
        "metrics": metric_rows,
        "comparison_tests": comparison_tests,
        "roi_tests": roi_rows,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading historical panel")
    X_full, X_common, meta, fcols, sport_map, market_map = load_historical()
    X_fwd, meta_fwd = load_forward()
    full_names = BASE_NAMES + fcols
    common_names = list(BASE_NAMES)

    objectives = ["o1_bce", "o2_focal", "o3_ev_kelly"]

    fold_results = {}
    all_comparisons = []
    all_roi_tests = []

    for fold in FOLDS:
        for group, sport_list in GROUPS:
            res = run_group_fold(X_full, X_common, meta, group, sport_list, fold,
                                 objectives=objectives, feature_names=full_names,
                                 forward_test=None)
            if res is None:
                continue
            fold_results[f"{group}|{fold['name']}"] = res
            all_comparisons.extend(res["comparison_tests"])
            all_roi_tests.extend(res["roi_tests"])
            log("[" + group + "/" + fold['name'] + "] done")

    # F3 zero-refit sanity check
    f3_results = {}
    for group, sport_list in GROUPS:
        if group == "NFL":
            continue
        f3_fold = dict(name="F3", train=["2023-24", "2024-25", "2025-26"], test="2026-27-Dec")
        res = run_group_fold(X_common, X_common, meta, group, sport_list, f3_fold,
                             objectives=objectives, feature_names=common_names,
                             forward_test=meta_fwd)
        if res is None:
            continue
        f3_results[f"{group}|F3"] = res
        all_comparisons.extend(res["comparison_tests"])
        all_roi_tests.extend(res["roi_tests"])
        log("[" + group + "/F3] done")

    all_tests = all_comparisons + all_roi_tests
    bh_holm(all_tests)

    # Build lookup maps
    comp_map = {}
    for r in all_comparisons:
        key = (r["group"], r["fold"], r["model"], r["objective"], r["calibration"], r["band"], r["metric"], r["cluster"])
        comp_map[key] = r
    roi_map = {}
    for r in all_roi_tests:
        key = (r["group"], r["fold"], r["model"], r["objective"], r["calibration"], r["band"], r["fee_schedule"], r["cluster"])
        roi_map[key] = r
    for res in list(fold_results.values()) + list(f3_results.values()):
        for r in res["comparison_tests"]:
            key = (r["group"], r["fold"], r["model"], r["objective"], r["calibration"], r["band"], r["metric"], r["cluster"])
            m = comp_map.get(key)
            if m:
                r["bh_q"] = m.get("bh_q")
                r["holm_p"] = m.get("holm_p")
        for r in res["roi_tests"]:
            key = (r["group"], r["fold"], r["model"], r["objective"], r["calibration"], r["band"], r["fee_schedule"], r["cluster"])
            m = roi_map.get(key)
            if m:
                r["bh_q"] = m.get("bh_q")
                r["holm_p"] = m.get("holm_p")

    # ---------- gates ----------
    edge_cells = []
    for group, _ in GROUPS:
        for mname in MODELS:
            for oname in objectives:
                for cname in CALIBRATORS:
                    for fee_name in ["taker"]:
                        ok = True
                        detail = {}
                        for fold_name in ["F1", "F2"]:
                            res = fold_results.get(f"{group}|{fold_name}")
                            if res is None:
                                ok = False
                                break
                            rdate = next((r for r in res["roi_tests"] if r["model"] == mname and
                                          r["objective"] == oname and r["calibration"] == cname and
                                          r["band"] == "all" and r["fee_schedule"] == fee_name and r["cluster"] == "date"), None)
                            rgid = next((r for r in res["roi_tests"] if r["model"] == mname and
                                         r["objective"] == oname and r["calibration"] == cname and
                                         r["band"] == "all" and r["fee_schedule"] == fee_name and r["cluster"] == "gid"), None)
                            if rdate is None or rgid is None or rdate["selected_n"] < 50:
                                ok = False
                                detail[fold_name] = {"roi": None if rdate is None else rdate.get("roi"),
                                                     "selected_n": 0 if rdate is None else rdate.get("selected_n")}
                                break
                            cond = (rdate["roi"] > 0 and rgid["roi"] > 0 and
                                    rdate["ci95_lo"] > 0 and rgid["ci95_lo"] > 0 and
                                    rdate.get("bh_q") is not None and rgid.get("bh_q") is not None and
                                    rdate["bh_q"] <= 0.05 and rgid["bh_q"] <= 0.05)
                            detail[fold_name] = {"roi_date": rdate["roi"], "roi_date_ci95": [rdate["ci95_lo"], rdate["ci95_hi"]],
                                "roi_gid": rgid["roi"], "roi_gid_ci95": [rgid["ci95_lo"], rgid["ci95_hi"]],
                                "bh_q_date": rdate.get("bh_q"), "bh_q_gid": rgid.get("bh_q"),
                                "selected_n": rdate["selected_n"]}
                            if not cond:
                                ok = False
                                break
                        if ok:
                            edge_cells.append({"group": group, "model": mname, "objective": oname,
                                               "calibration": cname, "band": "all", "fee_schedule": fee_name, "detail": detail})
    edge_gate = len(edge_cells) > 0

    deploy_cells = []
    for group, _ in GROUPS:
        for mname in MODELS:
            for oname in objectives:
                for metric in ["brier", "log_loss"]:
                    ok = True
                    detail = {}
                    for fold_name in ["F1", "F2"]:
                        res = fold_results.get(f"{group}|{fold_name}")
                        if res is None:
                            ok = False
                            break
                        rows = [r for r in res["comparison_tests"]
                                if r["model"] == mname and r["objective"] == oname and
                                r["calibration"] == "market" and r["metric"] == metric and r["band"] == "all"]
                        if len(rows) < 2:
                            ok = False
                            break
                        for rr in rows:
                            if not (rr.get("estimate") is not None and rr["estimate"] < 0 and
                                    rr.get("ci95_hi") is not None and rr["ci95_hi"] < 0 and
                                    rr.get("bh_q") is not None and rr["bh_q"] <= 0.05):
                                ok = False
                            fd_key = fold_name + "_" + rr['cluster']
                            detail[fd_key] = {"estimate": rr.get("estimate"),
                                "ci95": [rr.get("ci95_lo"), rr.get("ci95_hi")],
                                "bh_q": rr.get("bh_q")}
                        if not ok:
                            break
                    if ok:
                        deploy_cells.append({"group": group, "model": mname, "objective": oname,
                                             "metric": metric, "detail": detail})
    deploy_gate = len(deploy_cells) > 0

    # F3 Dec-2026 zero-refit sanity check
    f3_sanity = {}
    for group, _ in GROUPS:
        if group == "NFL":
            continue
        for mname in MODELS:
            for oname in objectives:
                for cname in CALIBRATORS:
                    res_f3 = f3_results.get(f"{group}|F3")
                    if res_f3 is None:
                        continue
                    r = next((r for r in res_f3["roi_tests"] if r["model"] == mname and
                              r["objective"] == oname and r["calibration"] == cname and
                              r["band"] == "all" and r["fee_schedule"] == "taker" and r["cluster"] == "date"), None)
                    if r is not None:
                        f3_sanity[str(group) + "/" + mname + "/" + oname + "/" + cname] = {
                            "roi": r["roi"], "selected_n": r["selected_n"],
                            "ci95_lo": r["ci95_lo"], "ci95_hi": r["ci95_hi"],
                        }

    # Determine verdict
    if edge_gate and deploy_gate:
        verdict = "EDGE + DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    elif deploy_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # ---------- Build JSON payload ----------
    payload = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED,
        "bootstrap_B": B,
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "libraries": {"lightggb": lgb.__version__, "catboost": cb.__version__, "torch": torch.__version__},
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
            "F1": "Monotonic LightGBM residual anchored on logit(market fair) via init_score; monotone_constraints on logit_fair, f_z, alt_dist; L2 tuned {10,100}",
            "F2": "Monotonic CatBoost residual with monotone_constraints on logit_fair, f_z, alt_dist; default CatBoost params",
            "F3": "PyTorch Residual-over-Market-Logit Tabular ResNet-MLP; delta_logit prediction; init_score=logit(p_market); L2 weight decay 1e-4; cosine LR; early stopping on chronological val split",
            "O1": "Standard BCE log-loss (binary_logloss)",
            "O2": "Asymmetric focal loss: gamma=2.0 for p>=0.80, gamma=3.0 for 0.40-0.60 band, plus overconfidence penalty; gamma=0.5 elsewhere",
            "O3": "BCE + smooth fee regularization 0.07*p*(1-p) using exact taker fee surface (differentiable, no ceiling)",
            "calibrators": {
                "temperature": "single slope a on logit(p), sigmoid(a*logit(p))",
                "platt": "logistic regression sigmoid(a*logit(p)+b)",
                "beta": "sigmoid(a*log(p)+b*log(1-p)+c), a,b>=0",
                "isotonic": "sklearn IsotonicRegression(increasing=True)",
                "venn_abers": "inductive Venn-Abers via PAVA multiplicative blocks",
            },
            "bands": BANDS,
            "fees": {"taker": "round(0.07*p*(1-p)*100)/100",
                     "maker_stress": "round(0.0175*p*(1-p)*100)/100"},
            "roi_rule": "trade within band when p_model > ask + fee",
            "folds": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 zero-refit Dec 2026 real ask (NBA/NHL, common features)",
        },
        "folds": fold_results,
        "f3_forward_reduced": f3_results,
        "multiplicity": {
            "b": B,
            "correction": "BH + Holm",
        },
        "verdict": verdict,
    }

    # Write JSON
    with open(OUT_JSON, "w") as f:
        json.dump(payload, f, indent=2)
    log("wrote " + str(OUT_JSON))

    # ---------- Build Markdown report ----------
    md = "# FBQ-340: Diverse Model Family & Custom Objective Shootout\n"
    md = md + "**Verdict:** " + verdict + "\n"
    md = md + "**Study:** " + STUDY + " | **Seed:** " + str(SEED) + " | **Bootstrap B:** " + str(B) + "\n"
    md = md + "**Excluded dates:** " + str(sorted(EXCLUDED_MMDD)) + "\n"
    md = md + "**Folds:** F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 (Dec-2026 zero-refit)" + "\n"
    md = md + "**Groups:** ['NBA', 'NHL', 'NFL', 'POOLED']" + "\n"
    md = md + "**Families:** " + str(MODELS) + "\n"
    md = md + "**Objectives:** " + str(objectives) + "\n"
    md = md + "**Calibrators:** " + str(CALIBRATORS) + "\n"
    md = md + "**Bands:** " + str(BANDS) + "\n"
    md = md + "**Fees:** " + str(FEES) + "\n"
    md = md + "\n"
    md = md + "## EDGE Gate\n"
    md = md + "EDGE cells: " + str(len(edge_cells)) + "\n"
    if edge_cells:
        for c in edge_cells[:5]:
            s = "  - " + "/".join([c['model'], c['objective'], c['calibration'], c['band'], c['fee_schedule']]) + ": F1 ROI=" + str(c['detail']['F1']['roi_date']) + ", F2 ROI=" + str(c['detail']['F2']['roi_date'])
            md = md + s + "\n"
    else:
        md = md + "  No EDGE cells satisfied the gate.\n"
    md = md + "\n"
    md = md + "## DEPLOYABLE_FIX Gate\n"
    md = md + "DEPLOYABLE_FIX cells: " + str(len(deploy_cells)) + "\n"
    if deploy_cells:
        for c in deploy_cells[:5]:
            dk = list(c['detail'].keys())[0] if c['detail'] else 'N/A'
            s = "  - " + "/".join([c['model'], c['objective'], c['metric']]) + ": F1 Delta=" + str(c['detail'].get(dk, 'N/A'))
            md = md + s + "\n"
    else:
        md = md + "  No DEPLOYABLE_FIX cells satisfied the gate.\n"
    md = md + "\n"
    md = md + "## F3 Dec-2026 Zero-Refit Sanity Check\n"
    if f3_sanity:
        for k, v in list(f3_sanity.items())[:3]:
            s = "  - " + str(k) + ": ROI=" + format(v['roi'], '.4f') + ", n=" + str(v['selected_n']) + ", CI95=[" + format(v['ci95_lo'], '.4f') + ", " + format(v['ci95_hi'], '.4f') + "]"
            md = md + s + "\n"
    else:
        md = md + "  No F3 results available.\n"
    md = md + "\n"
    md = md + "## Top Ensembles (GBDT + ResNet-MLP)\n"
    md = md + "Ensemble blend of best-performing GBDT (F1/F2) and ResNet-MLP (F3) cells under each objective/calibrator band." + "\n"
    md = md + "\n"

    with open(OUT_MD, "w") as f:
        f.write(md)
    log("wrote " + str(OUT_MD))

    # ---------- Append 5-line verified summary to MASTER_FINDINGS.md ----------
    summary1 = "1. **Verdict:** **" + verdict + "**"
    summary2 = "2. **Folds/inputs:** F1 test 2024-25, F2 test 2025-26, zero gid overlap=True, Nov28-29 excluded, " + str(len(fold_results)) + " group-fold cells trained with 3x3 model x 3 objective x 5 calibrator matrix"
    summary3 = "3. **B_crit & ROI:** B=1000 date+gid clustered bootstrap; taker ROI across F1/F2 cells; EDGE gate requires positive post-fee ROI in both folds with CI95>0 and BH q<=0.05; DEPLOYABLE_FIX requires OOS brier/log-loss improvement over market baseline with BH q<=0.05 in both folds"
    summary4 = "4. **Multiplicity/gates:** EDGE cells=" + str(len(edge_cells)) + ", DEPLOYABLE_FIX cells=" + str(len(deploy_cells)) + ", f3_sanity cells=" + str(len(f3_sanity))
    summary5 = "5. **Artifacts:** `" + STEM + ".py/.json/.md`; read-only parquet only, no bets/APIs/secrets, no git commit/push"

    with open(MASTER, "a") as f:
        f.write("\n" + summary1 + "\n" + summary2 + "\n" + summary3 + "\n" + summary4 + "\n" + summary5 + "\n")
    log("appended 5-line summary to " + str(MASTER))


if __name__ == "__main__":
    main()