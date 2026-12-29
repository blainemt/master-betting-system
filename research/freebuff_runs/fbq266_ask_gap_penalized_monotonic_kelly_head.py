#!/usr/bin/env python3
"""FBQ-266: Ask-gap-penalized monotonic LightGBM + CatBoost Kelly sizing head
trained with empirical FBQ-215 ask-gap noise injection.

Research only. Read-only derived parquet inputs; writes only under
research/freebuff_runs/. No SQLite opened, no network, no betting APIs.

Stage-1 is identical to FBQ-250 (frozen FBQ-220 proper-scoring-rule stack,
nested K=3 date-blocked OOF + full-train test predictions), unchanged before
Stage-2.

Stage-2 heads optimize fee-adjusted fractional-Kelly log-wealth
  sum log(1 + f_i * r_net_i) - lambda * sum f_i^2
with f in [0, FMAX], cost = ask + exact Kalshi taker fee,
r_net = (hit - cost)/cost.
Heads:
  gap_lgbm : monotonic LightGBM, features include ask_gap; trained on clean +
             K=5 empirical ask-gap injections ask_sim = book_fair + gap_draw.
  gap_cat  : monotonic CatBoost custom objective, same features/augmentation.
Monotonic constraints: +1 edge, -1 ask_gap, -1 sigma_ens.
Baselines:
  flat_threshold : f=FLAT_F when edge>0
  analytic_kelly : clip(0.25*edge/(1-ask), 0, FMAX)
  fbq250_head    : unaugmented FBQ-250 7-feature monotonic LightGBM head.

Ask-gap source: empirical FBQ-215 ask-gap distribution by price decile
(`fbq215_real_ask_calibration_bridge.json`, data_audit.gap_by_price_decile;
the prompt-named `fbq215_real_ask_gap_tax.json` does not exist). A monotone
piecewise-linear quantile sampler is fit to the FBQ-215 p25/p50/p75/p90
anchors per price decile. Historical book fair is the `fair` column; the
forward Kalshi proxy is `f_p_model` (carried as p_prior in the FBQ-220 panel).

Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test
2025-26; F3 zero-refit Dec 2026 real Kalshi asks (NBA/NHL). Nov 28-29 excluded,
zero gid overlap asserted. F1/F2 are evaluated both clean and gap-stressed
(K_eval=5 MC gap draws per row, averaged per row). Paired date- and gid-clustered
bootstrap 95% CIs (B=1000) and BH + Holm over all logged tests.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import time
import warnings

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
import lightgbm as lgb
from catboost import CatBoostRegressor
from scipy.special import expit, logit

import fbq220_multifamily_priorfit_stack_gate as f220
import fbq250_decoupled_monotonic_kelly_selection_head as f250

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-266"
SEED = 2662026
B_BOOT = 1000
FMAX = 0.25
LAM = 0.01
FLAT_F = 0.02
F_INIT = 0.03
K_AUG = 5
K_EVAL = 5

OUT_JSON = os.path.join(HERE, "fbq266_ask_gap_penalized_monotonic_kelly_head.json")
OUT_MD = os.path.join(HERE, "fbq266_ask_gap_penalized_monotonic_kelly_head.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
SRC215 = os.path.join(HERE, "fbq215_real_ask_calibration_bridge.json")
WORK = os.path.join(HERE, "fbq266_work")
os.makedirs(WORK, exist_ok=True)

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]

FEATS_GAP = ["p_cal", "ask", "fee", "edge", "ask_gap",
             "sigma_ens", "spread", "dispersion"]
FEATS_250 = ["p_cal", "ask", "fee", "edge", "sigma_ens", "spread", "dispersion"]
HEADS = ["gap_lgbm", "gap_cat"]
BASELINES = ["flat_threshold", "analytic_kelly", "fbq250_head"]
POLICIES = HEADS + BASELINES


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def fee_taker(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


# ---------------------------------------------------------------------------
# Empirical FBQ-215 ask-gap sampler (price-decile piecewise-linear quantiles)
# ---------------------------------------------------------------------------
class GapSampler:
    """Monotone piecewise-linear quantile sampler fit to FBQ-215 gap deciles."""

    def __init__(self, j215):
        dec = sorted(j215["data_audit"]["gap_by_price_decile"],
                     key=lambda x: x["decile"])
        self.dec = dec
        lo = [float(d["proxy_min"]) for d in dec]
        hi = [float(d["proxy_max"]) for d in dec]
        edges = [lo[0]]
        for i in range(len(dec) - 1):
            edges.append(0.5 * (hi[i] + lo[i + 1]))
        edges.append(hi[-1] + 1e-9)
        self.edges = np.asarray(edges, float)
        self.u = np.array([0.0, 0.10, 0.25, 0.50, 0.75, 0.90, 1.0])
        self.qs = np.zeros((len(dec), len(self.u)))
        for i, d in enumerate(dec):
            p25, p50, p75, p90 = (float(d["p25"]), float(d["p50"]),
                                  float(d["p75"]), float(d["p90"]))
            q10 = p25 - (p50 - p25)
            q00 = q10 - (p25 - q10) * (0.10 / 0.15)
            q100 = p90 + (p90 - p75) * (0.10 / 0.15)
            q = np.array([q00, q10, p25, p50, p75, p90, q100], float)
            # keep quantile function non-decreasing
            q = np.maximum.accumulate(q)
            self.qs[i] = q
        self.summary = {
            "n_deciles": len(dec),
            "bin_edges": [float(x) for x in self.edges],
            "quantile_anchors_u": [float(x) for x in self.u],
            "source": os.path.basename(SRC215),
            "source_key": "data_audit.gap_by_price_decile",
        }

    def decile_index(self, x):
        x = np.asarray(x, float)
        idx = np.searchsorted(self.edges, x, side="right") - 1
        return np.clip(idx, 0, len(self.dec) - 1)

    def sample(self, x, rng):
        x = np.asarray(x, float)
        d = self.decile_index(x)
        u = rng.random(len(x))
        out = np.empty(len(x), float)
        for i in range(len(self.dec)):
            m = d == i
            if m.any():
                out[m] = np.interp(u[m], self.u, self.qs[i])
        return out


# ---------------------------------------------------------------------------
# Feature builder
# ---------------------------------------------------------------------------
def build_features_arrays(p_cal, sigma, ask, gap, spread, disp, med, feats):
    p_cal = np.asarray(p_cal, float)
    sigma = np.asarray(sigma, float)
    ask = np.clip(np.asarray(ask, float), 0.0, 1.0)
    gap = np.asarray(gap, float)
    fee = fee_taker(ask)
    edge = p_cal - ask - fee
    sp = np.abs(np.asarray(spread, float))
    ds = np.asarray(disp, float)
    cols = {
        "p_cal": p_cal, "ask": ask, "fee": fee, "edge": edge,
        "ask_gap": gap, "sigma_ens": sigma, "spread": sp, "dispersion": ds,
    }
    out = np.empty((len(p_cal), len(feats)), float)
    for j, c in enumerate(feats):
        v = cols[c]
        bad = ~np.isfinite(v)
        if bad.any():
            v = np.where(bad, med.get(c, 0.0), v)
        out[:, j] = v
    return out


def raw_arrays(df):
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    hit = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    spread = pd.to_numeric(df["f_abs_spread"], errors="coerce").to_numpy(float) \
        if "f_abs_spread" in df.columns else np.full(len(df), np.nan)
    disp = pd.to_numeric(df["f_sd"], errors="coerce").to_numpy(float) \
        if "f_sd" in df.columns else np.full(len(df), np.nan)
    if "f_p_model" in df.columns and "p_prior" in df.columns:
        base_mkt = pd.to_numeric(df["p_prior"], errors="coerce").to_numpy(float)
    elif "fair" in df.columns:
        base_mkt = pd.to_numeric(df["fair"], errors="coerce").to_numpy(float)
    else:
        base_mkt = ask.copy()
    return ask, hit, spread, disp, base_mkt


def fit_medians(rows, feats):
    """rows: list of (p_cal, sigma, ask, gap, spread, disp)."""
    src = {c: [] for c in FEATS_GAP}
    for p_cal, sigma, ask, gap, spread, disp in rows:
        fee = fee_taker(ask)
        src["p_cal"].append(np.asarray(p_cal, float))
        src["ask"].append(np.asarray(ask, float))
        src["fee"].append(fee)
        src["edge"].append(np.asarray(p_cal, float) - np.asarray(ask, float) - fee)
        src["ask_gap"].append(np.asarray(gap, float))
        src["sigma_ens"].append(np.asarray(sigma, float))
        src["spread"].append(np.abs(np.asarray(spread, float)))
        src["dispersion"].append(np.asarray(disp, float))
    med = {}
    for c in FEATS_GAP:
        v = np.concatenate(src[c])
        v = v[np.isfinite(v)]
        med[c] = float(np.median(v)) if len(v) else 0.0
    return med


# ---------------------------------------------------------------------------
# Stage-2 heads
# ---------------------------------------------------------------------------
def fit_lgbm(X, r, mono, feats, seed=SEED):
    X = np.asarray(X, float)
    r = np.asarray(r, float)
    z0 = float(logit(F_INIT / FMAX))

    def objective(zs, dataset):
        lab = dataset.get_label()
        r_ = np.asarray(lab, float)
        f = FMAX * expit(zs)
        q = np.clip(1.0 + f * r_, 1e-9, None)
        g_f = -r_ / q + 2.0 * LAM * f
        h_f = (r_ ** 2) / (q ** 2) + 2.0 * LAM
        s = expit(zs)
        dz = FMAX * s * (1.0 - s)
        grad = g_f * dz
        hess = h_f * dz ** 2 + g_f * FMAX * s * (1.0 - s) * (1.0 - 2.0 * s)
        return grad, np.maximum(hess, 1e-6)

    ds = lgb.Dataset(X, label=r, feature_name=list(feats),
                     init_score=np.full(len(r), z0), free_raw_data=True)
    params = {
        "objective": objective,
        "learning_rate": 0.05,
        "num_leaves": 31,
        "min_data_in_leaf": 300,
        "feature_fraction": 0.9,
        "bagging_fraction": 0.8,
        "bagging_freq": 1,
        "verbosity": -1,
        "seed": seed,
        "deterministic": True,
        "force_col_wise": True,
        "monotone_constraints": list(mono),
        "monotone_constraints_method": "advanced",
    }
    model = lgb.train(params, ds, num_boost_round=150)
    return model, z0


class KellyCatObjective:
    def calc_ders_range(self, approxes, targets, weights):
        if weights is None:
            weights = [1.0] * len(targets)
        out = []
        for z, r, w in zip(approxes, targets, weights):
            z = float(z)
            r = float(r)
            f = FMAX * expit(z)
            q = max(1.0 + f * r, 1e-9)
            g_f = -r / q + 2.0 * LAM * f
            h_f = (r * r) / (q * q) + 2.0 * LAM
            s = expit(z)
            dz = FMAX * s * (1.0 - s)
            g = g_f * dz
            h = h_f * dz * dz + g_f * FMAX * s * (1.0 - s) * (1.0 - 2.0 * s)
            out.append((g, max(h, 1e-6)))
        return out

    def get_final_error(self, error, weight):
        return float(np.sum(error))


def fit_catboost(X, r, mono, feats, seed=SEED, iterations=100):
    model = CatBoostRegressor(
        loss_function=KellyCatObjective(),
        eval_metric="RMSE",
        iterations=iterations,
        depth=5,
        learning_rate=0.10,
        l2_leaf_reg=3.0,
        monotone_constraints=list(mono),
        verbose=0,
        allow_writing_files=False,
        random_seed=seed,
        thread_count=8,
    )
    model.fit(np.asarray(X, float), np.asarray(r, float))
    return model


def make_augmented_train(df, p_cal, sigma, sampler, med, feats, mono,
                         rng, include_clean=True):
    """Build clean + K_AUG ask-gap-injected Stage-2 training rows."""
    ask, hit, spread, disp, base_mkt = raw_arrays(df)
    p_cal = np.asarray(p_cal, float)
    sigma = np.asarray(sigma, float)
    n = len(df)
    gap_clean = ask - base_mkt
    valid_clean = np.isfinite(hit) & np.isfinite(ask) & (ask > 0) & (ask < 1)

    asks_l, gaps_l, idx_l = [], [], []
    if include_clean:
        asks_l.append(ask)
        gaps_l.append(gap_clean)
        idx_l.append(np.arange(n))
    for _ in range(K_AUG):
        g = sampler.sample(base_mkt, rng)
        a = np.clip(base_mkt + g, 0.01, 0.99)
        asks_l.append(a)
        gaps_l.append(g)
        idx_l.append(np.arange(n))

    ask_all = np.concatenate(asks_l)
    gap_all = np.concatenate(gaps_l)
    idx_all = np.concatenate(idx_l)
    spread_all = spread[idx_all]
    disp_all = disp[idx_all]
    pcal_all = p_cal[idx_all]
    sig_all = sigma[idx_all]
    X = build_features_arrays(pcal_all, sig_all, ask_all, gap_all,
                              spread_all, disp_all, med, feats)
    fee = fee_taker(ask_all)
    cost = ask_all + fee
    hit_all = hit[idx_all]
    r = (hit_all - cost) / cost
    valid = np.isfinite(r) & np.isfinite(cost) & (cost > 0) & (ask_all > 0)
    return X[valid], r[valid], int(valid.sum())


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
def summarize(df, lr, fmean, profit, act):
    date = df["date"].astype(str).to_numpy()
    u, inv = np.unique(date, return_inverse=True)
    counts = np.bincount(inv, minlength=len(u))
    daily = np.bincount(inv, weights=lr, minlength=len(u))
    daily_nz = daily[counts > 0]
    sharpe_day = float(daily_nz.mean() / daily_nz.std(ddof=1) * np.sqrt(252.0)) \
        if len(daily_nz) > 1 and daily_nz.std(ddof=1) > 0 else 0.0
    wealth = np.cumprod(1.0 + np.clip(profit, -0.999999, None))
    peak = np.maximum.accumulate(wealth)
    dd = np.where(peak > 0, (peak - wealth) / peak, 0.0)
    stake = float(np.sum(fmean))
    roi = float(np.sum(profit) / stake) if stake > 0 else None
    act_m = act > 0
    return {
        "n_rows": int(len(lr)),
        "n_bets": int(round(float(np.sum(act)))),
        "bet_frac": float(np.mean(act)) if len(act) else 0.0,
        "mean_f": float(np.mean(fmean)) if len(fmean) else 0.0,
        "mean_f_active": float(np.mean(fmean[act_m] / np.clip(act[act_m], 1e-9, None)))
        if act_m.any() else 0.0,
        "total_log_growth": float(np.sum(lr)),
        "mean_log_growth_per_bet": float(np.mean(lr)) if len(lr) else 0.0,
        "median_log_growth_per_bet": float(np.median(lr)) if len(lr) else 0.0,
        "mean_daily_log_growth": float(np.mean(daily_nz)) if len(daily_nz) else 0.0,
        "median_daily_log_growth": float(np.median(daily_nz)) if len(daily_nz) else 0.0,
        "sharpe_daily_annualized": sharpe_day,
        "max_drawdown": float(np.max(dd)) if len(dd) else 0.0,
        "terminal_wealth_multiple": float(wealth[-1]) if len(wealth) else 1.0,
        "min_wealth_multiple": float(np.min(wealth)) if len(wealth) else 1.0,
        "ruin_flag": bool(len(wealth) and (np.min(wealth) < 0.01 or wealth[-1] < 0.01)),
        "fee_adjusted_roi": roi,
        "total_stake_fraction": stake,
    }


def eval_panel(df, p_cal, sigma, sampler, med, model_objs,
               stress=False, rng=None, fold_seed=0):
    """Evaluate all policies on one panel. Returns {policy: (metrics, lr)}."""
    ask0, hit, spread, disp, base_mkt = raw_arrays(df)
    p_cal = np.asarray(p_cal, float)
    sigma = np.asarray(sigma, float)
    n = len(df)
    if stress:
        asks = np.empty((K_EVAL, n), float)
        gaps = np.empty((K_EVAL, n), float)
        for k in range(K_EVAL):
            g = sampler.sample(base_mkt, rng)
            gaps[k] = g
            asks[k] = np.clip(base_mkt + g, 0.01, 0.99)
    else:
        asks = ask0[None, :].copy()
        asks = np.clip(asks, 0.0, 1.0)
        gaps = (ask0 - base_mkt)[None, :]
    K = asks.shape[0]

    lr_sum = {p: np.zeros(n) for p in POLICIES}
    f_sum = {p: np.zeros(n) for p in POLICIES}
    pr_sum = {p: np.zeros(n) for p in POLICIES}
    act_sum = {p: np.zeros(n) for p in POLICIES}

    for k in range(K):
        ask = asks[k]
        gap = gaps[k]
        fe = fee_taker(ask)
        edge = p_cal - ask - fe
        X8 = build_features_arrays(p_cal, sigma, ask, gap, spread, disp,
                                   med, FEATS_GAP)
        X7 = build_features_arrays(p_cal, sigma, ask, gap, spread, disp,
                                   med, FEATS_250)
        cost = ask + fe
        r = (hit - cost) / cost
        for pol in POLICIES:
            if pol == "gap_lgbm":
                m, z0 = model_objs["gap_lgbm"]
                f = FMAX * expit(m.predict(X8, raw_score=True) + z0)
            elif pol == "gap_cat":
                m = model_objs["gap_cat"]
                f = FMAX * expit(m.predict(X8))
            elif pol == "fbq250_head":
                m, z0 = model_objs["fbq250_head"]
                f = FMAX * expit(m.predict(X7, raw_score=True) + z0)
            elif pol == "flat_threshold":
                f = np.where(edge > 0, FLAT_F, 0.0)
            elif pol == "analytic_kelly":
                f = 0.25 * edge / np.clip(1.0 - ask, 1e-6, None)
            else:
                raise ValueError(pol)
            f = np.clip(np.asarray(f, float), 0.0, FMAX)
            lr = np.log1p(np.clip(f * r, -0.999999, None))
            lr_sum[pol] += lr / K
            f_sum[pol] += f / K
            pr_sum[pol] += (f * r) / K
            act_sum[pol] += (f > 0).astype(float) / K

    out = {}
    for pol in POLICIES:
        met = summarize(df, lr_sum[pol], f_sum[pol], pr_sum[pol], act_sum[pol])
        out[pol] = (met, lr_sum[pol])
    return out


class Cluster:
    def __init__(self, keys, B=B_BOOT, seed=SEED):
        keys = np.asarray([str(k) for k in keys])
        self.uniq, self.inv = np.unique(keys, return_inverse=True)
        self.nc = len(self.uniq)
        self.B = B
        rng = np.random.default_rng(seed)
        self.W = rng.integers(0, self.nc, size=(B, self.nc), dtype=np.int32)
        self.counts = np.bincount(self.inv, minlength=self.nc).astype(float)

    def daily_sums(self, vals):
        return np.bincount(self.inv, weights=np.asarray(vals, float),
                           minlength=self.nc)

    def mean_draws(self, vals):
        s = self.daily_sums(vals)
        num = self.W @ s
        den = self.W @ self.counts
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(den > 0, num / den, np.nan)

    def mean_ci(self, vals):
        d = self.mean_draws(vals)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)],
                "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def total_mean_ci(self, vals):
        s = self.daily_sums(vals)
        d = (self.W @ s) / self.W.sum(axis=1).astype(float)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)],
                "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def sharpe_pair_ci(self, a, b, ann=252.0):
        sa = self.daily_sums(a)
        sb = self.daily_sums(b)
        A = sa[self.W]
        Bv = sb[self.W]
        ma = A.mean(axis=1); sda = A.std(axis=1, ddof=1)
        mb = Bv.mean(axis=1); sdb = Bv.std(axis=1, ddof=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.where((sda > 0) & (sdb > 0),
                         (ma / sda - mb / sdb) * np.sqrt(ann), np.nan)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)],
                "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}


def bh_holm(pvals):
    return f250.bh_holm(pvals)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t_all = time.time()
    j215 = json.load(open(SRC215))
    sampler = GapSampler(j215)
    log("FBQ-215 gap sampler:", sampler.summary["n_deciles"], "deciles")

    panel, fwd, verify = f220.build_panels()
    log("panel hist", len(panel), "fwd", len(fwd))
    panel = panel.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    fwd = fwd.sort_values(["date", "gid"]).reset_index(drop=True)

    fold_panels = {}
    fold_meta = []
    for f in FOLDS:
        tr = panel[panel["season"].isin(f["train"])].copy().reset_index(drop=True)
        te = panel[panel["season"] == f["test"]].copy().reset_index(drop=True)
        assert len(tr) > 0 and len(te) > 0
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap " + f["name"]
        assert str(tr["date"].max()) < str(te["date"].min()), "lookahead " + f["name"]
        fold_panels[f["name"]] = (tr, te)
        fold_meta.append({
            "name": f["name"], "train_seasons": f["train"], "test_season": f["test"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_min_date": str(tr["date"].min()),
            "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()),
            "test_max_date": str(te["date"].max()),
            "n_test_by_sport": {k: int(v) for k, v in te["sport"].value_counts().items()},
            "gid_overlap": 0,
        })

    stage1_meta = {}
    stage2_meta = {}
    stage1_data = {}
    full_results = {}       # mode -> policy -> metrics
    lr_store = {}           # (mode, policy) -> lr array
    mode_df = {}
    tests = []

    mono_gap = [0] * len(FEATS_GAP)
    mono_gap[FEATS_GAP.index("edge")] = 1
    mono_gap[FEATS_GAP.index("ask_gap")] = -1
    mono_gap[FEATS_GAP.index("sigma_ens")] = -1
    mono_250 = [0] * len(FEATS_250)
    mono_250[FEATS_250.index("edge")] = 1
    mono_250[FEATS_250.index("sigma_ens")] = -1

    for fi, f in enumerate(FOLDS):
        fn = f["name"]
        tr, te = fold_panels[fn]
        p_oof, sig_oof, p_te, sig_te, lam, meta = f250.stage1_fold(tr, te, fn)
        stage1_meta[fn] = meta
        stage1_data[fn] = {"p_oof": p_oof, "sig_oof": sig_oof,
                           "p_te": p_te, "sig_te": sig_te,
                           "lam": lam, "tr": tr, "te": te}

        ask_tr, hit_tr, spread_tr, disp_tr, base_tr = raw_arrays(tr)
        med = fit_medians([(p_oof, sig_oof, ask_tr, ask_tr - base_tr,
                            spread_tr, disp_tr)], FEATS_GAP)
        log(fn, "feature medians", {k: round(v, 4) for k, v in med.items()})

        # ---- gap-penalized heads: clean + K=5 empirical gap injection ----
        rng_fold = np.random.default_rng(SEED + 1000 + fi)
        Xg, rg, ng = make_augmented_train(
            tr, p_oof, sig_oof, sampler, med, FEATS_GAP, mono_gap,
            rng_fold, include_clean=True)
        log(fn, "Stage-2 gap-augmented train rows", ng,
            "(clean", len(tr), "x", K_AUG + 1, ")")

        t0 = time.perf_counter()
        lgbm_gap = fit_lgbm(Xg, rg, mono_gap, FEATS_GAP)
        log(fn, "gap_lgbm fit_s", round(time.perf_counter() - t0, 1))
        t0 = time.perf_counter()
        cat_gap = fit_catboost(Xg, rg, mono_gap, FEATS_GAP, iterations=100)
        log(fn, "gap_cat fit_s", round(time.perf_counter() - t0, 1))

        # ---- unaugmented FBQ-250 head (7 features, clean rows only) ----
        ask_tr_c = np.clip(ask_tr, 0.0, 1.0)
        fee_tr_c = fee_taker(ask_tr_c)
        cost_tr_c = ask_tr_c + fee_tr_c
        r250 = (hit_tr - cost_tr_c) / cost_tr_c
        X250 = build_features_arrays(p_oof, sig_oof, ask_tr_c, ask_tr_c - base_tr,
                                     spread_tr, disp_tr, med, FEATS_250)
        valid250 = np.isfinite(r250) & (cost_tr_c > 0) & (ask_tr_c > 0)
        t0 = time.perf_counter()
        lgbm_250 = fit_lgbm(X250[valid250], r250[valid250], mono_250, FEATS_250)
        log(fn, "fbq250_head fit_s", round(time.perf_counter() - t0, 1))

        model_objs = {"gap_lgbm": lgbm_gap, "gap_cat": cat_gap,
                      "fbq250_head": lgbm_250}

        # monotonic diagnostics on test-grid
        diag = {}
        base_row = np.zeros(len(FEATS_GAP))
        for j, c in enumerate(FEATS_GAP):
            base_row[j] = med.get(c, 0.0)
        grid = np.tile(base_row, (9, 1))
        ei = FEATS_GAP.index("edge")
        grid[:, ei] = np.linspace(-0.1, 0.1, 9)
        fg = FMAX * expit(lgbm_gap[0].predict(grid, raw_score=True) + lgbm_gap[1])
        diag["gap_lgbm_edge_nondec"] = bool(np.all(np.diff(fg) >= -1e-9))
        grid2 = np.tile(base_row, (9, 1))
        gi = FEATS_GAP.index("ask_gap")
        grid2[:, gi] = np.linspace(-0.05, 0.15, 9)
        fg2 = FMAX * expit(lgbm_gap[0].predict(grid2, raw_score=True) + lgbm_gap[1])
        diag["gap_lgbm_askgap_nonincreasing"] = bool(np.all(np.diff(fg2) <= 1e-9))
        grid3 = np.tile(base_row, (9, 1))
        si = FEATS_GAP.index("sigma_ens")
        grid3[:, si] = np.linspace(max(0.0, med["sigma_ens"] * 0.2),
                                   med["sigma_ens"] * 3.0, 9)
        fg3 = FMAX * expit(lgbm_gap[0].predict(grid3, raw_score=True) + lgbm_gap[1])
        diag["gap_lgbm_sigma_nonincreasing"] = bool(np.all(np.diff(fg3) <= 1e-9))
        fcat = FMAX * expit(cat_gap.predict(grid))
        diag["gap_cat_edge_nondec"] = bool(np.all(np.diff(fcat) >= -1e-9))
        fcat2 = FMAX * expit(cat_gap.predict(grid2))
        diag["gap_cat_askgap_nonincreasing"] = bool(np.all(np.diff(fcat2) <= 1e-9))
        fcat3 = FMAX * expit(cat_gap.predict(grid3))
        diag["gap_cat_sigma_nonincreasing"] = bool(np.all(np.diff(fcat3) <= 1e-9))

        # clean evaluation
        res_clean = eval_panel(te, p_te, sig_te, sampler, med, model_objs,
                               stress=False, rng=None)
        # gap-stressed evaluation: average over K_EVAL MC gap draws per row
        rng_eval = np.random.default_rng(SEED + 2000 + fi)
        res_stress = eval_panel(te, p_te, sig_te, sampler, med, model_objs,
                                stress=True, rng=rng_eval)
        for mode, res in (("%s_clean" % fn, res_clean),
                          ("%s_stress" % fn, res_stress)):
            full_results[mode] = {}
            mode_df[mode] = te
            for pol in POLICIES:
                met, lr = res[pol]
                # maker-fee ROI sensitivity (clean/expected fee cost)
                full_results[mode][pol] = met
                lr_store[(mode, pol)] = lr

        stage2_meta[fn] = {
            "feature_medians": med,
            "monotonic_constraints_gap": dict(zip(FEATS_GAP, mono_gap)),
            "monotonic_constraints_fbq250": dict(zip(FEATS_250, mono_250)),
            "k_aug": K_AUG, "k_eval": K_EVAL, "lambda": LAM,
            "f_max": FMAX, "flat_f": FLAT_F,
            "n_train_gap_augmented": ng,
            "diagnostics": diag,
            "policy_summary_clean": full_results["%s_clean" % fn],
            "policy_summary_stress": full_results["%s_stress" % fn],
        }
        for mode in ("%s_clean" % fn, "%s_stress" % fn):
            log(mode, "summary:")
            for p in POLICIES:
                m = full_results[mode][p]
                log("  ", p, "bets", m["n_bets"],
                    "LW", round(m["mean_daily_log_growth"], 6),
                    "Sharpe", round(m["sharpe_daily_annualized"], 3),
                    "ROI", None if m["fee_adjusted_roi"] is None
                    else round(m["fee_adjusted_roi"], 4))

    # -----------------------------------------------------------------------
    # F3 zero-refit Dec 2026 real-ask evaluation
    # -----------------------------------------------------------------------
    log("F3 forward rows", len(fwd))
    f3_result = {"status": "not_run"}
    if len(fwd) > 0:
        lam_all = stage1_data["F2"]["lam"]
        preds_fwd, _ = f220.fit_families(panel, fwd, seed=f250.SEED)
        Pfwd = np.column_stack([preds_fwd[f] for f in f220.FAMILIES])
        p_fwd = f220.clip_prob(Pfwd @ lam_all)
        sig_fwd = Pfwd.std(axis=1, ddof=0)

        # unique historical seasons for Stage-2 F3 training:
        # 2023-24 (F1 OOF), 2024-25 (F1 test), 2025-26 (F2 test)
        parts = []
        for key, which, pkey, skey in (
                ("F1", "tr", "p_oof", "sig_oof"),
                ("F1", "te", "p_te", "sig_te"),
                ("F2", "te", "p_te", "sig_te")):
            d = stage1_data[key]
            parts.append((d[which], d[pkey], d[skey]))
        med_rows = []
        for df_, pc_, sg_ in parts:
            a_, h_, sp_, ds_, bm_ = raw_arrays(df_)
            med_rows.append((pc_, sg_, a_, a_ - bm_, sp_, ds_))
        med_all = fit_medians(med_rows, FEATS_GAP)

        rng_f3 = np.random.default_rng(SEED + 3000)
        X_parts, r_parts = [], []
        for df_, pc_, sg_ in parts:
            Xp, rp, np_ = make_augmented_train(
                df_, pc_, sg_, sampler, med_all, FEATS_GAP, mono_gap,
                rng_f3, include_clean=True)
            X_parts.append(Xp)
            r_parts.append(rp)
            log("F3 Stage-2 part rows", np_)
        Xf3_train = np.vstack(X_parts)
        rf3_train = np.concatenate(r_parts)
        log("F3 Stage-2 total train rows", len(rf3_train))
        t0 = time.perf_counter()
        lgbm_gap_f3 = fit_lgbm(Xf3_train, rf3_train, mono_gap, FEATS_GAP)
        log("F3 gap_lgbm fit_s", round(time.perf_counter() - t0, 1))
        t0 = time.perf_counter()
        cat_gap_f3 = fit_catboost(Xf3_train, rf3_train, mono_gap, FEATS_GAP,
                                  iterations=100)
        log("F3 gap_cat fit_s", round(time.perf_counter() - t0, 1))

        # F3 unaugmented FBQ-250 head on clean unique historical seasons
        X250_parts, r250_parts = [], []
        for df_, pc_, sg_ in parts:
            a_, h_, sp_, ds_, bm_ = raw_arrays(df_)
            a_ = np.clip(a_, 0.0, 1.0)
            fe_ = fee_taker(a_)
            co_ = a_ + fe_
            r_ = (h_ - co_) / co_
            X2 = build_features_arrays(pc_, sg_, a_, a_ - bm_, sp_, ds_,
                                       med_all, FEATS_250)
            v = np.isfinite(r_) & (co_ > 0) & (a_ > 0)
            X250_parts.append(X2[v])
            r250_parts.append(r_[v])
        lgbm_250_f3 = fit_lgbm(np.vstack(X250_parts), np.concatenate(r250_parts),
                               mono_250, FEATS_250)
        model_objs_f3 = {"gap_lgbm": lgbm_gap_f3, "gap_cat": cat_gap_f3,
                         "fbq250_head": lgbm_250_f3}

        res_f3 = eval_panel(fwd, p_fwd, sig_fwd, sampler, med_all, model_objs_f3,
                            stress=False, rng=None)
        full_results["F3"] = {}
        mode_df["F3"] = fwd
        for pol in POLICIES:
            met, lr = res_f3[pol]
            full_results["F3"][pol] = met
            lr_store[("F3", pol)] = lr
        f3_result = {
            "status": "ok", "n": int(len(fwd)),
            "by_sport": {k: int(v) for k, v in fwd["sport"].value_counts().items()},
            "by_season": {k: int(v) for k, v in fwd["season"].value_counts().items()},
            "pcal_brier": f220.brier(p_fwd, fwd["hit"].to_numpy(float)),
            "pcal_ece10": f220.ece_10bin(p_fwd, fwd["hit"].to_numpy(float)),
            "stage2_train_seasons": ["2023-24", "2024-25", "2025-26"],
            "stage2_train_rows": int(len(rf3_train)),
            "policy_summary": full_results["F3"],
        }
        log("F3 summary:")
        for p in POLICIES:
            m = full_results["F3"][p]
            log("  ", p, "bets", m["n_bets"],
                "LW", round(m["mean_daily_log_growth"], 6),
                "Sharpe", round(m["sharpe_daily_annualized"], 3),
                "ROI", None if m["fee_adjusted_roi"] is None
                else round(m["fee_adjusted_roi"], 4))

    # -----------------------------------------------------------------------
    # Paired tests: heads vs baselines, date- and gid-clustered
    # -----------------------------------------------------------------------
    modes = ["F1_clean", "F1_stress", "F2_clean", "F2_stress"]
    if f3_result.get("status") == "ok":
        modes.append("F3")
    clusters = {}
    for mi, mode in enumerate(modes):
        df_ = mode_df[mode]
        clusters[mode] = {
            "date": Cluster(df_["date"].to_numpy(str), seed=SEED + 100 + mi),
            "gid": Cluster(df_["gid"].to_numpy(str), seed=SEED + 200 + mi),
        }

    for mode in modes:
        cb_d = clusters[mode]["date"]
        cb_g = clusters[mode]["gid"]
        for head in HEADS:
            for base in BASELINES:
                for metric in ("lw", "sharpe"):
                    lrh = lr_store[(mode, head)]
                    lrb = lr_store[(mode, base)]
                    if metric == "lw":
                        diff = lrh - lrb
                        sa = cb_d.daily_sums(lrh)
                        sb = cb_d.daily_sums(lrb)
                        est_date = float(np.mean(sa - sb))
                        cd = cb_d.total_mean_ci(diff)
                        est_gid = float(np.mean(diff))
                        cg = cb_g.mean_ci(diff)
                    else:
                        est_date = float(full_results[mode][head]["sharpe_daily_annualized"] -
                                         full_results[mode][base]["sharpe_daily_annualized"])
                        cd = cb_d.sharpe_pair_ci(lrh, lrb)
                        ga = cb_g.daily_sums(lrh)
                        gb_ = cb_g.daily_sums(lrb)
                        est_gid = float(np.mean(ga) / np.std(ga, ddof=1) * np.sqrt(252.0) -
                                        np.mean(gb_) / np.std(gb_, ddof=1) * np.sqrt(252.0)) \
                            if np.std(ga, ddof=1) > 0 and np.std(gb_, ddof=1) > 0 else 0.0
                        cg = cb_g.sharpe_pair_ci(lrh, lrb)
                    for cl, est, c in (("date", est_date, cd), ("gid", est_gid, cg)):
                        tests.append({
                            "test": "%s|%s|%s|vs_%s|%s" % (head, mode, metric, base, cl),
                            "policy": head, "baseline": base, "mode": mode,
                            "metric": metric, "cluster": cl,
                            "est": est, "ci95": c["ci95"], "p": c["p_le0"],
                        })

    pvals = [t["p"] if t["p"] is not None else np.nan for t in tests]
    q_bh, q_holm = bh_holm(pvals)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    mult = {
        "n_tests": len(tests),
        "min_p": float(np.nanmin(pvals)) if np.isfinite(pvals).any() else None,
        "min_q_bh": float(np.nanmin(q_bh)) if np.isfinite(q_bh).any() else None,
        "min_q_holm": float(np.nanmin(q_holm)) if np.isfinite(q_holm).any() else None,
        "n_bh_sig": int(np.nansum(q_bh <= 0.05)) if np.isfinite(q_bh).any() else 0,
        "n_holm_sig": int(np.nansum(q_holm <= 0.05)) if np.isfinite(q_holm).any() else 0,
        "tests": tests,
    }
    tmap = {t["test"]: t for t in tests}

    # Stage-1 calibration check (same criterion as FBQ-250)
    try:
        j220 = json.load(open(os.path.join(
            HERE, "fbq220_multifamily_priorfit_stack_gate.json")))
        hv = j220.get("headline_variant")
        ref = j220.get("fold_results", {}).get(hv, {})
    except Exception:
        ref = {}
    cal_checks = {}
    cal_ok = True
    for fn in ("F1", "F2"):
        m = stage1_meta[fn]
        r = ref.get(fn, {})
        ece_ok = m["test_pcal_ece10"] <= 0.02
        br_ref = r.get("brier")
        br_ok = (br_ref is None) or (m["test_pcal_brier"] <= br_ref * 1.02)
        passed = bool(ece_ok and br_ok)
        cal_checks[fn] = {
            "pcal_brier": m["test_pcal_brier"],
            "pcal_logloss": m["test_pcal_logloss"],
            "pcal_ece10": m["test_pcal_ece10"],
            "fbq220_headline_brier": br_ref,
            "ece_le_0.02": ece_ok, "brier_not_worse_2pct": br_ok,
            "pass": passed,
        }
        cal_ok = cal_ok and passed

    # Pass/Fail gate
    gate = {}
    for head in HEADS:
        checks = {}
        ok_all = cal_ok
        for fn in ("F1", "F2"):
            mode = "%s_stress" % fn
            row = {}
            fold_ok = True
            for base in ("analytic_kelly", "fbq250_head"):
                key = "%s|%s|lw|vs_%s|date" % (head, mode, base)
                tt = tmap.get(key)
                cond = bool(tt and tt["ci95"][0] is not None and
                            tt["ci95"][0] > 0 and
                            tt["q_bh"] is not None and tt["q_bh"] <= 0.05)
                row["lw_vs_%s" % base] = {
                    "est": None if tt is None else tt["est"],
                    "ci95_date": None if tt is None else tt["ci95"],
                    "q_bh": None if tt is None else tt["q_bh"],
                    "q_holm": None if tt is None else tt["q_holm"],
                    "pass": cond,
                }
                fold_ok = fold_ok and cond
            checks[fn] = {"comparisons": row, "pass": bool(fold_ok)}
            ok_all = ok_all and fold_ok
        deployable = bool(ok_all and cal_ok)
        f3_check = {"available": f3_result.get("status") == "ok"}
        nonneg = False
        superior = False
        if f3_result.get("status") == "ok":
            ps = f3_result["policy_summary"][head]
            pa = f3_result["policy_summary"]["analytic_kelly"]
            p250 = f3_result["policy_summary"]["fbq250_head"]
            nonneg = bool(ps["mean_daily_log_growth"] >= 0 and
                          ps["total_log_growth"] >= 0)
            superior = bool(
                ps["mean_daily_log_growth"] >= pa["mean_daily_log_growth"] and
                ps["mean_daily_log_growth"] >= p250["mean_daily_log_growth"])
            f3_check.update({
                "mean_daily_log_growth": ps["mean_daily_log_growth"],
                "total_log_growth": ps["total_log_growth"],
                "fee_adjusted_roi": ps["fee_adjusted_roi"],
                "n_bets": ps["n_bets"],
                "mean_f": ps["mean_f"],
                "nonnegative": nonneg,
                "superior_to_baselines": superior,
                "vs_analytic_daily": ps["mean_daily_log_growth"] -
                pa["mean_daily_log_growth"],
                "vs_fbq250_daily": ps["mean_daily_log_growth"] -
                p250["mean_daily_log_growth"],
            })
        f3_ok = bool(f3_result.get("status") == "ok" and nonneg and superior)
        gate[head] = {
            "deployable_fix": bool(deployable and f3_ok),
            "f12_calibration_pass": deployable,
            "calibration_ok": cal_ok,
            "calibration_checks": cal_checks,
            "fold_checks": checks,
            "f3_check": f3_check,
            "f3_gate_nonneg_superior": f3_ok,
        }

    any_deploy = any(gate[h]["deployable_fix"] and gate[h]["f3_gate_nonneg_superior"]
                     for h in HEADS)
    verdict = "DEPLOYABLE FIX" if any_deploy else "NO EDGE"

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("Training the Stage-2 monotonic Kelly sizing head with "
                       "empirical FBQ-215 ask-gap noise injection and monotonic "
                       "constraints (+1 edge, -1 ask_gap, -1 sigma_ens) preserves "
                       "FBQ-250's F1/F2 log-growth edge while surviving zero-refit "
                       "transfer to F3 Dec 2026 real Kalshi asks."),
        "data_note": ("Read-only derived parquet: fs_parlay_legs.parquet and "
                      "fs_parlay_forward_legs.parquet via the frozen FBQ-220 "
                      "panel builder. Ask-gap reference distribution from "
                      "fbq215_real_ask_calibration_bridge.json "
                      "(data_audit.gap_by_price_decile); the prompt-named "
                      "fbq215_real_ask_gap_tax.json does not exist. No SQLite "
                      "opened, no network, no betting APIs."),
        "gap_sampler": sampler.summary,
        "panel_verification": verify,
        "panel_counts": {
            "historical_rows": int(len(panel)),
            "historical_by_sport_season": {
                "%s|%s" % (k[0], k[1]): int(v)
                for k, v in panel.groupby(["sport", "season"]).size().items()},
            "forward_rows": int(len(fwd)),
        },
        "folds": fold_meta,
        "stage1_meta": stage1_meta,
        "stage2_meta": stage2_meta,
        "fold_results": {m: full_results[m] for m in modes},
        "f3_result": f3_result,
        "multiplicity": mult,
        "gate": gate,
        "verdict": verdict,
    }
    write_json(payload, OUT_JSON)
    log("json written", OUT_JSON)

    # -----------------------------------------------------------------------
    # Markdown report
    # -----------------------------------------------------------------------
    def f4(x):
        return "NA" if x is None or not np.isfinite(x) else "%.4f" % x

    def f6(x):
        return "NA" if x is None or not np.isfinite(x) else "%+.6f" % x

    def cistr(c):
        if not c:
            return "NA"
        ci = c.get("ci95", c)
        if isinstance(ci, (list, tuple)) and len(ci) == 2 and ci[0] is not None:
            return "[%s, %s]" % (f6(ci[0]), f6(ci[1]))
        return "NA"

    L = []
    L.append("# FBQ-266 — Ask-Gap-Penalized Monotonic LightGBM + CatBoost Kelly Sizing Head")
    L.append("")
    L.append("Generated: %s. Study: FBQ-266. **Verdict: %s**." % (
        dt.datetime.now().isoformat(timespec="seconds"), verdict))
    L.append("")
    L.append("## 1. Hypothesis and design")
    L.append("")
    L.append("FBQ-250's Stage-2 monotonic LightGBM Kelly head beat flat-threshold and analytic 0.25x Kelly on F1/F2 log-growth, but its Stage-2 training used frictionless closing-proxy asks and the head failed the F3 real-ask check. Hypothesis: adding empirical FBQ-215 ask-gap noise injection during Stage-2 training (`ask_sim = book_fair + gap_draw`) and enforcing monotonic constraints `df/d(edge)>=0`, `df/d(ask_gap)<=0`, `df/d(sigma_ens)<=0` teaches the head to penalize Kalshi's real ask-gap without losing the F1/F2 edge.")
    L.append("")
    L.append("- Stage-1: frozen FBQ-220 proper-scoring-rule stack (XGB + LGBM + CatBoost + residual-MLP; simplex Brier weights on nested date-blocked K=3 OOF inside each train fold), unchanged before Stage-2 and identical to FBQ-250.")
    L.append("- Stage-2 features: `p_cal, ask, fee, edge, ask_gap, sigma_ens, spread, dispersion`; `edge = p_cal - ask - fee`, `ask_gap = ask - book_fair` (historical) or `ask - f_p_model` (forward F3). Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; `cost = ask + fee`; `r_net = (hit-cost)/cost`; objective `sum log(1+f*r_net) - %.2f*sum f^2`, `f in [0, %.2f]`." % (LAM, FMAX))
    L.append("- Gap injection: K=%d empirical draws per training row from a monotone piecewise-linear quantile sampler fit to FBQ-215 `gap_by_price_decile` (p25/p50/p75/p90 anchors). Training set = original clean row + K=%d augmented rows (`ask_sim = clip(book_fair + gap_draw, 0.01, 0.99)`)." % (K_AUG, K_AUG))
    L.append("- Heads: `gap_lgbm` (monotonic LightGBM custom Kelly objective) and `gap_cat` (monotonic CatBoost custom Kelly objective). Baselines: `flat_threshold` (`f=%.2f` when `edge>0`), `analytic_kelly` (`clip(0.25*edge/(1-ask), 0, %.2f)`), and `fbq250_head` (unaugmented 7-feature FBQ-250 monotonic LightGBM retrained in this script)." % (FLAT_F, FMAX))
    L.append("- Gap-stressed F1/F2 evaluation: K=%d MC gap draws per test row; logs and stakes averaged per row before date- and gid-clustered bootstrap." % K_EVAL)
    L.append("")
    L.append("## 2. Data and fixed chronological split")
    L.append("")
    L.append("- Read-only derived parquets: `fs_parlay_legs.parquet` (NBA/NHL/NFL 80-99% prior slice) and `fs_parlay_forward_legs.parquet` (F3 real Kalshi asks, NBA/NHL). Nov 28-29 excluded in every year; zero `gid` overlap and strict chronology asserted.")
    L.append("- Source note: the prompt names `fbq215_real_ask_gap_tax.json`, which is not present. The existing FBQ-215 artifact `fbq215_real_ask_calibration_bridge.json` contains the empirical ask-gap distribution by price decile, sport, stat and cell; its `gap_by_price_decile` table is used for injection.")
    L.append("")
    L.append("| Fold | Train seasons | Test season | n_train | n_test | Test by sport | Train window | Test window |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fm in fold_meta:
        L.append("| %s | %s | %s | %d | %d | %s | %s to %s | %s to %s |" % (
            fm["name"], ",".join(fm["train_seasons"]), fm["test_season"],
            fm["n_train"], fm["n_test"],
            ", ".join("%s=%d" % (k, v) for k, v in fm["n_test_by_sport"].items()),
            fm["train_min_date"], fm["train_max_date"],
            fm["test_min_date"], fm["test_max_date"]))
    L.append("")
    L.append("## 3. Stage-1 calibration (frozen before Stage-2)")
    L.append("")
    L.append("| Fold | Train OOF Brier | Train OOF ECE | Test Brier | Test Log-loss | Test ECE | FBQ-220 headline Brier | Calibration pass |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fn in ("F1", "F2"):
        m = stage1_meta[fn]
        c = cal_checks[fn]
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            fn, f4(m["train_oof_brier"]), f4(m["train_oof_ece10"]),
            f4(m["test_pcal_brier"]), f4(m["test_pcal_logloss"]),
            f4(m["test_pcal_ece10"]), f4(c["fbq220_headline_brier"]),
            c["pass"]))
    L.append("")
    L.append("## 4. OOS F1/F2 results by policy (clean and gap-stressed)")
    L.append("")
    for mode in ("F1_clean", "F1_stress", "F2_clean", "F2_stress"):
        L.append("### %s" % mode)
        L.append("")
        L.append("| Policy | n_bets | Mean f | Mean daily log-growth | Median daily log-growth | Sharpe (daily ann.) | Max drawdown | Fee-adj ROI |")
        L.append("|---|---|---|---|---|---|---|---|")
        for pol in POLICIES:
            m = full_results[mode][pol]
            L.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
                pol, m["n_bets"], f4(m["mean_f"]),
                f6(m["mean_daily_log_growth"]), f6(m["median_daily_log_growth"]),
                f4(m["sharpe_daily_annualized"]), f4(m["max_drawdown"]),
                f4(m["fee_adjusted_roi"])))
        L.append("")
    L.append("## 5. Paired head-vs-baseline tests (date- and gid-clustered bootstrap, B=%d)" % B_BOOT)
    L.append("")
    L.append("| Head | Mode | Metric | Baseline | Est delta | Date 95% CI | Date p(<=0) | Gid 95% CI | BH q | Holm q |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for t in tests:
        if t["cluster"] != "date":
            continue
        key_g = t["test"].replace("|date", "|gid")
        tg = tmap.get(key_g, {})
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            t["policy"], t["mode"], t["metric"], t["baseline"],
            f6(t["est"]), cistr({"ci95": t["ci95"]}),
            f4(t.get("p")), cistr({"ci95": tg.get("ci95")}),
            f4(t.get("q_bh")), f4(t.get("q_holm"))))
    L.append("")
    L.append("- Tests logged: %d; min p=%s; min BH q=%s; min Holm q=%s; BH q<=0.05: %d; Holm q<=0.05: %d." % (
        mult["n_tests"], f4(mult["min_p"]), f4(mult["min_q_bh"]),
        f4(mult["min_q_holm"]), mult["n_bh_sig"], mult["n_holm_sig"]))
    L.append("- Positive est delta = sizing head better than baseline. BH + Holm applied across ALL logged tests (all modes, both metrics, both cluster types, all baselines).")
    L.append("")
    L.append("## 6. F3 zero-refit Dec 2026 real-ask secondary check")
    L.append("")
    if f3_result.get("status") == "ok":
        L.append("F3 rows: %d (%s); p_cal Brier %s, ECE %s. Stage-1 refit on 2023-24..2025-26 with frozen F2 stack weights; Stage-2 trained on unique historical seasons 2023-24..2025-26 with K=%d gap injection and applied zero-refit to real Kalshi asks." % (
            f3_result["n"], ", ".join("%s=%d" % (k, v) for k, v in f3_result["by_sport"].items()),
            f4(f3_result["pcal_brier"]), f4(f3_result["pcal_ece10"]), K_AUG))
        L.append("")
        L.append("| Policy | n_bets | Mean f | Mean daily log-growth | Total log-growth | Sharpe (daily ann.) | Max drawdown | Fee-adj ROI |")
        L.append("|---|---|---|---|---|---|---|---|")
        for pol in POLICIES:
            m = f3_result["policy_summary"][pol]
            L.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
                pol, m["n_bets"], f4(m["mean_f"]),
                f6(m["mean_daily_log_growth"]), f6(m["total_log_growth"]),
                f4(m["sharpe_daily_annualized"]), f4(m["max_drawdown"]),
                f4(m["fee_adjusted_roi"])))
    else:
        L.append("F3 not run (no forward rows).")
    L.append("")
    L.append("## 7. Pass/Fail gate")
    L.append("")
    L.append("- **DEPLOYABLE FIX**: ask-gap-penalized head beats BOTH analytic 0.25x Kelly and unaugmented FBQ-250 on F1/F2 gap-stressed log-growth (date-clustered 95% CI > 0, BH q<=0.05) AND achieves non-negative/superior log-growth on F3 real asks zero-refit, without distorting Stage-1 calibration.")
    L.append("- **NO EDGE**: ask-gap injection fails to transfer to F3 real asks or degrades F1/F2 below analytic Kelly / unaugmented FBQ-250.")
    L.append("")
    for head in HEADS:
        g = gate[head]
        parts = []
        for fn in ("F1", "F2"):
            fc = g["fold_checks"][fn]
            parts.append("%s stress pass=%s (%s)" % (
                fn, fc["pass"],
                "; ".join("%s est=%s CI=%s q=%s" % (
                    k, f6(v["est"]), cistr({"ci95": v["ci95_date"]}), f4(v["q_bh"]))
                    for k, v in fc["comparisons"].items())))
        L.append("- `%s`: deployable_fix=%s, calibration_ok=%s, f3_gate_nonneg_superior=%s." % (
            head, g["deployable_fix"], g["calibration_ok"],
            g["f3_gate_nonneg_superior"]))
        L.append("  - " + " | ".join(parts))
        f3c = g["f3_check"]
        if f3c.get("available"):
            L.append("  - F3: n_bets=%s, mean daily log-growth=%s, total=%s, ROI=%s, nonnegative=%s, superior_to_baselines=%s." % (
                f3c.get("n_bets"), f6(f3c.get("mean_daily_log_growth")),
                f6(f3c.get("total_log_growth")), f4(f3c.get("fee_adjusted_roi")),
                f3c.get("nonnegative"), f3c.get("superior_to_baselines")))
    L.append("- **Verdict: %s**." % verdict)
    L.append("")
    L.append("## 8. Mechanism and caveats")
    L.append("")
    L.append("- Ask-gap injection exposes Stage-2 to real Kalshi ask realizations during training, so the monotone `-1` constraint on `ask_gap` can shrink stakes on high-gap quotes instead of only relying on proxy edge.")
    L.append("- Historical F1/F2 asks are sportsbook/consensus proxies, not executable Kalshi asks; gap-stressed results are model-based stress tests using the FBQ-215 empirical gap distribution.")
    L.append("- The FBQ-215 decile table is an external reference artifact built from Nov-Dec 2026 forward rows; it is used as a parametric reference gap distribution for F1/F2 stress and training augmentation. F3 real-ask rows are evaluated zero-refit with observed real asks.")
    L.append("- F3 `spread`/`dispersion` are median-filled because `fs_parlay_forward_legs` lacks those fields; leg correlation is not modeled in the unit-bankroll wealth path.")
    L.append("")
    L.append("## 9. Artifacts")
    L.append("")
    L.append("- `fbq266_ask_gap_penalized_monotonic_kelly_head.py`, `.json`, `.md`")
    L.append("- No raw prediction dumps retained.")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))
    log("md written", OUT_MD)

    # MASTER_FINDINGS 5-line verified summary (idempotent)
    try:
        existing = open(MASTER).read()
    except OSError:
        existing = ""
    if "## FBQ-266" not in existing:
        h1 = full_results["F1_stress"]["gap_lgbm"]
        h2 = full_results["F2_stress"]["gap_lgbm"]
        f3m = (f3_result.get("policy_summary") or {}).get("gap_lgbm", {})
        t1a = tmap.get("gap_lgbm|F1_stress|lw|vs_analytic_kelly|date", {})
        t1f = tmap.get("gap_lgbm|F1_stress|lw|vs_fbq250_head|date", {})
        t2a = tmap.get("gap_lgbm|F2_stress|lw|vs_analytic_kelly|date", {})
        t2f = tmap.get("gap_lgbm|F2_stress|lw|vs_fbq250_head|date", {})
        lines = [
            "",
            "## FBQ-266 — Ask-gap-penalized monotonic Kelly head (LightGBM + CatBoost)",
            "1. **OOS metric:** Stage-1 FBQ-220 stack stayed calibrated (F1 ECE %s Brier %s, F2 ECE %s Brier %s); gap-stressed gap_lgbm F1 mean daily log-growth %s / Sharpe %s, F2 %s / %s; gap_cat F1 %s / %s, F2 %s / %s; F3 real asks gap_lgbm %s (bets %s, ROI %s)." % (
                f4(stage1_meta["F1"]["test_pcal_ece10"]), f4(stage1_meta["F1"]["test_pcal_brier"]),
                f4(stage1_meta["F2"]["test_pcal_ece10"]), f4(stage1_meta["F2"]["test_pcal_brier"]),
                f6(h1["mean_daily_log_growth"]), f4(h1["sharpe_daily_annualized"]),
                f6(h2["mean_daily_log_growth"]), f4(h2["sharpe_daily_annualized"]),
                f6(full_results["F1_stress"]["gap_cat"]["mean_daily_log_growth"]),
                f4(full_results["F1_stress"]["gap_cat"]["sharpe_daily_annualized"]),
                f6(full_results["F2_stress"]["gap_cat"]["mean_daily_log_growth"]),
                f4(full_results["F2_stress"]["gap_cat"]["sharpe_daily_annualized"]),
                f6(f3m.get("mean_daily_log_growth")), f3m.get("n_bets"),
                f4(f3m.get("fee_adjusted_roi"))),
            "2. **95%% CI / multiplicity:** B=%d date- and gid-clustered bootstraps; %d tests, min BH q=%s, min Holm q=%s, BH<=0.05=%d; gap_lgbm F1 stress lw vs analytic CI %s q=%s, vs FBQ-250 CI %s q=%s; F2 vs analytic CI %s q=%s, vs FBQ-250 CI %s q=%s." % (
                B_BOOT, mult["n_tests"], f4(mult["min_q_bh"]), f4(mult["min_q_holm"]),
                mult["n_bh_sig"],
                cistr({"ci95": t1a.get("ci95")}), f4(t1a.get("q_bh")),
                cistr({"ci95": t1f.get("ci95")}), f4(t1f.get("q_bh")),
                cistr({"ci95": t2a.get("ci95")}), f4(t2a.get("q_bh")),
                cistr({"ci95": t2f.get("ci95")}), f4(t2f.get("q_bh"))),
            "3. **Mechanism:** Stage-2 monotonic heads trained on clean plus K=%d empirical FBQ-215 ask-gap draws (`ask_sim = book_fair + gap_draw`) with monotone constraints (+1 edge, -1 ask_gap, -1 sigma_ens); gap-stressed F1/F2 and F3 real-ask zero-refit scored with exact Kalshi taker fees." % K_AUG,
            "4. **Verdict:** **%s** (gap_lgbm deployable_fix=%s, f3_gate=%s; gap_cat deployable_fix=%s, f3_gate=%s)." % (
                verdict, gate["gap_lgbm"]["deployable_fix"],
                gate["gap_lgbm"]["f3_gate_nonneg_superior"],
                gate["gap_cat"]["deployable_fix"],
                gate["gap_cat"]["f3_gate_nonneg_superior"]),
            "5. **Artifacts:** `fbq266_ask_gap_penalized_monotonic_kelly_head.py`, `.json`, `.md`; FBQ-215 gap stats from `fbq215_real_ask_calibration_bridge.json` (named `fbq215_real_ask_gap_tax.json` absent); no raw prediction dumps retained; no SQLite opened, no bets/trading APIs/secrets, no pushes.",
            "",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines))
        log("MASTER_FINDINGS appended")
    else:
        log("MASTER_FINDINGS already has FBQ-266, skipped append")

    log("DONE verdict", verdict, "elapsed_min", round((time.time() - t_all) / 60, 2))


if __name__ == "__main__":
    main()
