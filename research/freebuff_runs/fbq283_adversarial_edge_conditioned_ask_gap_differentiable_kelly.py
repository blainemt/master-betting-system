#!/usr/bin/env python3
"""FBQ-283: Adversarial edge-conditioned ask-gap simulation & direct
differentiable Kelly log-wealth head to fix FBQ-266/267 F3 real-ask collapse.

Research only. Read-only derived parquets via frozen FBQ-220 panel builder;
writes only under research/freebuff_runs/. No SQLite opened, no network,
no betting APIs, no secrets.

Design:
- Stage-1 identical to FBQ-250/266/267 (FBQ-220 stack, nested K=3 date-blocked
  OOF + full-train test preds; F2 Brier stack weights for F3 zero-refit).
- Forensic diagnostic (no F3 refitting for selection): corr/slope of
  (p_hat-p_book) vs (p_ask-p_book), deciles by (p_hat-p_ask) with hit rate,
  mean p_hat/p_ask, gap and flat post-fee ROI. Book = fair (hist) or
  p_prior=f_p_model (F3 forward proxy, as in FBQ-266/267; raw forward
  fair==ask for 99% of rows so no separate book quote exists).
- Stage-2 differentiable fee-adjusted Kelly heads trained strictly on train
  folds under adversarial ask-gap stress:
    gap_sim = g0_draw + gamma*max(0, p_hat-book_fair), gamma in
    {0,0.25,0.50,0.75,1.0}; ask_sim=clip(book+gap_sim,0.01,0.99);
    g0 drawn from frozen FBQ-215 price-decile quantile sampler (FBQ-266).
  Heads per gamma: (a) monotonic LightGBM custom grad/hess Kelly objective
  (+edge,-ask_gap,-sigma), (b) L-BFGS logistic parametric Kelly head,
  (c) PyTorch MLP Kelly head (FBQ-250 code, clean+2 draws, <=300k subsample).
  Mirage cap: veto if (p_hat-p_ask) > e_max, e_max in {0.04,0.06,0.08,0.12,inf}
  applied as a post-head gate; (gamma,e_max) selected per fold by maximum
  mean daily log-wealth on TRAIN panel under gamma_eval=0.75 stress (K=3
  shared draws). Applied zero-refit to test folds and to F3.
- Folds F1 (2023-24->2024-25), F2 (2023-24..2024-25->2025-26), zero gid
  overlap, Nov 28-29 excluded (FBQ-220 builder); F3 Dec-2026 real asks
  secondary zero-refit sanity only. Exact taker fee
  ceil(0.07*p*(1-p)*100)/100 (maker 0.0175 sensitivity for ROI).
  Date- and gid-clustered bootstrap B=1000, BH+Holm over all logged tests.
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
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import spearmanr

import fbq220_multifamily_priorfit_stack_gate as f220
import fbq250_decoupled_monotonic_kelly_selection_head as f250

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-283"
SEED = 2832026
B_BOOT = 1000
FMAX = 0.25
LAM = 0.01
FLAT_F = 0.02
F_INIT_LBFGS = 0.03
K_AUG = 3          # adversarial draws per train row (+clean) [FBQ-266 used 5]
K_EVAL = 3         # stress draws per eval row
GAMMA_GRID = [0.0, 0.25, 0.50, 0.75, 1.0]
EMAX_GRID = [0.04, 0.06, 0.08, 0.12, float("inf")]
GAMMA_EVAL_STRESS = 0.75
TORCH_MAX_ROWS = 300000

OUT_JSON = os.path.join(HERE, "fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.json")
OUT_MD = os.path.join(HERE, "fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
SRC215 = os.path.join(HERE, "fbq215_real_ask_calibration_bridge.json")
SRC266 = os.path.join(HERE, "fbq266_ask_gap_penalized_monotonic_kelly_head.json")
SRC267 = os.path.join(HERE, "fbq267_epistemic_ball_minimax_robust_kelly.json")
WORK = os.path.join(HERE, "fbq283_work")
os.makedirs(WORK, exist_ok=True)
CACHE = os.path.join(WORK, "stage1_cache.npz")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FEATS_GAP = ["p_cal", "ask", "fee", "edge", "ask_gap", "sigma_ens", "spread", "dispersion"]
MONO_GAP = [0] * len(FEATS_GAP)
MONO_GAP[FEATS_GAP.index("edge")] = 1
MONO_GAP[FEATS_GAP.index("ask_gap")] = -1
MONO_GAP[FEATS_GAP.index("sigma_ens")] = -1
PARAM_FEATS = ["edge", "ask_gap", "sigma_ens", "p_cal", "ask"]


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


class GapSampler:
    """Monotone piecewise-linear quantile sampler fit to FBQ-215 gap deciles
    (identical construction to FBQ-266)."""

    def __init__(self, j215):
        dec = sorted(j215["data_audit"]["gap_by_price_decile"], key=lambda x: x["decile"])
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
            p25, p50, p75, p90 = (float(d["p25"]), float(d["p50"]), float(d["p75"]), float(d["p90"]))
            q10 = p25 - (p50 - p25)
            q00 = q10 - (p25 - q10) * (0.10 / 0.15)
            q100 = p90 + (p90 - p75) * (0.10 / 0.15)
            q = np.maximum.accumulate(np.array([q00, q10, p25, p50, p75, p90, q100], float))
            self.qs[i] = q
        self.summary = {"n_deciles": len(dec), "bin_edges": [float(x) for x in self.edges],
                        "quantile_anchors_u": [float(x) for x in self.u],
                        "source": os.path.basename(SRC215),
                        "source_key": "data_audit.gap_by_price_decile"}

    def decile_index(self, x):
        idx = np.searchsorted(self.edges, np.asarray(x, float), side="right") - 1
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

    def draws(self, x, K, rng):
        return np.vstack([self.sample(x, rng) for _ in range(K)])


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


def build_X(p_cal, sigma, ask, gap, spread, disp, med):
    p_cal = np.asarray(p_cal, float)
    ask = np.clip(np.asarray(ask, float), 0.0, 1.0)
    fee = fee_taker(ask)
    edge = p_cal - ask - fee
    cols = {"p_cal": p_cal, "ask": ask, "fee": fee, "edge": edge,
            "ask_gap": np.asarray(gap, float), "sigma_ens": np.asarray(sigma, float),
            "spread": np.abs(np.asarray(spread, float)), "dispersion": np.asarray(disp, float)}
    out = np.empty((len(p_cal), len(FEATS_GAP)), float)
    for j, c in enumerate(FEATS_GAP):
        v = cols[c]
        out[:, j] = np.where(np.isfinite(v), v, med.get(c, 0.0))
    return out


def fit_medians(rows):
    src = {c: [] for c in FEATS_GAP}
    for p_cal, sigma, ask, gap, spread, disp in rows:
        ask = np.asarray(ask, float)
        fee = fee_taker(ask)
        src["p_cal"].append(np.asarray(p_cal, float)); src["ask"].append(ask); src["fee"].append(fee)
        src["edge"].append(np.asarray(p_cal, float) - ask - fee)
        src["ask_gap"].append(np.asarray(gap, float)); src["sigma_ens"].append(np.asarray(sigma, float))
        src["spread"].append(np.abs(np.asarray(spread, float))); src["dispersion"].append(np.asarray(disp, float))
    med = {}
    for c in FEATS_GAP:
        v = np.concatenate(src[c]); v = v[np.isfinite(v)]
        med[c] = float(np.median(v)) if len(v) else 0.0
    return med


def adv_asks(base, p_cal, g0_draws, gamma):
    """ask_sim for each draw row of g0_draws: base+g0+gamma*max(0,p-book)."""
    pos = np.clip(np.asarray(p_cal, float) - np.asarray(base, float), 0.0, None)
    ask_sim = np.clip(np.asarray(base, float)[None, :] + g0_draws + gamma * pos[None, :], 0.01, 0.99)
    return ask_sim


def make_train_Xr(df, p_cal, sigma, med, gamma, g0_draws, include_clean=True):
    ask, hit, spread, disp, base = raw_arrays(df)
    p_cal = np.asarray(p_cal, float); sigma = np.asarray(sigma, float)
    n = len(df)
    ask_list, idx_list = [], []
    if include_clean:
        ask_list.append(np.clip(ask, 0.0, 1.0)); idx_list.append(np.arange(n))
    if g0_draws is not None and len(g0_draws):
        sim = adv_asks(base, p_cal, g0_draws, gamma)
        for k in range(sim.shape[0]):
            ask_list.append(sim[k]); idx_list.append(np.arange(n))
    ask_all = np.concatenate(ask_list); idx_all = np.concatenate(idx_list)
    gap_all = ask_all - base[idx_all]
    X = build_X(p_cal[idx_all], sigma[idx_all], ask_all, gap_all, spread[idx_all], disp[idx_all], med)
    fee = fee_taker(ask_all); cost = ask_all + fee
    r = (hit[idx_all] - cost) / cost
    valid = np.isfinite(r) & np.isfinite(cost) & (cost > 0) & (ask_all > 0)
    return X[valid], r[valid]


def fit_lgbm(X, r, seed):
    z0 = float(logit(f250.F_INIT / f250.FMAX))

    def objective(zs, dataset):
        r_ = np.asarray(dataset.get_label(), float)
        f = f250.FMAX * expit(zs)
        q = np.clip(1.0 + f * r_, 1e-9, None)
        g_f = -r_ / q + 2.0 * LAM * f
        h_f = (r_ ** 2) / (q ** 2) + 2.0 * LAM
        s = expit(zs); dz = f250.FMAX * s * (1.0 - s)
        grad = g_f * dz
        hess = h_f * dz ** 2 + g_f * f250.FMAX * s * (1.0 - s) * (1.0 - 2.0 * s)
        return grad, np.maximum(hess, 1e-6)

    ds = lgb.Dataset(X, label=r, feature_name=list(FEATS_GAP),
                     init_score=np.full(len(r), z0), free_raw_data=True)
    params = {"objective": objective, "learning_rate": 0.05, "num_leaves": 31,
              "min_data_in_leaf": 300, "feature_fraction": 0.9, "bagging_fraction": 0.8,
              "bagging_freq": 1, "verbosity": -1, "seed": seed, "deterministic": True,
              "force_col_wise": True, "monotone_constraints": list(MONO_GAP),
              "monotone_constraints_method": "advanced"}
    model = lgb.train(params, ds, num_boost_round=150)
    return model, z0


def pred_lgbm(mz, X):
    m, z0 = mz
    return f250.FMAX * expit(m.predict(np.asarray(X, float), raw_score=True) + z0)


# ---- L-BFGS logistic parametric Kelly head ----
def param_design(X):
    idx = [FEATS_GAP.index(c) for c in PARAM_FEATS]
    return np.asarray(X, float)[:, idx]


def fit_lbfgs(X, r):
    Z0 = param_design(X)
    mu = np.nanmean(Z0, axis=0); sd = np.nanstd(Z0, axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Z = (Z0 - mu) / sd
    Z = np.hstack([np.ones((len(Z), 1)), Z])
    r = np.asarray(r, float); n = len(r)
    b0 = np.zeros(Z.shape[1]); b0[0] = float(logit(F_INIT_LBFGS / FMAX))
    l2 = 1e-4

    def fg(b):
        z = Z @ b; s = expit(z); f = FMAX * s
        q = np.clip(1.0 + f * r, 1e-9, None)
        loss = -np.mean(np.log(q)) + LAM * np.mean(f ** 2) + l2 * np.sum(b[1:] ** 2)
        df_ = -r / q + 2.0 * LAM * f
        dz = df_ * (FMAX * s * (1.0 - s))
        grad = (Z.T @ dz) / n
        grad[1:] += 2.0 * l2 * b[1:]
        return float(loss), grad

    res = minimize(lambda b: fg(b)[0], b0, jac=lambda b: fg(b)[1], method="L-BFGS-B",
                   options={"maxiter": 200})
    return {"b": res.x, "mu": mu, "sd": sd, "success": bool(res.success), "nit": int(res.nit),
            "loss": float(res.fun)}


def pred_lbfgs(obj, X):
    Z0 = param_design(X)
    Z = (Z0 - obj["mu"]) / obj["sd"]
    Z = np.hstack([np.ones((len(Z), 1)), Z])
    return FMAX * expit(Z @ obj["b"])


def fit_torch_sub(X, r, seed):
    X = np.asarray(X, float); r = np.asarray(r, float)
    m, mu, sd = f250.fit_torch_mlp(X, r, seed=seed)
    return (m, mu, sd)


def pred_torch(obj, X):
    return f250.pred_torch_mlp(obj[0], obj[1], obj[2], X)


# ---- policy evaluation ----
def summarize(df, lr, fmean, profit, act):
    date = df["date"].astype(str).to_numpy()
    u, inv = np.unique(date, return_inverse=True)
    counts = np.bincount(inv, minlength=len(u))
    daily = np.bincount(inv, weights=lr, minlength=len(u))
    daily_nz = daily[counts > 0]
    sharpe = float(daily_nz.mean() / daily_nz.std(ddof=1) * np.sqrt(252.0)) \
        if len(daily_nz) > 1 and daily_nz.std(ddof=1) > 0 else 0.0
    wealth = np.cumprod(1.0 + np.clip(profit, -0.999999, None))
    peak = np.maximum.accumulate(wealth)
    dd = np.where(peak > 0, (peak - wealth) / peak, 0.0)
    stake = float(np.sum(fmean))
    roi = float(np.sum(profit) / stake) if stake > 0 else None
    act_m = act > 0
    return {"n_rows": int(len(lr)), "n_bets": int(round(float(np.sum(act)))),
            "bet_frac": float(np.mean(act)) if len(act) else 0.0,
            "mean_f": float(np.mean(fmean)) if len(fmean) else 0.0,
            "mean_f_active": float(np.mean(fmean[act_m] / np.clip(act[act_m], 1e-9, None))) if act_m.any() else 0.0,
            "total_log_growth": float(np.sum(lr)), "mean_log_growth_per_bet": float(np.mean(lr)) if len(lr) else 0.0,
            "median_log_growth_per_bet": float(np.median(lr)) if len(lr) else 0.0,
            "mean_daily_log_growth": float(np.mean(daily_nz)) if len(daily_nz) else 0.0,
            "median_daily_log_growth": float(np.median(daily_nz)) if len(daily_nz) else 0.0,
            "sharpe_daily_annualized": sharpe, "max_drawdown": float(np.max(dd)) if len(dd) else 0.0,
            "terminal_wealth_multiple": float(wealth[-1]) if len(wealth) else 1.0,
            "min_wealth_multiple": float(np.min(wealth)) if len(wealth) else 1.0,
            "ruin_flag": bool(len(wealth) and (np.min(wealth) < 0.01 or wealth[-1] < 0.01)),
            "fee_adjusted_roi": roi, "total_stake_fraction": stake}


def maker_roi(f, ask, hit):
    f = np.asarray(f, float); ask = np.asarray(ask, float)
    if np.sum(f) <= 0:
        return None
    cost_m = ask + fee_maker(ask)
    r_m = (np.asarray(hit, float) - cost_m) / cost_m
    return float(np.sum(f * r_m) / np.sum(f))


def eval_head(df, p_cal, sigma, med, models, g0_eval, gamma_eval, headline_specs):
    """Evaluate headline_specs: list of (policy_name, kind, gamma, emax).
    kind in {lgbm,lbfgs,torch,analytic,flat}. gamma_eval None => clean asks.
    models: dict gamma -> {'lgbm':mz,'lbfgs':obj,'torch':obj}
    Returns {policy: (metrics, lr, fmean, profit)} averaged over draws."""
    ask0, hit, spread, disp, base = raw_arrays(df)
    p_cal = np.asarray(p_cal, float); sigma = np.asarray(sigma, float)
    n = len(df)
    if gamma_eval is None:
        asks = np.clip(ask0, 0.0, 1.0)[None, :]
    else:
        asks = adv_asks(base, p_cal, g0_eval, gamma_eval)
    K = asks.shape[0]
    acc = {spec[0]: [np.zeros(n) for _ in range(4)] for spec in headline_specs}
    for k in range(K):
        ask = asks[k]; gap = ask - base
        fee = fee_taker(ask); edge_net = p_cal - ask - fee; cost = ask + fee
        r = (hit - cost) / cost
        X = build_X(p_cal, sigma, ask, gap, spread, disp, med)
        fcache = {}
        def base_f(kind, gamma):
            key = (kind, gamma)
            if key not in fcache:
                if kind == "lgbm":
                    fcache[key] = pred_lgbm(models[gamma]["lgbm"], X)
                elif kind == "lbfgs":
                    fcache[key] = pred_lbfgs(models[gamma]["lbfgs"], X)
                elif kind == "torch":
                    fcache[key] = pred_torch(models[gamma]["torch"], X)
                elif kind == "analytic":
                    fcache[key] = np.clip(0.25 * edge_net / np.clip(1.0 - ask, 1e-6, None), 0.0, FMAX)
                elif kind == "flat":
                    fcache[key] = np.where(edge_net > 0, FLAT_F, 0.0)
                else:
                    raise ValueError(kind)
            return fcache[key]
        for name, kind, gamma, emax in headline_specs:
            f = np.clip(np.asarray(base_f(kind, gamma), float), 0.0, FMAX).copy()
            if np.isfinite(emax):
                f = np.where((p_cal - ask) > emax, 0.0, f)
            lr = np.log1p(np.clip(f * r, -0.999999, None))
            a = acc[name]
            a[0] += lr / K; a[1] += f / K; a[2] += (f * r) / K; a[3] += (f > 0).astype(float) / K
    out = {}
    for name, kind, gamma, emax in headline_specs:
        lr, fm, pr, act = acc[name]
        met = summarize(df, lr, fm, pr, act)
        out[name] = (met, lr, fm, pr)
    return out


def grid_eval_clean(df, p_cal, sigma, med, models):
    """All gamma x emax LGBM cells on clean asks: compact metrics + lr/f/profit per cell keyed (gamma,emax)."""
    ask0, hit, spread, disp, base = raw_arrays(df)
    ask = np.clip(ask0, 0.0, 1.0); gap = ask - base
    fee = fee_taker(ask); cost = ask + fee; r = (hit - cost) / cost
    X = build_X(p_cal, sigma, ask, gap, spread, disp, med)
    cells = {}
    for gamma in GAMMA_GRID:
        f0 = np.clip(pred_lgbm(models[gamma]["lgbm"], X), 0.0, FMAX)
        for emax in EMAX_GRID:
            f = f0 if not np.isfinite(emax) else np.where((p_cal - ask) > emax, 0.0, f0)
            lr = np.log1p(np.clip(f * r, -0.999999, None))
            met = summarize(df, lr, f, f * r, (f > 0).astype(float))
            cells[(gamma, emax)] = (met, lr, f, f * r)
    return cells


class Cluster:
    def __init__(self, keys, B=B_BOOT, seed=SEED):
        keys = np.asarray([str(k) for k in keys])
        self.uniq, self.inv = np.unique(keys, return_inverse=True)
        self.nc = len(self.uniq); self.B = B
        rng = np.random.default_rng(seed)
        self.W = rng.integers(0, self.nc, size=(B, self.nc), dtype=np.int32)
        self.counts = np.bincount(self.inv, minlength=self.nc).astype(float)

    def sums(self, vals):
        return np.bincount(self.inv, weights=np.asarray(vals, float), minlength=self.nc)

    def ratio_ci(self, num, den):
        sn = self.sums(num); sd_ = self.sums(den)
        N = self.W @ sn; D = self.W @ sd_
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.where(D > 0, N / D, np.nan)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)], "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def total_mean_ci(self, vals):
        s = self.sums(vals)
        d = (self.W @ s) / self.W.sum(axis=1).astype(float)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)], "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def paired_ratio_diff_ci(self, n1, d1, n0, d0):
        N1 = self.W @ self.sums(n1); D1 = self.W @ self.sums(d1)
        N0 = self.W @ self.sums(n0); D0 = self.W @ self.sums(d0)
        with np.errstate(divide="ignore", invalid="ignore"):
            a = np.where(D1 > 0, N1 / D1, np.nan); b = np.where(D0 > 0, N0 / D0, np.nan)
            dd = a - b
        dd = dd[np.isfinite(dd)]
        if len(dd) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(dd, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)], "p_le0": float((np.sum(dd <= 0) + 1) / (len(dd) + 1))}

    def sharpe_pair_ci(self, a, b, ann=252.0):
        sa = self.sums(a); sb = self.sums(b)
        A = sa[self.W]; Bv = sb[self.W]
        ma = A.mean(axis=1); sda = A.std(axis=1, ddof=1)
        mb = Bv.mean(axis=1); sdb = Bv.std(axis=1, ddof=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.where((sda > 0) & (sdb > 0), (ma / sda - mb / sdb) * np.sqrt(ann), np.nan)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)], "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}


def bh_holm(pvals):
    return f250.bh_holm(pvals)


# ---- diagnostic ----
def diagnostic(df, p_hat, book, label):
    ask, hit, _, _, _ = raw_arrays(df)
    p_hat = np.asarray(p_hat, float); book = np.asarray(book, float)
    ok = np.isfinite(ask) & np.isfinite(hit) & np.isfinite(book) & np.isfinite(p_hat)
    ask, hit, p_hat, book = ask[ok], hit[ok], p_hat[ok], book[ok]
    fee = fee_taker(ask); cost = ask + fee
    e_book = p_hat - book; gap = ask - book; e_ask = p_hat - ask; e_net = p_hat - cost
    pos_book = np.clip(e_book, 0.0, None)
    def ols(x, y):
        A = np.vstack([np.ones(len(x)), x]).T
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        return float(coef[0]), float(coef[1])
    i0, s_book = ols(e_book, gap)
    i1, s_pos = ols(pos_book, gap)
    corr_p = float(np.corrcoef(e_book, gap)[0, 1]) if len(ok) and np.std(e_book) > 0 and np.std(gap) > 0 else None
    corr_s = float(spearmanr(e_book, gap).statistic) if len(ok) else None
    corr_pos = float(np.corrcoef(pos_book, gap)[0, 1]) if np.std(pos_book) > 0 else None
    bet = e_net > 0
    out = {"label": label, "n": int(ok.sum()), "n_bets_edge_net_pos": int(bet.sum()),
           "corr_e_book_gap_pearson": corr_p, "corr_e_book_gap_spearman": corr_s,
           "corr_pos_e_book_gap_pearson": corr_pos,
           "ols_gap_on_e_book": {"intercept": i0, "slope": s_book},
           "ols_gap_on_pos_e_book": {"intercept": i1, "slope": s_pos},
           "mean_p_hat": float(p_hat.mean()), "mean_book": float(book.mean()),
           "mean_ask": float(ask.mean()), "mean_gap": float(gap.mean()),
           "mean_e_book": float(e_book.mean()), "mean_e_ask_raw": float(e_ask.mean()),
           "hit_rate": float(hit.mean()),
           "flat_roi_all": float(np.mean((hit - cost) / cost)),
           "deciles_by_e_ask_raw": [], "deciles_by_e_book": []}
    if bet.sum() > 10:
        out["corr_e_book_gap_bets_only_pearson"] = float(np.corrcoef(e_book[bet], gap[bet])[0, 1]) \
            if np.std(e_book[bet]) > 0 and np.std(gap[bet]) > 0 else None
        out["hit_rate_bets_only"] = float(hit[bet].mean())
        out["flat_roi_bets_only"] = float(np.mean((hit[bet] - cost[bet]) / cost[bet]))
    for key, var in (("deciles_by_e_ask_raw", e_ask), ("deciles_by_e_book", e_book)):
        edges = np.quantile(var, np.linspace(0, 1, 11))
        rows = []
        for i in range(10):
            lo_e, hi_e = edges[i], edges[i + 1]
            m = (var >= lo_e) & (var <= hi_e) if i == 9 else (var >= lo_e) & (var < hi_e)
            if i == 0:
                m = (var >= lo_e) & (var < hi_e) if len(var) else m
            if m.sum() == 0:
                continue
            rows.append({"decile": i, "edge_lo": float(lo_e), "edge_hi": float(hi_e),
                         "n": int(m.sum()), "hit_rate": float(hit[m].mean()),
                         "mean_p_hat": float(p_hat[m].mean()), "mean_ask": float(ask[m].mean()),
                         "mean_book": float(book[m].mean()), "mean_gap_ask_minus_book": float(gap[m].mean()),
                         "mean_e_book": float(e_book[m].mean()), "mean_e_ask_raw": float(e_ask[m].mean()),
                         "flat_roi_post_fee": float(np.mean((hit[m] - cost[m]) / cost[m]))})
        out[key] = rows
    return out


def train_heads(train_parts, med, sampler, tag, seed_base):
    """train_parts: list of (df, p_cal, sigma). Returns models dict gamma->{...}, meta."""
    models = {}
    # shared base gap draws per part (K_AUG) reused across gammas
    part_draws = []
    for df_, pc_, sg_ in train_parts:
        _, _, _, _, base_ = raw_arrays(df_)
        rng = np.random.default_rng(seed_base + 7919 + len(part_draws) * 131)
        part_draws.append(sampler.draws(base_, K_AUG, rng))
    for gi, gamma in enumerate(GAMMA_GRID):
        t0 = time.perf_counter()
        Xs, rs = [], []
        for (df_, pc_, sg_), g0 in zip(train_parts, part_draws):
            Xp, rp = make_train_Xr(df_, pc_, sg_, med, gamma, g0, include_clean=True)
            Xs.append(Xp); rs.append(rp)
        Xall = np.vstack(Xs); rall = np.concatenate(rs)
        log(tag, "gamma", gamma, "train rows", len(rall))
        mz = fit_lgbm(Xall, rall, seed=seed_base + 100 * gi + 7)
        lbf = fit_lbfgs(Xall, rall)
        # torch on clean+2 draws subsample (reuse draws[0:2] via make with subset)
        rng_sub = np.random.default_rng(seed_base + 555 + gi)
        Xs2, rs2 = [], []
        for (df_, pc_, sg_), g0 in zip(train_parts, part_draws):
            Xp, rp = make_train_Xr(df_, pc_, sg_, med, gamma, g0[:2], include_clean=True)
            Xs2.append(Xp); rs2.append(rp)
        Xt = np.vstack(Xs2); rt = np.concatenate(rs2)
        if len(rt) > TORCH_MAX_ROWS:
            idx = rng_sub.choice(len(rt), size=TORCH_MAX_ROWS, replace=False)
            Xt, rt = Xt[idx], rt[idx]
        torch_obj = fit_torch_sub(Xt, rt, seed=seed_base + 900 + gi)
        models[gamma] = {"lgbm": mz, "lbfgs": lbf, "torch": torch_obj}
        log(tag, "gamma", gamma, "fit_s", round(time.perf_counter() - t0, 1),
            "lbfgs_nit", lbf["nit"], "torch_rows", len(rt))
    return models


def select_combo(train_df, p_tr, sig_tr, med, models, sampler, tag):
    """Select (gamma,emax) maximizing train mean daily log-wealth under
    gamma_eval=0.75 stress, K_EVAL shared draws. LGBM head only."""
    _, _, _, _, base = raw_arrays(train_df)
    rng = np.random.default_rng(SEED + 4242)
    g0_eval = sampler.draws(base, K_EVAL, rng)
    specs = []
    for gamma in GAMMA_GRID:
        specs.append((f"g{gamma}_inf", "lgbm", gamma, float("inf")))
    res = eval_head(train_df, p_tr, sig_tr, med, models, g0_eval, GAMMA_EVAL_STRESS, specs)
    # need per-emax: recompute via grid over stress draws manually using eval_head per emax would retrain preds;
    # instead evaluate each emax spec (cheap-ish: predictions repeated but ok, K=3)
    specs_all = []
    for gamma in GAMMA_GRID:
        for emax in EMAX_GRID:
            specs_all.append((f"g{gamma}_e{emax}", "lgbm", gamma, emax))
    res_all = eval_head(train_df, p_tr, sig_tr, med, models, g0_eval, GAMMA_EVAL_STRESS, specs_all)
    table = []
    best = None
    for gamma in GAMMA_GRID:
        for emax in EMAX_GRID:
            met = res_all[f"g{gamma}_e{emax}"][0]
            row = {"gamma": gamma, "emax": (None if not np.isfinite(emax) else float(emax)),
                   "mean_daily_log_growth": met["mean_daily_log_growth"],
                   "total_log_growth": met["total_log_growth"],
                   "fee_adjusted_roi": met["fee_adjusted_roi"], "n_bets": met["n_bets"],
                   "sharpe_daily_annualized": met["sharpe_daily_annualized"]}
            table.append(row)
            key = (met["mean_daily_log_growth"], -gamma, emax if np.isfinite(emax) else 1e9)
            if best is None or key > best[0]:
                best = (key, gamma, emax)
    log(tag, "selected gamma", best[1], "emax", best[2], "train_stress_dailyLW", best[0][0])
    return best[1], best[2], table


def specs_for(gamma_sel, emax_sel):
    inf = float("inf")
    return [
        ("adv_lgbm_sel", "lgbm", gamma_sel, emax_sel),
        ("adv_lgbm_g0_inf", "lgbm", 0.0, inf),
        ("adv_lgbm_g0_emaxsel", "lgbm", 0.0, emax_sel),
        ("adv_lgbm_sel_inf", "lgbm", gamma_sel, inf),
        ("lbfgs_sel", "lbfgs", gamma_sel, emax_sel),
        ("torch_sel", "torch", gamma_sel, emax_sel),
        ("torch_g05_inf", "torch", 0.50, inf),
        ("analytic_kelly", "analytic", 0.0, inf),
        ("analytic_emaxsel", "analytic", 0.0, emax_sel),
        ("flat_threshold", "flat", 0.0, inf),
    ]


def main():
    t_all = time.time()
    j215 = json.load(open(SRC215))
    sampler = GapSampler(j215)
    log("FBQ-215 gap sampler deciles", sampler.summary["n_deciles"])
    try:
        j266 = json.load(open(SRC266)); j267 = json.load(open(SRC267))
        ref266 = j266.get("f3_result", {}).get("policy_summary", {}).get("gap_lgbm", {})
        ref267 = j267.get("f3_result", {}).get("policy_summary", {}).get("robust_closed_k0.25", {})
        refs = {"fbq266_gap_lgbm_f3_roi": ref266.get("fee_adjusted_roi"),
                "fbq266_gap_lgbm_f3_total_lw": ref266.get("total_log_growth"),
                "fbq267_robust_k025_f3_roi": ref267.get("fee_adjusted_roi"),
                "fbq267_robust_k025_f3_total_lw": ref267.get("total_log_growth")}
    except Exception as e:
        refs = {"error": str(e)}

    panel, fwd, verify = f220.build_panels()
    panel = panel.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    fwd = fwd.sort_values(["date", "gid"]).reset_index(drop=True)
    log("panel hist", len(panel), "fwd", len(fwd))

    fold_panels, fold_meta = {}, []
    for f in FOLDS:
        tr = panel[panel["season"].isin(f["train"])].copy().reset_index(drop=True)
        te = panel[panel["season"] == f["test"]].copy().reset_index(drop=True)
        assert len(tr) > 0 and len(te) > 0
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap " + f["name"]
        assert str(tr["date"].max()) < str(te["date"].min()), "lookahead " + f["name"]
        bad = tr["date"].astype(str).str[5:10].isin(["11-28", "11-29"]) | te["date"].astype(str).str[5:10].isin(["11-28", "11-29"])
        assert not bad.any(), "nov28-29 leak " + f["name"]
        fold_panels[f["name"]] = (tr, te)
        fold_meta.append({"name": f["name"], "train_seasons": f["train"], "test_season": f["test"],
                          "n_train": int(len(tr)), "n_test": int(len(te)),
                          "train_min_date": str(tr["date"].min()), "train_max_date": str(tr["date"].max()),
                          "test_min_date": str(te["date"].min()), "test_max_date": str(te["date"].max()),
                          "n_test_by_sport": {k: int(v) for k, v in te["sport"].value_counts().items()},
                          "gid_overlap": 0})

    # ---- Stage-1 (cached) ----
    cache_keys = ["p_oof_F1", "sig_oof_F1", "p_te_F1", "sig_te_F1", "p_oof_F2", "sig_oof_F2",
                  "p_te_F2", "sig_te_F2", "p_fwd", "sig_fwd"]
    stage1 = {}
    stage1_meta = {}
    if os.path.exists(CACHE):
        z = np.load(CACHE)
        if all(k in z for k in cache_keys) and len(z["p_te_F1"]) == len(fold_panels["F1"][1]) \
                and len(z["p_te_F2"]) == len(fold_panels["F2"][1]) and len(z["p_fwd"]) == len(fwd) \
                and len(z["p_oof_F1"]) == len(fold_panels["F1"][0]) and len(z["p_oof_F2"]) == len(fold_panels["F2"][0]):
            for k in cache_keys:
                stage1[k] = z[k]
            # recompute metas cheaply from cached preds
            for fn in ("F1", "F2"):
                tr, te = fold_panels[fn]
                stage1_meta[fn] = {"fold": fn, "n_train": int(len(tr)), "n_test": int(len(te)),
                                   "test_pcal_brier": f220.brier(stage1[f"p_te_{fn}"], te["hit"].to_numpy(float)),
                                   "test_pcal_logloss": f220.logloss(stage1[f"p_te_{fn}"], te["hit"].to_numpy(float)),
                                   "test_pcal_ece10": f220.ece_10bin(stage1[f"p_te_{fn}"], te["hit"].to_numpy(float)),
                                   "train_oof_brier": f220.brier(stage1[f"p_oof_{fn}"], tr["hit"].to_numpy(float)),
                                   "train_oof_logloss": f220.logloss(stage1[f"p_oof_{fn}"], tr["hit"].to_numpy(float)),
                                   "train_oof_ece10": f220.ece_10bin(stage1[f"p_oof_{fn}"], tr["hit"].to_numpy(float)),
                                   "test_sigma_mean": float(stage1[f"sig_te_{fn}"].mean()),
                                   "train_oof_sigma_mean": float(np.nanmean(stage1[f"sig_oof_{fn}"])),
                                   "cached": True}
            log("stage1 cache loaded")
    if not stage1:
        lam_by_fold = {}
        for f in FOLDS:
            fn = f["name"]; tr, te = fold_panels[fn]
            p_oof, sig_oof, p_te, sig_te, lam, meta = f250.stage1_fold(tr, te, fn)
            stage1[f"p_oof_{fn}"] = p_oof; stage1[f"sig_oof_{fn}"] = sig_oof
            stage1[f"p_te_{fn}"] = p_te; stage1[f"sig_te_{fn}"] = sig_te
            stage1_meta[fn] = meta; lam_by_fold[fn] = lam
        lam_all = lam_by_fold["F2"]
        preds_fwd, _ = f220.fit_families(panel, fwd, seed=f250.SEED)
        Pfwd = np.column_stack([preds_fwd[fam] for fam in f220.FAMILIES])
        stage1["p_fwd"] = f220.clip_prob(Pfwd @ lam_all)
        stage1["sig_fwd"] = Pfwd.std(axis=1, ddof=0)
        np.savez_compressed(CACHE, **stage1)
        log("stage1 cache saved", CACHE)
    # stack weights for record (from meta if present else refit metas above lack weights; reload from 266 json)
    try:
        j266b = json.load(open(SRC266))
        for fn in ("F1", "F2"):
            if "stack_weights_brier" not in stage1_meta.get(fn, {}):
                stage1_meta[fn]["stack_weights_brier"] = j266b["stage1_meta"][fn].get("stack_weights_brier")
    except Exception:
        pass

    # ---- Forensic diagnostic ----
    log("forensic diagnostic...")
    diags = {}
    for fn in ("F1", "F2"):
        tr, te = fold_panels[fn]
        _, _, _, _, base_te = raw_arrays(te)
        diags[f"{fn}_test"] = diagnostic(te, stage1[f"p_te_{fn}"], base_te, f"{fn} test (book=fair)")
    _, _, _, _, base_fwd = raw_arrays(fwd)
    diags["F3_fwd"] = diagnostic(fwd, stage1["p_fwd"], base_fwd, "F3 Dec2026 real asks (book=p_prior=f_p_model proxy)")
    for s in fwd["sport"].unique():
        m = (fwd["sport"] == s).to_numpy()
        sub = fwd.loc[m].reset_index(drop=True)
        diags[f"F3_{s}"] = diagnostic(sub, stage1["p_fwd"][m], base_fwd[m], f"F3 {s} only")
    with open(os.path.join(WORK, "diagnostic_partial.json"), "w") as fh:
        json.dump(clean(diags), fh, indent=2)
    d3 = diags["F3_fwd"]
    log("F3 corr e_book,gap", d3["corr_e_book_gap_pearson"], "slope pos", d3["ols_gap_on_pos_e_book"]["slope"],
        "flatROI all", d3["flat_roi_all"])

    # ---- Per-fold adversarial heads + selection + OOS eval ----
    fold_results = {}      # mode -> policy -> metrics (+maker roi)
    lr_store = {}          # (mode,policy) -> (lr,f,profit)
    mode_df = {}
    selection = {}
    grid_clean = {}        # fold -> {(gamma,emax): metrics}
    grid_store = {}        # (fold,gamma,emax) -> (lr,f,profit)
    for fi, f in enumerate(FOLDS):
        fn = f["name"]; tr, te = fold_panels[fn]
        p_oof, sig_oof = stage1[f"p_oof_{fn}"], stage1[f"sig_oof_{fn}"]
        p_te, sig_te = stage1[f"p_te_{fn}"], stage1[f"sig_te_{fn}"]
        a_tr, _, sp_tr, ds_tr, b_tr = raw_arrays(tr)
        med = fit_medians([(p_oof, sig_oof, a_tr, a_tr - b_tr, sp_tr, ds_tr)])
        models = train_heads([(tr, p_oof, sig_oof)], med, sampler, fn, SEED + 1000 * fi)
        gamma_sel, emax_sel, sel_table = select_combo(tr, p_oof, sig_oof, med, models, sampler, fn + "_train")
        selection[fn] = {"gamma": gamma_sel, "emax": (None if not np.isfinite(emax_sel) else float(emax_sel)),
                         "table_train_stress075": sel_table, "medians": med}
        specs = specs_for(gamma_sel, emax_sel)
        # clean test
        res_clean = eval_head(te, p_te, sig_te, med, models, None, None, specs)
        # stress test gamma_eval=0.75 shared draws
        _, _, _, _, base_te = raw_arrays(te)
        rng_eval = np.random.default_rng(SEED + 2000 + fi)
        g0_eval = sampler.draws(base_te, K_EVAL, rng_eval)
        res_stress = eval_head(te, p_te, sig_te, med, models, g0_eval, GAMMA_EVAL_STRESS, specs)
        for mode, res in ((f"{fn}_clean", res_clean), (f"{fn}_stress075", res_stress)):
            fold_results[mode] = {}; mode_df[mode] = te
            for name, kind, gamma, emax in specs:
                met, lr, fm, pr = res[name]
                met = dict(met)
                if mode.endswith("_clean"):
                    ask_te, hit_te, *_ = raw_arrays(te)
                    met["roi_maker_clean"] = maker_roi(fm, ask_te, hit_te)
                fold_results[mode][name] = met
                lr_store[(mode, name)] = (lr, fm, pr)
            log(mode, {p: (round(fold_results[mode][p]["mean_daily_log_growth"], 5),
                           None if fold_results[mode][p]["fee_adjusted_roi"] is None else round(fold_results[mode][p]["fee_adjusted_roi"], 4))
                       for p in fold_results[mode]})
        cells = grid_eval_clean(te, p_te, sig_te, med, models)
        grid_clean[fn] = {}
        for (gamma, emax), (met, lr, fm, pr) in cells.items():
            key = f"g{gamma}_e{emax}"
            grid_clean[fn][key] = met
            grid_store[(fn, gamma, emax)] = (lr, fm, pr)
        # keep models for F2-selection reuse? F3 heads retrained on all-hist below; free memory implicit

    # ---- F3 zero-refit: heads trained on all historical seasons ----
    log("F3 all-hist Stage-2 training...")
    parts = []
    for key, which, pk, sk in (("F1", "tr", "p_oof_F1", "sig_oof_F1"),
                               ("F1", "te", "p_te_F1", "sig_te_F1"),
                               ("F2", "te", "p_te_F2", "sig_te_F2")):
        d_tr, d_te = fold_panels[key]
        parts.append((d_tr if which == "tr" else d_te, stage1[pk], stage1[sk]))
    med_rows = []
    for df_, pc_, sg_ in parts:
        a_, _, sp_, ds_, bm_ = raw_arrays(df_)
        med_rows.append((pc_, sg_, a_, a_ - bm_, sp_, ds_))
    med_all = fit_medians(med_rows)
    models_f3 = train_heads(parts, med_all, sampler, "F3all", SEED + 9000)
    # selection on all-hist assembled panel under stress075
    hist_all = pd.concat([p[0] for p in parts], ignore_index=True)
    p_hist = np.concatenate([p[1] for p in parts]); sig_hist = np.concatenate([p[2] for p in parts])
    gamma_f3, emax_f3, sel_f3_table = select_combo(hist_all, p_hist, sig_hist, med_all, models_f3, sampler, "F3all_train")
    selection["F3all"] = {"gamma": gamma_f3, "emax": (None if not np.isfinite(emax_f3) else float(emax_f3)),
                          "table_train_stress075": sel_f3_table, "medians": med_all}
    # F2-selected combo (strictly prior-fold selection) as sensitivity
    gamma_f2sel = selection["F2"]["gamma"]
    emax_f2sel = selection["F2"]["emax"]
    emax_f2sel_v = float(emax_f2sel) if emax_f2sel is not None else float("inf")
    specs_f3 = specs_for(gamma_f3, emax_f3)
    specs_f3.append(("adv_lgbm_f2selcombo", "lgbm", gamma_f2sel, emax_f2sel_v))
    res_f3 = eval_head(fwd, stage1["p_fwd"], stage1["sig_fwd"], med_all, models_f3, None, None, specs_f3)
    fold_results["F3_clean"] = {}; mode_df["F3_clean"] = fwd
    ask_fwd, hit_fwd, *_ = raw_arrays(fwd)
    for name, kind, gamma, emax in specs_f3:
        met, lr, fm, pr = res_f3[name]
        met = dict(met); met["roi_maker_clean"] = maker_roi(fm, ask_fwd, hit_fwd)
        fold_results["F3_clean"][name] = met
        lr_store[("F3_clean", name)] = (lr, fm, pr)
    log("F3_clean", {p: (round(fold_results["F3_clean"][p]["mean_daily_log_growth"], 5),
                          None if fold_results["F3_clean"][p]["fee_adjusted_roi"] is None else round(fold_results["F3_clean"][p]["fee_adjusted_roi"], 4))
                     for p in fold_results["F3_clean"]})
    cells_f3 = grid_eval_clean(fwd, stage1["p_fwd"], stage1["sig_fwd"], med_all, models_f3)
    grid_clean["F3"] = {}
    for (gamma, emax), (met, lr, fm, pr) in cells_f3.items():
        grid_clean["F3"][f"g{gamma}_e{emax}"] = met
        grid_store[("F3", gamma, emax)] = (lr, fm, pr)
    f3_result = {"status": "ok", "n": int(len(fwd)),
                 "by_sport": {k: int(v) for k, v in fwd["sport"].value_counts().items()},
                 "by_season": {k: int(v) for k, v in fwd["season"].value_counts().items()},
                 "pcal_brier": f220.brier(stage1["p_fwd"], fwd["hit"].to_numpy(float)),
                 "pcal_ece10": f220.ece_10bin(stage1["p_fwd"], fwd["hit"].to_numpy(float)),
                 "stage2_train_seasons": ["2023-24", "2024-25", "2025-26"],
                 "selected_gamma": gamma_f3, "selected_emax": (None if not np.isfinite(emax_f3) else float(emax_f3)),
                 "f2_selected_gamma": gamma_f2sel, "f2_selected_emax": emax_f2sel,
                 "policy_summary": fold_results["F3_clean"]}

    # ---- Bootstrap tests + multiplicity ----
    log("bootstrap tests...")
    modes_all = ["F1_clean", "F1_stress075", "F2_clean", "F2_stress075", "F3_clean"]
    clusters = {}
    for mi, mode in enumerate(modes_all):
        df_ = mode_df[mode]
        clusters[mode] = {"date": Cluster(df_["date"].to_numpy(str), seed=SEED + 100 + mi),
                          "gid": Cluster(df_["gid"].to_numpy(str), seed=SEED + 200 + mi)}
    tests = []

    def add_single(mode, policy):
        lr, fm, pr = lr_store[(mode, policy)]
        for clname in ("date", "gid"):
            cb = clusters[mode][clname]
            c_roi = cb.ratio_ci(pr, fm)
            tests.append({"test": f"{policy}|{mode}|roi_gt0|{clname}", "policy": policy, "mode": mode,
                          "metric": "roi", "cluster": clname, "est": fold_results[mode][policy]["fee_adjusted_roi"],
                          "ci95": c_roi["ci95"], "p": c_roi["p_le0"]})
            c_lw = cb.total_mean_ci(lr)
            tests.append({"test": f"{policy}|{mode}|lw_gt0|{clname}", "policy": policy, "mode": mode,
                          "metric": "lw", "cluster": clname, "est": fold_results[mode][policy]["mean_daily_log_growth"],
                          "ci95": c_lw["ci95"], "p": c_lw["p_le0"]})

    headline_policies = ["adv_lgbm_sel", "adv_lgbm_g0_inf", "lbfgs_sel", "torch_sel", "analytic_kelly", "flat_threshold"]
    for mode in modes_all:
        for pol in headline_policies:
            if (mode, pol) in lr_store:
                add_single(mode, pol)
    # F3 extra policies single tests (date+gid roi/lw) for sel_inf / f2selcombo
    for pol in ("adv_lgbm_sel_inf", "adv_lgbm_f2selcombo", "analytic_emaxsel"):
        if ("F3_clean", pol) in lr_store:
            add_single("F3_clean", pol)
    # paired tests F1/F2
    for mode in ("F1_clean", "F1_stress075", "F2_clean", "F2_stress075"):
        for pol, base in (("adv_lgbm_sel", "analytic_kelly"), ("adv_lgbm_sel", "adv_lgbm_g0_inf"),
                          ("adv_lgbm_sel", "flat_threshold"), ("lbfgs_sel", "analytic_kelly"),
                          ("torch_sel", "analytic_kelly")):
            lrh, _, _ = lr_store[(mode, pol)]; lrb, _, _ = lr_store[(mode, base)]
            diff = lrh - lrb
            for clname in ("date", "gid"):
                cb = clusters[mode][clname]
                c = cb.total_mean_ci(diff)
                est = float(np.mean(cb.sums(diff))) if clname == "date" else float(np.mean(diff))
                tests.append({"test": f"{pol}|{mode}|lw|vs_{base}|{clname}", "policy": pol, "baseline": base,
                              "mode": mode, "metric": "lw", "cluster": clname, "est": est,
                              "ci95": c["ci95"], "p": c["p_le0"]})
            cd = clusters[mode]["date"].sharpe_pair_ci(lrh, lrb)
            est_s = float(fold_results[mode][pol]["sharpe_daily_annualized"] - fold_results[mode][base]["sharpe_daily_annualized"])
            tests.append({"test": f"{pol}|{mode}|sharpe|vs_{base}|date", "policy": pol, "baseline": base,
                          "mode": mode, "metric": "sharpe", "cluster": "date", "est": est_s,
                          "ci95": cd["ci95"], "p": cd["p_le0"]})
    # F3 paired ROI improvement sel vs g0 (date+gid)
    for clname in ("date", "gid"):
        cb = clusters["F3_clean"][clname]
        _, fm1, pr1 = lr_store[("F3_clean", "adv_lgbm_sel")]
        _, fm0, pr0 = lr_store[("F3_clean", "adv_lgbm_g0_inf")]
        c = cb.paired_ratio_diff_ci(pr1, fm1, pr0, fm0)
        roi1 = fold_results["F3_clean"]["adv_lgbm_sel"]["fee_adjusted_roi"]
        roi0 = fold_results["F3_clean"]["adv_lgbm_g0_inf"]["fee_adjusted_roi"]
        tests.append({"test": f"adv_lgbm_sel|F3_clean|roi|vs_adv_lgbm_g0_inf|{clname}", "policy": "adv_lgbm_sel",
                      "baseline": "adv_lgbm_g0_inf", "mode": "F3_clean", "metric": "roi",
                      "cluster": clname, "est": float(roi1 - roi0), "ci95": c["ci95"], "p": c["p_le0"]})
    # grid clean ROI>0 date tests (all gamma x emax x F1/F2/F3)
    for fn in ("F1", "F2", "F3"):
        mode = f"{fn}_clean"
        cb = clusters[mode]["date"]
        for gamma in GAMMA_GRID:
            for emax in EMAX_GRID:
                lr, fm, pr = grid_store[(fn, gamma, emax)]
                c = cb.ratio_ci(pr, fm)
                key = f"g{gamma}_e{emax}"
                tests.append({"test": f"grid_{key}|{mode}|roi_gt0|date", "policy": f"grid_{key}",
                              "mode": mode, "metric": "roi", "cluster": "date",
                              "est": grid_clean[fn][key]["fee_adjusted_roi"],
                              "ci95": c["ci95"], "p": c["p_le0"]})

    pvals = [t["p"] if t["p"] is not None else np.nan for t in tests]
    q_bh, q_holm = bh_holm(pvals)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    tmap = {t["test"]: t for t in tests}
    mult = {"n_tests": len(tests),
            "min_p": float(np.nanmin(pvals)) if np.isfinite(pvals).any() else None,
            "min_q_bh": float(np.nanmin(q_bh)) if np.isfinite(q_bh).any() else None,
            "min_q_holm": float(np.nanmin(q_holm)) if np.isfinite(q_holm).any() else None,
            "n_bh_sig": int(np.nansum(q_bh <= 0.05)) if np.isfinite(q_bh).any() else 0,
            "n_holm_sig": int(np.nansum(q_holm <= 0.05)) if np.isfinite(q_holm).any() else 0,
            "tests": tests}

    def get_test(name):
        return tmap.get(name)

    # ---- Gates ----
    def sel_pass_fold(fn):
        out = {}
        for metric in ("roi", "lw"):
            tt = get_test(f"adv_lgbm_sel|{fn}_clean|{metric}_gt0|date")
            out[metric] = {"est": None if tt is None else tt["est"],
                           "ci95_date": None if tt is None else tt["ci95"],
                           "q_bh": None if tt is None else tt["q_bh"],
                           "q_holm": None if tt is None else tt["q_holm"],
                           "p": None if tt is None else tt["p"],
                           "pass": bool(tt and tt["ci95"][0] is not None and tt["ci95"][0] > 0
                                        and tt["q_bh"] is not None and tt["q_bh"] <= 0.05)}
        ts = get_test(f"adv_lgbm_sel|{fn}_stress075|lw_gt0|date")
        out["stress_lw"] = {"est": None if ts is None else ts["est"], "ci95_date": None if ts is None else ts["ci95"],
                            "q_bh": None if ts is None else ts["q_bh"],
                            "pass": bool(ts and ts["ci95"][0] is not None and ts["ci95"][0] > 0)}
        out["pass_all"] = bool(out["roi"]["pass"] and out["lw"]["pass"] and out["stress_lw"]["pass"])
        return out

    f12 = {fn: sel_pass_fold(fn) for fn in ("F1", "F2")}
    f3_roi_test = get_test("adv_lgbm_sel|F3_clean|roi_gt0|date")
    f3_roi = fold_results["F3_clean"]["adv_lgbm_sel"]["fee_adjusted_roi"]
    f3_g0_roi = fold_results["F3_clean"]["adv_lgbm_g0_inf"]["fee_adjusted_roi"]
    f3_diff_test = get_test("adv_lgbm_sel|F3_clean|roi|vs_adv_lgbm_g0_inf|date")
    f3_roi_ci_pos = bool(f3_roi_test and f3_roi_test["ci95"][0] is not None and f3_roi_test["ci95"][0] > 0)
    improve_bps = None if (f3_roi is None or f3_g0_roi is None) else float((f3_roi - f3_g0_roi) * 10000.0)
    improve_pass = bool(improve_bps is not None and improve_bps >= 150.0 and f3_diff_test
                        and f3_diff_test["ci95"][0] is not None and f3_diff_test["ci95"][0] > 0)
    f3_nonneg = bool(f3_roi is not None and f3_roi >= 0.0)
    # Sharpe degradation (stressed, sel vs g0 point estimates)
    sharpe_checks = {}
    sharpe_ok = True
    for fn in ("F1", "F2"):
        s_sel = fold_results[f"{fn}_stress075"]["adv_lgbm_sel"]["sharpe_daily_annualized"]
        s_g0 = fold_results[f"{fn}_stress075"]["adv_lgbm_g0_inf"]["sharpe_daily_annualized"]
        s_an = fold_results[f"{fn}_stress075"]["analytic_kelly"]["sharpe_daily_annualized"]
        ok = bool(s_sel >= s_g0)
        sharpe_ok = sharpe_ok and ok
        sharpe_checks[fn] = {"sel_stress_sharpe": s_sel, "g0_stress_sharpe": s_g0,
                             "analytic_stress_sharpe": s_an, "not_degraded_vs_g0": ok}
    edge_pass = bool(f12["F1"]["pass_all"] and f12["F2"]["pass_all"] and f3_roi_ci_pos)
    deployable = bool((f3_nonneg or improve_pass) and sharpe_ok)
    # NO EDGE across train-selected settings: F3 sel + F2-combo negative?
    f3_f2combo_roi = fold_results["F3_clean"].get("adv_lgbm_f2selcombo", {}).get("fee_adjusted_roi")
    grid_f3_rois = [v["fee_adjusted_roi"] for v in grid_clean["F3"].values() if v["fee_adjusted_roi"] is not None]
    gate = {"F1": f12["F1"], "F2": f12["F2"],
            "f3": {"selected_roi": f3_roi, "selected_roi_date_test": f3_roi_test,
                   "g0_roi": f3_g0_roi, "improvement_bps_vs_g0": improve_bps,
                   "improvement_test": f3_diff_test, "improve_150bps_ci_pos": improve_pass,
                   "nonnegative": f3_nonneg, "roi_date_ci_gt0": f3_roi_ci_pos,
                   "f2combo_roi": f3_f2combo_roi,
                   "grid_f3_roi_min": float(np.min(grid_f3_rois)) if grid_f3_rois else None,
                   "grid_f3_roi_max": float(np.max(grid_f3_rois)) if grid_f3_rois else None,
                   "grid_f3_n_positive_roi": int(sum(1 for x in grid_f3_rois if x > 0))},
            "sharpe_stress_checks": sharpe_checks, "sharpe_not_degraded_vs_g0": bool(sharpe_ok),
            "EDGE": edge_pass, "DEPLOYABLE_FIX": deployable}
    if edge_pass:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("Adversarial edge-dependent ask-gap stress (gap_sim=gap_0+gamma*max(0,p_hat-book_fair)) "
                       "plus a mirage-edge cap (veto if p_hat-p_ask>e_max) in a direct differentiable "
                       "fee-adjusted Kelly log-wealth head eliminates the FBQ-266/267 F3 real-ask collapse "
                       "while preserving F1/F2 log-growth."),
        "data_note": ("Read-only derived parquets fs_parlay_legs.parquet / fs_parlay_forward_legs.parquet via "
                      "frozen FBQ-220 builder; FBQ-215 gap sampler; FBQ-266/267 reference ROIs loaded from their "
                      "JSONs. No SQLite opened (odds_hist.db not needed), no network, no betting APIs."),
        "design": {"K_AUG": K_AUG, "K_EVAL": K_EVAL, "gamma_grid": GAMMA_GRID,
                   "emax_grid": [None if not np.isfinite(x) else float(x) for x in EMAX_GRID],
                   "gamma_eval_stress": GAMMA_EVAL_STRESS, "f_max": FMAX, "lambda": LAM, "flat_f": FLAT_F,
                   "selection_rule": "per fold argmax train mean daily log-wealth under gamma_eval=0.75 stress (LGBM head)",
                   "heads": "monotonic LightGBM custom Kelly + L-BFGS logistic parametric + PyTorch MLP (clean+2 draws, <=300k rows subsample)"},
        "reference_prior_f3": refs,
        "panel_verification": verify,
        "panel_counts": {"historical_rows": int(len(panel)),
                         "historical_by_sport_season": {f"{k[0]}|{k[1]}": int(v) for k, v in panel.groupby(["sport", "season"]).size().items()},
                         "forward_rows": int(len(fwd))},
        "folds": fold_meta,
        "stage1_meta": stage1_meta,
        "diagnostic": diags,
        "selection": selection,
        "fold_results": fold_results,
        "grid_clean": grid_clean,
        "f3_result": f3_result,
        "multiplicity": mult,
        "gate": gate,
        "verdict": verdict,
        "elapsed_min": round((time.time() - t_all) / 60.0, 1),
    }
    write_json(payload, OUT_JSON)
    log("json written", OUT_JSON, "verdict", verdict)

    # ---- Markdown ----
    def f4(x):
        return "NA" if x is None or not np.isfinite(x) else "%.4f" % x

    def f6(x):
        return "NA" if x is None or not np.isfinite(x) else "%+.6f" % x

    def pct(x):
        return "NA" if x is None or not np.isfinite(x) else "%.2f%%" % (100.0 * x)

    def cistr(c):
        if not c:
            return "NA"
        ci = c.get("ci95", c) if isinstance(c, dict) else c
        if isinstance(ci, (list, tuple)) and len(ci) == 2 and ci[0] is not None:
            return "[%s, %s]" % (f6(ci[0]), f6(ci[1]))
        return "NA"

    L = []
    L.append("# FBQ-283 — Adversarial Edge-Conditioned Ask-Gap Simulation & Direct Differentiable Kelly Log-Wealth Head")
    L.append("")
    L.append("Generated: %s. Study: FBQ-283. **Verdict: %s**." % (dt.datetime.now().isoformat(timespec="seconds"), verdict))
    L.append("")
    L.append("## 1. Hypothesis and design")
    L.append("")
    L.append("FBQ-266 (edge-independent empirical ask-gap injection, `ask_sim=book_fair+gap_draw`) and FBQ-267 (epistemic-ball minimax Kelly) both collapsed on zero-refit Dec-2026 real Kalshi asks (FBQ-266 gap_lgbm F3 ROI %s, total log-growth %s; FBQ-267 robust k=0.25 F3 ROI %s). Hypothesis: the real ask-gap is adversarially correlated with apparent model edge, so training under edge-proportional gap stress `gap_sim = g0 + gamma*max(0, p_hat-book_fair)`, gamma in {0,0.25,0.50,0.75,1.0}, plus a mirage cap `veto if p_hat-p_ask > e_max`, e_max in {0.04,0.06,0.08,0.12,inf}, fixes the collapse without losing F1/F2 log-growth." % (pct(refs.get("fbq266_gap_lgbm_f3_roi")), f6(refs.get("fbq266_gap_lgbm_f3_total_lw")), pct(refs.get("fbq267_robust_k025_f3_roi"))))
    L.append("")
    L.append("- Stage-1 frozen FBQ-220/250 stack (nested K=3 date-blocked OOF, Brier simplex weights; F2 weights for F3), identical to FBQ-266/267. Stage-1 predictions cached in `fbq283_work/stage1_cache.npz` (reused on rerun; no prediction dumps retained beyond this cache).")
    L.append("- Stage-2 differentiable fee-adjusted Kelly heads maximize `sum log(1+f*r_net)-%.2f*sum f^2`, `f in [0,%.2f]`, `cost=ask+exact taker fee`, `r_net=(hit-cost)/cost`. Heads per gamma: monotonic LightGBM custom grad/hess (+edge, -ask_gap, -sigma_ens; 150 rounds), L-BFGS logistic parametric head, PyTorch MLP head (FBQ-250 code; clean+2 adversarial draws, deterministic subsample <=%d rows). Training rows per gamma: clean + K=%d adversarial draws sharing the same base FBQ-215 gap draws across gammas (FBQ-266 used K=5; K=3 here for compute parity across the gamma grid)." % (LAM, FMAX, TORCH_MAX_ROWS, K_AUG))
    L.append("- (gamma, e_max) selected **per fold strictly on train folds**: argmax train mean daily log-wealth under gamma_eval=0.75 stress (K=%d shared draws, LGBM head). The same rule on the all-historical panel selects the F3 combo; the F2-selected combo applied to F3 heads is reported as a sensitivity. F3 real asks are never used for fitting or selection (diagnostic slope/deciles are reported only)." % K_EVAL)
    L.append("- Evaluation: F1/F2 clean (actual book asks) and adversarial stress gamma_eval=0.75 (K=%d draws averaged per row); F3 zero-refit real Kalshi asks (Dec-2026 panel, NBA/NHL). Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; maker-fee ROI (`ceil(0.0175*...)`) reported as sensitivity on clean/F3. Date- and gid-clustered bootstrap B=%d; BH+Holm across all logged tests (headline single + paired + full gamma x e_max clean grid ROI tests)." % (K_EVAL, B_BOOT))
    L.append("")
    L.append("## 2. Data and fixed split")
    L.append("")
    L.append("Read-only derived parquets via the frozen FBQ-220 builder (NBA/NHL/NFL 80-99% prior slice; forward NBA/NHL real asks). Nov 28-29 excluded; zero gid overlap and strict chronology asserted in-script. Book-fair proxy: historical `fair`; F3 `p_prior=f_p_model` (raw forward `fair==ask` on 99.1% of rows, so no independent book quote exists — same convention as FBQ-266/267).")
    L.append("")
    L.append("| Fold | Train | Test | n_train | n_test | Test by sport |")
    L.append("|---|---|---|---|---|---|")
    for fm in fold_meta:
        L.append("| %s | %s | %s | %d | %d | %s |" % (fm["name"], ",".join(fm["train_seasons"]), fm["test_season"], fm["n_train"], fm["n_test"], ", ".join("%s=%d" % (k, v) for k, v in fm["n_test_by_sport"].items())))
    L.append("")
    L.append("Stage-1 calibration: " + "; ".join("%s test Brier %s ECE %s" % (fn, f4(stage1_meta[fn]["test_pcal_brier"]), f4(stage1_meta[fn]["test_pcal_ece10"])) for fn in ("F1", "F2")) +
             "; F3 Brier %s ECE %s (n=%d)." % (f4(f3_result["pcal_brier"]), f4(f3_result["pcal_ece10"]), f3_result["n"]))
    L.append("")
    L.append("## 3. Forensic diagnostic (no F3 refitting)")
    L.append("")
    L.append("Definitions: `e_book=p_hat-p_book`, `gap=p_ask-p_book`, `e_ask=p_hat-p_ask`. OLS slopes are of gap on e_book (and on max(0,e_book)).")
    L.append("")
    L.append("| Panel | n | Pearson corr(e_book,gap) | Spearman | OLS slope gap~e_book | OLS slope gap~max(0,e_book) | Mean e_book | Mean gap | Flat ROI (all rows) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for key in ("F1_test", "F2_test", "F3_fwd", "F3_NBA", "F3_NHL"):
        d = diags.get(key)
        if d:
            L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                key, d["n"], f4(d["corr_e_book_gap_pearson"]), f4(d["corr_e_book_gap_spearman"]),
                f4(d["ols_gap_on_e_book"]["slope"]), f4(d["ols_gap_on_pos_e_book"]["slope"]),
                f6(d["mean_e_book"]), f6(d["mean_gap"]), pct(d["flat_roi_all"])))
    L.append("")
    L.append("Interpretation must respect the book proxy difference (hist `fair` vs F3 prior-model proxy): the F3 slope/correlation measures how the real ask sits relative to the prior model when the stacked model disagrees with that prior, not a pure stale-quote effect. Full decile tables are in the JSON (`diagnostic`). Key F3 deciles by apparent edge `p_hat-p_ask`:")
    L.append("")
    L.append("| Decile (p_hat-p_ask) | n | Hit rate | Mean p_hat | Mean p_ask | Mean gap (ask-book) | Mean e_book | Flat post-fee ROI |")
    L.append("|---|---|---|---|---|---|---|---|")
    for row in diags["F3_fwd"]["deciles_by_e_ask_raw"]:
        L.append("| %d | %d | %s | %s | %s | %s | %s | %s |" % (row["decile"], row["n"], f4(row["hit_rate"]), f4(row["mean_p_hat"]), f4(row["mean_ask"]), f6(row["mean_gap_ask_minus_book"]), f6(row["mean_e_book"]), pct(row["flat_roi_post_fee"])))
    L.append("")
    L.append("F3 bets-only (p_hat>cost, n=%d): hit rate %s vs mean p_hat %s; flat ROI %s. See JSON for deciles by e_book and per-sport splits." % (
        diags["F3_fwd"]["n_bets_edge_net_pos"], f4(diags["F3_fwd"].get("hit_rate_bets_only")), f4(diags["F3_fwd"]["mean_p_hat"]), pct(diags["F3_fwd"].get("flat_roi_bets_only"))))
    L.append("")
    L.append("## 4. Train-fold selection (gamma, e_max)")
    L.append("")
    L.append("| Scope | gamma | e_max | Train stressed mean daily log-wealth of selected cell |")
    L.append("|---|---|---|---|")
    for scope in ("F1", "F2", "F3all"):
        s = selection[scope]
        best_row = max(s["table_train_stress075"], key=lambda r: r["mean_daily_log_growth"])
        L.append("| %s | %s | %s | %s |" % (scope, s["gamma"], "inf" if s["emax"] is None else s["emax"], f6(best_row["mean_daily_log_growth"])))
    L.append("")
    L.append("Caveat: selection evaluates Stage-2 heads on their own training rows (Stage-1 OOF predictions, adversarially re-priced asks), mirroring FBQ-267's train-OOF tuning of k; it is train-only but in-sample at Stage-2 level. Full 25-cell selection tables are in the JSON.")
    L.append("")
    L.append("## 5. OOS F1/F2 results (selected adversarial head vs baselines)")
    L.append("")
    for mode in ("F1_clean", "F1_stress075", "F2_clean", "F2_stress075"):
        L.append("### %s" % mode)
        L.append("")
        L.append("| Policy | n_bets | Mean f | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI |")
        L.append("|---|---|---|---|---|---|---|")
        for pol in ("adv_lgbm_sel", "adv_lgbm_g0_inf", "lbfgs_sel", "torch_sel", "analytic_kelly", "flat_threshold"):
            m = fold_results[mode][pol]
            L.append("| %s | %d | %s | %s | %s | %s | %s |" % (pol, m["n_bets"], f4(m["mean_f"]), f6(m["mean_daily_log_growth"]), f4(m["sharpe_daily_annualized"]), pct(m["fee_adjusted_roi"]), pct(m.get("roi_maker_clean"))))
        L.append("")
    L.append("## 6. F3 zero-refit Dec-2026 real-ask check (secondary)")
    L.append("")
    L.append("F3 rows %d (%s). Selected (all-hist train): gamma=%s, e_max=%s. F2-selected combo on F3 heads: gamma=%s, e_max=%s, ROI %s." % (
        f3_result["n"], ", ".join("%s=%d" % (k, v) for k, v in f3_result["by_sport"].items()),
        gamma_f3, "inf" if not np.isfinite(emax_f3) else emax_f3, gamma_f2sel,
        "inf" if emax_f2sel is None else emax_f2sel, pct(f3_f2combo_roi)))
    L.append("")
    L.append("| Policy | n_bets | Mean f | Mean daily LW | Total LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI |")
    L.append("|---|---|---|---|---|---|---|---|")
    for pol in ("adv_lgbm_sel", "adv_lgbm_f2selcombo", "adv_lgbm_g0_inf", "lbfgs_sel", "torch_sel", "analytic_kelly", "flat_threshold"):
        m = fold_results["F3_clean"][pol]
        L.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (pol, m["n_bets"], f4(m["mean_f"]), f6(m["mean_daily_log_growth"]), f6(m["total_log_growth"]), f4(m["sharpe_daily_annualized"]), pct(m["fee_adjusted_roi"]), pct(m.get("roi_maker_clean"))))
    L.append("")
    L.append("Full clean gamma x e_max grid on F3 (diagnostic only, never used for selection): ROI range %s to %s; %d/25 cells with positive point ROI. Best cell: %s. See JSON `grid_clean.F3` and date-clustered ROI tests in `multiplicity.tests` (prefix `grid_`)." % (
        pct(gate["f3"]["grid_f3_roi_min"]), pct(gate["f3"]["grid_f3_roi_max"]), gate["f3"]["grid_f3_n_positive_roi"],
        max(grid_clean["F3"].items(), key=lambda kv: (kv[1]["fee_adjusted_roi"] if kv[1]["fee_adjusted_roi"] is not None else -9))[0]))
    L.append("")
    L.append("## 7. Inference and multiplicity")
    L.append("")
    L.append("- Tests logged: %d (headline ROI/LW>0 date+gid, paired LW/Sharpe vs baselines, F3 paired ROI improvement, and 75 clean-grid ROI date tests). Min p=%s, min BH q=%s, min Holm q=%s; BH q<=0.05: %d; Holm q<=0.05: %d." % (
        mult["n_tests"], f4(mult["min_p"]), f4(mult["min_q_bh"]), f4(mult["min_q_holm"]), mult["n_bh_sig"], mult["n_holm_sig"]))
    L.append("- Selected-head clean tests: " + "; ".join(
        "%s ROI est %s dateCI %s BHq %s pass=%s; LW est %s BHq %s pass=%s" % (
            fn, pct(f12[fn]["roi"]["est"]), cistr({"ci95": f12[fn]["roi"]["ci95_date"]}), f4(f12[fn]["roi"]["q_bh"]), f12[fn]["roi"]["pass"],
            f6(f12[fn]["lw"]["est"]), f4(f12[fn]["lw"]["q_bh"]), f12[fn]["lw"]["pass"]) for fn in ("F1", "F2")))
    L.append("- F3 selected ROI %s, date CI %s (CI>0: %s). Improvement vs gamma=0 head: %+0.1f bps, paired date CI %s (pass>=150bps & CI>0: %s)." % (
        pct(f3_roi), cistr(f3_roi_test or {}), f3_roi_ci_pos, improve_bps if improve_bps is not None else float("nan"), cistr(f3_diff_test or {}), improve_pass))
    L.append("- Gap-stressed Sharpe (selected vs gamma=0): " + "; ".join(
        "%s sel %s vs g0 %s (not degraded: %s)" % (fn, f4(sharpe_checks[fn]["sel_stress_sharpe"]), f4(sharpe_checks[fn]["g0_stress_sharpe"]), sharpe_checks[fn]["not_degraded_vs_g0"]) for fn in ("F1", "F2")) + ".")
    L.append("")
    L.append("## 8. Pass/Fail gate")
    L.append("")
    L.append("- **EDGE**: selected head positive OOS ROI & log-growth in F1 and F2 (BH q<=0.05, date CI>0, incl. stressed LW) AND positive F3 ROI with date CI>0 → %s." % edge_pass)
    L.append("- **DEPLOYABLE FIX**: F3 ROI >= 0%% OR improvement >= +150 bps vs gamma=0 with paired date CI>0, without degrading F1/F2 stressed Sharpe vs gamma=0 → %s." % deployable)
    L.append("- **NO EDGE**: F3 ROI remains negative across train-selected settings (selected %s; F2-combo %s; gamma=0 %s)." % (pct(f3_roi), pct(f3_f2combo_roi), pct(f3_g0_roi)))
    L.append("- **Verdict: %s**." % verdict)
    L.append("")
    L.append("## 9. Mechanism and caveats")
    L.append("")
    L.append("- The adversarial term widens simulated asks exactly where the model disagrees with the book, teaching all three differentiable heads to shrink stakes on mirage edges; the e_max veto additionally zeroes the largest apparent edges. Whether this transfers depends on the diagnostic slope in §3 and on F3 hit rates by edge decile (top apparent-edge deciles must not be systematically over-optimistic hits).")
    L.append("- F3 is a secondary zero-refit sanity check on 5,055 legs (21 dates); primary evidence is the full-season F1/F2 walk-forward. Stage-2 selection is train-only but Stage-2-in-sample (see §4). K_AUG=3 (vs FBQ-266's 5) and the torch subsample are compute adaptations disclosed here; gamma=0 LGBM here is therefore an FBQ-266-style comparator, not an exact replication.")
    L.append("- Book-proxy asymmetry (hist `fair` vs F3 prior) limits causal interpretation of the F3 slope. Maker ROI is a fee sensitivity only (no fill/adverse-selection model). No SQLite was opened; narrower `odds_hist.db` checks were unnecessary for this derived-panel study.")
    L.append("")
    L.append("## 10. Artifacts")
    L.append("")
    L.append("- Script: `fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.py`; metrics: `fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.json`; this report: `fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.md`. Cache: `fbq283_work/stage1_cache.npz`, `fbq283_work/diagnostic_partial.json`. No raw prediction dumps retained, no bets/APIs/secrets, no git commit/push by this worker.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log("md written", OUT_MD)

    # ---- MASTER_FINDINGS (5-line verified summary) ----
    lines = []
    lines.append("")
    lines.append("## FBQ-283 — Adversarial edge-conditioned ask-gap differentiable Kelly (2026-12-23): verdict=%s" % verdict)
    lines.append("1. Verdict **%s**; EDGE=%s, DEPLOYABLE_FIX=%s; selected F1 gamma=%s e_max=%s, F2 gamma=%s e_max=%s, F3(all-hist) gamma=%s e_max=%s (train-only selection under gamma_eval=0.75 stress); tests=%d BH<=0.05=%d Holm<=0.05=%d." % (
        verdict, edge_pass, deployable, selection["F1"]["gamma"], selection["F1"]["emax"], selection["F2"]["gamma"], selection["F2"]["emax"], selection["F3all"]["gamma"], selection["F3all"]["emax"], mult["n_tests"], mult["n_bh_sig"], mult["n_holm_sig"]))
    lines.append("2. Diagnostic (no F3 refit): F3 corr(p_hat-p_book,p_ask-p_book)=%s, OLS slope on max(0,e_book)=%s (F1 %s/%s, F2 %s/%s); F3 flat ROI all %s, bets-only %s; full deciles in JSON." % (
        f4(d3["corr_e_book_gap_pearson"]), f4(d3["ols_gap_on_pos_e_book"]["slope"]),
        f4(diags["F1_test"]["corr_e_book_gap_pearson"]), f4(diags["F1_test"]["ols_gap_on_pos_e_book"]["slope"]),
        f4(diags["F2_test"]["corr_e_book_gap_pearson"]), f4(diags["F2_test"]["ols_gap_on_pos_e_book"]["slope"]),
        pct(d3["flat_roi_all"]), pct(d3.get("flat_roi_bets_only"))))
    lines.append("3. OOS selected head: F1 clean ROI %s LW/day %s; F2 clean ROI %s LW/day %s (BH ROI q %s/%s); stressed Sharpe sel vs gamma0 F1 %s/%s, F2 %s/%s." % (
        pct(fold_results["F1_clean"]["adv_lgbm_sel"]["fee_adjusted_roi"]), f6(fold_results["F1_clean"]["adv_lgbm_sel"]["mean_daily_log_growth"]),
        pct(fold_results["F2_clean"]["adv_lgbm_sel"]["fee_adjusted_roi"]), f6(fold_results["F2_clean"]["adv_lgbm_sel"]["mean_daily_log_growth"]),
        f4(f12["F1"]["roi"]["q_bh"]), f4(f12["F2"]["roi"]["q_bh"]),
        f4(sharpe_checks["F1"]["sel_stress_sharpe"]), f4(sharpe_checks["F1"]["g0_stress_sharpe"]),
        f4(sharpe_checks["F2"]["sel_stress_sharpe"]), f4(sharpe_checks["F2"]["g0_stress_sharpe"])))
    lines.append("4. F3 zero-refit real asks (n=5055): selected ROI %s (date CI %s), gamma0 ROI %s, improvement %+0.0f bps (paired date CI %s), F2-combo ROI %s; FBQ-266/267 refs %s/%s; grid F3 ROI range %s..%s (%d/25 positive)." % (
        pct(f3_roi), cistr(f3_roi_test or {}), pct(f3_g0_roi), improve_bps if improve_bps is not None else 0.0,
        cistr(f3_diff_test or {}), pct(f3_f2combo_roi), pct(refs.get("fbq266_gap_lgbm_f3_roi")), pct(refs.get("fbq267_robust_k025_f3_roi")),
        pct(gate["f3"]["grid_f3_roi_min"]), pct(gate["f3"]["grid_f3_roi_max"]), gate["f3"]["grid_f3_n_positive_roi"]))
    lines.append("5. Artifacts: `fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.py/.json/.md`; cache `fbq283_work/stage1_cache.npz`; B=1000 date+gid CIs, BH+Holm over %d tests, exact taker/maker fees; no SQLite opened, no bets/APIs/secrets/commits." % mult["n_tests"])
    with open(MASTER, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("MASTER_FINDINGS appended")
    log("DONE verdict", verdict, "elapsed_min", round((time.time() - t_all) / 60.0, 1))


if __name__ == "__main__":
    main()
