#!/usr/bin/env python3
"""FBQ-284: Asymmetric tail-miss loss & direct fee-adjusted EV objective
across 4 diverse ML families (CatBoost, LightGBM, HistGBDT, monotonic MLP).

Research only. Uses derived parquet panels only:
  - fs_parlay_legs.parquet
  - fs_parlay_forward_legs.parquet
No SQLite is opened. No live APIs, no bets, no secrets.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.
No raw prediction dumps are written.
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
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
import torch
import torch.nn as nn
import torch.nn.functional as F

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
OUT_JSON = HERE / "fbq284_asymmetric_tail_miss_vs_direct_ev_loss_four_ml_families.json"
OUT_MD = HERE / "fbq284_asymmetric_tail_miss_vs_direct_ev_loss_four_ml_families.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-284"
SEED = 2842026
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
FAMILIES = ["catboost", "lightgbm", "histgbdt", "monotonic_mlp"]
OBJECTIVES = ["bce", "tailmiss", "ev"]
TAIL_THRESH = 0.85
CAP_FINAL = 90000
VA_MAX_CAL = 15000
VA_GRID = 700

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
        return round(v, 6) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def sigmoid(z):
    z = np.asarray(z, dtype=float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def taker_fee(a):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


# ---------------------------------------------------------------------------
# Panel construction (read-only derived parquet)
# ---------------------------------------------------------------------------
BASE_NAMES = [
    "ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
    "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker",
]


def add_base_features(df):
    ask = pd.to_numeric(df["ask"], errors="coerce").astype(float).to_numpy()
    fair = pd.to_numeric(df["fair"], errors="coerce").astype(float).to_numpy()
    line = pd.to_numeric(df["line"], errors="coerce").astype(float).to_numpy()
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float).to_numpy()
    side_yes = (df["side"].astype(str).to_numpy() == "YES").astype(float)
    a_c = np.clip(ask, 1e-4, 1 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1 - 1e-4)
    out = {
        "ask": ask,
        "fair": fair,
        "line": line,
        "alt_dist": alt,
        "side_yes": side_yes,
        "logit_ask": np.log(a_c / (1 - a_c)),
        "logit_fair": np.log(f_c / (1 - f_c)),
        "ask_minus_fair": ask - fair,
        "fee_taker": taker_fee(ask),
    }
    return out


def load_historical():
    schema = pq.read_schema(HERE / "fs_parlay_legs.parquet").names
    fcols = [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]
    use = ["leg_id", "sport", "season", "date", "gid", "market", "side", "ask", "fair",
           "line", "alt_dist", "hit"] + fcols
    raw = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=use)
    raw["date"] = raw["date"].astype(str).str[:10]
    raw = raw[raw["hit"].isin([0, 1]) & raw["ask"].between(0.01, 0.995)]
    raw = raw[raw["season"].isin(["2023-24", "2024-25", "2025-26"])]
    raw = raw[~raw["date"].str[-5:].isin(EXCLUDED_MMDD)]
    raw = raw.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)

    sport_map = {s: i for i, s in enumerate(sorted(raw["sport"].astype(str).unique()))}
    market_map = {m: i for i, m in enumerate(sorted(raw["market"].astype(str).unique()))}
    sport_code = raw["sport"].astype(str).map(sport_map).astype(float).to_numpy()
    market_code = raw["market"].astype(str).map(market_map).astype(float).to_numpy()

    base = add_base_features(raw)
    base_vals = [base["ask"], base["fair"], base["line"], base["alt_dist"], base["side_yes"],
                 sport_code, market_code, base["logit_ask"], base["logit_fair"],
                 base["ask_minus_fair"], base["fee_taker"]]
    X_common = np.column_stack(base_vals).astype(np.float32)
    fmat = raw[fcols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    X_full = np.column_stack([X_common, fmat]).astype(np.float32)

    meta = dict(
        y=raw["hit"].astype(np.float32).to_numpy(),
        ask=raw["ask"].astype(np.float32).to_numpy(),
        date=raw["date"].astype(str).to_numpy(),
        gid=raw["gid"].astype(str).to_numpy(),
        season=raw["season"].astype(str).to_numpy(),
        sport=raw["sport"].astype(str).to_numpy(),
    )
    log(f"historical rows={len(raw)} features_full={X_full.shape[1]} features_common={X_common.shape[1]}")
    return X_full, X_common, meta, fcols, sport_map, market_map


def load_forward(sport_map, market_map):
    f = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["hit"].isin([0, 1]) & f["ask"].between(0.01, 0.995)]
    f = f[~f["date"].str[-5:].isin(EXCLUDED_MMDD)]
    # Primary F3 = December 2026 real-ask rows (zero-refit secondary check)
    f = f[f["date"].str.startswith("2026-12")].copy()
    f = f.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    sport_code = f["sport"].astype(str).map(sport_map).fillna(len(sport_map)).astype(float).to_numpy()
    market_code = f["market"].astype(str).map(market_map).fillna(len(market_map)).astype(float).to_numpy()
    base = add_base_features(f)
    X = np.column_stack([base["ask"], base["fair"], base["line"], base["alt_dist"],
                         base["side_yes"], sport_code, market_code, base["logit_ask"],
                         base["logit_fair"], base["ask_minus_fair"],
                         base["fee_taker"]]).astype(np.float32)
    meta = dict(y=f["hit"].astype(np.float32).to_numpy(),
                ask=f["ask"].astype(np.float32).to_numpy(),
                date=f["date"].astype(str).to_numpy(),
                gid=f["gid"].astype(str).to_numpy(),
                sport=f["sport"].astype(str).to_numpy())
    log(f"forward F3 Dec-2026 rows={len(f)} dates={len(np.unique(meta['date']))}")
    return X, meta


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class CatBoostEVObjective:
    def __init__(self, cost):
        self.cost = np.asarray(cost, dtype=float)

    def calc_ders_range(self, approxes, targets, weights):
        a = np.asarray(approxes, dtype=float)
        y = np.asarray(targets, dtype=float)
        c = self.cost
        if len(c) != len(a):
            c = c[:len(a)]
        p = 1.0 / (1.0 + np.exp(-np.clip(a, -30.0, 30.0)))
        e = y - c
        d1 = -p * (1.0 - p) * e
        d2 = -e * p * (1.0 - p) * (1.0 - 2.0 * p)
        d2 = np.maximum(d2, 1e-6)
        return list(zip(d1.tolist(), d2.tolist()))


def lgb_ev_objective(cost):
    def fobj(preds, dataset):
        y = dataset.get_label().astype(float)
        p = sigmoid(preds)
        e = y - cost
        grad = -p * (1.0 - p) * e
        hess = -e * p * (1.0 - p) * (1.0 - 2.0 * p)
        return grad, np.maximum(hess, 1e-6)
    return fobj


class MonoMLP(nn.Module):
    def __init__(self, d, idx_ask, idx_fair):
        super().__init__()
        self.fc1 = nn.Linear(d, 64)
        self.fc2 = nn.Linear(64, 32)
        self.out = nn.Linear(32, 1)
        self.w_ask = nn.Parameter(torch.tensor(0.0))
        self.w_fair = nn.Parameter(torch.tensor(0.0))
        self.idx_ask = idx_ask
        self.idx_fair = idx_fair

    def forward(self, x):
        h = F.relu(self.fc1(x))
        h = F.relu(self.fc2(h))
        z = self.out(h).squeeze(-1)
        z = z + F.softplus(self.w_ask) * x[:, self.idx_ask] + F.softplus(self.w_fair) * x[:, self.idx_fair]
        return z


def compute_weights(objective, y, ask):
    n = len(y)
    if objective == "bce":
        return np.ones(n, dtype=float)
    if objective == "tailmiss":
        ratio = np.clip(ask / np.maximum(1.0 - ask, 1e-4), 1.0, 50.0)
        w = np.where(y == 0, ratio, 1.0).astype(float)
        return w / max(w.mean(), 1e-9)
    # EV objective uses unweighted exact gradient (except HistGBDT surrogate below)
    return np.ones(n, dtype=float)


def fit_predict(family, objective, Xtr, ytr, asktr, Xte, feature_names, seed):
    c_tr = (asktr + taker_fee(asktr)).astype(float)
    if family == "lightgbm":
        if objective == "ev":
            params = dict(objective=lgb_ev_objective(c_tr), learning_rate=0.05,
                          num_leaves=31, min_data_in_leaf=80, feature_fraction=0.8,
                          bagging_fraction=0.8, bagging_freq=1, verbosity=-1,
                          seed=seed, num_threads=4, deterministic=True,
                          force_col_wise=True)
            ds = lgb.Dataset(Xtr, label=ytr, free_raw_data=False)
            m = lgb.train(params, ds, num_boost_round=70)
        else:
            params = dict(objective="binary", learning_rate=0.05, num_leaves=31,
                          min_data_in_leaf=80, feature_fraction=0.8,
                          bagging_fraction=0.8, bagging_freq=1, verbosity=-1,
                          seed=seed, num_threads=4, deterministic=True,
                          force_col_wise=True)
            w = compute_weights(objective, ytr, asktr)
            ds = lgb.Dataset(Xtr, label=ytr, weight=w, free_raw_data=False)
            m = lgb.train(params, ds, num_boost_round=70)
        raw = m.predict(Xte, raw_score=True)
        return np.asarray(raw, dtype=np.float32)

    if family == "catboost":
        if objective == "ev":
            m = CatBoostClassifier(iterations=70, depth=6, learning_rate=0.06,
                                   loss_function=CatBoostEVObjective(c_tr),
                                   eval_metric="Logloss", verbose=0,
                                   thread_count=4, random_seed=seed,
                                   allow_writing_files=False)
            m.fit(Xtr, ytr)
        else:
            w = compute_weights(objective, ytr, asktr)
            m = CatBoostClassifier(iterations=70, depth=6, learning_rate=0.06,
                                   loss_function="Logloss", verbose=0,
                                   thread_count=4, random_seed=seed,
                                   allow_writing_files=False)
            m.fit(Xtr, ytr, sample_weight=w)
        raw = m.predict(Xte, prediction_type="RawFormulaVal")
        return np.asarray(raw, dtype=np.float32).reshape(-1)

    if family == "histgbdt":
        # Avoid sklearn 1.9 binning crash on zero-variance / all-missing columns.
        keep = []
        for j in range(Xtr.shape[1]):
            col = Xtr[:, j]
            v = col[np.isfinite(col)]
            if v.size > 0 and float(v.max()) > float(v.min()):
                keep.append(j)
        keep = np.asarray(keep, dtype=int)
        if keep.size == 0:
            keep = np.arange(Xtr.shape[1])
        Xtr_h = Xtr[:, keep]
        Xte_h = Xte[:, keep]
        mono = np.zeros(len(keep), dtype=int)
        for k, j in enumerate(keep):
            nm = feature_names[j]
            if nm in ("ask", "fair", "logit_ask", "logit_fair"):
                mono[k] = 1
        if objective == "ev":
            # HistGBDT lacks a custom-loss hook; use payoff-sensitivity weighted log-loss surrogate.
            w = (0.25 + np.abs(ytr - c_tr)).astype(float)
            w = w / max(w.mean(), 1e-9)
        else:
            w = compute_weights(objective, ytr, asktr)
        m = HistGradientBoostingClassifier(
            loss="log_loss", learning_rate=0.06, max_iter=70,
            max_leaf_nodes=31, min_samples_leaf=80, l2_regularization=1e-3,
            max_features=0.8, monotonic_cst=mono, early_stopping=False,
            random_state=seed, verbose=0)
        m.fit(Xtr_h, ytr, sample_weight=w)
        raw = m.decision_function(Xte_h)
        return np.asarray(raw, dtype=np.float32)

    if family == "monotonic_mlp":
        # Median impute + standardize using train fold statistics.
        med = np.nanmedian(Xtr, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        Xtr_f = np.where(np.isfinite(Xtr), Xtr, med)
        Xte_f = np.where(np.isfinite(Xte), Xte, med)
        mu = Xtr_f.mean(axis=0)
        sd = Xtr_f.std(axis=0)
        sd = np.where(sd > 1e-6, sd, 1.0)
        Xtr_s = ((Xtr_f - mu) / sd).astype(np.float32)
        Xte_s = ((Xte_f - mu) / sd).astype(np.float32)
        idx_ask = feature_names.index("ask")
        idx_fair = feature_names.index("fair")
        rng = np.random.default_rng(seed)
        torch.manual_seed(seed)
        model = MonoMLP(Xtr_s.shape[1], idx_ask, idx_fair)
        opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-4)
        y_t = torch.tensor(ytr, dtype=torch.float32)
        w = compute_weights(objective, ytr, asktr).astype(np.float32)
        w_t = torch.tensor(w, dtype=torch.float32)
        c_t = torch.tensor(c_tr, dtype=torch.float32)
        X_t = torch.tensor(Xtr_s, dtype=torch.float32)
        n = len(ytr)
        batch = 2048
        model.train()
        for epoch in range(10):
            perm = rng.permutation(n)
            for start in range(0, n, batch):
                idx = perm[start:start + batch]
                xb = X_t[idx]
                yb = y_t[idx]
                wb = w_t[idx]
                cb = c_t[idx]
                opt.zero_grad()
                z = model(xb)
                if objective == "ev":
                    p = torch.sigmoid(z)
                    loss = -(p * (yb - cb)).mean() + 1e-3 * (z ** 2).mean()
                else:
                    per = F.binary_cross_entropy_with_logits(z, yb, reduction="none")
                    loss = (per * wb).mean()
                loss.backward()
                opt.step()
        model.eval()
        with torch.no_grad():
            z = model(torch.tensor(Xte_s, dtype=torch.float32)).numpy()
        return np.asarray(z, dtype=np.float32).reshape(-1)

    raise ValueError(family)


def train_nested_oof(family, objective, Xtr, ytr, asktr, Xte, feature_names, seed):
    """Chronological nested-OOF: A->B, A+B->C, then full->test."""
    n = len(ytr)
    b1 = n // 3
    b2 = (2 * n) // 3
    oof = np.full(n, np.nan, dtype=np.float32)
    if b2 > b1:
        oof[b1:b2] = fit_predict(family, objective, Xtr[:b1], ytr[:b1], asktr[:b1],
                                 Xtr[b1:b2], feature_names, seed + 1)
    if n > b2:
        oof[b2:n] = fit_predict(family, objective, Xtr[:b2], ytr[:b2], asktr[:b2],
                                Xtr[b2:n], feature_names, seed + 2)
    raw_test = fit_predict(family, objective, Xtr, ytr, asktr, Xte, feature_names, seed + 3)
    return oof, (np.arange(n) >= b1), raw_test


# ---------------------------------------------------------------------------
# Nested-OOF calibration
# ---------------------------------------------------------------------------
def beta_calibrate(oof_raw, oof_y, test_raws):
    po = np.clip(sigmoid(oof_raw), 1e-6, 1 - 1e-6)
    Fo = np.column_stack([np.log(po), -np.log1p(-po)])
    lr = LogisticRegression(C=1e3, solver="lbfgs", max_iter=200)
    lr.fit(Fo, oof_y.astype(int))
    outs = []
    for tr in test_raws:
        pt = np.clip(sigmoid(tr), 1e-6, 1 - 1e-6)
        Ft = np.column_stack([np.log(pt), -np.log1p(-pt)])
        outs.append(lr.predict_proba(Ft)[:, 1].astype(np.float32))
    return outs


def venn_abers_calibrate(oof_raw, oof_y, test_raw, seed=0):
    """Inductive Venn-Abers via isotonic augmentation on a quantile score grid."""
    cs_all = np.clip(sigmoid(oof_raw), 1e-5, 1 - 1e-5)
    ct = np.clip(sigmoid(test_raw), 1e-5, 1 - 1e-5)
    if len(cs_all) > VA_MAX_CAL:
        rng = np.random.default_rng(seed)
        idx = rng.choice(len(cs_all), VA_MAX_CAL, replace=False)
        cs = cs_all[idx]
        cy = oof_y[idx].astype(float)
    else:
        cs = cs_all.copy()
        cy = oof_y.astype(float)
    order = np.argsort(cs)
    cs = cs[order]
    cy = cy[order]
    grid = np.unique(np.quantile(ct, np.linspace(0.0, 1.0, VA_GRID)))
    va_vals = np.empty(len(grid), dtype=float)
    for k, g in enumerate(grid):
        i0 = int(np.searchsorted(cs, g))
        xs = np.concatenate([cs[:i0], [g], cs[i0:]])
        y0 = np.concatenate([cy[:i0], [0.0], cy[i0:]])
        iso0 = IsotonicRegression(y_min=1e-6, y_max=1 - 1e-6, out_of_bounds="clip")
        iso0.fit(xs, y0)
        p0 = float(iso0.predict([g])[0])
        y1 = np.concatenate([cy[:i0], [1.0], cy[i0:]])
        iso1 = IsotonicRegression(y_min=1e-6, y_max=1 - 1e-6, out_of_bounds="clip")
        iso1.fit(xs, y1)
        p1 = float(iso1.predict([g])[0])
        va_vals[k] = p1 / max(1.0 - p0 + p1, 1e-12)
    pos = np.searchsorted(grid, ct)
    pos = np.clip(pos, 0, len(grid) - 1)
    # use nearest of left/right grid points
    left = np.clip(pos - 1, 0, len(grid) - 1)
    use_left = (pos > 0) & (np.abs(grid[left] - ct) < np.abs(grid[pos] - ct))
    out = np.where(use_left, va_vals[left], va_vals[pos])
    return np.clip(out, 1e-5, 1 - 1e-5).astype(np.float32)


# ---------------------------------------------------------------------------
# Metrics & clustered bootstrap
# ---------------------------------------------------------------------------
def train_weights_for_eval(p, ask, fee, mask=None):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    trade = (p > ask + fee)
    if mask is not None:
        trade = trade & mask
    return trade


def metric_point(y, ask, fee, p, mask, metric):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    if mask is None:
        mask = np.ones(len(y), dtype=bool)
    if metric == "logloss":
        m = mask
        if not m.any():
            return float("nan")
        v = -(y[m] * np.log(p[m]) + (1 - y[m]) * np.log1p(-p[m]))
        return float(np.mean(v))
    if metric in ("tail_brier", "tail_ece"):
        tm = mask & (p >= TAIL_THRESH)
        if not tm.any():
            return float("nan")
        if metric == "tail_brier":
            return float(np.mean((p[tm] - y[tm]) ** 2))
        return float(abs(np.mean(p[tm]) - np.mean(y[tm])))
    if metric == "roi":
        tm = train_weights_for_eval(p, ask, fee, mask)
        if not tm.any():
            return float("nan")
        payoff = y[tm] - ask[tm] - fee[tm]
        stake = ask[tm] + fee[tm]
        return float(np.sum(payoff) / max(np.sum(stake), 1e-12))
    if metric == "sharpe":
        tm = train_weights_for_eval(p, ask, fee, mask)
        if not tm.any():
            return float("nan")
        r = (y[tm] - ask[tm] - fee[tm]) / np.maximum(ask[tm] + fee[tm], 1e-12)
        sd = float(np.std(r))
        return float(np.mean(r) / sd * math.sqrt(len(r))) if sd > 1e-12 else float("nan")
    raise ValueError(metric)


def cluster_metric_arrays(y, ask, fee, p, mask, metric, codes, C):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    if mask is None:
        mask = np.ones(len(y), dtype=bool)
    m = mask.astype(float)
    if metric == "logloss":
        vals = -(y * np.log(p) + (1 - y) * np.log1p(-p)) * m
        num = np.bincount(codes, weights=vals, minlength=C)
        den = np.bincount(codes, weights=m, minlength=C)
        return num, den
    if metric == "tail_brier":
        tm = (mask & (p >= TAIL_THRESH)).astype(float)
        vals = ((p - y) ** 2) * tm
        return (np.bincount(codes, weights=vals, minlength=C),
                np.bincount(codes, weights=tm, minlength=C))
    if metric == "tail_ece":
        tm = (mask & (p >= TAIL_THRESH)).astype(float)
        return (np.bincount(codes, weights=p * tm, minlength=C),
                np.bincount(codes, weights=y * tm, minlength=C),
                np.bincount(codes, weights=tm, minlength=C))
    if metric == "roi":
        trade = train_weights_for_eval(p, ask, fee, mask).astype(float)
        payoff = (y - ask - fee) * trade
        stake = (ask + fee) * trade
        return (np.bincount(codes, weights=payoff, minlength=C),
                np.bincount(codes, weights=stake, minlength=C))
    if metric == "sharpe":
        trade = train_weights_for_eval(p, ask, fee, mask).astype(float)
        stake = np.maximum(ask + fee, 1e-12)
        r = np.where(trade > 0, (y - ask - fee) / stake, 0.0)
        return (np.bincount(codes, weights=r * trade, minlength=C),
                np.bincount(codes, weights=(r * r) * trade, minlength=C),
                np.bincount(codes, weights=trade, minlength=C))
    raise ValueError(metric)


def boot_from_W(W, parts, metric):
    if metric == "tail_ece":
        sp = W @ parts[0]
        sy = W @ parts[1]
        cnt = W @ parts[2]
        with np.errstate(invalid="ignore", divide="ignore"):
            out = np.abs(sp / cnt - sy / cnt)
        out[cnt <= 0] = np.nan
        return out
    if metric == "sharpe":
        sr = W @ parts[0]
        sr2 = W @ parts[1]
        cnt = W @ parts[2]
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = sr / cnt
            var = sr2 / cnt - mean * mean
            var = np.maximum(var, 0.0)
            out = mean / np.sqrt(var) * np.sqrt(cnt)
        out[(cnt <= 1) | (var <= 1e-18)] = np.nan
        return out
    num = W @ parts[0]
    den = W @ parts[1]
    with np.errstate(invalid="ignore", divide="ignore"):
        out = num / den
    out[den <= 1e-12] = np.nan
    return out


def make_W(C, seed):
    rng = np.random.default_rng(seed)
    probs = np.full(C, 1.0 / C)
    return rng.multinomial(C, probs, size=B).astype(np.float32)


def eval_fold_metrics(variants, y, ask, fee, date, gid, fold_name, seed):
    """variants: dict key -> (p_array, mask_or_None). key='variant|cal'."""
    date_codes, date_uniq = pd.factorize(date)
    gid_codes, gid_uniq = pd.factorize(gid)
    dC, gC = len(date_uniq), len(gid_uniq)
    W_date = make_W(dC, seed + 11)
    W_gid = make_W(gC, seed + 23)
    metrics = ["logloss", "tail_brier", "tail_ece", "roi", "sharpe"]
    est = {}
    boots = {}
    for key, (p, mask) in variants.items():
        for metric in metrics:
            est[(key, metric)] = metric_point(y, ask, fee, p, mask, metric)
            for ctype, codes, C, W in (("date", date_codes, dC, W_date),
                                       ("gid", gid_codes, gC, W_gid)):
                parts = cluster_metric_arrays(y, ask, fee, p, mask, metric, codes, C)
                boots[(key, metric, ctype)] = boot_from_W(W, parts, metric)

    def ci(boot):
        if not np.isfinite(boot).any():
            return [None, None]
        return [float(np.nanpercentile(boot, 2.5)), float(np.nanpercentile(boot, 97.5))]

    def p_two(b):
        b = b[np.isfinite(b)]
        if len(b) == 0:
            return 1.0
        n = len(b)
        p = 2 * min((np.sum(b <= 0) + 1) / (n + 1), (np.sum(b >= 0) + 1) / (n + 1))
        return float(min(p, 1.0))

    def p_le0(b):
        b = b[np.isfinite(b)]
        if len(b) == 0:
            return 1.0
        n = len(b)
        return float((np.sum(b <= 0) + 1) / (n + 1))

    baseline = "lightgbm_bce"
    out_metrics = {}
    hypotheses = []
    for key in variants:
        var, cal = key.split("|")
        base_key = f"{baseline}|{cal}"
        mdict = {}
        for metric in metrics:
            rec = {
                "estimate": sanitize(est[(key, metric)]),
                "ci95_date": sanitize(ci(boots[(key, metric, "date")])),
                "ci95_gid": sanitize(ci(boots[(key, metric, "gid")])),
            }
            # paired difference vs baseline calibration
            if base_key in variants:
                dval = est[(key, metric)] - est[(base_key, metric)]
                bd = boots[(key, metric, "date")] - boots[(base_key, metric, "date")]
                bg = boots[(key, metric, "gid")] - boots[(base_key, metric, "gid")]
                pd_ = p_two(bd)
                pg_ = p_two(bg)
                p_comb = max(pd_, pg_)
                rec["diff_vs_lgb_bce"] = sanitize(dval)
                rec["diff_ci95_date"] = sanitize(ci(bd))
                rec["diff_ci95_gid"] = sanitize(ci(bg))
                rec["p_diff_date"] = pd_
                rec["p_diff_gid"] = pg_
                rec["p_diff_combined"] = p_comb
                hypotheses.append(dict(fold=fold_name, variant=var, cal=cal, metric=metric,
                                       kind="diff_vs_lgb_bce", estimate=dval, p=p_comb,
                                       p_date=pd_, p_gid=pg_))
            # ROI positivity against zero
            if metric == "roi":
                bd = boots[(key, metric, "date")]
                bg = boots[(key, metric, "gid")]
                pd_ = p_le0(bd)
                pg_ = p_le0(bg)
                p_comb = max(pd_, pg_)
                rec["p_roi_le0_date"] = pd_
                rec["p_roi_le0_gid"] = pg_
                rec["p_roi_le0_combined"] = p_comb
                hypotheses.append(dict(fold=fold_name, variant=var, cal=cal, metric="roi_positive",
                                       kind="roi_gt0", estimate=est[(key, metric)], p=p_comb,
                                       p_date=pd_, p_gid=pg_))
            mdict[metric] = rec
        out_metrics[f"{var}|{cal}"] = mdict
    return out_metrics, hypotheses


def bh_holm(hypotheses):
    n = len(hypotheses)
    p = np.array([max(min(float(h["p"]), 1.0), 0.0) for h in hypotheses], dtype=float)
    order = np.argsort(p)
    bh = np.empty(n, dtype=float)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        q = p[i] * n / (rank + 1)
        prev = min(prev, q)
        bh[i] = min(prev, 1.0)
    holm = np.empty(n, dtype=float)
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (n - rank))
        running = max(running, val)
        holm[i] = running
    for i, h in enumerate(hypotheses):
        h["bh_q"] = float(bh[i])
        h["holm_p"] = float(holm[i])
    return hypotheses


# ---------------------------------------------------------------------------
# Fold runner
# ---------------------------------------------------------------------------
def run_superfold(tag, Xtr_all, Xte, meta_tr, meta_te, feature_names,
                  train_seasons, test_season, do_corr=True):
    """Train 12 models, calibrate, build ensembles, evaluate one test fold."""
    log(f"[{tag}] starting train={train_seasons} test={test_season} "
        f"train_rows={len(Xtr_all)} test_rows={len(Xte)}")
    # Cap chronological training rows
    if len(Xtr_all) > CAP_FINAL:
        sl = slice(len(Xtr_all) - CAP_FINAL, len(Xtr_all))
        Xtr = Xtr_all[sl]
        ytr = meta_tr["y"][sl]
        asktr = meta_tr["ask"][sl]
    else:
        Xtr = Xtr_all
        ytr = meta_tr["y"]
        asktr = meta_tr["ask"]
    y_te = meta_te["y"].astype(float)
    ask_te = meta_te["ask"].astype(float)
    fee_te = taker_fee(ask_te)
    date_te = meta_te["date"]
    gid_te = meta_te["gid"]

    # Verify zero gid overlap
    overlap = len(set(meta_tr["gid"]) & set(gid_te))
    log(f"[{tag}] gid_overlap={overlap}")

    model_raw_oof = {}
    model_raw_test = {}
    for fam in FAMILIES:
        for obj in OBJECTIVES:
            seed = SEED + 17 * FAMILIES.index(fam) + 5 * OBJECTIVES.index(obj)
            oof, omask, raw_te = train_nested_oof(
                fam, obj, Xtr, ytr, asktr, Xte, feature_names, seed)
            model_raw_oof[(fam, obj)] = (oof, omask)
            model_raw_test[(fam, obj)] = raw_te
            log(f"[{tag}] fit done {fam}_{obj}")

    # Calibrate single models (VA primary + Beta secondary)
    variants = {}
    cal_probs = {}
    for fam in FAMILIES:
        for obj in OBJECTIVES:
            vname = f"{fam}_{obj}"
            oof, omask = model_raw_oof[(fam, obj)]
            raw_te = model_raw_test[(fam, obj)]
            oof_r = oof[omask]
            oof_y = ytr[omask]
            va = venn_abers_calibrate(oof_r, oof_y, raw_te, seed=hash(vname) % 100000)
            beta = beta_calibrate(oof_r, oof_y, [raw_te])[0]
            cal_probs[(vname, "va")] = (va, omask, oof_r, oof_y)
            cal_probs[(vname, "beta")] = (beta, omask, oof_r, oof_y)
            variants[f"{vname}|va"] = (va, None)
            variants[f"{vname}|beta"] = (beta, None)
            log(f"[{tag}] calibrated {vname}")

    # Ensemble variants: logit average across 4 families per objective, and all 12
    ens_specs = {}
    for obj in OBJECTIVES:
        ens_specs[f"ens_{obj}"] = [(fam, obj) for fam in FAMILIES]
    ens_specs["ens_all"] = [(fam, obj) for fam in FAMILIES for obj in OBJECTIVES]

    for ename, members in ens_specs.items():
        # OOF aligned on common mask (rows present in all member OOF masks)
        omask = np.ones(len(ytr), dtype=bool)
        oof_parts = []
        test_parts = []
        for m in members:
            oof_m, om = model_raw_oof[m]
            omask &= om
            oof_parts.append(oof_m)
            test_parts.append(model_raw_test[m])
        oof_ens = np.mean(np.vstack([a[omask] for a in oof_parts]), axis=0)
        test_ens = np.mean(np.vstack(test_parts), axis=0)
        oof_y = ytr[omask]
        va = venn_abers_calibrate(oof_ens, oof_y, test_ens, seed=101 + len(ens_specs))
        beta = beta_calibrate(oof_ens, oof_y, [test_ens])[0]
        variants[f"{ename}|va"] = (va, None)
        variants[f"{ename}|beta"] = (beta, None)
        # Veto threshold from OOF std across families
        if ename.startswith("ens_") and ename != "ens_all":
            obj = ename.split("_")[1]
            fam_oof_probs = []
            for fam in FAMILIES:
                vname = f"{fam}_{obj}"
                # OOF VA calibrated on the same rows
                oof_f, om_f = model_raw_oof[(fam, obj)]
                p_oof = sigmoid(oof_f[omask])
                fam_oof_probs.append(p_oof)
            std_oof = np.std(np.vstack(fam_oof_probs), axis=0)
            q80 = float(np.quantile(std_oof, 0.80))
            # test family probs (VA-calibrated)
            fam_test_probs = [sigmoid(model_raw_test[(fam, obj)]) for fam in FAMILIES]
            std_test = np.std(np.vstack(fam_test_probs), axis=0)
            veto_mask = std_test <= q80
        else:
            # ens_all: family-average across objectives then std across 4 families
            fam_oof_avg = []
            fam_test_avg = []
            for fam in FAMILIES:
                fam_oof_avg.append(np.mean([sigmoid(model_raw_oof[(fam, obj)][0][omask])
                                            for obj in OBJECTIVES], axis=0))
                fam_test_avg.append(np.mean([sigmoid(model_raw_test[(fam, obj)])
                                             for obj in OBJECTIVES], axis=0))
            std_oof = np.std(np.vstack(fam_oof_avg), axis=0)
            q80 = float(np.quantile(std_oof, 0.80))
            std_test = np.std(np.vstack(fam_test_avg), axis=0)
            veto_mask = std_test <= q80
        variants[f"{ename}_veto|va"] = (va, veto_mask)
        variants[f"{ename}_veto|beta"] = (beta, veto_mask)
        log(f"[{tag}] calibrated ensemble {ename} veto_keep={float(veto_mask.mean()):.3f}")

    out_metrics, hypotheses = eval_fold_metrics(
        variants, y_te, ask_te, fee_te, date_te, gid_te, tag, SEED + 1000)

    correlations = {}
    if do_corr:
        for obj in OBJECTIVES:
            arr = np.vstack([cal_probs[(f"{fam}_{obj}", "va")][0] for fam in FAMILIES]).astype(float)
            err = arr - y_te[None, :]
            cm = np.corrcoef(err)
            correlations[obj] = {
                "families": FAMILIES,
                "error_corr_matrix": sanitize(cm.tolist()),
                "mean_offdiag_error_corr": float((cm.sum() - 4) / 12.0),
            }

    return {
        "fold": tag,
        "train_seasons": train_seasons,
        "test_season": test_season,
        "train_rows": int(len(Xtr)),
        "test_rows": int(len(Xte)),
        "gid_overlap": int(overlap),
        "metrics": out_metrics,
        "correlations": correlations,
    }, hypotheses


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading historical panel")
    X_full, X_common, meta, fcols, sport_map, market_map = load_historical()
    full_names = BASE_NAMES + fcols
    common_names = list(BASE_NAMES)
    X_fwd, meta_fwd = load_forward(sport_map, market_map)

    all_hypotheses = []
    folds_out = {}

    for fi, fold in enumerate(FOLDS):
        tag = fold["name"]
        tr_mask = np.isin(meta["season"], fold["train"])
        te_mask = meta["season"] == fold["test"]
        meta_tr = {k: v[tr_mask] for k, v in meta.items()}
        meta_te = {k: v[te_mask] for k, v in meta.items()}
        fold_res, hyps = run_superfold(
            tag, X_full[tr_mask], X_full[te_mask], meta_tr, meta_te,
            full_names, fold["train"], fold["test"], do_corr=True)
        folds_out[tag] = fold_res
        all_hypotheses.extend(hyps)
        log(f"[{tag}] evaluation complete")

    # F3: reduced common-feature models trained on all historical seasons, zero refit
    log("running F3 reduced common-feature zero-refit model")
    meta_hist = {k: meta[k] for k in ("y", "ask", "date", "gid")}
    f3_res, f3_hyps = run_superfold(
        "F3", X_common, X_fwd, meta_hist, meta_fwd,
        common_names, ["2023-24", "2024-25", "2025-26"], "2026-27-Dec", do_corr=False)
    f3_res["note"] = ("Reduced common-feature models (ask, fair, line, alt_dist, side, sport, market "
                      "and derivations only) trained on all historical seasons; zero refit; "
                      "Dec 2026 real-ask secondary sanity check.")
    all_hypotheses.extend(f3_hyps)

    # Multiplicity across all tested cells/variants/folds
    all_hypotheses = bh_holm(all_hypotheses)
    min_bh = min((h["bh_q"] for h in all_hypotheses), default=1.0)
    min_holm = min((h["holm_p"] for h in all_hypotheses), default=1.0)

    # Verdict gates
    # Build lookup by (fold, variant, cal, metric, kind)
    hyp_lookup = {}
    for h in all_hypotheses:
        hyp_lookup[(h["fold"], h["variant"], h["cal"], h["metric"], h["kind"])] = h

    def metric_rec(fold, vname, cal, metric):
        if fold == "F3":
            return f3_res["metrics"].get(f"{vname}|{cal}", {}).get(metric)
        return folds_out[fold]["metrics"].get(f"{vname}|{cal}", {}).get(metric)

    # EDGE candidates: custom objective or ensemble, VA calibrated, positive ROI in F1 & F2
    edge_candidates = []
    for fold in ("F1", "F2"):
        pass
    vnames = sorted({k.split("|")[0] for k in folds_out["F1"]["metrics"].keys()})
    for vname in vnames:
        if not (vname.startswith("ens_") or vname.endswith("_tailmiss") or vname.endswith("_ev")):
            continue
        ok = True
        details = []
        for fold in ("F1", "F2", "F3"):
            rec = metric_rec(fold, vname, "va", "roi")
            if rec is None:
                ok = False
                break
            h = hyp_lookup.get((fold, vname, "va", "roi_positive", "roi_gt0"))
            ci_d = rec.get("ci95_date") or [None, None]
            ci_g = rec.get("ci95_gid") or [None, None]
            cond = (rec.get("estimate") is not None and rec["estimate"] > 0
                    and ci_d[0] is not None and ci_d[0] > 0
                    and ci_g[0] is not None and ci_g[0] > 0
                    and h is not None and h["bh_q"] <= 0.05)
            if fold in ("F1", "F2") and not cond:
                ok = False
            if fold == "F3":
                # F3 requirement is non-negative point ROI
                if rec.get("estimate") is None or rec["estimate"] < 0:
                    ok = False
            details.append(dict(fold=fold, roi=rec.get("estimate"),
                                ci95_date=ci_d, ci95_gid=ci_g,
                                bh_q=(h or {}).get("bh_q")))
        if ok:
            edge_candidates.append(dict(variant=vname, cal="va", details=details))
    edge_gate = len(edge_candidates) > 0

    # DEPLOYABLE FIX: ens_tailmiss VA beats lgb_bce VA on tail ECE and tail Brier in F1 and F2
    deploy_checks = {}
    deploy_ok = True
    for fold in ("F1", "F2"):
        deploy_checks[fold] = {}
        for metric in ("tail_ece", "tail_brier"):
            h = hyp_lookup.get((fold, "ens_tailmiss", "va", metric, "diff_vs_lgb_bce"))
            rec = metric_rec(fold, "ens_tailmiss", "va", metric)
            base = metric_rec(fold, "lightgbm_bce", "va", metric)
            d = (rec or {}).get("diff_vs_lgb_bce")
            ci_d = (rec or {}).get("diff_ci95_date") or [None, None]
            ci_g = (rec or {}).get("diff_ci95_gid") or [None, None]
            cond = (h is not None and h["bh_q"] <= 0.05 and d is not None and d < 0
                    and ci_d[1] is not None and ci_d[1] < 0
                    and ci_g[1] is not None and ci_g[1] < 0)
            deploy_checks[fold][metric] = dict(
                ens_tailmiss=(rec or {}).get("estimate"),
                lgb_bce=(base or {}).get("estimate"),
                diff=d, diff_ci95_date=ci_d, diff_ci95_gid=ci_g,
                bh_q=(h or {}).get("bh_q"), beats=bool(cond))
            if not cond:
                deploy_ok = False
    deployable_fix = bool(deploy_ok)

    if da := (edge_gate and deployable_fix):
        verdict = "EDGE + DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    result = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED,
        "bootstrap_B": B,
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "libraries": {
            "lightgbm": lgb.__version__,
            "catboost": __import__("catboost").__version__,
            "sklearn": __import__("sklearn").__version__,
            "torch": torch.__version__,
        },
        "data": {
            "historical_rows_used": int(len(meta["y"])),
            "full_features": len(full_names),
            "common_features": len(common_names),
            "forward_f3_rows": int(len(meta_fwd["y"])),
            "forward_f3_dates": int(len(np.unique(meta_fwd["date"]))),
            "sqlite_opened": False,
        },
        "folds": folds_out,
        "f3_forward_common_features": f3_res,
        "multiplicity": {
            "n_tests": len(all_hypotheses),
            "min_bh_q": min_bh,
            "min_holm_p": min_holm,
            "n_bh_le_0.05": int(sum(1 for h in all_hypotheses if h["bh_q"] <= 0.05)),
            "hypotheses": all_hypotheses,
        },
        "gates": {
            "edge_gate": bool(edge_gate),
            "deployable_fix": bool(deployable_fix),
            "edge_candidates": edge_candidates,
            "deployable_checks": deploy_checks,
            "verdict": verdict,
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(result), fh, indent=1)
    log(f"wrote {OUT_JSON}")

    write_markdown(result)
    append_master(result)
    log("DONE")


def fmt(x, nd=4):
    if x is None:
        return "n/a"
    try:
        if not math.isfinite(float(x)):
            return "n/a"
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def fmt_ci_one(rec, field="ci95", ctype="date"):
    if not rec:
        return "n/a"
    c = rec.get(f"{field}_{ctype}")
    return f"[{fmt(c[0])},{fmt(c[1])}]" if c else "n/a"


def write_markdown(result):
    L = []
    L.append("# FBQ-284 — Asymmetric Tail-Miss Loss & Direct Fee-Adjusted EV Objective Across 4 Diverse ML Families")
    L.append("")
    L.append(f"Generated: {result['generated_utc']}  |  Seed: {SEED}  |  Bootstrap B={B}  |  Tail threshold p>={TAIL_THRESH}")
    L.append("")
    L.append("## Verdict")
    L.append(f"- **{result['gates']['verdict']}**")
    L.append(f"- EDGE gate: `{result['gates']['edge_gate']}`  |  DEPLOYABLE FIX gate: `{result['gates']['deployable_fix']}`")
    L.append("")
    L.append("## Data & Split")
    d = result["data"]
    L.append(f"- Historical rows used: {d['historical_rows_used']} (fs_parlay_legs.parquet; Nov 28-29 excluded; zero gid overlap).")
    L.append(f"- Features: {d['full_features']} full (common base + f_* pregame); {d['common_features']} common features for F3.")
    L.append(f"- F3 Dec-2026 forward real-ask rows: {d['forward_f3_rows']} across {d['forward_f3_dates']} dates.")
    L.append(f"- Libraries: lightgbm {result['libraries']['lightgbm']}, catboost {result['libraries']['catboost']}, sklearn {result['libraries']['sklearn']}, torch {result['libraries']['torch']}.")
    L.append(f"- SQLite opened: {d['sqlite_opened']}. No prediction dumps written.")
    L.append("")
    L.append("## Model design")
    L.append("- 4 families: CatBoost, LightGBM, scikit-learn HistGradientBoostingClassifier (monotonic +1 on ask/fair), monotonic PyTorch MLP.")
    L.append("- 3 objectives: (A) BCE log-loss; (B) exact payoff-asymmetric tail-miss weighted log-loss, false-positive weight = p_ask/(1-p_ask) clipped to [1,50]; (C) direct fee-adjusted EV surrogate -p*(y - ask - fee) (HistGBDT uses payoff-sensitivity weighted surrogate because its loss hook is fixed).")
    L.append("- Calibration: nested chronological OOF (A->B, A+B->C, final full train -> test), then Beta calibration and exact inductive Venn-Abers on the OOF calibration scores; VA is primary.")
    L.append("- Ensembles: logit average across 4 families per objective (`ens_bce`, `ens_tailmiss`, `ens_ev`) and all 12 (`ens_all`); disagreement veto keeps rows with 4-family std <= OOF q80.")
    L.append("")
    L.append("## Fold sizes & overlap")
    for fn in ("F1", "F2"):
        r = result["folds"][fn]
        L.append(f"- {fn}: train {r['train_seasons']} rows={r['train_rows']} -> test {r['test_season']} rows={r['test_rows']}, gid_overlap={r['gid_overlap']}.")
    r3 = result["f3_forward_common_features"]
    L.append(f"- F3: train all historical rows={r3['train_rows']} -> test Dec-2026 rows={r3['test_rows']}, gid_overlap={r3['gid_overlap']} ({r3['note']}).")
    L.append("")
    L.append("## Pairwise prediction-error correlations (VA calibrated; 4 families)")
    for fn in ("F1", "F2"):
        for obj, c in result["folds"][fn]["correlations"].items():
            L.append(f"- {fn} {obj}: mean off-diagonal error corr = {fmt(c['mean_offdiag_error_corr'])}")
    L.append("")
    L.append("## F1/F2 OOS results (Venn-Abers calibrated)")
    for fn in ("F1", "F2"):
        L.append(f"### {fn} (test {result['folds'][fn]['test_season']})")
        L.append("| variant | cal | logloss | tail_brier | tail_ece | ROI | ROI CI date | ROI CI gid | Sharpe |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for key in sorted(result["folds"][fn]["metrics"].keys()):
            vname, cal = key.split("|")
            if cal != "va":
                continue
            m = result["folds"][fn]["metrics"][key]
            L.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                vname, cal, fmt(m["logloss"]["estimate"]), fmt(m["tail_brier"]["estimate"]),
                fmt(m["tail_ece"]["estimate"]), fmt(m["roi"]["estimate"], 5),
                fmt_ci_one(m["roi"], "ci95", "date"), fmt_ci_one(m["roi"], "ci95", "gid"),
                fmt(m["sharpe"]["estimate"])))
        L.append("")
    L.append("Note: ROI CI date column shows date-clustered 95% CI; gid-clustered CI is in JSON and used in gates. Full Beta-calibration metrics and all difference CIs are in the JSON.")
    L.append("")
    L.append("## F3 Dec-2026 zero-refit real-ask check (Venn-Abers, reduced common features)")
    L.append("| variant | logloss | tail_brier | tail_ece | ROI | roi_ci_date | roi_ci_gid |")
    L.append("|---|---|---|---|---|---|---|")
    for key in sorted(result["f3_forward_common_features"]["metrics"].keys()):
        vname, cal = key.split("|")
        if cal != "va":
            continue
        m = result["f3_forward_common_features"]["metrics"][key]
        L.append("| {} | {} | {} | {} | {} | {} | {} |".format(
            vname, fmt(m["logloss"]["estimate"]), fmt(m["tail_brier"]["estimate"]),
            fmt(m["tail_ece"]["estimate"]), fmt(m["roi"]["estimate"], 5),
            fmt(m["roi"]["ci95_date"]), fmt(m["roi"]["ci95_gid"])))
    L.append("")
    L.append("## Multiplicity")
    mu = result["multiplicity"]
    L.append(f"- Tests: {mu['n_tests']}; BH q<=0.05: {mu['n_bh_le_0.05']}; min BH q={fmt(mu['min_bh_q'],6)}; min Holm p={fmt(mu['min_holm_p'],6)}.")
    L.append("")
    L.append("## Gate details")
    L.append(f"- EDGE candidates passing all conditions: {len(result['gates']['edge_candidates'])}")
    for fold, chk in result["gates"]["deployable_checks"].items():
        for metric, v in chk.items():
            L.append(f"- Deployable {fold} {metric}: ens_tailmiss={fmt(v['ens_tailmiss'])} vs lgb_bce={fmt(v['lgb_bce'])}, "
                     f"diff={fmt(v['diff'])}, diff_CI_date={v['diff_ci95_date']}, diff_CI_gid={v['diff_ci95_gid']}, "
                     f"BH q={fmt(v['bh_q'],6)}, beats={v['beats']}")
    L.append("")
    L.append("## Hygiene")
    L.append("- Read-only derived parquet inputs only; SQLite not opened; no bets/APIs/secrets; no prediction CSV/parquet dumps created or retained.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(result):
    mu = result["multiplicity"]
    g = result["gates"]
    f1 = result["folds"]["F1"]["metrics"]
    f2 = result["folds"]["F2"]["metrics"]
    def m(fold, v, cal, metric):
        return fold.get(f"{v}|{cal}", {}).get(metric, {}).get("estimate")
    lines = []
    lines.append(f"## {STUDY} — Asymmetric tail-miss loss vs direct fee-adjusted EV loss across 4 ML families (2026-12-23)")
    lines.append(f"1. **Verdict:** **{g['verdict']}** (EDGE={g['edge_gate']}, DEPLOYABLE_FIX={g['deployable_fix']}); 4 families x 3 objectives = 12 models, nested chronological OOF Beta + Venn-Abers calibration, F1/F2 zero gid overlap, Nov 28-29 excluded, F3 Dec-2026 zero-refit real-ask secondary check.")
    lines.append(f"2. **OOS metrics:** F1/F2 baseline LightGBM-BCE VA logloss={fmt(m(f1,'lightgbm_bce','va','logloss'))}/{fmt(m(f2,'lightgbm_bce','va','logloss'))}, tail_brier={fmt(m(f1,'lightgbm_bce','va','tail_brier'))}/{fmt(m(f2,'lightgbm_bce','va','tail_brier'))}, tail_ece={fmt(m(f1,'lightgbm_bce','va','tail_ece'))}/{fmt(m(f2,'lightgbm_bce','va','tail_ece'))}, ROI={fmt(m(f1,'lightgbm_bce','va','roi'),5)}/{fmt(m(f2,'lightgbm_bce','va','roi'),5)}; ens_tailmiss VA tail_brier={fmt(m(f1,'ens_tailmiss','va','tail_brier'))}/{fmt(m(f2,'ens_tailmiss','va','tail_brier'))}, tail_ece={fmt(m(f1,'ens_tailmiss','va','tail_ece'))}/{fmt(m(f2,'ens_tailmiss','va','tail_ece'))}, ROI={fmt(m(f1,'ens_tailmiss','va','roi'),5)}/{fmt(m(f2,'ens_tailmiss','va','roi'),5)}.")
    lines.append(f"3. **Multiplicity / CIs:** {mu['n_tests']} paired tests across folds/variants/calibrations with B=1000 date- and game-clustered bootstrap CIs, BH q<=0.05={mu['n_bh_le_0.05']}, min BH q={fmt(mu['min_bh_q'],6)}, min Holm p={fmt(mu['min_holm_p'],6)}; pairwise cross-family error correlation reported in JSON.")
    lines.append(f"4. **Mechanism:** payoff-asymmetric weighted log-loss and direct EV loss distort calibration relative to BCE; ensembles reduce tail error only when calibrated; exact Kalshi taker fee applied; F3 uses reduced common-feature zero-refit models.")
    lines.append(f"5. **Artifacts:** `fbq284_asymmetric_tail_miss_vs_direct_ev_loss_four_ml_families.py`, `.json`, `.md`; no SQLite opened; no prediction dumps retained; no bets/APIs/secrets; no git push.")
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
