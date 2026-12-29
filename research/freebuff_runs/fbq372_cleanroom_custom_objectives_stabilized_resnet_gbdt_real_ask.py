#!/usr/bin/env python3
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

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "fbq372_cleanroom_custom_objectives_stabilized_resnet_gbdt_real_ask"
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-372"
SEED = 3722026
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SPORTS = ["NBA", "NHL", "NFL"]
GROUPS = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("NFL", ["NFL"]), ("POOLED", ["NBA", "NHL", "NFL"])]
F3_GROUPS = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("POOLED", ["NBA", "NHL"])]
MODELS = ["mono_lgbm", "mono_catboost", "resnet_mlp"]
OBJECTIVES = ["o1_bce", "o2_focal", "o3_asym_tail", "o4_kelly_logwealth"]
CALIBRATORS = ["temperature", "beta", "venn_abers"]
BANDS = ["all", "fair>=0.65"]
STRESSES = ["0c", "real_gap_3.4c"]
FEES = ["taker", "maker_stress"]

CAP_FIT, CAP_VAL, CAP_CAL = 20000, 6000, 12000
LGB_ROUNDS = 240
LGB_LAMBDAS = [10.0, 100.0]
CB_ITERS = 180
CB_DEPTH = 4
CB_LR = 0.04
NN_EPOCHS = 50
NN_WIDTH = 64
NN_BATCH = 1024
NN_PATIENCE = 10
VA_ROUND = 3

GAP = 0.034
FEE_RATE = 0.07
KELLY_FRAC = 0.5
KELLY_BETA = 40.0
KELLY_ANCHOR = 0.1
FOCAL_GAMMA = 2.0
ASYM_P0 = 0.55
ASYM_P1 = 0.65
ASYM_MAX_W = 2.5
ASYM_WP = (ASYM_MAX_W - 1.0) / (ASYM_P1 - ASYM_P0)
TARGET_SCALE = 10.0

BASE_NAMES = [
    "ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
    "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker",
]

T0 = time.time()


def log(msg):
    print("[" + str(time.time() - T0)[:7] + "s] " + msg, flush=True)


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
        return round(v, 6) if math.isfinite(v) else None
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


def obj_grad_hess(name, z, y, fair):
    z = np.asarray(z, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    fair = np.asarray(fair, dtype=np.float64)
    p = sigmoid(z)
    if name == "o1_bce":
        return p - y, np.maximum(p * (1.0 - p), 1e-7)
    if name == "o2_focal":
        s = 2.0 * y - 1.0
        q = np.where(y > 0.5, p, 1.0 - p)
        q = np.clip(q, 1e-12, 1.0 - 1e-12)
        u = 1.0 - q
        lq = np.log(q)
        g = s * (u ** FOCAL_GAMMA) * (FOCAL_GAMMA * q * lq - u)
        h = q * (u ** FOCAL_GAMMA) * (
            FOCAL_GAMMA * (u - FOCAL_GAMMA * q) * lq + (2.0 * FOCAL_GAMMA + 1.0) * u
        )
        return g, np.maximum(h, 1e-6)
    if name == "o3_asym_tail":
        w = 1.0 + (ASYM_MAX_W - 1.0) * np.clip((p - ASYM_P0) / (ASYM_P1 - ASYM_P0), 0.0, 1.0)
        wp = ASYM_WP * ((p >= ASYM_P0) & (p <= ASYM_P1))
        l0 = -np.log(np.clip(1.0 - p, 1e-12, 1.0))
        g_pos = p - 1.0
        h_pos = p * (1.0 - p)
        g_neg = p * (1.0 - p) * wp * l0 + p * w
        h_neg = p * (1.0 - p) * (w + 2.0 * p * wp + (1.0 - 2.0 * p) * wp * l0)
        g = np.where(y > 0.5, g_pos, g_neg)
        h = np.where(y > 0.5, h_pos, h_neg)
        return g, np.maximum(h, 1e-6)
    if name == "o4_kelly_logwealth":
        ask_s = np.clip(fair + GAP, 0.01, 0.99)
        fee_s = FEE_RATE * ask_s * (1.0 - ask_s)
        c = np.clip(ask_s + fee_s, 1e-3, 0.999)
        wwin = 1.0 / c - 1.0
        x = (p - c) / (1.0 - c)
        bx = np.clip(KELLY_BETA * x, -60.0, 60.0)
        s1 = 1.0 / (1.0 + np.exp(-bx))
        f = KELLY_FRAC * np.logaddexp(0.0, bx) / KELLY_BETA
        df = KELLY_FRAC * s1 / (1.0 - c)
        d2f = KELLY_FRAC * KELLY_BETA * s1 * (1.0 - s1) / ((1.0 - c) ** 2)
        a = 1.0 + f * wwin
        b = 1.0 - f
        dl_df = -y * wwin / a + (1.0 - y) / b
        d2l_df2 = y * (wwin ** 2) / (a ** 2) + (1.0 - y) / (b ** 2)
        dl_dp = dl_df * df
        d2l_dp2 = d2l_df2 * (df ** 2) + dl_df * d2f
        g = dl_dp * p * (1.0 - p) + KELLY_ANCHOR * (p - y)
        h = (p * (1.0 - p)) ** 2 * d2l_dp2 + p * (1.0 - p) * (1.0 - 2.0 * p) * dl_dp
        h = h + KELLY_ANCHOR * p * (1.0 - p)
        return g, np.maximum(h, 1e-5)
    raise ValueError("Unknown objective: " + str(name))


def obj_loss(name, z, y, fair):
    z = np.asarray(z, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    fair = np.asarray(fair, dtype=np.float64)
    p = np.clip(sigmoid(z), 1e-12, 1.0 - 1e-12)
    if name == "o1_bce":
        return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    if name == "o2_focal":
        q = np.where(y > 0.5, p, 1.0 - p)
        return float(-np.mean(((1.0 - q) ** FOCAL_GAMMA) * np.log(q)))
    if name == "o3_asym_tail":
        w = 1.0 + (ASYM_MAX_W - 1.0) * np.clip((p - ASYM_P0) / (ASYM_P1 - ASYM_P0), 0.0, 1.0)
        return float(np.mean(-y * np.log(p) - (1.0 - y) * w * np.log(1.0 - p)))
    if name == "o4_kelly_logwealth":
        ask_s = np.clip(fair + GAP, 0.01, 0.99)
        fee_s = FEE_RATE * ask_s * (1.0 - ask_s)
        c = np.clip(ask_s + fee_s, 1e-3, 0.999)
        wwin = 1.0 / c - 1.0
        x = (p - c) / (1.0 - c)
        bx = np.clip(KELLY_BETA * x, -60.0, 60.0)
        f = KELLY_FRAC * np.logaddexp(0.0, bx) / KELLY_BETA
        a = 1.0 + f * wwin
        b = 1.0 - f
        lk = -np.mean(y * np.log(a) + (1.0 - y) * np.log(b))
        bce = -np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
        return float(lk + KELLY_ANCHOR * bce)
    raise ValueError("Unknown objective: " + str(name))


def torch_obj_loss(name, z, y, fair):
    p = torch.sigmoid(z)
    if name == "o1_bce":
        return nn.functional.binary_cross_entropy_with_logits(z, y)
    if name == "o2_focal":
        q = torch.where(y > 0.5, p, 1.0 - p).clamp(1e-9, 1.0 - 1e-9)
        return (-((1.0 - q) ** FOCAL_GAMMA) * torch.log(q)).mean()
    if name == "o3_asym_tail":
        w = 1.0 + (ASYM_MAX_W - 1.0) * torch.clamp(
            (p - ASYM_P0) / (ASYM_P1 - ASYM_P0), 0.0, 1.0
        )
        lp = torch.log(p.clamp(1e-9, 1.0))
        lq = torch.log((1.0 - p).clamp(1e-9, 1.0))
        return (-y * lp - (1.0 - y) * w * lq).mean()
    if name == "o4_kelly_logwealth":
        ask_s = torch.clamp(fair + GAP, 0.01, 0.99)
        fee_s = FEE_RATE * ask_s * (1.0 - ask_s)
        c = torch.clamp(ask_s + fee_s, 1e-3, 0.999)
        wwin = 1.0 / c - 1.0
        x = (p - c) / (1.0 - c)
        bx = torch.clamp(KELLY_BETA * x, -60.0, 60.0)
        f = KELLY_FRAC * torch.nn.functional.softplus(bx) / KELLY_BETA
        a = 1.0 + f * wwin
        b = 1.0 - f
        lk = -(y * torch.log(a) + (1.0 - y) * torch.log(b)).mean()
        bce = nn.functional.binary_cross_entropy_with_logits(z, y)
        return lk + KELLY_ANCHOR * bce
    raise ValueError("Unknown objective: " + str(name))


def objective_unit_assertions():
    rng = np.random.default_rng(SEED + 1)
    n = 400
    z = np.linspace(-3.0, 3.0, n)
    y = (rng.random(n) < sigmoid(z)).astype(float)
    y[: n // 4] = 0.0
    y[-n // 4:] = 1.0
    fair = rng.uniform(0.05, 0.95, n)
    grads = {}
    for name in OBJECTIVES:
        g, h = obj_grad_hess(name, z, y, fair)
        assert np.all(np.isfinite(g)) and np.all(np.isfinite(h))
        grads[name] = g
    np_pairs = {}
    for i in range(len(OBJECTIVES)):
        for j in range(i + 1, len(OBJECTIVES)):
            a, b = OBJECTIVES[i], OBJECTIVES[j]
            d = float(np.max(np.abs(grads[a] - grads[b])))
            assert d > 1e-4, (a, b, d)
            np_pairs[a + "|" + b] = {
                "max_abs_grad_diff": d,
                "mean_abs_grad_diff": float(np.mean(np.abs(grads[a] - grads[b]))),
                "non_identical": bool(d > 0.0),
            }
    tz = torch.tensor(z, dtype=torch.float32, requires_grad=True)
    ty = torch.tensor(y, dtype=torch.float32)
    tf = torch.tensor(fair, dtype=torch.float32)
    torch_grads = {}
    analytic_vs_autograd = {}
    for name in OBJECTIVES:
        tz.grad = None
        loss = torch_obj_loss(name, tz, ty, tf)
        loss.backward()
        tg = tz.grad.detach().numpy().copy()
        assert np.all(np.isfinite(tg))
        torch_grads[name] = tg
        ad = float(np.max(np.abs(tg - grads[name] / n)))
        assert ad < 5e-4, (name, ad)
        analytic_vs_autograd[name] = ad
    torch_pairs = {}
    for i in range(len(OBJECTIVES)):
        for j in range(i + 1, len(OBJECTIVES)):
            a, b = OBJECTIVES[i], OBJECTIVES[j]
            d = float(np.max(np.abs(torch_grads[a] - torch_grads[b])))
            assert d > 1e-4, (a, b, d)
            torch_pairs[a + "|" + b] = {
                "max_abs_grad_diff": d,
                "mean_abs_grad_diff": float(np.mean(np.abs(torch_grads[a] - torch_grads[b]))),
                "non_identical": bool(d > 0.0),
            }
    return {
        "numpy_probe": np_pairs,
        "torch_probe": torch_pairs,
        "analytic_vs_torch_autograd_max_abs_diff": analytic_vs_autograd,
        "all_finite": True,
        "all_non_identical": True,
        "pass": True,
    }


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
    fee = 0.07 * ask * (1.0 - ask)
    return {
        "ask": ask, "fair": fair, "line": line, "alt_dist": alt,
        "side_yes": side_yes, "sport_code": sport_code, "market_code": market_code,
        "logit_ask": np.log(a_c / (1.0 - a_c)),
        "logit_fair": np.log(f_c / (1.0 - f_c)),
        "ask_minus_fair": ask - fair, "fee_taker": fee,
    }


def load_historical():
    path = HERE / "fs_parlay_legs.parquet"
    schema = pq.read_schema(path).names
    fcols_all = [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]
    use = ["leg_id", "sport", "season", "date", "gid", "market", "side", "ask",
           "fair", "line", "alt_dist", "hit", "actual"] + fcols_all
    raw = pd.read_parquet(path, columns=use)
    raw["date"] = raw["date"].astype(str).str[:10]
    raw = raw[raw["sport"].isin(SPORTS)]
    raw = raw[raw["season"].isin(SEASONS)]
    raw = raw[raw["hit"].isin([0, 1])]
    raw = raw[raw["ask"].between(0.01, 0.995) & raw["fair"].between(0.005, 0.995)]
    raw = raw[~raw["date"].str[-5:].isin(EXCLUDED_MMDD)]
    raw = raw.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    fcols = [c for c in fcols_all if raw[c].notna().any()]
    sport_map = {s: i for i, s in enumerate(sorted(raw["sport"].astype(str).unique()))}
    market_map = {m: i for i, m in enumerate(sorted(raw["market"].astype(str).unique()))}
    b = base_features(raw, sport_map, market_map)
    X_common = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    fmat = raw[fcols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    X_full = np.column_stack([X_common, fmat]).astype(np.float32)
    meta = dict(
        y=raw["hit"].astype(np.float64).to_numpy(),
        actual=pd.to_numeric(raw["actual"], errors="coerce").astype(np.float64).to_numpy(),
        ask=raw["ask"].astype(np.float64).to_numpy(),
        fair=raw["fair"].astype(np.float64).to_numpy(),
        line=raw["line"].astype(np.float64).to_numpy(),
        side_yes=b["side_yes"].astype(np.float64),
        date=raw["date"].astype(str).to_numpy(),
        gid=raw["gid"].astype(str).to_numpy(),
        gid_s=(raw["sport"].astype(str) + ":" + raw["gid"].astype(str)).to_numpy(),
        season=raw["season"].astype(str).to_numpy(),
        sport=raw["sport"].astype(str).to_numpy(),
    )
    log("historical rows=" + str(len(raw)) + " full_features=" + str(X_full.shape[1]) +
        " common_features=" + str(X_common.shape[1]) + " valid_fcols=" + str(len(fcols)))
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
    X_fwd = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    meta = dict(
        y=f["hit"].astype(np.float64).to_numpy(),
        actual=np.full(len(f), np.nan, dtype=np.float64),
        ask=f["ask"].astype(np.float64).to_numpy(),
        fair=f["fair"].astype(np.float64).to_numpy(),
        line=f["line"].astype(np.float64).to_numpy(),
        side_yes=b["side_yes"].astype(np.float64),
        date=f["date"].astype(str).to_numpy(),
        gid=f["gid"].astype(str).to_numpy(),
        gid_s=(f["sport"].astype(str) + ":" + f["gid"].astype(str)).to_numpy(),
        season=f["season"].astype(str).to_numpy(),
        sport=f["sport"].astype(str).to_numpy(),
    )
    log("forward F3 Dec-2026 rows=" + str(len(f)) + " dates=" + str(len(np.unique(meta["date"]))))
    return X_fwd, meta


def cap_indices(idx, cap):
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]


def make_split_indices(idx_tr_all, date_arr):
    days = np.unique(date_arr[idx_tr_all])
    days.sort()
    n_days = len(days)
    i70 = max(1, int(math.floor(n_days * 0.70)))
    i85 = min(max(i70 + 1, int(math.floor(n_days * 0.85))), n_days - 1)
    fit_days = set(days[:i70])
    val_days = set(days[i70:i85])
    cal_days = set(days[i85:])
    dtr = date_arr[idx_tr_all]
    fit_idx = cap_indices(idx_tr_all[np.isin(dtr, list(fit_days))], CAP_FIT)
    val_idx = cap_indices(idx_tr_all[np.isin(dtr, list(val_days))], CAP_VAL)
    cal_idx = cap_indices(idx_tr_all[np.isin(dtr, list(cal_days))], CAP_CAL)
    return fit_idx, val_idx, cal_idx


class ResidualBlock(nn.Module):
    def __init__(self, width, dropout=0.10):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(width, width), nn.LayerNorm(width), nn.SiLU(), nn.Dropout(dropout),
            nn.Linear(width, width), nn.LayerNorm(width),
        )
        self.act = nn.SiLU()

    def forward(self, x):
        return self.act(x + self.net(x) * 0.5)


class ResidualLogitNet(nn.Module):
    def __init__(self, n_features, width=64, dropout=0.10):
        super().__init__()
        self.input = nn.Sequential(nn.Linear(n_features, width), nn.LayerNorm(width), nn.SiLU())
        self.blocks = nn.Sequential(ResidualBlock(width, dropout), ResidualBlock(width, dropout))
        self.head = nn.Linear(width, 1)
        nn.init.zeros_(self.head.weight)
        nn.init.zeros_(self.head.bias)

    def forward(self, x):
        return self.head(self.blocks(self.input(x))).squeeze(-1)


def resnet_preprocessor(Xfit):
    Xf = np.asarray(Xfit, dtype=np.float64)
    Xf = np.where(np.isfinite(Xf), Xf, np.nan)
    med = np.nanmedian(Xf, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Z = np.where(np.isfinite(Xf), Xf, med)
    mu = Z.mean(axis=0)
    sd = Z.std(axis=0)
    sd = np.where(sd > 1e-6, sd, 1.0)
    return med, mu, sd


def apply_resnet_preprocessor(X, med, mu, sd):
    Z = np.asarray(X, dtype=np.float64)
    Z = np.where(np.isfinite(Z), Z, med)
    Z = np.clip((Z - mu) / sd, -8.0, 8.0)
    Z = np.where(np.isfinite(Z), Z, 0.0)
    assert np.all(np.isfinite(Z))
    return Z.astype(np.float32)


def train_lgbm(Xfit, yfit, off_fit, fair_fit, Xval, yval, off_val, fair_val,
               Xcal, off_cal, Xtest, off_test, name, mono, seed):
    def make_obj():
        def fobj(preds, dset):
            yy = dset.get_label().astype(np.float64)
            return obj_grad_hess(name, preds, yy, fair_fit)
        return fobj

    def make_feval():
        def feval(preds, dset):
            return name + "_val", obj_loss(name, preds, yval, fair_val), False
        return feval

    best = None
    for lam in LGB_LAMBDAS:
        params = dict(
            objective=make_obj(), metric="None", learning_rate=0.025,
            max_depth=3, num_leaves=7, min_child_samples=50,
            subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
            lambda_l2=lam, seed=seed, verbosity=-1, num_threads=4,
            deterministic=True, force_col_wise=True,
            monotone_constraints=[int(v) for v in mono],
        )
        da = lgb.Dataset(Xfit, label=yfit, init_score=off_fit)
        dv = lgb.Dataset(Xval, label=yval, init_score=off_val, reference=da)
        m = lgb.train(
            params, da, num_boost_round=LGB_ROUNDS, valid_sets=[dv],
            feval=make_feval(), callbacks=[lgb.early_stopping(20, verbose=False)],
        )
        zv = off_val + m.predict(Xval, raw_score=True)
        vl = obj_loss(name, zv, yval, fair_val)
        best_it = int(getattr(m, "best_iteration", 0) or 0)
        n_trees = int(m.num_trees())
        rounds = best_it if best_it > 0 else n_trees
        if best is None or vl < best[0]:
            best = (vl, lam, max(1, rounds), m)
    vl, lam, rounds, model = best
    zc = off_cal + model.predict(Xcal, raw_score=True)
    zt = off_test + model.predict(Xtest, raw_score=True)
    pc = np.clip(sigmoid(zc), 1e-6, 1.0 - 1e-6)
    pt = np.clip(sigmoid(zt), 1e-6, 1.0 - 1e-6)
    info = {"family": "monotonic_lightgbm", "objective": name, "lambda_l2": lam,
            "rounds": int(rounds), "val_loss": float(vl), "val_loss_finite": bool(np.isfinite(vl))}
    assert np.isfinite(vl) and np.all(np.isfinite(pc)) and np.all(np.isfinite(pt))
    return {"cal": pc, "test": pt, "info": info}


class CBCustomLoss:
    def __init__(self, name):
        self.name = name

    def calc_ders_range(self, approxes, targets, weights):
        a = np.asarray(approxes, dtype=np.float64)
        t = np.asarray(targets, dtype=np.float64)
        yy = np.round(t / TARGET_SCALE)
        fa = t - yy * TARGET_SCALE
        g, h = obj_grad_hess(self.name, a, yy, fa)
        g = np.where(np.isfinite(g), g, 0.0)
        h = np.where(np.isfinite(h) & (h > 0), h, 1e-5)
        return list(zip(g.tolist(), h.tolist()))

    def get_final_error(self, error, weight):
        return float(np.mean(error))


def train_catboost(Xfit, yfit, off_fit, fair_fit, Xval, yval, off_val, fair_val,
                   Xcal, off_cal, Xtest, off_test, name, mono_dims, seed):
    target_fit = yfit * TARGET_SCALE + fair_fit
    n_features = Xfit.shape[1]
    mono_arr = [0] * n_features
    for dim in mono_dims:
        if dim < n_features:
            mono_arr[dim] = 1
    params = dict(
        loss_function=CBCustomLoss(name), eval_metric="MAE",
        iterations=CB_ITERS, depth=CB_DEPTH, learning_rate=CB_LR,
        l2_leaf_reg=2.0, random_seed=seed, verbose=False,
        allow_writing_files=False, bootstrap_type="Bernoulli", subsample=0.8,
        min_data_in_leaf=50, monotone_constraints=mono_arr,
    )
    m = cb.CatBoostRegressor(**params)
    m.fit(cb.Pool(data=Xfit, label=target_fit, baseline=off_fit))
    raw_v = m.predict(Xval, prediction_type="RawFormulaVal")
    vl = obj_loss(name, off_val + raw_v, yval, fair_val)
    raw_c = m.predict(Xcal, prediction_type="RawFormulaVal")
    raw_t = m.predict(Xtest, prediction_type="RawFormulaVal")
    pc = np.clip(sigmoid(off_cal + raw_c), 1e-6, 1.0 - 1e-6)
    pt = np.clip(sigmoid(off_test + raw_t), 1e-6, 1.0 - 1e-6)
    info = {"family": "monotonic_catboost_regressor_target_encoded", "objective": name,
            "iterations": CB_ITERS, "depth": CB_DEPTH, "val_loss": float(vl),
            "val_loss_finite": bool(np.isfinite(vl))}
    assert np.isfinite(vl) and np.all(np.isfinite(pc)) and np.all(np.isfinite(pt))
    return {"cal": pc, "test": pt, "info": info}


def train_resnet(Xfit, yfit, off_fit, fair_fit, Xval, yval, off_val, fair_val,
                 Xcal, off_cal, Xtest, off_test, name, seed):
    med, mu, sd = resnet_preprocessor(Xfit)
    Xf = apply_resnet_preprocessor(Xfit, med, mu, sd)
    Xv = apply_resnet_preprocessor(Xval, med, mu, sd)
    Xc = apply_resnet_preprocessor(Xcal, med, mu, sd)
    Xt = apply_resnet_preprocessor(Xtest, med, mu, sd)
    torch.manual_seed(seed)
    torch.set_num_threads(4)
    model = ResidualLogitNet(Xf.shape[1], width=NN_WIDTH, dropout=0.10).cpu()
    opt = torch.optim.AdamW(model.parameters(), lr=1.5e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=NN_EPOCHS, eta_min=1e-5)
    tx = torch.tensor(Xf, dtype=torch.float32)
    ty = torch.tensor(yfit, dtype=torch.float32)
    to = torch.tensor(off_fit, dtype=torch.float32)
    tf = torch.tensor(fair_fit, dtype=torch.float32)
    vx = torch.tensor(Xv, dtype=torch.float32)
    vy = torch.tensor(yval, dtype=torch.float32)
    vo = torch.tensor(off_val, dtype=torch.float32)
    vf = torch.tensor(fair_val, dtype=torch.float32)
    loader = DataLoader(
        TensorDataset(tx, ty, to, tf), batch_size=NN_BATCH, shuffle=True,
        num_workers=0, generator=torch.Generator().manual_seed(seed),
    )
    best_loss = float("inf")
    best_epoch = 1
    best_state = None
    stale = 0
    for epoch in range(1, NN_EPOCHS + 1):
        model.train()
        for xb, yb, ob, fb in loader:
            opt.zero_grad(set_to_none=True)
            loss = torch_obj_loss(name, model(xb) + ob, yb, fb)
            if not torch.isfinite(loss):
                raise RuntimeError("non-finite train loss " + name)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        sched.step()
        model.eval()
        with torch.no_grad():
            val_loss = float(torch_obj_loss(name, model(vx) + vo, vy, vf).item())
        if not math.isfinite(val_loss):
            raise RuntimeError("non-finite val loss " + name)
        if val_loss < best_loss - 1e-6:
            best_loss = val_loss
            best_epoch = epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= NN_PATIENCE:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        zc = model(torch.tensor(Xc, dtype=torch.float32)).numpy() + off_cal
        zt = model(torch.tensor(Xt, dtype=torch.float32)).numpy() + off_test
    pc = np.clip(sigmoid(zc), 1e-6, 1.0 - 1e-6)
    pt = np.clip(sigmoid(zt), 1e-6, 1.0 - 1e-6)
    info = {"family": "stabilized_residual_over_market_logit_resnet_mlp",
            "objective": name, "best_epoch": int(best_epoch),
            "val_loss": float(best_loss), "val_loss_finite": bool(np.isfinite(best_loss)),
            "input_imputed_median": True, "standardized_clipped_8": True,
            "gradient_clip_norm": 1.0, "optimizer": "AdamW_cosine"}
    assert np.isfinite(best_loss) and np.all(np.isfinite(pc)) and np.all(np.isfinite(pt))
    return {"cal": pc, "test": pt, "info": info}


def _nll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def calibrate_temperature(raw_cal, y_cal, raw_test_list):
    z_cal = logit(raw_cal)
    y_cal = np.asarray(y_cal, float)

    def obj_f(a):
        return _nll(sigmoid(a * z_cal), y_cal)

    res = minimize_scalar(obj_f, bounds=(0.05, 20.0), method="bounded")
    a = float(res.x)
    outs = [sigmoid(a * logit(np.asarray(rt, float))) for rt in raw_test_list]
    return outs, {"a": a, "temperature": 1.0 / max(a, 1e-9)}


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
    outs = []
    for rt in raw_test_list:
        pt = np.clip(np.asarray(rt, float), 1e-6, 1.0 - 1e-6)
        outs.append(sigmoid(a * np.log(pt) + b * np.log(1.0 - pt) + c))
    return outs, {"a": a, "b": b, "c": c}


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
            lo.pop()
            hi.pop()
            sy += csum.pop()
            ct += ccnt.pop()
        lo.append(i)
        hi.append(i)
        csum.append(sy)
        ccnt.append(ct)
    lo = np.asarray(lo, int)
    hi = np.asarray(hi, int)
    csum = np.asarray(csum, float)
    ccnt = np.asarray(ccnt, float)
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
            sy += csum[left]
            ct += ccnt[left]
            left -= 1
            continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]
            ct += ccnt[right]
            right += 1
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
    return np.clip(p1 / np.maximum(1.0 - p0 + p1, 1e-12), 1e-6, 1.0 - 1e-6)


def calibrate_venn_abers(raw_cal, y_cal, raw_test_list):
    blocks = pava_blocks(raw_cal, y_cal)
    outs = [venn_interval(blocks, rt) for rt in raw_test_list]
    return outs, {"n_blocks": int(len(blocks["means"]))}


CAL_FN = {"temperature": calibrate_temperature, "beta": calibrate_beta,
          "venn_abers": calibrate_venn_abers}


def eval_trade_selected(p, y, cost, mask):
    elig = mask & np.isfinite(p) & np.isfinite(cost) & (p > cost)
    idx = np.where(elig)[0]
    n_sel = int(len(idx))
    if n_sel == 0:
        return dict(n_sel=0, idx=idx, net=np.zeros(0), stake=np.zeros(0),
                    r=np.zeros(0), r2=np.zeros(0), point_roi=None, point_sharpe=None)
    net = y[idx] - cost[idx]
    stake = cost[idx]
    r = net / np.maximum(stake, 1e-9)
    r2 = r * r
    point_roi = float(net.sum() / max(stake.sum(), 1e-12))
    if n_sel >= 2 and np.std(r) > 1e-12:
        point_sharpe = float(np.mean(r) / np.std(r))
    else:
        point_sharpe = None
    return dict(n_sel=n_sel, idx=idx, net=net, stake=stake, r=r, r2=r2,
                point_roi=point_roi, point_sharpe=point_sharpe)


def cluster_vec(codes, C, idx, vals):
    if len(idx) == 0:
        return np.zeros(C, dtype=np.float64)
    return np.bincount(codes[idx], weights=vals, minlength=C).astype(np.float64)


def summarize_boot(boot, positive_edge):
    b = boot[np.isfinite(boot)]
    if len(b) == 0:
        return None, None
    lo, hi = np.percentile(b, [2.5, 97.5])
    if positive_edge:
        p_raw = float((np.sum(b <= 0.0) + 1) / (len(b) + 1))
    else:
        p_raw = float((np.sum(b >= 0.0) + 1) / (len(b) + 1))
    return [float(lo), float(hi)], p_raw


def compute_scope(codes, C, W, calibrated, strategy_list, yte, fair_te, ask_te,
                  band_masks, sel_cache):
    Wd = W.astype(np.float64)
    n_all = len(yte)
    score_keys = []
    sums = []
    cnts = []
    for m, o, c in strategy_list:
        p = np.clip(calibrated[m + "/" + o][c], 1e-9, 1.0 - 1e-9)
        brier = (p - yte) ** 2
        ll = -(yte * np.log(p) + (1.0 - yte) * np.log(1.0 - p))
        for metric, vec in [("brier", brier), ("log_loss", ll)]:
            score_keys.append((m, o, c, metric))
            sums.append(np.bincount(codes, weights=vec, minlength=C).astype(np.float64))
            cnts.append(np.bincount(codes, minlength=C).astype(np.float64))
    S = np.column_stack(sums)
    Dn = np.column_stack(cnts)
    denom = Wd @ Dn
    boot_score_mat = np.divide(Wd @ S, denom,
                               out=np.full((B, S.shape[1]), np.nan), where=denom > 1e-12)
    score_boot = {k: boot_score_mat[:, j] for j, k in enumerate(score_keys)}
    point_score = {k: float(S[:, j].sum() / max(Dn[:, j].sum(), 1e-12))
                   for j, k in enumerate(score_keys)}
    market_boot = {}
    market_point = {}
    pv = np.clip(fair_te, 1e-9, 1.0 - 1e-9)
    for metric, vec in [("brier", (pv - yte) ** 2),
                        ("log_loss", -(yte * np.log(pv) + (1.0 - yte) * np.log(1.0 - pv)))]:
        cs = np.bincount(codes, weights=vec, minlength=C).astype(np.float64)
        cc = np.bincount(codes, minlength=C).astype(np.float64)
        den = Wd @ cc
        market_boot[metric] = np.divide(Wd @ cs, den,
                                        out=np.full(B, np.nan), where=den > 1e-12)
        market_point[metric] = float(cs.sum() / max(cc.sum(), 1e-12))

    costs = {}
    for stress in STRESSES:
        ask_eval = ask_te if stress == "0c" else np.clip(fair_te + GAP, 0.01, 0.99)
        for fee_name in FEES:
            costs[(stress, fee_name)] = ask_eval + FEE_FN[fee_name](ask_eval)

    roi_keys = []
    roi_net = []
    roi_stake = []
    roi_r = []
    roi_r2 = []
    roi_cnt = []
    roi_points = {}
    roi_sh = {}
    roi_nsel = {}
    for m, o, c in strategy_list:
        p = calibrated[m + "/" + o][c]
        for stress in STRESSES:
            for fee_name in FEES:
                cost = costs[(stress, fee_name)]
                for band in BANDS:
                    bm = band_masks[band]
                    k = (m, o, c, stress, fee_name, band)
                    if k not in sel_cache:
                        ev = eval_trade_selected(p, yte, cost, bm)
                        sel_cache[k] = (ev, ev["point_roi"], ev["point_sharpe"], ev["n_sel"])
                    ev, point_roi, point_sh, n_sel = sel_cache[k]
                    roi_keys.append(k)
                    roi_net.append(cluster_vec(codes, C, ev["idx"], ev["net"]))
                    roi_stake.append(cluster_vec(codes, C, ev["idx"], ev["stake"]))
                    roi_r.append(cluster_vec(codes, C, ev["idx"], ev["r"]))
                    roi_r2.append(cluster_vec(codes, C, ev["idx"], ev["r2"]))
                    roi_cnt.append(cluster_vec(codes, C, ev["idx"], np.ones(n_sel)))
                    roi_points[k] = point_roi
                    roi_sh[k] = point_sh
                    roi_nsel[k] = n_sel
    ROI_N = np.column_stack(roi_net)
    ROI_S = np.column_stack(roi_stake)
    ROI_R = np.column_stack(roi_r)
    ROI_R2 = np.column_stack(roi_r2)
    ROI_C = np.column_stack(roi_cnt)
    denom = Wd @ ROI_S
    boot_roi_mat = np.divide(Wd @ ROI_N, denom,
                             out=np.full((B, ROI_N.shape[1]), np.nan), where=denom > 1e-12)
    br = Wd @ ROI_R
    br2 = Wd @ ROI_R2
    bc = Wd @ ROI_C
    with np.errstate(divide="ignore", invalid="ignore"):
        mean_r = np.where(bc > 0, br / bc, np.nan)
        m2 = np.where(bc > 0, br2 / bc, np.nan)
        var_r = m2 - mean_r * mean_r
        boot_sh_mat = np.where((bc >= 2) & (var_r > 1e-18),
                               mean_r / np.sqrt(np.maximum(var_r, 1e-18)), np.nan)
    roi_boot = {k: boot_roi_mat[:, j] for j, k in enumerate(roi_keys)}
    sh_boot = {k: boot_sh_mat[:, j] for j, k in enumerate(roi_keys)}
    return {
        "score_boot": score_boot, "point_score": point_score,
        "market_boot": market_boot, "market_point": market_point,
        "roi_boot": roi_boot, "sh_boot": sh_boot,
        "point_roi": roi_points, "point_sharpe": roi_sh, "nsel": roi_nsel,
    }


def run_group_fold(Xmat, meta, group, sport_list, fold, feature_names,
                   forward_test=None, Xte_fwd=None):
    tag = "[" + group + "/" + fold["name"] + "]"
    if forward_test is None:
        tr_mask = np.isin(meta["season"], fold["train"]) & np.isin(meta["sport"], sport_list)
        te_mask = (meta["season"] == fold["test"]) & np.isin(meta["sport"], sport_list)
        idx_tr_all = np.where(tr_mask)[0]
        idx_te = np.where(te_mask)[0]
        yte = meta["y"][idx_te].astype(float)
        date_te = meta["date"][idx_te]
        gid_te = meta["gid_s"][idx_te]
        fair_te = meta["fair"][idx_te].astype(float)
        ask_te = meta["ask"][idx_te].astype(float)
        Xte = Xmat[idx_te]
        train_dates = set(meta["date"][idx_tr_all])
        test_dates = set(date_te)
        assert len(train_dates & test_dates) == 0, tag + " date overlap"
        assert not (set(meta["gid_s"][idx_tr_all]) & set(gid_te)), tag + " gid overlap"
        assert not (set(meta["gid"][idx_tr_all]) & set(meta["gid"][idx_te])), tag + " raw gid overlap"
        assert meta["date"][idx_tr_all].max() < date_te.min(), tag + " date order"
    else:
        tr_mask = np.isin(meta["season"], SEASONS) & np.isin(meta["sport"], sport_list)
        idx_tr_all = np.where(tr_mask)[0]
        idx_te = np.where(np.isin(forward_test["sport"], sport_list))[0]
        yte = forward_test["y"][idx_te].astype(float)
        date_te = forward_test["date"][idx_te]
        gid_te = forward_test["gid_s"][idx_te]
        fair_te = forward_test["fair"][idx_te].astype(float)
        ask_te = forward_test["ask"][idx_te].astype(float)
        Xte = Xte_fwd[idx_te]
        train_dates = set(meta["date"][idx_tr_all])
        test_dates = set(date_te)
        assert len(train_dates & test_dates) == 0, tag + " forward date overlap"
        assert not (set(meta["gid_s"][idx_tr_all]) & set(gid_te)), tag + " forward gid overlap"
        assert not (set(meta["gid"][idx_tr_all]) & set(forward_test["gid"][idx_te])), tag + " forward raw gid overlap"
        assert meta["date"][idx_tr_all].max() < date_te.min(), tag + " forward date order"
    assert len(idx_tr_all) > 0 and len(idx_te) > 0, tag + " empty split"
    fit_idx, val_idx, cal_idx = make_split_indices(idx_tr_all, meta["date"])
    assert len(fit_idx) > 0 and len(val_idx) > 0 and len(cal_idx) > 0, tag + " empty fit/val/cal"
    date_codes, date_uniq = pd.factorize(pd.Series(date_te).astype(str), sort=True)
    gid_codes, gid_uniq = pd.factorize(pd.Series(gid_te).astype(str), sort=True)
    C_date, C_gid = len(date_uniq), len(gid_uniq)
    rng = np.random.default_rng(SEED + 100 + sum(ord(ch) for ch in group) * 7 +
                                (0 if fold["name"] in ("F1", "F3") else 1))
    W_date = rng.multinomial(C_date, np.full(C_date, 1.0 / C_date), size=B).astype(np.float32)
    W_gid = rng.multinomial(C_gid, np.full(C_gid, 1.0 / C_gid), size=B).astype(np.float32)
    Xfit, Xval, Xcal = Xmat[fit_idx], Xmat[val_idx], Xmat[cal_idx]
    yfit = meta["y"][fit_idx].astype(float)
    yval = meta["y"][val_idx].astype(float)
    ycal = meta["y"][cal_idx].astype(float)
    fair_fit = meta["fair"][fit_idx].astype(float)
    fair_val = meta["fair"][val_idx].astype(float)
    fair_cal = meta["fair"][cal_idx].astype(float)
    off_fit = logit(fair_fit)
    off_val = logit(fair_val)
    off_cal = logit(fair_cal)
    off_te = logit(fair_te)
    log(tag + " fit=" + str(len(fit_idx)) + " val=" + str(len(val_idx)) +
        " cal=" + str(len(cal_idx)) + " test=" + str(len(yte)) +
        " features=" + str(Xfit.shape[1]))
    n2i = {nm: i for i, nm in enumerate(feature_names)}
    mono = np.zeros(len(feature_names), dtype=int)
    mono_dims = []
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in n2i:
            mono[n2i[nm]] = 1
            mono_dims.append(n2i[nm])

    model_raw = {}
    model_info = {}
    val_losses = {}
    pred_div = {}
    for mname in MODELS:
        for oname in OBJECTIVES:
            t1 = time.time()
            if mname == "mono_lgbm":
                res = train_lgbm(Xfit, yfit, off_fit, fair_fit, Xval, yval, off_val, fair_val,
                                 Xcal, off_cal, Xte, off_te, oname, mono, SEED + 11 + len(oname))
            elif mname == "mono_catboost":
                res = train_catboost(Xfit, yfit, off_fit, fair_fit, Xval, yval, off_val, fair_val,
                                     Xcal, off_cal, Xte, off_te, oname, mono_dims, SEED + 23 + len(oname))
            else:
                res = train_resnet(Xfit, yfit, off_fit, fair_fit, Xval, yval, off_val, fair_val,
                                   Xcal, off_cal, Xte, off_te, oname, SEED + 37 + len(oname))
            key = mname + "/" + oname
            model_raw[key] = res
            model_info[key] = res["info"]
            val_losses[key] = float(res["info"]["val_loss"])
            assert np.isfinite(val_losses[key]), tag + " non-finite val_loss " + key
            log(tag + " " + key + " val=" + format(val_losses[key], ".5f") +
                " time=" + format(time.time() - t1, ".1f") + "s")
        maxd = 0.0
        pairs = {}
        for i in range(len(OBJECTIVES)):
            for j in range(i + 1, len(OBJECTIVES)):
                a = model_raw[mname + "/" + OBJECTIVES[i]]["test"]
                b = model_raw[mname + "/" + OBJECTIVES[j]]["test"]
                d = float(np.max(np.abs(a - b)))
                pairs[OBJECTIVES[i] + "|" + OBJECTIVES[j]] = d
                maxd = max(maxd, d)
        assert maxd > 1e-3, tag + " objective prediction collapse " + mname + " maxdiff=" + str(maxd)
        pred_div[mname] = {"max_pairwise_abs_diff_raw_test": maxd, "pairs": pairs}

    calibrated = {}
    cal_params = {}
    for mname in MODELS:
        for oname in OBJECTIVES:
            key = mname + "/" + oname
            raw_cal = model_raw[key]["cal"]
            raw_te = model_raw[key]["test"]
            calibrated[key] = {}
            cal_params[key] = {}
            for cname in CALIBRATORS:
                outs, info = CAL_FN[cname](raw_cal, ycal, [raw_te])
                arr = np.clip(np.asarray(outs[0], dtype=float), 1e-6, 1.0 - 1e-6)
                assert np.all(np.isfinite(arr))
                calibrated[key][cname] = arr
                cal_params[key][cname] = info

    band_masks = {"all": np.ones(len(yte), dtype=bool), "fair>=0.65": fair_te >= 0.65}
    strategy_list = [(m, o, c) for m in MODELS for o in OBJECTIVES for c in CALIBRATORS]
    scopes = {"date": (date_codes.astype(np.int32), C_date, W_date),
              "gid": (gid_codes.astype(np.int32), C_gid, W_gid)}
    scope_data = {}
    sel_cache = {}
    for sname, (codes, C, W) in scopes.items():
        scope_data[sname] = compute_scope(codes, C, W, calibrated, strategy_list,
                                          yte, fair_te, ask_te, band_masks, sel_cache)

    roi_agg = {}
    for m, o, c in strategy_list:
        for stress in STRESSES:
            for fee_name in FEES:
                for band in BANDS:
                    k = (m, o, c, stress, fee_name, band)
                    agg = {
                        "group": group, "fold": fold["name"], "model": m, "objective": o,
                        "calibration": c, "stress": stress, "fee": fee_name, "band": band,
                        "selected_n": int(scope_data["date"]["nsel"][k]),
                        "test_n": int(len(yte)),
                        "band_n": int(band_masks[band].sum()),
                        "roi": scope_data["date"]["point_roi"][k],
                        "sharpe": scope_data["date"]["point_sharpe"][k],
                    }
                    ref_same = (m, "o1_bce", c, stress, fee_name, band)
                    ref_canon = ("mono_lgbm", "o1_bce", c, stress, fee_name, band)
                    for sname in ["date", "gid"]:
                        sd = scope_data[sname]
                        rb = sd["roi_boot"][k]
                        ci, p = summarize_boot(rb, True)
                        agg["roi_ci_" + sname] = ci
                        agg["roi_p_" + sname] = p
                        sb = sd["sh_boot"][k]
                        sci, sp = summarize_boot(sb, True)
                        agg["sharpe_ci_" + sname] = sci
                        agg["sharpe_p_" + sname] = sp
                        if o != "o1_bce":
                            d = None
                            if agg["roi"] is not None and sd["point_roi"].get(ref_same) is not None:
                                d = agg["roi"] - sd["point_roi"][ref_same]
                            diff = rb - sd["roi_boot"][ref_same]
                            dci, dp = summarize_boot(diff, True)
                            agg["same_delta_" + sname] = d
                            agg["same_ci_" + sname] = dci
                            agg["same_p_" + sname] = dp
                        else:
                            agg["same_delta_" + sname] = None
                            agg["same_ci_" + sname] = None
                            agg["same_p_" + sname] = None
                        if k != ref_canon:
                            d = None
                            if agg["roi"] is not None and sd["point_roi"].get(ref_canon) is not None:
                                d = agg["roi"] - sd["point_roi"][ref_canon]
                            diff = rb - sd["roi_boot"][ref_canon]
                            dci, dp = summarize_boot(diff, True)
                            agg["canon_delta_" + sname] = d
                            agg["canon_ci_" + sname] = dci
                            agg["canon_p_" + sname] = dp
                            ds = None
                            if agg["sharpe"] is not None and sd["point_sharpe"].get(ref_canon) is not None:
                                ds = agg["sharpe"] - sd["point_sharpe"][ref_canon]
                            sdiff = sb - sd["sh_boot"][ref_canon]
                            dsci, dsp = summarize_boot(sdiff, True)
                            agg["canon_sharpe_delta_" + sname] = ds
                            agg["canon_sharpe_ci_" + sname] = dsci
                            agg["canon_sharpe_p_" + sname] = dsp
                        else:
                            agg["canon_delta_" + sname] = 0.0 if agg["roi"] is not None else None
                            agg["canon_ci_" + sname] = [0.0, 0.0] if agg["roi"] is not None else None
                            agg["canon_p_" + sname] = 1.0 if agg["roi"] is not None else None
                            agg["canon_sharpe_delta_" + sname] = 0.0 if agg["sharpe"] is not None else None
                            agg["canon_sharpe_ci_" + sname] = [0.0, 0.0] if agg["sharpe"] is not None else None
                            agg["canon_sharpe_p_" + sname] = 1.0 if agg["sharpe"] is not None else None
                    roi_agg[k] = agg

    score_agg = {}
    for m, o, c in strategy_list:
        for metric in ["brier", "log_loss"]:
            k = (m, o, c, metric)
            agg = {
                "group": group, "fold": fold["name"], "model": m, "objective": o,
                "calibration": c, "band": "all", "metric": metric,
                "estimate": scope_data["date"]["point_score"][k],
            }
            ref_same = (m, "o1_bce", c, metric)
            ref_canon = ("mono_lgbm", "o1_bce", c, metric)
            for sname in ["date", "gid"]:
                sd = scope_data[sname]
                sb = sd["score_boot"][k]
                ci, p = summarize_boot(sb, False)
                agg["abs_ci_" + sname] = ci
                mb = sd["market_boot"][metric]
                mp = sd["market_point"][metric]
                dm = None if (agg["estimate"] is None or mp is None) else agg["estimate"] - mp
                dci, dp = summarize_boot(sb - mb, False)
                agg["mkt_delta_" + sname] = dm
                agg["mkt_ci_" + sname] = dci
                agg["mkt_p_" + sname] = dp
                if o != "o1_bce":
                    dsame = None
                    if agg["estimate"] is not None and sd["point_score"].get(ref_same) is not None:
                        dsame = agg["estimate"] - sd["point_score"][ref_same]
                    dci2, dp2 = summarize_boot(sb - sd["score_boot"][ref_same], False)
                    agg["same_delta_" + sname] = dsame
                    agg["same_ci_" + sname] = dci2
                    agg["same_p_" + sname] = dp2
                else:
                    agg["same_delta_" + sname] = None
                    agg["same_ci_" + sname] = None
                    agg["same_p_" + sname] = None
                if k != ref_canon:
                    dcan = None
                    if agg["estimate"] is not None and sd["point_score"].get(ref_canon) is not None:
                        dcan = agg["estimate"] - sd["point_score"][ref_canon]
                    dci3, dp3 = summarize_boot(sb - sd["score_boot"][ref_canon], False)
                    agg["canon_delta_" + sname] = dcan
                    agg["canon_ci_" + sname] = dci3
                    agg["canon_p_" + sname] = dp3
                else:
                    agg["canon_delta_" + sname] = 0.0
                    agg["canon_ci_" + sname] = [0.0, 0.0]
                    agg["canon_p_" + sname] = 1.0
            score_agg[k] = agg

    return {
        "group": group, "fold": fold["name"],
        "n_train": int(len(idx_tr_all)), "n_fit": int(len(fit_idx)),
        "n_val": int(len(val_idx)), "n_cal": int(len(cal_idx)), "n_test": int(len(yte)),
        "gid_overlap": 0, "date_overlap": 0, "date_order_ok": True,
        "train_max_date": str(meta["date"][idx_tr_all].max()),
        "test_min_date": str(date_te.min()) if len(date_te) else None,
        "pred_divergence": pred_div,
        "val_losses": val_losses,
        "model_infos": model_info,
        "calibrator_params": cal_params,
        "roi_agg": roi_agg, "score_agg": score_agg,
    }


def bh_holm_tests(tests):
    valid = [(i, h, cl, float(h["p"][cl])) for i, (h, cl) in enumerate(tests)
             if h.get("p", {}).get(cl) is not None and np.isfinite(h["p"][cl])]
    if not valid:
        return
    vals = np.array([x[3] for x in valid], dtype=float)
    n = len(vals)
    order = np.argsort(vals)
    bh = np.minimum.accumulate((vals[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    holm = np.maximum.accumulate(vals[order] * (n - np.arange(n)))
    for rank, pos in enumerate(order):
        idx = valid[pos][0]
        h, cl = tests[idx]
        h.setdefault("q", {})[cl] = float(min(1.0, bh[rank]))
        h.setdefault("holm", {})[cl] = float(min(1.0, holm[rank]))


def multiplicity_stats(tests):
    n = len(tests)
    valid_p, bh_vals, holm_vals = [], [], []
    for h, cl in tests:
        p = h.get("p", {}).get(cl)
        if p is not None and np.isfinite(p):
            valid_p.append(float(p))
        q = h.get("q", {}).get(cl)
        if q is not None and np.isfinite(q):
            bh_vals.append(float(q))
        hm = h.get("holm", {}).get(cl)
        if hm is not None and np.isfinite(hm):
            holm_vals.append(float(hm))
    return {
        "n_tests": int(n),
        "n_valid_p": int(len(valid_p)),
        "n_bh_q_le_0_05": int(sum(v <= 0.05 for v in bh_vals)),
        "n_holm_le_0_05": int(sum(v <= 0.05 for v in holm_vals)),
        "min_bh_q": float(min(bh_vals)) if bh_vals else None,
        "min_holm_p": float(min(holm_vals)) if holm_vals else None,
        "min_raw_p": float(min(valid_p)) if valid_p else None,
    }


def build_rows_and_tests(all_results):
    tests = []
    roi_rows = []
    tail_rows = []
    score_rows = []
    for res in all_results:
        group, fold_name = res["group"], res["fold"]
        for k, a in res["roi_agg"].items():
            m, o, c, stress, fee_name, band = k
            base = {
                "group": group, "fold": fold_name, "model": m, "objective": o,
                "calibration": c, "stress": stress, "fee": fee_name, "band": band,
                "selected_n": a["selected_n"], "test_n": a["test_n"],
                "band_n": a["band_n"], "roi": a["roi"], "sharpe": a["sharpe"],
            }
            abs_roi = {
                "delta": None,
                "ci": {"date": a["roi_ci_date"], "gid": a["roi_ci_gid"]},
                "p": {"date": a["roi_p_date"], "gid": a["roi_p_gid"]},
            }
            tests.append((abs_roi, "date"))
            tests.append((abs_roi, "gid"))
            base["abs_roi"] = abs_roi
            if band != "all":
                tail_rows.append(base)
                continue
            abs_sh = {
                "delta": None,
                "ci": {"date": a["sharpe_ci_date"], "gid": a["sharpe_ci_gid"]},
                "p": {"date": a["sharpe_p_date"], "gid": a["sharpe_p_gid"]},
            }
            tests.append((abs_sh, "date"))
            tests.append((abs_sh, "gid"))
            base["abs_sharpe"] = abs_sh
            if o != "o1_bce":
                same = {
                    "delta": a["same_delta_date"],
                    "ci": {"date": a["same_ci_date"], "gid": a["same_ci_gid"]},
                    "p": {"date": a["same_p_date"], "gid": a["same_p_gid"]},
                }
                tests.append((same, "date"))
                tests.append((same, "gid"))
                base["vs_o1_same"] = same
            if not (m == "mono_lgbm" and o == "o1_bce"):
                canon = {
                    "delta": a["canon_delta_date"],
                    "ci": {"date": a["canon_ci_date"], "gid": a["canon_ci_gid"]},
                    "p": {"date": a["canon_p_date"], "gid": a["canon_p_gid"]},
                }
                tests.append((canon, "date"))
                tests.append((canon, "gid"))
                base["vs_o1_canon"] = canon
                shcanon = {
                    "delta": a["canon_sharpe_delta_date"],
                    "ci": {"date": a["canon_sharpe_ci_date"], "gid": a["canon_sharpe_ci_gid"]},
                    "p": {"date": a["canon_sharpe_p_date"], "gid": a["canon_sharpe_p_gid"]},
                }
                tests.append((shcanon, "date"))
                tests.append((shcanon, "gid"))
                base["sharpe_vs_o1_canon"] = shcanon
            roi_rows.append(base)
        for k, a in res["score_agg"].items():
            m, o, c, metric = k
            row = {
                "group": group, "fold": fold_name, "model": m, "objective": o,
                "calibration": c, "band": "all", "metric": metric,
                "estimate": a["estimate"],
            }
            row["abs_ci"] = {"date": a["abs_ci_date"], "gid": a["abs_ci_gid"]}
            row["vs_market"] = {
                "delta": a["mkt_delta_date"],
                "ci": {"date": a["mkt_ci_date"], "gid": a["mkt_ci_gid"]},
                "p": {"date": a["mkt_p_date"], "gid": a["mkt_p_gid"]},
            }
            tests.append((row["vs_market"], "date"))
            tests.append((row["vs_market"], "gid"))
            if o != "o1_bce":
                row["vs_o1_same"] = {
                    "delta": a["same_delta_date"],
                    "ci": {"date": a["same_ci_date"], "gid": a["same_ci_gid"]},
                    "p": {"date": a["same_p_date"], "gid": a["same_p_gid"]},
                }
                tests.append((row["vs_o1_same"], "date"))
                tests.append((row["vs_o1_same"], "gid"))
            if not (m == "mono_lgbm" and o == "o1_bce"):
                row["vs_o1_canon"] = {
                    "delta": a["canon_delta_date"],
                    "ci": {"date": a["canon_ci_date"], "gid": a["canon_ci_gid"]},
                    "p": {"date": a["canon_p_date"], "gid": a["canon_p_gid"]},
                }
                tests.append((row["vs_o1_canon"], "date"))
                tests.append((row["vs_o1_canon"], "gid"))
            score_rows.append(row)
    return roi_rows, tail_rows, score_rows, tests


def index_roi_rows(rows):
    return {(r["group"], r["fold"], r["model"], r["objective"], r["calibration"],
             r["stress"], r["fee"], r["band"]): r for r in rows}


def index_score_rows(rows):
    return {(r["group"], r["fold"], r["model"], r["objective"], r["calibration"],
             r["metric"]): r for r in rows}


def _ci_lower_positive(holder, cl):
    ci = holder.get("ci", {}).get(cl)
    return ci is not None and len(ci) == 2 and ci[0] is not None and ci[0] > 0.0


def _ci_upper_negative(holder, cl):
    ci = holder.get("ci", {}).get(cl)
    return ci is not None and len(ci) == 2 and ci[1] is not None and ci[1] < 0.0


def _q_sig(holder, cl):
    q = holder.get("q", {}).get(cl)
    return q is not None and np.isfinite(q) and q <= 0.05


def roi_abs_pass(row):
    if row is None or row.get("selected_n", 0) < 50:
        return False
    if row.get("roi") is None or row["roi"] <= 0.0:
        return False
    holder = row.get("abs_roi")
    if not holder:
        return False
    return all(_ci_lower_positive(holder, cl) and _q_sig(holder, cl)
               for cl in ("date", "gid"))


def score_contrast_pass(row, field="vs_o1_canon"):
    if row is None:
        return False
    holder = row.get(field)
    if not holder:
        return False
    d = holder.get("delta")
    if d is None or d >= 0.0:
        return False
    return all(_ci_upper_negative(holder, cl) and _q_sig(holder, cl)
               for cl in ("date", "gid"))


def compact_roi_cell(row):
    if row is None:
        return None
    return {
        "roi": row.get("roi"), "selected_n": row.get("selected_n"),
        "band_n": row.get("band_n"),
        "ci_date": row.get("abs_roi", {}).get("ci", {}).get("date"),
        "ci_gid": row.get("abs_roi", {}).get("ci", {}).get("gid"),
        "q_date": row.get("abs_roi", {}).get("q", {}).get("date"),
        "q_gid": row.get("abs_roi", {}).get("q", {}).get("gid"),
    }


def evaluate_gates(roi_rows, tail_rows, score_rows):
    all_roi = index_roi_rows(roi_rows + tail_rows)
    score_idx = index_score_rows(score_rows)
    groups = ["NBA", "NHL", "NFL", "POOLED"]
    f3_groups = ["NBA", "NHL", "POOLED"]

    edge_f1f2 = []
    edge_cells = []
    for group in groups:
        for m in MODELS:
            for o in OBJECTIVES:
                for c in CALIBRATORS:
                    for band in BANDS:
                        fee = "taker"
                        hist_rows = {}
                        hist_ok = True
                        for fold in ("F1", "F2"):
                            for stress in STRESSES:
                                row = all_roi.get((group, fold, m, o, c, stress, fee, band))
                                hist_rows[fold + "_" + stress] = compact_roi_cell(row)
                                hist_ok = hist_ok and roi_abs_pass(row)
                        if not hist_ok:
                            continue
                        cell = {"group": group, "model": m, "objective": o,
                                "calibration": c, "fee": fee, "band": band,
                                "f1f2": hist_rows}
                        edge_f1f2.append(cell)
                        if group in f3_groups:
                            f3row = all_roi.get((group, "F3", m, o, c, "0c", fee, band))
                            if roi_abs_pass(f3row):
                                c2 = dict(cell)
                                c2["f3"] = compact_roi_cell(f3row)
                                edge_cells.append(c2)

    deploy_score_only = []
    deploy_f3_roi_only = []
    deploy_cells = []
    for group in f3_groups:
        for m in MODELS:
            for o in OBJECTIVES:
                if m == "mono_lgbm" and o == "o1_bce":
                    continue
                for c in CALIBRATORS:
                    score_ok_by_metric = {}
                    for metric in ("brier", "log_loss"):
                        ok = all(score_contrast_pass(score_idx.get((group, fold, m, o, c, metric)))
                                 for fold in ("F1", "F2", "F3"))
                        score_ok_by_metric[metric] = bool(ok)
                    any_score_ok = any(score_ok_by_metric.values())
                    if any_score_ok:
                        deploy_score_only.append({"group": group, "model": m,
                                                  "objective": o, "calibration": c,
                                                  "metric_pass": score_ok_by_metric})
                    f1f2_roi_ok = all(
                        roi_abs_pass(all_roi.get((group, fold, m, o, c, stress, "taker", "all")))
                        for fold in ("F1", "F2") for stress in STRESSES
                    )
                    f3row = all_roi.get((group, "F3", m, o, c, "0c", "taker", "all"))
                    f3_roi_ok = roi_abs_pass(f3row)
                    if f3_roi_ok:
                        deploy_f3_roi_only.append({"group": group, "model": m,
                                                   "objective": o, "calibration": c,
                                                   "f1f2_roi_ok": bool(f1f2_roi_ok),
                                                   "f3_roi": compact_roi_cell(f3row)})
                    if any_score_ok and f1f2_roi_ok and f3_roi_ok:
                        deploy_cells.append({"group": group, "model": m, "objective": o,
                                             "calibration": c, "metric_pass": score_ok_by_metric,
                                             "f3_roi": compact_roi_cell(f3row)})

    edge_def = (
        "EDGE cell = group in {NBA,NHL,POOLED} x model x objective x calibration x band "
        "(taker fee only), requiring F1 and F2 post-fee ROI > 0 with selected_n>=50, "
        "date- and gid-cluster 95% bootstrap CI lower > 0, and BH q<=0.05 under both "
        "stress=0c and stress=real_gap_3.4c; and zero-refit F3 Dec-2026 real-ask "
        "(stress=0c) post-fee ROI > 0 with selected_n>=50, both-cluster CI lower > 0, "
        "and BH q<=0.05. NFL historical F1+F2 cells are reported separately as "
        "historical-only because NFL has no F3 forward data and therefore cannot qualify "
        "for the full EDGE gate."
    )
    deploy_def = (
        "DEPLOYABLE_FIX cell = group in NBA/NHL/POOLED, non-canonical (model,objective) "
        "!= (mono_lgbm,o1_bce), same-calibrator reference mono_lgbm/o1_bce; requires "
        "(a) paired score delta vs canonical O1 BCE < 0 with both-cluster CI upper < 0 "
        "and BH q<=0.05 for Brier or log-loss in each of F1, F2, and F3; and "
        "(b) the full EDGE ROI condition for all-band taker fee (F1/F2 both stresses "
        "plus F3 real-ask 0c)."
    )
    return {
        "edge_definition": edge_def,
        "edge_gate": bool(len(edge_cells) > 0),
        "edge_cells_count": int(len(edge_cells)),
        "edge_cells": edge_cells[:40],
        "edge_f1f2_both_stress_cells_count": int(len(edge_f1f2)),
        "edge_f1f2_both_stress_cells": edge_f1f2[:20],
        "deployable_fix_definition": deploy_def,
        "deployable_fix_gate": bool(len(deploy_cells) > 0),
        "deployable_fix_cells_count": int(len(deploy_cells)),
        "deployable_fix_cells": deploy_cells[:40],
        "deployable_score_only_cells_count": int(len(deploy_score_only)),
        "deployable_score_only_cells": deploy_score_only[:20],
        "deployable_f3_roi_positive_cells_count": int(len(deploy_f3_roi_only)),
        "deployable_f3_roi_positive_cells": deploy_f3_roi_only[:20],
    }


def build_hypothesis_summary(roi_rows, score_rows):
    score_idx = index_score_rows(score_rows)
    f3_groups = ["NBA", "NHL", "POOLED"]
    by_mo = {}
    sig_improvements = []
    n_contrasts = n_delta_neg = n_ci_both_neg = n_sig = 0
    for group in f3_groups:
        for m in MODELS:
            for o in OBJECTIVES:
                if m == "mono_lgbm" and o == "o1_bce":
                    continue
                for c in CALIBRATORS:
                    for metric in ("brier", "log_loss"):
                        row = score_idx.get((group, "F3", m, o, c, metric))
                        if row is None:
                            continue
                        holder = row.get("vs_o1_canon")
                        if not holder:
                            continue
                        d = holder.get("delta")
                        n_contrasts += 1
                        key = m + "|" + o
                        rec = by_mo.setdefault(key, {
                            "n_metric_contrasts": 0, "n_delta_negative": 0,
                            "n_ci_both_below_0": 0, "n_bh_q_sig_both": 0,
                            "best_brier": None, "best_log_loss": None,
                        })
                        rec["n_metric_contrasts"] += 1
                        delta_neg = d is not None and d < 0.0
                        ci_neg = all(_ci_upper_negative(holder, cl) for cl in ("date", "gid"))
                        q_sig = all(_q_sig(holder, cl) for cl in ("date", "gid"))
                        if delta_neg:
                            rec["n_delta_negative"] += 1
                            n_delta_neg += 1
                        if ci_neg:
                            rec["n_ci_both_below_0"] += 1
                            n_ci_both_neg += 1
                        sig = bool(delta_neg and ci_neg and q_sig)
                        if sig:
                            rec["n_bh_q_sig_both"] += 1
                            n_sig += 1
                            sig_improvements.append({
                                "group": group, "model": m, "objective": o,
                                "calibration": c, "metric": metric, "delta": d,
                                "ci_date": holder["ci"].get("date"),
                                "ci_gid": holder["ci"].get("gid"),
                                "q_date": holder.get("q", {}).get("date"),
                                "q_gid": holder.get("q", {}).get("gid"),
                            })
                        best_field = "best_brier" if metric == "brier" else "best_log_loss"
                        if d is not None:
                            cur = rec[best_field]
                            if cur is None or d < cur["delta"]:
                                rec[best_field] = {
                                    "delta": d,
                                    "ci_date": holder["ci"].get("date"),
                                    "ci_gid": holder["ci"].get("gid"),
                                    "q_date": holder.get("q", {}).get("date"),
                                    "q_gid": holder.get("q", {}).get("gid"),
                                    "group": group, "calibration": c,
                                }

    f3_roi_rows = [
        r for r in roi_rows
        if r["fold"] == "F3" and r["group"] in f3_groups and r["stress"] == "0c"
        and r["fee"] == "taker" and r["band"] == "all"
    ]
    f3_roi_top = sorted([r for r in f3_roi_rows if r["selected_n"] >= 50],
                        key=lambda r: (r["roi"] is None, -(r["roi"] or -9e9)))[:15]
    top_compact = []
    for r in f3_roi_top:
        top_compact.append({
            "group": r["group"], "model": r["model"], "objective": r["objective"],
            "calibration": r["calibration"], "selected_n": r["selected_n"],
            "band_n": r["band_n"], "roi": r["roi"], "sharpe": r["sharpe"],
            "roi_ci_date": r["abs_roi"]["ci"].get("date"),
            "roi_ci_gid": r["abs_roi"]["ci"].get("gid"),
            "roi_q_date": r["abs_roi"].get("q", {}).get("date"),
            "roi_q_gid": r["abs_roi"].get("q", {}).get("gid"),
        })
    best_mo = {}
    for r in f3_roi_rows:
        if r["selected_n"] < 50:
            continue
        key = r["group"] + "|" + r["model"] + "|" + r["objective"]
        cur = best_mo.get(key)
        if cur is None or (r["roi"] is not None and (cur["roi"] is None or r["roi"] > cur["roi"])):
            best_mo[key] = {
                "calibration": r["calibration"], "roi": r["roi"],
                "selected_n": r["selected_n"], "band_n": r["band_n"],
                "sharpe": r["sharpe"],
                "roi_ci_date": r["abs_roi"]["ci"].get("date"),
                "roi_ci_gid": r["abs_roi"]["ci"].get("gid"),
                "roi_q_date": r["abs_roi"].get("q", {}).get("date"),
                "roi_q_gid": r["abs_roi"].get("q", {}).get("gid"),
            }
    canonical_f3 = []
    for r in f3_roi_rows:
        if r["model"] == "mono_lgbm" and r["objective"] == "o1_bce":
            canonical_f3.append({
                "group": r["group"], "calibration": r["calibration"],
                "selected_n": r["selected_n"], "roi": r["roi"],
                "sharpe": r["sharpe"],
                "roi_ci_date": r["abs_roi"]["ci"].get("date"),
                "roi_ci_gid": r["abs_roi"]["ci"].get("gid"),
                "roi_q_date": r["abs_roi"].get("q", {}).get("date"),
                "roi_q_gid": r["abs_roi"].get("q", {}).get("gid"),
            })
    sig_improvements.sort(key=lambda x: (x["delta"] is None, x["delta"] or 9e9))
    return {
        "reference": ("canonical O1 BCE reference = mono_lgbm/o1_bce with the same "
                      "calibrator; vs_o1_same compares objectives within the same model, "
                      "vs_o1_canon compares against mono_lgbm/o1_bce at the same calibrator."),
        "f3_score_contrasts_vs_o1_canon": {
            "n_metric_contrasts": int(n_contrasts),
            "n_delta_negative": int(n_delta_neg),
            "n_ci_both_clusters_upper_below_0": int(n_ci_both_neg),
            "n_bh_q_sig_both_clusters": int(n_sig),
            "by_model_objective": by_mo,
            "top_sig_improvements": sig_improvements[:15],
        },
        "f3_real_ask_roi_top_n_ge_50": top_compact,
        "f3_real_ask_roi_best_by_group_model_objective_n_ge_50": best_mo,
        "f3_real_ask_canonical_o1_bce": canonical_f3,
    }


def _fmt_pct(x):
    return "n/a" if x is None else format(100.0 * float(x), "+.2f") + "%"


def _fmt_num(x, d=6):
    return "n/a" if x is None else format(float(x), "." + str(d) + "f")


def _fmt_ci(ci):
    if ci is None or ci[0] is None or ci[1] is None:
        return "n/a"
    return "[" + format(100.0 * ci[0], "+.2f") + "%, " + format(100.0 * ci[1], "+.2f") + "%]"


def _fmt_q(q):
    return "n/a" if q is None else format(float(q), ".4g")


def build_markdown(payload):
    res = payload["results"]
    roi_rows, tail_rows, score_rows = res["roi_all_band"], res["roi_tail_band"], res["scores"]
    roi_idx = index_roi_rows(roi_rows + tail_rows)
    score_idx = index_score_rows(score_rows)
    gates = payload["gates"]
    hyp = payload["hypothesis_tests"]
    L = []
    L.append("# FBQ-372: Clean-Room Custom Objective Shootout (Focal vs Asymmetric Tail-Miss vs Differentiable Kelly EV) on Stabilized ResNet/MLP and Monotonic GBDT Under Real-Ask Stress")
    L.append("")
    L.append("**Verdict:** " + str(payload["verdict"]))
    L.append("**Study:** " + payload["study"] + " | **Seed:** " + str(payload["seed"]) +
             " | **Bootstrap B:** " + str(payload["bootstrap_B"]))
    L.append("**Excluded dates:** " + str(payload["excluded_dates"]))
    L.append("**Folds:** F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 (Dec-2026 zero-refit real Kalshi asks; NBA/NHL only)")
    L.append("**Models:** " + ", ".join(MODELS))
    L.append("**Objectives:** " + ", ".join(OBJECTIVES))
    L.append("**Calibrators:** " + ", ".join(CALIBRATORS))
    L.append("**Bands:** " + ", ".join(BANDS) + " | **Stresses:** " + ", ".join(STRESSES) +
             " | **Fees:** " + ", ".join(FEES))
    L.append("")

    L.append("## Gate Definitions and Verdicts")
    L.append("- **EDGE gate** = `" + str(gates["edge_gate"]) + "`: " + gates["edge_definition"])
    L.append("  - Cells passing historical F1+F2 both-stress condition: " +
             str(gates["edge_f1f2_both_stress_cells_count"]))
    hist_groups = sorted(set(c["group"] for c in gates.get("edge_f1f2_both_stress_cells", [])))
    if hist_groups:
        L.append("    - Historical-only groups: " + ", ".join(hist_groups) +
                 " (no F3 forward data; cannot qualify for full EDGE gate)")
    L.append("  - Cells passing full EDGE gate including F3 real-ask survival: " +
             str(gates["edge_cells_count"]))
    if gates["edge_cells"]:
        for c in gates["edge_cells"][:8]:
            f3c = c.get("f3") or {}
            L.append("    - " + c["group"] + "/" + c["model"] + "/" + c["objective"] + "/" +
                     c["calibration"] + "/" + c["band"] + " F3 ROI=" +
                     _fmt_pct(f3c.get("roi")) + " n=" + str(f3c.get("selected_n")) +
                     " CI(date)=" + _fmt_ci(f3c.get("ci_date")))
    L.append("- **DEPLOYABLE_FIX gate** = `" + str(gates["deployable_fix_gate"]) + "`: " +
             gates["deployable_fix_definition"])
    L.append("  - Full DEPLOYABLE_FIX cells: " + str(gates["deployable_fix_cells_count"]) +
             " (score-only cells: " + str(gates["deployable_score_only_cells_count"]) +
             ", F3 real-ask ROI-positive cells: " +
             str(gates["deployable_f3_roi_positive_cells_count"]) + ")")
    if gates["deployable_fix_cells"]:
        for c in gates["deployable_fix_cells"][:8]:
            L.append("    - " + c["group"] + "/" + c["model"] + "/" + c["objective"] + "/" +
                     c["calibration"] + " metric_pass=" + str(c["metric_pass"]) +
                     " F3 ROI=" + _fmt_pct((c.get("f3_roi") or {}).get("roi")))
    if gates.get("deployable_score_only_cells"):
        for c in gates["deployable_score_only_cells"][:8]:
            L.append("    - score-only: " + c["group"] + "/" + c["model"] + "/" +
                     c["objective"] + "/" + c["calibration"] +
                     " metric_pass=" + str(c["metric_pass"]))
    L.append("- **Final verdict:** **" + str(payload["verdict"]) + "** (EDGE=" +
             str(gates["edge_gate"]) + ", DEPLOYABLE_FIX=" +
             str(gates["deployable_fix_gate"]) + ")")
    L.append("")

    L.append("## O3/O4/ResNet vs O1 BCE under F3 Dec-2026 Real-Ask Stress")
    f3c = hyp["f3_score_contrasts_vs_o1_canon"]
    L.append("- Paired F3 score contrasts vs canonical O1 BCE (same calibrator; `vs_o1_canon`, lower is better): " +
             str(f3c["n_metric_contrasts"]) + " contrasts; " +
             str(f3c["n_delta_negative"]) + " delta<0; " +
             str(f3c["n_ci_both_clusters_upper_below_0"]) + " both-cluster CI95 upper<0; " +
             str(f3c["n_bh_q_sig_both_clusters"]) + " both-cluster BH q<=0.05.")
    L.append("")
    L.append("| model | objective | N contrasts | delta<0 | CI both<0 | q both<=.05 | best F3 Brier delta (group/cal, q_date) | best F3 log-loss delta (group/cal, q_date) |")
    L.append("|---|---|---:|---:|---:|---:|---|---|")
    for key, rec in sorted(f3c["by_model_objective"].items()):
        m, o = key.split("|", 1)
        bb = rec.get("best_brier")
        bl = rec.get("best_log_loss")
        bbs = "n/a" if bb is None else _fmt_num(bb["delta"], 6) + " (" + bb["group"] + "/" + bb["calibration"] + ", q=" + _fmt_q(bb.get("q_date")) + ")"
        bls = "n/a" if bl is None else _fmt_num(bl["delta"], 6) + " (" + bl["group"] + "/" + bl["calibration"] + ", q=" + _fmt_q(bl.get("q_date")) + ")"
        L.append("| " + m + " | " + o + " | " + str(rec["n_metric_contrasts"]) + " | " +
                 str(rec["n_delta_negative"]) + " | " + str(rec["n_ci_both_below_0"]) + " | " +
                 str(rec["n_bh_q_sig_both"]) + " | " + bbs + " | " + bls + " |")
    L.append("")
    if f3c["top_sig_improvements"]:
        L.append("**Significant F3 paired score improvements vs canonical O1 BCE (both clusters, BH q<=0.05):**")
        for it in f3c["top_sig_improvements"][:10]:
            L.append("- " + it["group"] + "/" + it["model"] + "/" + it["objective"] + "/" +
                     it["calibration"] + " " + it["metric"] + " delta=" + _fmt_num(it["delta"], 6) +
                     " CI(date)=" + str(it["ci_date"]) + " CI(gid)=" + str(it["ci_gid"]) +
                     " q(date)=" + _fmt_q(it.get("q_date")) + " q(gid)=" + _fmt_q(it.get("q_gid")))
        L.append("")
    else:
        L.append("**Significant F3 paired score improvements vs canonical O1 BCE: none after both-cluster CI and BH q<=0.05 gates.**")
        L.append("")

    L.append("### F3 Dec-2026 Real-Ask ROI Top Cells (taker, band=all, stress=0c, n>=50)")
    L.append("| group | model | objective | calibration | selected_n / band_n | ROI | CI95(date) | CI95(gid) | q(date) | Sharpe |")
    L.append("|---|---|---|---|---:|---:|---|---|---:|---:|")
    for r in hyp["f3_real_ask_roi_top_n_ge_50"][:12]:
        L.append("| " + r["group"] + " | " + r["model"] + " | " + r["objective"] + " | " +
                 r["calibration"] + " | " + str(r["selected_n"]) + " / " + str(r["band_n"]) +
                 " | " + _fmt_pct(r["roi"]) + " | " + _fmt_ci(r["roi_ci_date"]) + " | " +
                 _fmt_ci(r["roi_ci_gid"]) + " | " + _fmt_q(r.get("roi_q_date")) + " | " +
                 _fmt_num(r.get("sharpe"), 3) + " |")
    L.append("")
    L.append("**Canonical O1 BCE F3 real-ask reference (mono_lgbm/o1_bce, taker, band=all, stress=0c):**")
    for r in hyp["f3_real_ask_canonical_o1_bce"]:
        L.append("- " + r["group"] + "/" + r["calibration"] + ": ROI=" + _fmt_pct(r["roi"]) +
                 " n=" + str(r["selected_n"]) + " CI(date)=" + _fmt_ci(r["roi_ci_date"]) +
                 " CI(gid)=" + _fmt_ci(r["roi_ci_gid"]) + " q(date)=" + _fmt_q(r.get("roi_q_date")) +
                 " Sharpe=" + _fmt_num(r.get("sharpe"), 3))
    L.append("")

    L.append("## Historical F1/F2 OOS Summary (taker, band=all, stress=0c and +3.4c)")
    L.append("### Canonical O1 BCE reference (mono_lgbm/o1_bce/temperature)")
    L.append("| group | fold | stress | selected_n / band_n | ROI | CI95(date) | CI95(gid) | q(date) | Sharpe |")
    L.append("|---|---|---|---:|---:|---|---|---:|---:|")
    for group in ["NBA", "NHL", "NFL", "POOLED"]:
        for fold in ("F1", "F2"):
            for stress in STRESSES:
                r = roi_idx.get((group, fold, "mono_lgbm", "o1_bce", "temperature",
                                 stress, "taker", "all"))
                if r is None:
                    continue
                L.append("| " + group + " | " + fold + " | " + stress + " | " +
                         str(r["selected_n"]) + " / " + str(r["band_n"]) + " | " +
                         _fmt_pct(r["roi"]) + " | " +
                         _fmt_ci(r["abs_roi"]["ci"].get("date")) + " | " +
                         _fmt_ci(r["abs_roi"]["ci"].get("gid")) + " | " +
                         _fmt_q(r["abs_roi"].get("q", {}).get("date")) + " | " +
                         _fmt_num(r.get("sharpe"), 3) + " |")
    L.append("")
    for fold in ("F1", "F2", "F3"):
        n_sig = 0
        n_neg = 0
        n_tot = 0
        for key, r in score_idx.items():
            if key[1] != fold:
                continue
            if r["model"] == "mono_lgbm" and r["objective"] == "o1_bce":
                continue
            holder = r.get("vs_o1_canon")
            if not holder:
                continue
            n_tot += 1
            if holder.get("delta") is not None and holder["delta"] < 0:
                n_neg += 1
            if score_contrast_pass(r):
                n_sig += 1
        L.append("- Paired score contrasts vs canonical O1 BCE in " + fold + ": total=" +
                 str(n_tot) + ", delta<0=" + str(n_neg) +
                 ", both-cluster CI95>0 improvement & BH q<=0.05=" + str(n_sig))
    L.append("")

    L.append("## Objective Unit Assertions and Model/Fold Validity")
    ua = payload["unit_assertions"]
    L.append("- Objective gradient probes (numpy): all finite=" + str(ua["all_finite"]) +
             ", all pairwise non-identical=" + str(ua["all_non_identical"]) +
             ", min/max pairwise max|g_a-g_b|=" +
             _fmt_num(ua["numpy_pairwise_max_abs_grad_diff_min"], 6) + "/" +
             _fmt_num(ua["numpy_pairwise_max_abs_grad_diff_max"], 6))
    L.append("- Objective gradient probes (torch autograd): min/max pairwise max|grad_a-grad_b|=" +
             _fmt_num(ua["torch_pairwise_max_abs_grad_diff_min"], 6) + "/" +
             _fmt_num(ua["torch_pairwise_max_abs_grad_diff_max"], 6) +
             "; max analytic-vs-autograd abs diff=" +
             _fmt_num(ua["analytic_vs_autograd_max_abs_diff_max"], 6))
    val = payload["validation"]
    L.append("- Prediction divergence on raw OOS test (max pairwise |p_a-p_b| across objectives per model/fold): min=" +
             _fmt_num(val["prediction_divergence"]["min"], 6) + ", max=" +
             _fmt_num(val["prediction_divergence"]["max"], 6) +
             ", all >1e-3=" + str(val["prediction_divergence"]["all_gt_1e-3"]))
    L.append("- Validation losses: n=" + str(val["val_loss"]["n"]) +
             ", all finite=" + str(val["val_loss"]["all_finite"]) +
             ", min/max=" + _fmt_num(val["val_loss"]["min"], 6) + "/" +
             _fmt_num(val["val_loss"]["max"], 6))
    L.append("")
    L.append("| group | fold | n_train | n_fit/val/cal | n_test | train_max_date | test_min_date | gid_overlap | date_overlap |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---:|")
    for key, fm in payload["folds"].items():
        L.append("| " + fm["group"] + " | " + fm["fold"] + " | " + str(fm["n_train"]) +
                 " | " + str(fm["n_fit"]) + "/" + str(fm["n_val"]) + "/" + str(fm["n_cal"]) +
                 " | " + str(fm["n_test"]) + " | " + str(fm["train_max_date"]) + " | " +
                 str(fm["test_min_date"]) + " | " + str(fm["gid_overlap"]) + " | " +
                 str(fm["date_overlap"]) + " |")
    L.append("")

    L.append("## Data and Design")
    d = payload["data"]
    L.append("- Historical extracted rows=" + str(d["historical_rows_used"]) +
             " (full features=" + str(d["full_features"]) + ", common/base=" +
             str(d["common_features"]) + ", valid f_ features=" + str(d["valid_f_features"]) + ")")
    L.append("- Historical date range=" + str(d["historical_date_min"]) + ".." +
             str(d["historical_date_max"]) + "; sports=" + str(d["historical_sports"]))
    L.append("- Forward F3 filtered rows=" + str(d["forward_f3_rows"]) +
             ", sports=" + str(d["forward_f3_sports"]) +
             ", dates=" + str(d["forward_f3_dates"]["min"]) + ".." +
             str(d["forward_f3_dates"]["max"]) + " (" +
             str(d["forward_f3_dates"]["n_unique"]) + " unique), gids=" +
             str(d["forward_f3_gids"]) +
             ", mean|ask-fair|=" + _fmt_num(d["forward_ask_fair_mean_abs_diff"], 8))
    L.append("- Training caps fit/val/cal=" + str(d["training_caps"]) +
             "; strictly chronological 70/15/15 date split inside each train fold; calibration fit only on calibration split.")
    L.append("- Objectives: O1 standard BCE on market-logit residual; O2 focal gamma=2.0; O3 asymmetric tail-miss with FP weight 1x at p<=0.55 rising linearly to 2.5x at p>=0.65; O4 differentiable half-Kelly log-wealth at ask_stress=clip(fair+0.034,0.01,0.99) with smooth fee 0.07*ask*(1-ask) plus 0.1 BCE anchor.")
    L.append("- Families: monotonic LightGBM residual (init_score=logit(fair), L2 in {10,100}, early stopping); monotonic CatBoost regressor with target-encoded (y*10+fair) custom loss and baseline=logit(fair), fixed 180 iters depth 4; stabilized residual-over-market-logit ResNet/MLP (LayerNorm, SiLU, dropout, median-impute/standardize/clip +/-8, AdamW cosine, grad clip 1.0, early stopping).")
    L.append("- Calibrators: Temperature (single slope on logit p), Beta (a*log p + b*log(1-p)+c), Venn-Abers (inductive PAVA blocks, rounded 3dp), fit strictly on OOF calibration split.")
    L.append("- ROI rule: select if calibrated p > cost where cost=ask_eval+fee(ask_eval); ROI=sum(y-cost)/sum(cost); Sharpe=mean((y-cost)/cost)/std((y-cost)/cost) unannualized; exact taker ceil(0.07*p*(1-p)*100)/100 and maker-stress ceil(0.0175*p*(1-p)*100)/100.")
    L.append("- Bootstrap: B=1000 multinomial cluster bootstrap by date and gid separately; paired candidate/reference differences use the same replicate weights; 95% percentile CI and one-sided bootstrap p-values; full-family BH and Holm correction.")
    L.append("")

    L.append("## Multiplicity")
    m = payload["multiplicity"]
    L.append("- Full-family tests (date+gid clusters separately, all ROI absolute/delta and score delta cells across F1/F2/F3): " +
             str(m["n_tests"]) + " (valid p=" + str(m["n_valid_p"]) + ")")
    L.append("- BH q<=0.05 count=" + str(m["n_bh_q_le_0_05"]) +
             ", min BH q=" + _fmt_q(m["min_bh_q"]) +
             "; Holm p<=0.05 count=" + str(m["n_holm_le_0_05"]) +
             ", min Holm p=" + _fmt_q(m["min_holm_p"]) +
             ", min raw p=" + _fmt_q(m["min_raw_p"]))
    L.append("")

    L.append("## F3 Dec-2026 Real-Ask Caveats and Interpretation")
    L.append("- F3 uses only the " + str(payload["data"]["common_features"]) +
             " common/base features because `fs_parlay_forward_legs.parquet` lacks the historical `f_*` feature columns; models and calibrators are fit on historical 2023-24..2025-26 and applied zero-refit to forward Dec-2026.")
    L.append("- In the filtered forward rows ask equals fair (mean |ask-fair|=" +
             _fmt_num(d["forward_ask_fair_mean_abs_diff"], 8) +
             "); thus F3 stress=0c uses the provided real ask and stress=real_gap_3.4c is an additional stress.")
    L.append("- Historical asks are sportsbook-proxy implied prices rather than executable Kalshi combo asks; historical results are proxy OOS evidence only.")
    L.append("- CatBoost custom loss uses the target as a carrier (y*10+fair) because `calc_ders_range` chunks are not guaranteed row-aligned to an external fair array; CatBoost baseline warning is benign and predictions restore baseline manually.")
    L.append("- CatBoost custom-loss Newton fits showed model-objective numerical instability on some historical folds (worst validation loss 6.6275 for o2_focal on NBA/F1, finite but extreme raw margins); all predictions remain finite and calibrated, and this instability is treated as part of the comparison rather than hidden.")
    L.append("- O4 smooths the fee surface (no ceiling) inside the differentiable objective; evaluation uses exact ceil fees. No bets, trading APIs, secrets, live processes, or DB writes were used; no temporary raw prediction dumps were written.")
    L.append("")

    L.append("## Artifacts")
    L.append("- `research/freebuff_runs/fbq372_cleanroom_custom_objectives_stabilized_resnet_gbdt_real_ask.py`")
    L.append("- `research/freebuff_runs/fbq372_cleanroom_custom_objectives_stabilized_resnet_gbdt_real_ask.json`")
    L.append("- `research/freebuff_runs/fbq372_cleanroom_custom_objectives_stabilized_resnet_gbdt_real_ask.md`")
    L.append("- `research/freebuff_runs/MASTER_FINDINGS.md` (5-line verified summary appended)")
    L.append("")
    return "\n".join(L)


def build_master_summary_lines(payload):
    roi_idx = index_roi_rows(payload["results"]["roi_all_band"] + payload["results"]["roi_tail_band"])
    gates = payload["gates"]
    hyp = payload["hypothesis_tests"]
    ua = payload["unit_assertions"]
    val = payload["validation"]
    mult = payload["multiplicity"]
    d = payload["data"]
    c1_f1 = roi_idx.get(("POOLED", "F1", "mono_lgbm", "o1_bce", "temperature", "0c", "taker", "all"))
    c2_f1 = roi_idx.get(("POOLED", "F1", "mono_lgbm", "o1_bce", "temperature", "real_gap_3.4c", "taker", "all"))
    c1_f2 = roi_idx.get(("POOLED", "F2", "mono_lgbm", "o1_bce", "temperature", "0c", "taker", "all"))
    c2_f2 = roi_idx.get(("POOLED", "F2", "mono_lgbm", "o1_bce", "temperature", "real_gap_3.4c", "taker", "all"))
    c1_f3 = roi_idx.get(("POOLED", "F3", "mono_lgbm", "o1_bce", "temperature", "0c", "taker", "all"))
    c1_f3_beta = roi_idx.get(("POOLED", "F3", "mono_lgbm", "o1_bce", "beta", "0c", "taker", "all"))
    f3c = hyp["f3_score_contrasts_vs_o1_canon"]
    f3top = hyp["f3_real_ask_roi_top_n_ge_50"][:3]
    top_txt = "; ".join(
        r["group"] + "/" + r["model"] + "/" + r["objective"] + "/" + r["calibration"] +
        " ROI=" + _fmt_pct(r["roi"]) + " n=" + str(r["selected_n"]) for r in f3top
    ) if f3top else "none with n>=50"
    hist_cells = gates.get("edge_f1f2_both_stress_cells", [])
    hist_groups = sorted(set(c["group"] for c in hist_cells))
    hist_txt = (str(len(hist_cells)) + " historical-only cells, groups=" +
                ",".join(hist_groups) if hist_cells else "0 historical-only cells")
    def rowtxt(r):
        if r is None:
            return "n/a"
        return "ROI=" + _fmt_pct(r["roi"]) + " n=" + str(r["selected_n"]) + " CI(date)=" + _fmt_ci(r["abs_roi"]["ci"].get("date"))
    lines = [
        "1. **Verdict:** **" + str(payload["verdict"]) + "** (EDGE=" + str(gates["edge_gate"]) +
        ", DEPLOYABLE_FIX=" + str(gates["deployable_fix_gate"]) +
        "); clean-room 4-objective (O1 BCE, O2 focal gamma=2.0, O3 asymmetric 2.5x tail-miss, O4 differentiable fee-adjusted half-Kelly log-wealth) x 3-family (monotonic LightGBM, monotonic CatBoost, stabilized residual-over-market-logit ResNet/MLP) x 3 OOF calibrators (temperature, beta, Venn-Abers), F1/F2 strict walk-forward, F3 Dec-2026 zero-refit real-ask, Nov 28-29 excluded, B=1000 date+gid clustered bootstrap, exact Kalshi taker/maker fees, full-family BH+Holm; read-only parquets only, no DB/API/secrets/live processes.",
        "2. **Unit/fold assertions:** all 4 objectives finite and pairwise non-identical on numpy and torch probes (max pairwise |grad diff| range numpy " +
        _fmt_num(ua["numpy_pairwise_max_abs_grad_diff_min"], 4) + "-" + _fmt_num(ua["numpy_pairwise_max_abs_grad_diff_max"], 4) +
        ", torch " + _fmt_num(ua["torch_pairwise_max_abs_grad_diff_min"], 4) + "-" + _fmt_num(ua["torch_pairwise_max_abs_grad_diff_max"], 4) +
        "; max analytic-vs-autograd diff " + _fmt_num(ua["analytic_vs_autograd_max_abs_diff_max"], 6) +
        "); OOS raw prediction divergence min/max " + _fmt_num(val["prediction_divergence"]["min"], 5) + "/" + _fmt_num(val["prediction_divergence"]["max"], 5) +
        " (all >1e-3=" + str(val["prediction_divergence"]["all_gt_1e-3"]) + "); all " + str(val["val_loss"]["n"]) +
        " validation losses finite (min/max " + _fmt_num(val["val_loss"]["min"], 4) + "/" + _fmt_num(val["val_loss"]["max"], 4) +
        "; max is CatBoost O2 focal NBA/F1, extreme but finite, noted as model-objective instability); folds " +
        str(len(payload["folds"])) + " with zero gid/date overlap and strict date order; historical rows=" + str(d["historical_rows_used"]) +
        ", F3 rows=" + str(d["forward_f3_rows"]) + " (NBA/NHL, 2026-12-01..16, ask==fair mean|diff|=" + _fmt_num(d["forward_ask_fair_mean_abs_diff"], 6) + ").",
        "3. **Historical F1/F2 OOS (POOLED canonical mono_lgbm/o1_bce/temperature, taker, band=all):** F1 0c " + rowtxt(c1_f1) +
        ", F1 real-gap(+3.4c) " + rowtxt(c2_f1) + "; F2 0c " + rowtxt(c1_f2) + ", F2 real-gap(+3.4c) " + rowtxt(c2_f2) + "; " +
        "O3/O4/ResNet paired ROI/Sharpe/score contrasts vs O1 and full fold/band tables in JSON/MD; EDGE cells passing historical F1+F2 both stresses=" +
        str(gates["edge_f1f2_both_stress_cells_count"]) + " (" + hist_txt +
        "; groups without F3 data, e.g. NFL, cannot qualify for full EDGE gate).",
        "4. **F3 Dec-2026 real-ask hypothesis (O3/O4/ResNet vs O1 BCE):** canonical O1 POOLED temp " + rowtxt(c1_f3) +
        ", beta " + rowtxt(c1_f3_beta) + "; F3 paired score contrasts vs canonical O1 (same calibrator) total=" +
        str(f3c["n_metric_contrasts"]) + ", delta<0=" + str(f3c["n_delta_negative"]) + ", CI95 both<0=" + str(f3c["n_ci_both_clusters_upper_below_0"]) +
        ", BH q<=0.05 both=" + str(f3c["n_bh_q_sig_both_clusters"]) + "; top F3 taker all-band 0c ROI cells n>=50: " + top_txt +
        "; full EDGE cells=" + str(gates["edge_cells_count"]) + ", DEPLOYABLE_FIX cells=" + str(gates["deployable_fix_cells_count"]) +
        " (score-only=" + str(gates["deployable_score_only_cells_count"]) + ", F3 ROI-positive=" + str(gates["deployable_f3_roi_positive_cells_count"]) + ").",
        "5. **Multiplicity/artifacts/compliance:** full family tests=" + str(mult["n_tests"]) + " (BH q<=0.05=" + str(mult["n_bh_q_le_0_05"]) +
        ", min BH q=" + _fmt_q(mult["min_bh_q"]) + "; Holm p<=0.05=" + str(mult["n_holm_le_0_05"]) + ", min Holm p=" + _fmt_q(mult["min_holm_p"]) +
        "); artifacts `fbq372_cleanroom_custom_objectives_stabilized_resnet_gbdt_real_ask.py/.json/.md` + this summary; read-only parquet inputs only, SQLite not opened, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.",
    ]
    return lines


def update_master_findings(lines):
    marker = "## FBQ-372 verified summary"
    block = marker + " (2026-12-23)\n" + "\n".join(lines) + "\n"
    text = MASTER.read_text() if MASTER.exists() else ""
    if marker in text:
        start = text.index(marker)
        nxt = text.find("\n## ", start + len(marker))
        if nxt == -1:
            new_text = text[:start].rstrip() + "\n\n" + block
        else:
            new_text = text[:start].rstrip() + "\n\n" + block + "\n" + text[nxt + 1:]
    else:
        new_text = text.rstrip() + "\n\n" + block
    MASTER.write_text(new_text)


def main():
    log("starting FBQ-372 clean-room custom objective shootout")
    unit_assertions = objective_unit_assertions()
    log("objective unit assertions passed")
    X_full, X_common, meta, fcols, sport_map, market_map = load_historical()
    X_fwd, meta_fwd = load_forward(sport_map, market_map)

    full_names = BASE_NAMES + fcols
    common_names = list(BASE_NAMES)
    all_results = []
    for fold in FOLDS:
        for group, sport_list in GROUPS:
            res = run_group_fold(X_full, meta, group, sport_list, fold, full_names)
            if res is not None:
                all_results.append(res)
                log("completed " + group + "/" + fold["name"])
    f3_results = []
    for group, sport_list in F3_GROUPS:
        f3_fold = dict(name="F3", train=SEASONS, test="2026-27-Dec")
        res = run_group_fold(X_common, meta, group, sport_list, f3_fold, common_names,
                             forward_test=meta_fwd, Xte_fwd=X_fwd)
        if res is not None:
            f3_results.append(res)
            log("completed " + group + "/F3")
    all_results.extend(f3_results)

    roi_rows, tail_rows, score_rows, tests = build_rows_and_tests(all_results)
    bh_holm_tests(tests)
    mult = multiplicity_stats(tests)
    log("multiplicity tests=" + str(len(tests)))
    gates = evaluate_gates(roi_rows, tail_rows, score_rows)
    hyp = build_hypothesis_summary(roi_rows, score_rows)

    edge_gate = bool(gates["edge_gate"])
    deploy_gate = bool(gates["deployable_fix_gate"])
    if edge_gate and deploy_gate:
        verdict = "EDGE + DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    elif deploy_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    folds_meta = {}
    for res in all_results:
        key = res["group"] + "|" + res["fold"]
        folds_meta[key] = {
            "group": res["group"], "fold": res["fold"],
            "n_train": res["n_train"], "n_fit": res["n_fit"],
            "n_val": res["n_val"], "n_cal": res["n_cal"], "n_test": res["n_test"],
            "gid_overlap": res["gid_overlap"], "date_overlap": res["date_overlap"],
            "date_order_ok": res["date_order_ok"],
            "train_max_date": res["train_max_date"], "test_min_date": res["test_min_date"],
            "pred_divergence": res["pred_divergence"],
            "val_losses": res["val_losses"],
            "model_infos": res["model_infos"],
            "calibrator_params": res["calibrator_params"],
        }

    pred_vals = []
    for res in all_results:
        for m in res["pred_divergence"].values():
            pred_vals.append(float(m["max_pairwise_abs_diff_raw_test"]))
    val_vals = []
    for res in all_results:
        val_vals.extend(float(v) for v in res["val_losses"].values())

    np_diffs = []
    for v in unit_assertions["numpy_probe"].values():
        np_diffs.append(float(v["max_abs_grad_diff"]))
    torch_diffs = []
    for v in unit_assertions["torch_probe"].values():
        torch_diffs.append(float(v["max_abs_grad_diff"]))
    analytic_vs = [float(v) for v in unit_assertions["analytic_vs_torch_autograd_max_abs_diff"].values()]
    unit_summary = {
        "probe": unit_assertions,
        "all_finite": bool(unit_assertions["all_finite"]),
        "all_non_identical": bool(unit_assertions["all_non_identical"]),
        "pass": bool(unit_assertions["pass"]),
        "numpy_pairwise_max_abs_grad_diff_min": float(min(np_diffs)),
        "numpy_pairwise_max_abs_grad_diff_max": float(max(np_diffs)),
        "torch_pairwise_max_abs_grad_diff_min": float(min(torch_diffs)),
        "torch_pairwise_max_abs_grad_diff_max": float(max(torch_diffs)),
        "analytic_vs_autograd_max_abs_diff_max": float(max(analytic_vs)),
    }

    hist_dates = meta["date"]
    fwd_dates = meta_fwd["date"]
    fwd_sports = pd.Series(meta_fwd["sport"]).value_counts().to_dict()
    hist_sports = pd.Series(meta["sport"]).value_counts().to_dict()
    hist_seasons = pd.Series(meta["season"]).value_counts().to_dict()
    data_stats = {
        "historical_rows_used": int(len(meta["y"])),
        "full_features": int(X_full.shape[1]),
        "common_features": int(X_common.shape[1]),
        "valid_f_features": int(len(fcols)),
        "historical_date_min": str(hist_dates.min()),
        "historical_date_max": str(hist_dates.max()),
        "historical_sports": {str(k): int(v) for k, v in hist_sports.items()},
        "historical_seasons": {str(k): int(v) for k, v in hist_seasons.items()},
        "forward_f3_rows": int(len(meta_fwd["y"])),
        "forward_f3_sports": {str(k): int(v) for k, v in fwd_sports.items()},
        "forward_f3_dates": {"min": str(fwd_dates.min()), "max": str(fwd_dates.max()),
                             "n_unique": int(len(np.unique(fwd_dates)))},
        "forward_f3_gids": int(len(np.unique(meta_fwd["gid_s"]))),
        "forward_ask_fair_mean_abs_diff": float(np.mean(np.abs(meta_fwd["ask"] - meta_fwd["fair"]))),
        "forward_ask_fair_max_abs_diff": float(np.max(np.abs(meta_fwd["ask"] - meta_fwd["fair"]))),
        "forward_ask_range": [float(meta_fwd["ask"].min()), float(meta_fwd["ask"].max())],
        "forward_fair_range": [float(meta_fwd["fair"].min()), float(meta_fwd["fair"].max())],
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "sqlite_opened": False,
        "prediction_dumps_written": False,
        "training_caps": {"fit": CAP_FIT, "val": CAP_VAL, "cal": CAP_CAL},
    }

    model_design = {
        "families": {
            "mono_lgbm": "Monotonic LightGBM residual anchored on logit(market fair) via init_score; monotone +1 on logit_fair, f_z, alt_dist; L2 tuned {10,100}; early stopping on chronological val custom loss.",
            "mono_catboost": "Monotonic CatBoostRegressor custom loss with target carrying (y*10+fair) so fair stays row-aligned in calc_ders_range; baseline=logit(fair); 180 iters depth 4 lr .04; fixed iterations, MAE logging metric only.",
            "resnet_mlp": "Stabilized residual-over-market-logit Tabular ResNet/MLP: 64 width, 2 residual blocks, LayerNorm, SiLU, dropout .10, median impute, standardize, clip +/-8, AdamW cosine, grad clip 1.0, early stopping on chronological val.",
        },
        "objectives": {
            "o1_bce": "Standard BCE on market-logit residual.",
            "o2_focal": "Focal loss gamma=2.0 (mean over rows; analytic grad/hess in boosted trees, autograd in ResNet).",
            "o3_asym_tail": "Asymmetric tail-miss: loss=-y*log(p)-(1-y)*w(p)*log(1-p), w=1 at p<=0.55 rising linearly to 2.5x at p>=0.65 (FP high-confidence errors weighted 2x-3x).",
            "o4_kelly_logwealth": "Differentiable half-Kelly log-wealth: ask_stress=clip(fair+0.034,0.01,0.99), smooth fee=0.07*ask_stress*(1-ask_stress), cost=ask_stress+fee, f=0.5*softplus(40*x)/40 with x=(p-cost)/(1-cost), log wealth multipliers 1+f*(1/cost-1) on win and 1-f on loss, plus 0.1 BCE anchor.",
        },
        "calibrators": {
            "temperature": "sigmoid(a*logit(p)), single slope a fit on OOF calibration split.",
            "beta": "sigmoid(a*log(p)+b*log(1-p)+c), L2-tiny, fit on OOF calibration split.",
            "venn_abers": "Inductive Venn-Abers via PAVA multiplicative blocks, inputs rounded 3dp; p=p1/(1-p0+p1).",
        },
        "bands": BANDS,
        "stresses": {"0c": "use provided ask", "real_gap_3.4c": "clip(fair+0.034,0.01,0.99)"},
        "fees": {
            "taker": "ceil(0.07*p*(1-p)*100)/100",
            "maker_stress": "ceil(0.0175*p*(1-p)*100)/100",
        },
        "roi_rule": "trade when calibrated p > ask_eval + fee(ask_eval); ROI=sum(y-cost)/sum(cost); Sharpe=mean(r)/std(r), r=(y-cost)/cost, unannualized.",
        "bootstrap": "B=1000 paired date-clustered and gid-clustered multinomial bootstrap, 95% percentile CIs, one-sided p-values, BH+Holm full family.",
        "folds": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 zero-refit Dec-2026 NBA/NHL common features.",
    }

    payload = {
        "study": STUDY,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "bootstrap_B": B,
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "libraries": {
            "numpy": np.__version__, "pandas": pd.__version__,
            "pyarrow": __import__("pyarrow").__version__,
            "lightgbm": lgb.__version__, "catboost": cb.__version__, "torch": torch.__version__,
            "scipy": __import__("scipy").__version__,
        },
        "data": data_stats,
        "unit_assertions": unit_summary,
        "validation": {
            "prediction_divergence": {
                "n_model_fold_fits": int(len(pred_vals)),
                "min": float(min(pred_vals)),
                "max": float(max(pred_vals)),
                "all_gt_1e-3": bool(all(v > 1e-3 for v in pred_vals)),
            },
            "val_loss": {
                "n": int(len(val_vals)),
                "min": float(min(val_vals)),
                "max": float(max(val_vals)),
                "all_finite": bool(all(np.isfinite(v) for v in val_vals)),
            },
        },
        "model_design": model_design,
        "folds": folds_meta,
        "multiplicity": {
            **mult,
            "b": B,
            "correction": "Benjamini-Hochberg (BH) and Holm",
            "family_scope": "All ROI absolute/delta tests (all-band abs ROI/Sharpe and vs-O1 contrasts, tail-band abs ROI) and score vs-market/vs-O1 contrasts, across F1/F2/F3, all groups/models/objectives/calibrators/stresses/fees/bands, with date and gid clusters as separate tests.",
        },
        "hypothesis_tests": hyp,
        "gates": gates,
        "verdict": verdict,
        "results": {
            "roi_all_band": roi_rows,
            "roi_tail_band": tail_rows,
            "scores": score_rows,
        },
    }

    payload = sanitize(payload)
    json_text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    if len(json_text.encode("utf-8")) >= 5 * 1024 * 1024:
        raise RuntimeError("JSON output exceeds 5MB limit: " + str(len(json_text)))
    OUT_JSON.write_text(json_text)
    log("wrote JSON bytes=" + str(len(json_text.encode("utf-8"))))

    md = build_markdown(payload)
    OUT_MD.write_text(md)
    log("wrote Markdown chars=" + str(len(md)))

    lines = build_master_summary_lines(payload)
    assert len(lines) == 5
    update_master_findings(lines)
    log("updated MASTER_FINDINGS.md with 5-line verified summary; verdict=" + verdict)


if __name__ == "__main__":
    main()
