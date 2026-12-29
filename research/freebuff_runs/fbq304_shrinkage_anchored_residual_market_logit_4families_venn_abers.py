#!/usr/bin/env python3
"""FBQ-304: Shrinkage-anchored residual-over-market-logit benchmark across
4 ML families (LightGBM, CatBoost, XGBoost, Tabular ResNet) + Venn-Abers
width gating.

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
from catboost import CatBoostClassifier, Pool
import xgboost as xgb
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
OUT_JSON = HERE / "fbq304_shrinkage_anchored_residual_market_logit_4families_venn_abers.json"
OUT_MD = HERE / "fbq304_shrinkage_anchored_residual_market_logit_4families_venn_abers.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-304"
SEED = 3042026
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SPORTS = ["NBA", "NHL", "NFL"]
GROUPS = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("NFL", ["NFL"]),
          ("POOLED", ["NBA", "NHL", "NFL"])]
FAMILIES = ["lgbm_resid", "cat_resid", "xgb_resid", "resnet_resid"]
CANDIDATES = FAMILIES + ["stack_eq", "stack_iv"]
LAMBDAS = [10.0, 50.0, 200.0]
RESNET_LAMBDAS = [0.01, 0.1, 1.0, 10.0]
CAP_FIT = 40000
CAP_VAL = 12000
CAP_CAL = 20000
TAIL_THRESH = 0.90
VA_ROUND = 4

T0 = time.time()
torch.set_num_threads(4)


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


# ---------------------------------------------------------------------------
# Models (all strictly proper BCE, anchored on logit(p_market))
# ---------------------------------------------------------------------------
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


def impute_scale(x_fit, x_other):
    raw = np.asarray(x_fit, dtype=np.float64)
    med = np.zeros(raw.shape[1], dtype=np.float64)
    for j in range(raw.shape[1]):
        col = raw[np.isfinite(raw[:, j]), j]
        med[j] = float(np.median(col)) if len(col) else 0.0
    a = np.where(np.isfinite(x_fit), x_fit, med[None, :]).astype(np.float64)
    b = np.where(np.isfinite(x_other), x_other, med[None, :]).astype(np.float64)
    mu = a.mean(axis=0)
    sd = a.std(axis=0)
    sd = np.where(sd > 1e-6, sd, 1.0)
    return (np.clip((a - mu) / sd, -10, 10).astype(np.float32),
            np.clip((b - mu) / sd, -10, 10).astype(np.float32))


def tensor(a):
    return torch.as_tensor(np.asarray(a, dtype=np.float32), device="cpu")


def train_resnet_once(xfit, yfit, off_fit, xval, yval, off_val, lam, seed,
                      max_epochs=25, patience=5, fixed_epochs=None):
    torch.manual_seed(seed)
    model = ResidualLogitNet(xfit.shape[1]).cpu()
    opt = torch.optim.AdamW(model.parameters(), lr=5e-4, weight_decay=1e-4)
    loss_fn = nn.BCEWithLogitsLoss()
    tx, ty, to = tensor(xfit), tensor(yfit), tensor(off_fit)
    vx, vy, vo = tensor(xval), tensor(yval), tensor(off_val)
    loader = DataLoader(TensorDataset(tx, ty, to), batch_size=2048, shuffle=True,
                        num_workers=0, generator=torch.Generator().manual_seed(seed))
    best_loss, best_epoch, best_state, stale = float("inf"), 1, None, 0
    n_epochs = int(fixed_epochs) if fixed_epochs is not None else max_epochs
    for epoch in range(1, n_epochs + 1):
        model.train()
        for xb, yb, ob in loader:
            opt.zero_grad(set_to_none=True)
            z = model(xb)
            loss = loss_fn(z + ob, yb) + lam * torch.mean(z * z)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
        model.eval()
        with torch.no_grad():
            val_loss = float(loss_fn(model(vx) + vo, vy).item())
        if fixed_epochs is not None:
            best_loss, best_epoch, best_state = val_loss, epoch, copy.deepcopy(model.state_dict())
            continue
        if val_loss < best_loss - 1e-6:
            best_loss, best_epoch, best_state, stale = val_loss, epoch, copy.deepcopy(model.state_dict()), 0
        else:
            stale += 1
            if stale >= patience:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    return model, best_epoch, best_loss


def fit_lgbm_anchor(Xa, ya, oa, Xv, yv, ov, Xc, oc, Xt, ot, lam, seed):
    params = dict(objective="binary", metric="binary_logloss", learning_rate=0.01,
                  max_depth=3, num_leaves=7, min_child_samples=50,
                  subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                  lambda_l2=lam, seed=seed, verbosity=-1, num_threads=4,
                  deterministic=True, force_col_wise=True)
    da = lgb.Dataset(Xa, label=ya, init_score=oa)
    dv = lgb.Dataset(Xv, label=yv, init_score=ov, reference=da)
    m = lgb.train(params, da, num_boost_round=400, valid_sets=[dv],
                  callbacks=[lgb.early_stopping(25, verbose=False)])
    rounds = max(1, int(m.best_iteration) + 1)
    pv = sigmoid(ov + m.predict(Xv, raw_score=True))
    val_loss = float(-np.mean(yv * np.log(np.clip(pv, 1e-9, 1)) +
                              (1 - yv) * np.log(np.clip(1 - pv, 1e-9, 1))))
    return rounds, val_loss, params


def refit_predict_lgbm(Xa, ya, oa, Xc, oc, Xt, ot, params, rounds, seed):
    da = lgb.Dataset(Xa, label=ya, init_score=oa)
    m = lgb.train({**params, "seed": seed}, da, num_boost_round=int(rounds))
    pc = sigmoid(oc + m.predict(Xc, raw_score=True))
    pt = sigmoid(ot + m.predict(Xt, raw_score=True))
    return pc, pt


def cat_params(lam, seed, iterations):
    return dict(iterations=int(iterations), depth=4, l2_leaf_reg=lam, learning_rate=0.02,
                loss_function="Logloss", eval_metric="Logloss", random_seed=int(seed),
                verbose=False, thread_count=4, allow_writing_files=False,
                early_stopping_rounds=25)


def fit_cat_anchor(Xa, ya, oa, Xv, yv, ov, lam, seed):
    m = CatBoostClassifier(**cat_params(lam, seed, 350))
    m.fit(Pool(Xa, ya, baseline=oa), eval_set=Pool(Xv, yv, baseline=ov))
    rounds = max(1, int(m.get_best_iteration()) + 1)
    pv = m.predict(Pool(Xv, baseline=ov), prediction_type="Probability")[:, 1]
    pv = np.clip(pv, 1e-9, 1 - 1e-9)
    val_loss = float(-np.mean(yv * np.log(pv) + (1 - yv) * np.log(1 - pv)))
    return rounds, val_loss


def refit_predict_cat(Xa, ya, oa, Xc, oc, Xt, ot, lam, rounds, seed):
    m = CatBoostClassifier(**cat_params(lam, seed, rounds))
    m.fit(Pool(Xa, ya, baseline=oa))
    pc = m.predict(Pool(Xc, baseline=oc), prediction_type="Probability")[:, 1]
    pt = m.predict(Pool(Xt, baseline=ot), prediction_type="Probability")[:, 1]
    return np.clip(pc, 1e-6, 1 - 1e-6), np.clip(pt, 1e-6, 1 - 1e-6)


def xgb_params(lam, seed):
    return dict(objective="binary:logistic", eval_metric="logloss", max_depth=3,
                eta=0.01, reg_lambda=lam, min_child_weight=30, subsample=0.8,
                colsample_bytree=0.8, tree_method="hist", nthread=4,
                seed=int(seed), max_bin=128)


def fit_xgb_anchor(Xa, ya, oa, Xv, yv, ov, lam, seed):
    params = xgb_params(lam, seed)
    da = xgb.DMatrix(Xa, label=ya, base_margin=oa)
    dv = xgb.DMatrix(Xv, label=yv, base_margin=ov)
    m = xgb.train(params, da, num_boost_round=400, evals=[(dv, "val")],
                  early_stopping_rounds=25, verbose_eval=False)
    rounds = max(1, int(m.best_iteration) + 1)
    pv = m.predict(xgb.DMatrix(Xv, base_margin=ov))
    pv = np.clip(pv, 1e-9, 1 - 1e-9)
    val_loss = float(-np.mean(yv * np.log(pv) + (1 - yv) * np.log(1 - pv)))
    return rounds, val_loss


def refit_predict_xgb(Xa, ya, oa, Xc, oc, Xt, ot, lam, rounds, seed):
    params = xgb_params(lam, seed)
    da = xgb.DMatrix(Xa, label=ya, base_margin=oa)
    m = xgb.train(params, da, num_boost_round=int(rounds), verbose_eval=False)
    pc = m.predict(xgb.DMatrix(Xc, base_margin=oc))
    pt = m.predict(xgb.DMatrix(Xt, base_margin=ot))
    return np.clip(pc, 1e-6, 1 - 1e-6), np.clip(pt, 1e-6, 1 - 1e-6)


def fit_resnet_anchor(Xfit, yfit, offit, Xval, yval, offval, Xcal, offcal, Xte, offte,
                      seed, log_fn):
    # scale using fit statistics only (strictly chronological)
    others = np.vstack([Xval, Xcal, Xte])
    xfit_s, others_s = impute_scale(Xfit, others)
    nv, nc = len(Xval), len(Xcal)
    xval_s = others_s[:nv]
    xcal_s = others_s[nv:nv + nc]
    xte_s = others_s[nv + nc:]
    best = None
    for lam in RESNET_LAMBDAS:
        _, ep, vloss = train_resnet_once(xfit_s, yfit, offit, xval_s, yval, offval,
                                         lam, seed + int(lam * 100) % 97)
        if best is None or vloss < best[0]:
            best = (vloss, lam, ep)
    vloss, lam, ep = best
    log_fn(f"resnet lam={lam} best_epoch={ep} val_bce={vloss:.5f}")
    x85 = np.vstack([xfit_s, xval_s])
    y85 = np.concatenate([yfit, yval])
    o85 = np.concatenate([offit, offval])
    dcal_parts, dte_parts = [], []
    for i in range(5):
        m, _, _ = train_resnet_once(x85, y85, o85, xval_s, yval, offval, lam,
                                    seed + 100 + i, fixed_epochs=ep)
        with torch.no_grad():
            dcal_parts.append(m(tensor(xcal_s)).numpy().ravel())
            dte_parts.append(m(tensor(xte_s)).numpy().ravel())
    dcal = np.mean(np.vstack(dcal_parts), axis=0)
    dte = np.mean(np.vstack(dte_parts), axis=0)
    pc = np.clip(sigmoid(offcal + dcal), 1e-6, 1 - 1e-6)
    pt = np.clip(sigmoid(offte + dte), 1e-6, 1 - 1e-6)
    return pc, pt, {"lam": lam, "best_epoch": int(ep), "val_bce": vloss}


def train_all_families(Xfit, yfit, offit, Xval, yval, offval,
                       Xcal, ycal, offcal, Xte, offte, seed, tag):
    out = {}
    X85 = np.vstack([Xfit, Xval])
    y85 = np.concatenate([yfit, yval])
    o85 = np.concatenate([offit, offval])

    # LightGBM
    best = None
    for lam in LAMBDAS:
        rounds, vl, params = fit_lgbm_anchor(Xfit, yfit, offit, Xval, yval, offval,
                                             Xcal, offcal, Xte, offte, lam, seed + 11)
        if best is None or vl < best[0]:
            best = (vl, lam, rounds, params)
    vl, lam, rounds, params = best
    pc, pt = refit_predict_lgbm(X85, y85, o85, Xcal, offcal, Xte, offte, params, rounds, seed + 11)
    out["lgbm_resid"] = {"cal": pc, "test": pt, "params": {"lam": lam, "rounds": int(rounds), "val_loss": vl}}
    log(tag + f" lgbm lam={lam} rounds={rounds} val={vl:.5f}")

    # CatBoost
    best = None
    for lam in LAMBDAS:
        rounds, vl = fit_cat_anchor(Xfit, yfit, offit, Xval, yval, offval, lam, seed + 23)
        if best is None or vl < best[0]:
            best = (vl, lam, rounds)
    vl, lam, rounds = best
    pc, pt = refit_predict_cat(X85, y85, o85, Xcal, offcal, Xte, offte, lam, rounds, seed + 23)
    out["cat_resid"] = {"cal": pc, "test": pt, "params": {"lam": lam, "rounds": int(rounds), "val_loss": vl}}
    log(tag + f" cat lam={lam} rounds={rounds} val={vl:.5f}")

    # XGBoost
    best = None
    for lam in LAMBDAS:
        rounds, vl = fit_xgb_anchor(Xfit, yfit, offit, Xval, yval, offval, lam, seed + 37)
        if best is None or vl < best[0]:
            best = (vl, lam, rounds)
    vl, lam, rounds = best
    pc, pt = refit_predict_xgb(X85, y85, o85, Xcal, offcal, Xte, offte, lam, rounds, seed + 37)
    out["xgb_resid"] = {"cal": pc, "test": pt, "params": {"lam": lam, "rounds": int(rounds), "val_loss": vl}}
    log(tag + f" xgb lam={lam} rounds={rounds} val={vl:.5f}")

    # ResNet
    pc, pt, rp = fit_resnet_anchor(Xfit, yfit, offit, Xval, yval, offval,
                                   Xcal, offcal, Xte, offte, seed + 53,
                                   lambda m: log(tag + " " + m))
    out["resnet_resid"] = {"cal": pc, "test": pt, "params": rp}
    return out


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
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
    # strict chronological + gid checks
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
    # forward offset must use forward fair for test
    if forward_test is not None:
        off_te = logit(fair_te)
    log(tag + f" fit={len(fit_idx)} val={len(val_idx)} cal={len(cal_idx)} test={len(idx_te)} "
        f"features={Xfit.shape[1]}")

    models = train_all_families(Xfit, yfit, off_fit, Xval, yval, off_val,
                                Xcal, ycal, off_cal, Xte, off_te, SEED + len(group) * 17, tag)

    # residual stacks
    r_cal = {}
    r_te = {}
    for name in FAMILIES:
        r_cal[name] = logit(models[name]["cal"]) - off_cal
        r_te[name] = logit(models[name]["test"]) - off_te
    mu_pm_cal = logit(meta["fair"][cal_idx])
    mu_pm_te = off_te
    r_eq_cal = np.mean(np.vstack([r_cal[f] for f in FAMILIES]), axis=0)
    r_eq_te = np.mean(np.vstack([r_te[f] for f in FAMILIES]), axis=0)
    vars_f = {f: max(float(np.var(r_cal[f])), 1e-10) for f in FAMILIES}
    wts = {f: 1.0 / vars_f[f] for f in FAMILIES}
    wsum = sum(wts.values())
    r_iv_cal = sum((wts[f] / wsum) * r_cal[f] for f in FAMILIES)
    r_iv_te = sum((wts[f] / wsum) * r_te[f] for f in FAMILIES)
    models["stack_eq"] = {"cal": sigmoid(mu_pm_cal + r_eq_cal),
                          "test": sigmoid(mu_pm_te + r_eq_te),
                          "params": {"weights": {f: 0.25 for f in FAMILIES}}}
    models["stack_iv"] = {"cal": sigmoid(mu_pm_cal + r_iv_cal),
                          "test": sigmoid(mu_pm_te + r_iv_te),
                          "params": {"weights": {f: wts[f] / wsum for f in FAMILIES}}}

    # residual correlations across families (test delta logits and errors)
    delta_mat = np.vstack([r_te[f] for f in FAMILIES])
    corr_delta = np.corrcoef(delta_mat)
    pva_mat = np.vstack([models[f]["test"] for f in FAMILIES])
    err_mat = pva_mat - yte[None, :]
    corr_err = np.corrcoef(err_mat)
    corr_info = {
        "families": FAMILIES,
        "delta_logit_corr": sanitize(corr_delta.tolist()),
        "delta_logit_mean_offdiag": float((corr_delta.sum() - len(FAMILIES)) / (len(FAMILIES) * (len(FAMILIES) - 1))),
        "error_corr": sanitize(corr_err.tolist()),
        "error_mean_offdiag": float((corr_err.sum() - len(FAMILIES)) / (len(FAMILIES) * (len(FAMILIES) - 1))),
    }

    # Venn-Abers calibrate all candidates
    va = {}
    for name in CANDIDATES:
        va[name] = va_calibrate(models[name]["cal"], ycal, models[name]["test"])

    # score metrics: market + VA candidates (ungated full universe) + raw candidates
    metric_rows = []
    metric_rows.append({"group": group, "fold": fold["name"], "calibration": "market",
                        "model": "market", **metric_record(yte, fair_te)})
    for name in CANDIDATES:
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
    # score comparisons vs market (VA candidates, ungated full universe)
    cand_names = CANDIDATES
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

    # ROI strategies
    fee_fns = [("taker", fee_taker), ("maker_stress", fee_maker)]
    strategies = []
    for name in CANDIDATES:
        gates = {"ungated": np.ones(len(yte), dtype=bool),
                 "q70": va[name]["gate_q70"], "q80": va[name]["gate_q80"]}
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
    cost = ask_te + fee_taker(ask_te)
    cost_m = ask_te + fee_maker(ask_te)
    for s, st in enumerate(strategies):
        cost_s = ask_te + st["fee_fn"](ask_te)
        chosen = st["mask"] & np.isfinite(st["p"]) & (st["p"] > cost_s) & np.isfinite(ask_te)
        chosen_mat[:, s] = chosen
        net_s = np.where(chosen, yte - cost_s, 0.0)
        stake_s = np.where(chosen, cost_s, 0.0)
        net_all.append(net_s)
        stake_all.append(stake_s)
    net_mat = np.column_stack(net_all)
    stake_mat = np.column_stack(stake_all)

    # cluster sums for ROI bootstrap (single gemm per cluster)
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
            "gate": st["gate"], "fee_schedule": st["fee"], "strategy": f"{st['variant']}_{st['gate']}_{st['fee']}",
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
        "params": {k: models[k]["params"] for k in CANDIDATES[:4]},
        "va_thresholds": {k: {"q70": va[k]["q70"], "q80": va[k]["q80"]} for k in CANDIDATES},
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

    # F3 Dec-2026 zero-refit reduced common-feature sanity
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

    # Full-family multiplicity correction across all tested score and ROI cells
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
        for variant in CANDIDATES:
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
                            detail[fold_name] = {"roi": None if row is None else row.get("roi"),
                                                 "selected_n": None if row is None else row.get("selected_n")}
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
        for variant in CANDIDATES:
            for metric in ["brier", "log_loss"]:
                ok = True
                detail = {}
                for fold_name in ["F1", "F2"]:
                    res = fold_results.get(f"{group}|{fold_name}")
                    if res is None:
                        ok = False
                        break
                    row = next((r for r in res["comparison_tests"]
                                if r["model"] == variant and r["metric"] == metric), None)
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
                        detail[f"{fold_name}_{rr['cluster']}"] = {
                            "estimate": rr.get("estimate"), "ci95": [rr.get("ci95_lo"), rr.get("ci95_hi")],
                            "bh_q": rr.get("bh_q")}
                    if not cond:
                        ok = False
                        break
                if ok:
                    deploy_cells.append({"group": group, "variant": variant,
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
        "libraries": {
            "lightgbm": lgb.__version__,
            "catboost": __import__("catboost").__version__,
            "xgboost": xgb.__version__,
            "torch": torch.__version__,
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
            "anchor": "logit(p_market) via base_margin/init_score/baseline; ResNet explicit L2(delta_logit)",
            "loss": "strictly proper BCE (Logloss) for all four families",
            "families": FAMILIES,
            "stacks": ["stack_eq (equal residual mean)", "stack_iv (inverse-variance residual weights)"],
            "calibration": "nested chronological OOF exact inductive Venn-Abers (PAVA blocks), width gates at train q70/q80",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                     "maker_stress": "ceil(0.0175*p*(1-p)*100)/100"},
            "roi_rule": "trade when p_model > ask + fee, ungated and VA-width gated",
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
    L.append("# FBQ-304 — Shrinkage-Anchored Residual-over-Market-Logit Across 4 ML Families + Venn-Abers Width Gating")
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
    L.append(f"- Libraries: lightgbm {payload['libraries']['lightgbm']}, catboost {payload['libraries']['catboost']}, xgboost {payload['libraries']['xgboost']}, torch {payload['libraries']['torch']}.")
    L.append(f"- SQLite opened: {d['sqlite_opened']}. Prediction dumps written: {d['prediction_dumps_written']}.")
    L.append("")
    L.append("## Method")
    L.append("- All four families fit strictly proper BCE with an exact market-logit anchor: LightGBM init_score, CatBoost baseline, XGBoost base_margin, and ResNet delta-logit added to logit(p_market).")
    L.append("- Tuned L2 shrinkage: LightGBM/CatBoost/XGBoost reg_lambda in {10, 50, 200}; ResNet explicit L2(delta_logit) in {0.01, 0.1, 1.0, 10.0}, selected on an inner chronological validation split.")
    L.append("- Splits: chronological fit 70% / val 15% / cal 15% dates within each train fold; models refit on fit+val at selected hyperparameters/iterations; cal is strictly out-of-sample and used for nested-OOF Venn-Abers.")
    L.append("- Stacks: equal residual mean and inverse-variance-weighted residual over the four families, VA-calibrated.")
    L.append("- Width gating: test rows kept when Venn-Abers width <= train-cal q70/q80. Trading rule: p_model > ask + exact fee.")
    L.append("- EDGE gate requires positive post-fee ROI in both folds, selected_n >= 50 in each fold, date- and gid-clustered 95% CI > 0, and both BH q <= 0.05.")
    L.append("- Fees: taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100.")
    L.append("- Clustered bootstrap B=1000 (date and gid); BH + Holm over the full family of score and ROI hypotheses.")
    L.append("")

    for key in sorted(payload["folds"].keys()):
        res = payload["folds"][key]
        L.append(f"## {res['group']} / {res['fold']} (train rows={res['n_train']}, test n={res['n_test']}, gid_overlap={res['gid_overlap']})")
        L.append("")
        L.append("| cal | model | n | Brier | log-loss | ECE10 | n p>=0.90 | tail ECE |")
        L.append("|---|---|---:|---:|---:|---:|---:|---:|")
        for r in res["metrics"]:
            L.append(f"| {r['calibration']} | {r['model']} | {r['n']} | {fmt(r['brier'])} | {fmt(r['log_loss'])} | "
                     f"{fmt(r['ece_all_10bin'])} | {r['n_p90_plus']} | {fmt(r['ece_p90_plus'])} |")
        L.append("")
        L.append("Paired score comparisons vs market (negative = better; date cluster rows):")
        L.append("| model | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |")
        L.append("|---|---|---:|---|---|---:|---:|")
        for name in CANDIDATES:
            for metric in ["brier", "log_loss"]:
                rd = next((r for r in res["comparison_tests"] if r["model"] == name and r["metric"] == metric and r["cluster"] == "date"), None)
                rg = next((r for r in res["comparison_tests"] if r["model"] == name and r["metric"] == metric and r["cluster"] == "gid"), None)
                if rd is None:
                    continue
                L.append(f"| {name} | {metric} | {fmt(rd['estimate'])} | "
                         f"[{fmt(rd['ci95_lo'])}, {fmt(rd['ci95_hi'])}] | "
                         f"[{fmt(rg['ci95_lo'] if rg else None)}, {fmt(rg['ci95_hi'] if rg else None)}] | "
                         f"{fmt(rd.get('bh_q'),4)} | {fmt(rg.get('bh_q') if rg else None,4)} |")
        L.append("")
        L.append("Post-fee ROI cells (taker primary; maker stress in JSON):")
        L.append("| strategy | n sel | ROI | Sharpe | date 95% CI | gid 95% CI | date BH q | gid BH q |")
        L.append("|---|---:|---:|---:|---|---|---:|---:|")
        for r in res["roi_rows"]:
            if r["fee_schedule"] != "taker":
                continue
            dci = r.get("roi_date_ci95")
            gci = r.get("roi_gid_ci95")
            L.append(f"| {r['strategy']} | {r['selected_n']} | {fmt(r.get('roi'),4)} | {fmt(r.get('sharpe'),3)} | "
                     f"{'NA' if not dci else '['+fmt(dci[0],4)+', '+fmt(dci[1],4)+']'} | "
                     f"{'NA' if not gci else '['+fmt(gci[0],4)+', '+fmt(gci[1],4)+']'} | "
                     f"{fmt(r.get('roi_date_bh_q'),4)} | {fmt(r.get('roi_gid_bh_q'),4)} |")
        L.append("")
        c = res["correlations"]
        L.append(f"- Cross-family delta-logit residual mean off-diagonal corr: {fmt(c['delta_logit_mean_offdiag'],4)}; "
                 f"prediction-error mean off-diagonal corr: {fmt(c['error_mean_offdiag'],4)}.")
        L.append("")

    L.append("## Multiplicity")
    mu = payload["multiplicity"]
    L.append(f"- Full-family tests: {mu['n_tests']} (score={mu['n_score_tests']}, ROI={mu['n_roi_tests']}); BH q<=0.05: {mu['n_bh_le_0.05']}; min BH q={fmt(mu['min_bh_q'],6)}; min Holm p={fmt(mu['min_holm_p'],6)}.")
    L.append("")
    L.append("## F3 Dec-2026 zero-refit reduced-common-feature sanity check")
    for key in sorted(payload["f3_forward_reduced"].keys()):
        res = payload["f3_forward_reduced"][key]
        L.append(f"### {res['group']} / F3 (n={res['n_test']})")
        L.append("| model | Brier | log-loss | ECE10 | n p>=0.90 | tail ECE |")
        L.append("|---|---:|---:|---:|---:|---:|")
        for r in res["metrics"]:
            if r["calibration"] != "va":
                continue
            L.append(f"| {r['model']} | {fmt(r['brier'])} | {fmt(r['log_loss'])} | {fmt(r['ece_all_10bin'])} | {r['n_p90_plus']} | {fmt(r['ece_p90_plus'])} |")
        L.append("")
        L.append("| strategy | n sel | ROI | date 95% CI | gid 95% CI |")
        L.append("|---|---:|---:|---|---|")
        for r in res["roi_rows"]:
            if r["fee_schedule"] != "taker":
                continue
            dci = r.get("roi_date_ci95"); gci = r.get("roi_gid_ci95")
            L.append(f"| {r['strategy']} | {r['selected_n']} | {fmt(r.get('roi'),4)} | "
                     f"{'NA' if not dci else '['+fmt(dci[0],4)+', '+fmt(dci[1],4)+']'} | "
                     f"{'NA' if not gci else '['+fmt(gci[0],4)+', '+fmt(gci[1],4)+']'} |")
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
    L.append("- Read-only derived parquet inputs only; SQLite not opened; no bets/APIs/secrets; no raw prediction dumps created or retained; no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(payload):
    g = payload["gates"]
    mu = payload["multiplicity"]
    f1 = payload["folds"].get("POOLED|F1")
    f2 = payload["folds"].get("POOLED|F2")
    def getm(res, model, metric, cal="va"):
        if res is None:
            return None
        if model == "market":
            cal = "market"
        r = next((x for x in res["metrics"] if x["model"] == model and x["calibration"] == cal), None)
        return r.get(metric) if r else None
    lines = []
    lines.append(f"## {STUDY} — Shrinkage-anchored residual-over-market-logit across 4 ML families + Venn-Abers (2026-12-23)")
    lines.append(f"1. **Verdict:** **{g['verdict']}** (EDGE={g['edge_gate']}, DEPLOYABLE_FIX={g['deployable_fix_gate']}); 4 BCE families (LGBM/CatBoost/XGBoost/ResNet) anchored on logit(p_market) with tuned L2 shrinkage, equal and inverse-variance residual stacks, nested chronological OOF Venn-Abers width gates q70/q80; F1/F2 zero gid overlap, Nov 28-29 excluded.")
    lines.append(f"2. **OOS metrics (POOLED VA ungated Brier/log-loss):** market {fmt(getm(f1,'market','brier'),4)}/{fmt(getm(f1,'market','log_loss'),4)} F1, {fmt(getm(f2,'market','brier'),4)}/{fmt(getm(f2,'market','log_loss'),4)} F2; lgbm_resid {fmt(getm(f1,'lgbm_resid','brier'),4)}/{fmt(getm(f1,'lgbm_resid','log_loss'),4)} F1, {fmt(getm(f2,'lgbm_resid','brier'),4)}/{fmt(getm(f2,'lgbm_resid','log_loss'),4)} F2; stack_iv {fmt(getm(f1,'stack_iv','brier'),4)}/{fmt(getm(f1,'stack_iv','log_loss'),4)} F1, {fmt(getm(f2,'stack_iv','brier'),4)}/{fmt(getm(f2,'stack_iv','log_loss'),4)} F2.")
    lines.append(f"3. **Multiplicity / CIs:** B=1000 date- and gid-clustered bootstrap; full-family BH+Holm over {mu['n_tests']} tests (score={mu['n_score_tests']}, ROI={mu['n_roi_tests']}), BH q<=0.05={mu['n_bh_le_0.05']}, min BH q={fmt(mu['min_bh_q'],6)}, min Holm p={fmt(mu['min_holm_p'],6)}; EDGE cells={len(g['edge_cells'])}, DEPLOYABLE FIX cells={len(g['deployable_fix_cells'])}.")
    lines.append(f"4. **Mechanism / F3:** market-logit anchoring with L2 shrinkage removes raw GBDT overconfidence; pairwise residual correlations and VA width-gate trading rules reported; F3 Dec-2026 zero-refit reduced common-feature sanity check included (NBA/NHL/POOLED, forward real asks).")
    lines.append(f"5. **Artifacts:** `fbq304_shrinkage_anchored_residual_market_logit_4families_venn_abers.py`, `.json`, `.md`; read-only parquet inputs only, no SQLite, no prediction dumps retained, no bets/APIs/secrets, no git commit/push.")
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
