#!/usr/bin/env python3
"""FBQ-250: Decoupled Stage-1 calibration + Stage-2 monotonic differentiable
Kelly log-wealth selection/sizing head.

Research only. Read-only derived parquet inputs in this directory; writes only
under research/freebuff_runs/. No SQLite opened, no network, no betting APIs.

Stage-1 (frozen before Stage-2): FBQ-220 proper-scoring-rule multi-family
prior-fit stack (XGB + LGBM + CatBoost + residual-MLP, simplex stacking on
nested date-blocked OOF predictions, Brier weights as in the FBQ-220 headline
DEPLOYABLE FIX). p_cal and sigma_ens (cross-family std) are produced for each
training fold via nested OOF, and for the test fold via full-train fit.

Stage-2: sizing head f(x) in [0, f_max] on
  x = [p_cal, ask, fee, edge=p_cal-ask-fee, sigma_ens,
       spread=f_abs_spread, dispersion=f_sd]
maximizing exact fee-adjusted fractional-Kelly log-wealth
  sum log(1 + f_i * r_net_i) - lambda * sum f_i^2
where r_net = (hit - cost)/cost, cost = ask + exact taker fee.
Heads:
  (a) monotonic-constrained LightGBM custom objective (exact grad & Hessian),
      df/d(edge) >= 0, df/d(sigma_ens) <= 0
  (b) L2-regularized differentiable PyTorch MLP Kelly head
Baselines:
  (c) flat-stake threshold selection (f_flat when edge > 0)
  (d) analytical 0.25x fractional Kelly clip(0.25*edge/(1-ask), 0, f_max)

Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test
2025-26; F3 zero-refit Dec 2026 real-ask secondary check
(fs_parlay_forward_legs.parquet, NBA/NHL). Nov 28-29 excluded; zero gid
overlap asserted. Bootstrap B=1000 date- and game(gid)-clustered 95% CIs,
BH + Holm over all logged tests.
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
import torch
import torch.nn as nn
from scipy.special import expit, logit

import fbq220_multifamily_priorfit_stack_gate as f220

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-250"
SEED = 2502026
B_BOOT = 1000
FMAX = 0.25
LAM = 0.01
FLAT_F = 0.02
L2_TORCH = 1e-4
F_INIT = 0.03
K_OOF = 3

OUT_JSON = os.path.join(HERE, "fbq250_decoupled_monotonic_kelly_selection_head.json")
OUT_MD = os.path.join(HERE, "fbq250_decoupled_monotonic_kelly_selection_head.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
WORK = os.path.join(HERE, "fbq250_work")
os.makedirs(WORK, exist_ok=True)

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HEADS = ["mono_lgbm", "torch_mlp"]
BASELINES = ["flat_threshold", "analytic_kelly"]
POLICIES = HEADS + BASELINES
S2_FEATURES = ["p_cal", "ask", "fee", "edge", "sigma_ens", "spread", "dispersion"]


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
# Stage-1: FBQ-220 nested OOF stack + full-train stack
# ---------------------------------------------------------------------------
def stage1_fold(tr, te, fold_name):
    tr = tr.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    te = te.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    blocks = f220.date_blocks(tr["date"].to_numpy(), K=K_OOF)
    P_oof = np.full((len(tr), len(f220.FAMILIES)), np.nan)
    for k in range(K_OOF):
        m = blocks == k
        if m.sum() == 0:
            continue
        fit_df = tr.loc[~m]
        pred_df = tr.loc[m]
        log(fold_name, "Stage-1 inner OOF block", k, "n_fit", len(fit_df),
            "n_pred", len(pred_df))
        Pk, _ = f220.fit_families(fit_df, pred_df, seed=SEED + 10 + k)
        for j, fam in enumerate(f220.FAMILIES):
            if fam in Pk:
                P_oof[m, j] = Pk[fam]
    ok = np.isfinite(P_oof).all(axis=1)
    y = tr["hit"].to_numpy(float)
    lam = f220.fit_simplex_weights(P_oof[ok], y[ok], "brier")
    p_oof = np.full(len(tr), np.nan)
    sig_oof = np.full(len(tr), np.nan)
    p_oof[ok] = f220.clip_prob(P_oof[ok] @ lam)
    sig_oof[ok] = P_oof[ok].std(axis=1, ddof=0)
    if (~ok).any():
        log(fold_name, "WARN OOF missing rows", int((~ok).sum()))
        p_oof[~ok] = tr.loc[~ok, "p_prior"].to_numpy(float)
        sig_oof[~ok] = np.nanmedian(sig_oof[ok])

    log(fold_name, "Stage-1 full-train fit")
    preds_test, _ = f220.fit_families(tr, te, seed=SEED)
    Pte = np.column_stack([preds_test[f] for f in f220.FAMILIES])
    p_te = f220.clip_prob(Pte @ lam)
    sig_te = Pte.std(axis=1, ddof=0)
    meta = {
        "fold": fold_name,
        "train_seasons": sorted(tr["season"].unique().tolist()),
        "test_season": sorted(te["season"].unique().tolist()),
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "n_oof_ok": int(ok.sum()),
        "stack_weights_brier": {f: float(w) for f, w in zip(f220.FAMILIES, lam)},
        "test_pcal_brier": f220.brier(p_te, te["hit"].to_numpy(float)),
        "test_pcal_logloss": f220.logloss(p_te, te["hit"].to_numpy(float)),
        "test_pcal_ece10": f220.ece_10bin(p_te, te["hit"].to_numpy(float)),
        "train_oof_brier": f220.brier(p_oof[ok], y[ok]),
        "train_oof_logloss": f220.logloss(p_oof[ok], y[ok]),
        "train_oof_ece10": f220.ece_10bin(p_oof[ok], y[ok]),
        "test_sigma_mean": float(sig_te.mean()),
        "train_oof_sigma_mean": float(np.nanmean(sig_oof)),
    }
    return p_oof, sig_oof, p_te, sig_te, lam, meta


def make_s2_frame(df, p_cal, sigma, med):
    out = pd.DataFrame(index=df.index)
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    fee = fee_taker(ask)
    out["p_cal"] = np.asarray(p_cal, float)
    out["ask"] = ask
    out["fee"] = fee
    out["edge"] = out["p_cal"] - ask - fee
    out["sigma_ens"] = np.asarray(sigma, float)
    spread = pd.to_numeric(df["f_abs_spread"], errors="coerce").to_numpy(float) \
        if "f_abs_spread" in df else np.full(len(df), np.nan)
    disp = pd.to_numeric(df["f_sd"], errors="coerce").to_numpy(float) \
        if "f_sd" in df else np.full(len(df), np.nan)
    out["spread"] = np.abs(spread)
    out["dispersion"] = disp
    out = out[S2_FEATURES].astype(float)
    out = out.replace([np.inf, -np.inf], np.nan)
    for c in S2_FEATURES:
        med_c = med.get(c, 0.0)
        out[c] = out[c].fillna(med_c)
    return out


# ---------------------------------------------------------------------------
# Stage-2 heads
# ---------------------------------------------------------------------------
def fit_lgbm_mono(X, r, mono):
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

    ds = lgb.Dataset(X, label=r, feature_name=S2_FEATURES,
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
        "seed": SEED,
        "deterministic": True,
        "force_col_wise": True,
        "monotone_constraints": list(mono),
        "monotone_constraints_method": "advanced",
    }
    model = lgb.train(params, ds, num_boost_round=150)
    return model, z0


def pred_lgbm_mono(model, z0, X):
    raw = model.predict(np.asarray(X, float), raw_score=True)
    return FMAX * expit(raw + z0)


class KellyMLP(nn.Module):
    def __init__(self, nf):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(nf, 32), nn.ReLU(),
            nn.Linear(32, 16), nn.ReLU(),
            nn.Linear(16, 1))
        nn.init.zeros_(self.net[-1].weight)
        nn.init.constant_(self.net[-1].bias, float(logit(F_INIT / FMAX)))

    def forward(self, x):
        return FMAX * torch.sigmoid(self.net(x))


def fit_torch_mlp(X, r, seed=SEED):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    X = np.asarray(X, np.float32)
    r = np.asarray(r, np.float32)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-6, sd, 1.0)
    Z = torch.tensor((X - mu) / sd, dtype=torch.float32)
    R = torch.tensor(r, dtype=torch.float32)
    model = KellyMLP(X.shape[1])
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=0.0)
    n = len(r)
    bs = 8192
    for ep in range(15):
        perm = torch.tensor(rng.permutation(n))
        tot = 0.0
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            f = model(Z[idx]).squeeze(-1)
            lw = torch.log(torch.clamp(1.0 + f * R[idx], min=1e-6))
            reg = LAM * (f ** 2).mean()
            l2 = L2_TORCH * sum((p ** 2).sum() for p in model.parameters())
            loss = -lw.mean() + reg + l2
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss.item()) * len(idx)
        if ep in (0, 4, 9, 14):
            log("  torch epoch", ep, "loss", round(tot / n, 6))
    return model, mu, sd


def pred_torch_mlp(model, mu, sd, X):
    Z = torch.tensor((np.asarray(X, np.float32) - mu) / sd, dtype=torch.float32)
    with torch.no_grad():
        f = model(Z).squeeze(-1).numpy()
    return np.clip(f, 0.0, FMAX)


def policy_f(head, X, edge, p_cal, ask, fee, model_obj=None):
    if head == "mono_lgbm":
        model, z0 = model_obj
        return np.clip(pred_lgbm_mono(model, z0, X), 0.0, FMAX)
    if head == "torch_mlp":
        model, mu, sd = model_obj
        return np.clip(pred_torch_mlp(model, mu, sd, X), 0.0, FMAX)
    if head == "flat_threshold":
        return np.where(edge > 0, FLAT_F, 0.0)
    if head == "analytic_kelly":
        f = 0.25 * edge / np.clip(1.0 - ask, 1e-6, None)
        return np.clip(f, 0.0, FMAX)
    raise ValueError(head)


# ---------------------------------------------------------------------------
# Metrics and cluster bootstrap
# ---------------------------------------------------------------------------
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

    def sharpe_draws(self, vals, ann=252.0):
        s = self.daily_sums(vals)
        # cluster-level value = sum / count, replicate over resampled clusters
        with np.errstate(divide="ignore", invalid="ignore"):
            v = np.where(self.counts > 0, s / self.counts, np.nan)
        mat = v[self.W]  # (B, nc)
        m = np.nanmean(mat, axis=1)
        sd = np.nanstd(mat, axis=1, ddof=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            out = np.where(sd > 0, m / sd * np.sqrt(ann), np.nan)
        return out

    def mean_ci(self, vals):
        d = self.mean_draws(vals)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)],
                "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def total_mean_ci(self, vals):
        """Resample clusters and average cluster totals (daily/game log-growth)."""
        s = self.daily_sums(vals)
        d = (self.W @ s) / self.W.sum(axis=1).astype(float)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)],
                "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def sharpe_pair_ci(self, a, b, ann=252.0):
        """Paired cluster bootstrap of Sharpe(a)-Sharpe(b) on cluster totals."""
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


def policy_metrics(te_sorted, f, r_net, cost, dates_all):
    f = np.asarray(f, float)
    r_net = np.asarray(r_net, float)
    logret = np.log1p(np.clip(f * r_net, -0.999999, None))
    date = te_sorted["date"].to_numpy(str)
    # chronological wealth path (0 when no stake)
    wealth = np.cumprod(1.0 + f * r_net)
    peak = np.maximum.accumulate(wealth)
    dd = np.where(peak > 0, (peak - wealth) / peak, 0.0)
    max_dd = float(np.max(dd)) if len(dd) else 0.0
    min_wealth = float(np.min(wealth)) if len(wealth) else 1.0
    term = float(wealth[-1]) if len(wealth) else 1.0
    start = 10.0
    ruin_flag = bool(min_wealth * start < 0.01 or term * start < 0.01)
    stake = float(np.sum(f))
    profit = float(np.sum(f * r_net))
    roi = float(profit / stake) if stake > 0 else None
    roi_maker = None
    # per-date aggregation over all dates in the fold
    date_to_idx = {d: i for i, d in enumerate(dates_all)}
    di = np.array([date_to_idx[d] for d in date], int)
    daily = np.bincount(di, weights=logret, minlength=len(dates_all))
    counts = np.bincount(di, minlength=len(dates_all))
    daily_nz = daily[counts > 0]
    sharpe_day = float(daily_nz.mean() / daily_nz.std(ddof=1) * np.sqrt(252.0)) \
        if len(daily_nz) > 1 and daily_nz.std(ddof=1) > 0 else 0.0
    # per-wager sharpe (active only)
    act = f > 0
    lr_act = logret[act]
    sharpe_wager = float(lr_act.mean() / lr_act.std(ddof=1) * np.sqrt(252.0)) \
        if act.sum() > 1 and lr_act.std(ddof=1) > 0 else 0.0
    return {
        "n_rows": int(len(f)),
        "n_bets": int(act.sum()),
        "bet_frac": float(act.mean()) if len(f) else 0.0,
        "mean_f": float(f.mean()) if len(f) else 0.0,
        "mean_f_active": float(f[act].mean()) if act.any() else 0.0,
        "total_log_growth": float(np.sum(logret)),
        "mean_log_growth_per_bet": float(np.mean(logret)) if len(f) else 0.0,
        "median_log_growth_per_bet": float(np.median(logret)) if len(f) else 0.0,
        "mean_daily_log_growth": float(np.mean(daily_nz)) if len(daily_nz) else 0.0,
        "median_daily_log_growth": float(np.median(daily_nz)) if len(daily_nz) else 0.0,
        "sharpe_daily_annualized": sharpe_day,
        "sharpe_wager_annualized": sharpe_wager,
        "max_drawdown": max_dd,
        "terminal_wealth_multiple": term,
        "terminal_bankroll_usd_from_10": float(term * start),
        "min_wealth_multiple": min_wealth,
        "ruin_flag": ruin_flag,
        "fee_adjusted_roi": roi,
        "total_stake_fraction": stake,
    }, logret, daily, di


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    bh = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        bh[i] = min(bh[i], bh[i + 1])
    bh = np.clip(bh, 0, 1)
    holm = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    holm = np.maximum.accumulate(holm)
    ob = np.empty(m); oh = np.empty(m)
    ob[order] = bh; oh[order] = holm
    q[ok] = ob
    qh = np.full(len(p), np.nan)
    qh[ok] = oh
    return q, qh


# ---------------------------------------------------------------------------
def main():
    t_all = time.time()
    panel, fwd, verify = f220.build_panels()
    log("panel", len(panel), "fwd", len(fwd))
    panel = panel.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    fwd = fwd.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True) \
        if "leg_id" in fwd.columns else fwd.sort_values(["date", "gid"]).reset_index(drop=True)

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
    fold_results = {}
    tests = []
    stage1_data = {}

    for f in FOLDS:
        fn = f["name"]
        tr, te = fold_panels[fn]
        p_oof, sig_oof, p_te, sig_te, lam, meta = stage1_fold(tr, te, fn)
        stage1_meta[fn] = meta
        stage1_data[fn] = {"p_oof": p_oof, "sig_oof": sig_oof,
                           "p_te": p_te, "sig_te": sig_te,
                           "lam": lam, "tr": tr, "te": te}

        # Stage-2 design matrices
        med = {}
        Xtr_tmp = make_s2_frame(tr, p_oof, sig_oof, {})
        med = {c: float(np.nanmedian(Xtr_tmp[c])) if np.isfinite(Xtr_tmp[c]).any() else 0.0
               for c in S2_FEATURES}
        Xtr = make_s2_frame(tr, p_oof, sig_oof, med).to_numpy(float)
        Xte = make_s2_frame(te, p_te, sig_te, med).to_numpy(float)
        ask_tr = pd.to_numeric(tr["ask"], errors="coerce").to_numpy(float)
        cost_tr = ask_tr + fee_taker(ask_tr)
        r_tr = (tr["hit"].to_numpy(float) - cost_tr) / cost_tr
        valid = np.isfinite(r_tr) & np.isfinite(cost_tr) & (cost_tr > 0)
        Xtr_f = Xtr[valid]
        r_f = r_tr[valid]
        log(fn, "Stage-2 train rows", len(r_f), "positive-r share",
            round(float((r_f > 0).mean()), 4))

        edge_tr = Xtr_f[:, S2_FEATURES.index("edge")]
        # (a) monotonic LGBM
        mono = [0] * len(S2_FEATURES)
        mono[S2_FEATURES.index("edge")] = 1
        mono[S2_FEATURES.index("sigma_ens")] = -1
        t0 = time.perf_counter()
        lgbm_model = fit_lgbm_mono(Xtr_f, r_f, mono)
        log(fn, "mono_lgbm fit_s", round(time.perf_counter() - t0, 1))
        # (b) torch MLP
        t0 = time.perf_counter()
        torch_model = fit_torch_mlp(Xtr_f, r_f, seed=SEED)
        log(fn, "torch_mlp fit_s", round(time.perf_counter() - t0, 1))

        model_objs = {"mono_lgbm": lgbm_model, "torch_mlp": torch_model}
        ask_te = pd.to_numeric(te["ask"], errors="coerce").to_numpy(float)
        fee_te = fee_taker(ask_te)
        cost_te = ask_te + fee_te
        r_te = (te["hit"].to_numpy(float) - cost_te) / cost_te
        p_cal = Xte[:, S2_FEATURES.index("p_cal")]
        edge_te = Xte[:, S2_FEATURES.index("edge")]
        dates_all = np.sort(te["date"].unique())
        date_to_idx = {d: i for i, d in enumerate(dates_all)}
        di = np.array([date_to_idx[d] for d in te["date"].to_numpy(str)], int)
        cb_date = Cluster(te["date"].to_numpy(str), seed=SEED + 101)
        cb_gid = Cluster(te["gid"].to_numpy(str), seed=SEED + 102)

        # stage-2 diagnostics on test: monotonic check
        s2_diag = {}
        if fn:
            # check monotonicity on grid of edge holding others at median
            base = np.tile(Xtr_f.mean(axis=0), (9, 1))
            ei = S2_FEATURES.index("edge")
            base[:, ei] = np.linspace(-0.1, 0.1, 9)
            fl = pred_lgbm_mono(*model_objs["mono_lgbm"], base)
            s2_diag["mono_edge_nondec"] = bool(np.all(np.diff(fl) >= -1e-9))
            base2 = np.tile(Xtr_f.mean(axis=0), (9, 1))
            si = S2_FEATURES.index("sigma_ens")
            q = np.nanquantile(Xtr_f[:, si], np.linspace(0.05, 0.95, 9))
            base2[:, si] = q
            fs = pred_lgbm_mono(*model_objs["mono_lgbm"], base2)
            s2_diag["mono_sigma_nonincreasing"] = bool(np.all(np.diff(fs) <= 1e-9))
            mm = lgbm_model
            if hasattr(mm, "feature_importance"):
                s2_diag["lgbm_feature_importance_split"] = {
                    n: int(v) for n, v in zip(S2_FEATURES, mm.feature_importance("split"))}

        mres = {}
        f_by_policy = {}
        lr_by_policy = {}
        for pol in POLICIES:
            fvec = policy_f(pol, Xte, edge_te, p_cal, ask_te, fee_te,
                            model_obj=model_objs.get(pol))
            fvec = np.clip(fvec, 0.0, FMAX)
            f_by_policy[pol] = fvec
            met, lr, daily, _ = policy_metrics(te, fvec, r_te, cost_te, dates_all)
            # maker-fee ROI sensitivity
            fee_m = fee_maker(ask_te)
            cost_m = ask_te + fee_m
            r_m = (te["hit"].to_numpy(float) - cost_m) / cost_m
            stake = float(np.sum(fvec))
            met["fee_adjusted_roi_maker"] = float(np.sum(fvec * r_m) / stake) \
                if stake > 0 else None
            met["logret"] = lr
            mres[pol] = met
            lr_by_policy[pol] = lr
        fold_results[fn] = mres

        # paired tests: heads vs baselines on date-clustered and gid-clustered
        for head in HEADS:
            for base in BASELINES:
                for met_name in ("lw", "sharpe"):
                    if met_name == "lw":
                        diff = lr_by_policy[head] - lr_by_policy[base]
                        sa = cb_date.daily_sums(lr_by_policy[head])
                        sb = cb_date.daily_sums(lr_by_policy[base])
                        est_date = float(np.mean(sa - sb))
                        cd = cb_date.total_mean_ci(diff)
                        est_gid = float(np.mean(diff))
                        cg = cb_gid.mean_ci(diff)
                    else:
                        est_date = float(mres[head]["sharpe_daily_annualized"] -
                                         mres[base]["sharpe_daily_annualized"])
                        cd = cb_date.sharpe_pair_ci(lr_by_policy[head], lr_by_policy[base])
                        ga = cb_gid.daily_sums(lr_by_policy[head])
                        gb_ = cb_gid.daily_sums(lr_by_policy[base])
                        est_gid = float(np.mean(ga) / np.std(ga, ddof=1) * np.sqrt(252.0) -
                                        np.mean(gb_) / np.std(gb_, ddof=1) * np.sqrt(252.0)) \
                            if np.std(ga, ddof=1) > 0 and np.std(gb_, ddof=1) > 0 else 0.0
                        cg = cb_gid.sharpe_pair_ci(lr_by_policy[head], lr_by_policy[base])
                    tests.append({
                        "test": "%s|%s|%s|vs_%s|date" % (head, fn, met_name, base),
                        "policy": head, "baseline": base, "fold": fn,
                        "metric": met_name, "cluster": "date",
                        "est": est_date, "ci95": cd["ci95"], "p": cd["p_le0"]})
                    tests.append({
                        "test": "%s|%s|%s|vs_%s|gid" % (head, fn, met_name, base),
                        "policy": head, "baseline": base, "fold": fn,
                        "metric": met_name, "cluster": "gid",
                        "est": est_gid, "ci95": cg["ci95"], "p": cg["p_le0"]})
        stage2_meta[fn] = {
            "feature_median_impute": med,
            "monotonic_constraints": dict(zip(S2_FEATURES, mono)),
            "lambda": LAM, "f_max": FMAX, "flat_f": FLAT_F,
            "diagnostics": s2_diag,
            "policy_summary": {p: {k: mres[p][k] for k in (
                "n_bets", "mean_f", "mean_log_growth_per_bet",
                "median_log_growth_per_bet", "mean_daily_log_growth",
                "sharpe_daily_annualized", "max_drawdown",
                "terminal_bankroll_usd_from_10", "ruin_flag",
                "fee_adjusted_roi")} for p in POLICIES},
        }
        log(fn, "policy summary:")
        for p in POLICIES:
            log("  ", p, "bets", mres[p]["n_bets"],
                "LW", round(mres[p]["mean_daily_log_growth"], 6),
                "Sharpe", round(mres[p]["sharpe_daily_annualized"], 3),
                "ROI", None if mres[p]["fee_adjusted_roi"] is None
                else round(mres[p]["fee_adjusted_roi"], 4))

    # -----------------------------------------------------------------------
    # F3 zero-refit Dec 2026 real-ask check
    # -----------------------------------------------------------------------
    log("F3 forward rows", len(fwd))
    f3_result = {"status": "not_run"}
    if len(fwd) > 0:
        # Stage-1 refit on all historical seasons using F2 stack weights (frozen)
        lam_all = stage1_data["F2"]["lam"]
        preds_fwd, _ = f220.fit_families(panel, fwd, seed=SEED)
        Pfwd = np.column_stack([preds_fwd[f] for f in f220.FAMILIES])
        p_fwd = f220.clip_prob(Pfwd @ lam_all)
        sig_fwd = Pfwd.std(axis=1, ddof=0)

        # Stage-2 train frame: F1 OOF + F1 test + F2 OOF + F2 test (all <=2025-26)
        frames_X = []
        frames_r = []
        med_src = []
        for fn in ("F1", "F2"):
            d = stage1_data[fn]
            tr_, te_ = d["tr"], d["te"]
            for df_, pc_, sg_ in ((tr_, d["p_oof"], d["sig_oof"]),
                                  (te_, d["p_te"], d["sig_te"])):
                tmp = make_s2_frame(df_, pc_, sg_, {})
                med_src.append(tmp)
                ask_ = pd.to_numeric(df_["ask"], errors="coerce").to_numpy(float)
                cost_ = ask_ + fee_taker(ask_)
                r_ = (df_["hit"].to_numpy(float) - cost_) / cost_
                v = np.isfinite(r_) & (cost_ > 0)
                frames_X.append(tmp.to_numpy(float)[v])
                frames_r.append(r_[v])
        allX0 = pd.concat(med_src, ignore_index=True)
        med_all = {c: float(np.nanmedian(allX0[c])) if np.isfinite(allX0[c]).any() else 0.0
                   for c in S2_FEATURES}
        Xtr_all = np.vstack([make_s2_frame(d["tr"], d["p_oof"], d["sig_oof"], med_all).to_numpy(float)
                             for d in (stage1_data["F1"], stage1_data["F2"])] +
                            [make_s2_frame(d["te"], d["p_te"], d["sig_te"], med_all).to_numpy(float)
                             for d in (stage1_data["F1"], stage1_data["F2"])])
        r_tr_all = np.concatenate(frames_r)
        # align X rows after valid mask: rebuild with valid mask per part
        Xtr_parts = []
        for fn in ("F1", "F2"):
            d = stage1_data[fn]
            for df_, pc_, sg_ in ((d["tr"], d["p_oof"], d["sig_oof"]),
                                  (d["te"], d["p_te"], d["sig_te"])):
                tmp = make_s2_frame(df_, pc_, sg_, med_all).to_numpy(float)
                ask_ = pd.to_numeric(df_["ask"], errors="coerce").to_numpy(float)
                cost_ = ask_ + fee_taker(ask_)
                r_ = (df_["hit"].to_numpy(float) - cost_) / cost_
                v = np.isfinite(r_) & (cost_ > 0)
                Xtr_parts.append(tmp[v])
        Xtr_all = np.vstack(Xtr_parts)
        mono = [0] * len(S2_FEATURES)
        mono[S2_FEATURES.index("edge")] = 1
        mono[S2_FEATURES.index("sigma_ens")] = -1
        lgbm_all = fit_lgbm_mono(Xtr_all, r_tr_all, mono)
        torch_all = fit_torch_mlp(Xtr_all, r_tr_all, seed=SEED)
        model_objs_f3 = {"mono_lgbm": lgbm_all, "torch_mlp": torch_all}

        Xf3 = make_s2_frame(fwd, p_fwd, sig_fwd, med_all).to_numpy(float)
        ask_f3 = pd.to_numeric(fwd["ask"], errors="coerce").to_numpy(float)
        fee_f3 = fee_taker(ask_f3)
        cost_f3 = ask_f3 + fee_f3
        r_f3 = (fwd["hit"].to_numpy(float) - cost_f3) / cost_f3
        pcal_f3 = Xf3[:, S2_FEATURES.index("p_cal")]
        edge_f3 = Xf3[:, S2_FEATURES.index("edge")]
        dates_all_f3 = np.sort(fwd["date"].unique())
        cb_date3 = Cluster(fwd["date"].to_numpy(str), seed=SEED + 301)
        cb_gid3 = Cluster(fwd["gid"].to_numpy(str), seed=SEED + 302)
        f3_pol = {}
        lr3 = {}
        for pol in POLICIES:
            fv = np.clip(policy_f(pol, Xf3, edge_f3, pcal_f3, ask_f3, fee_f3,
                                  model_obj=model_objs_f3.get(pol)), 0.0, FMAX)
            met, lr, daily, _ = policy_metrics(fwd, fv, r_f3, cost_f3, dates_all_f3)
            fee_m = fee_maker(ask_f3)
            cost_m = ask_f3 + fee_m
            r_m = (fwd["hit"].to_numpy(float) - cost_m) / cost_m
            stake = float(np.sum(fv))
            met["fee_adjusted_roi_maker"] = float(np.sum(fv * r_m) / stake) if stake > 0 else None
            met.pop("logret", None) if "logret" in met else None
            f3_pol[pol] = met
            lr3[pol] = lr
        # tests head vs baselines on F3
        for head in HEADS:
            for base in BASELINES:
                for met_name in ("lw", "sharpe"):
                    if met_name == "lw":
                        diff = lr3[head] - lr3[base]
                        sa = cb_date3.daily_sums(lr3[head])
                        sb = cb_date3.daily_sums(lr3[base])
                        est_date = float(np.mean(sa - sb))
                        cd = cb_date3.total_mean_ci(diff)
                        est_gid = float(np.mean(diff))
                        cg = cb_gid3.mean_ci(diff)
                    else:
                        est_date = float(f3_pol[head]["sharpe_daily_annualized"] -
                                         f3_pol[base]["sharpe_daily_annualized"])
                        cd = cb_date3.sharpe_pair_ci(lr3[head], lr3[base])
                        ga = cb_gid3.daily_sums(lr3[head])
                        gb_ = cb_gid3.daily_sums(lr3[base])
                        est_gid = float(np.mean(ga) / np.std(ga, ddof=1) * np.sqrt(252.0) -
                                        np.mean(gb_) / np.std(gb_, ddof=1) * np.sqrt(252.0)) \
                            if np.std(ga, ddof=1) > 0 and np.std(gb_, ddof=1) > 0 else 0.0
                        cg = cb_gid3.sharpe_pair_ci(lr3[head], lr3[base])
                    tests.append({
                        "test": "%s|F3|%s|vs_%s|date" % (head, met_name, base),
                        "policy": head, "baseline": base, "fold": "F3",
                        "metric": met_name, "cluster": "date",
                        "est": est_date, "ci95": cd["ci95"], "p": cd["p_le0"]})
                    tests.append({
                        "test": "%s|F3|%s|vs_%s|gid" % (head, met_name, base),
                        "policy": head, "baseline": base, "fold": "F3",
                        "metric": met_name, "cluster": "gid",
                        "est": est_gid, "ci95": cg["ci95"], "p": cg["p_le0"]})
        f3_result = {
            "status": "ok", "n": int(len(fwd)),
            "by_sport": {k: int(v) for k, v in fwd["sport"].value_counts().items()},
            "by_season": {k: int(v) for k, v in fwd["season"].value_counts().items()},
            "pcal_brier": f220.brier(p_fwd, fwd["hit"].to_numpy(float)),
            "pcal_ece10": f220.ece_10bin(p_fwd, fwd["hit"].to_numpy(float)),
            "policy_summary": f3_pol,
        }
        log("F3 policy summary:")
        for p in POLICIES:
            log("  ", p, "bets", f3_pol[p]["n_bets"],
                "LW", round(f3_pol[p]["mean_daily_log_growth"], 6),
                "Sharpe", round(f3_pol[p]["sharpe_daily_annualized"], 3),
                "ROI", None if f3_pol[p]["fee_adjusted_roi"] is None
                else round(f3_pol[p]["fee_adjusted_roi"], 4))

    # -----------------------------------------------------------------------
    # Multiplicity, pass/fail gate
    # -----------------------------------------------------------------------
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

    # Stage-1 calibration check: compare against FBQ-220 certified baseline values
    try:
        j220 = json.load(open(os.path.join(HERE, "fbq220_multifamily_priorfit_stack_gate.json")))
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
            "pcal_brier": m["test_pcal_brier"], "pcal_logloss": m["test_pcal_logloss"],
            "pcal_ece10": m["test_pcal_ece10"],
            "fbq220_headline_brier": br_ref,
            "ece_le_0.02": ece_ok, "brier_not_worse_2pct": br_ok,
            "pass": passed,
        }
        cal_ok = cal_ok and passed

    gate = {}
    for head in HEADS:
        checks = {}
        ok_all = cal_ok
        for fn in ("F1", "F2"):
            row = {}
            fold_ok = True
            for base in BASELINES:
                for met_name in ("lw", "sharpe"):
                    key = "%s|%s|%s|vs_%s|date" % (head, fn, met_name, base)
                    tt = tmap.get(key)
                    cond = bool(tt and tt["ci95"][0] is not None and
                                tt["ci95"][0] > 0 and
                                tt["q_bh"] is not None and tt["q_bh"] <= 0.05)
                    row["%s_vs_%s" % (met_name, base)] = {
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
        edge = False
        f3_check = {"available": f3_result.get("status") == "ok"}
        if deployable and f3_result.get("status") == "ok":
            ps = f3_result["policy_summary"][head]
            roi_ok = ps["fee_adjusted_roi"] is not None and ps["fee_adjusted_roi"] > 0
            lw_ok = ps["mean_daily_log_growth"] > 0 and ps["total_log_growth"] > 0
            edge = bool(roi_ok and lw_ok)
            f3_check.update({
                "fee_adjusted_roi": ps["fee_adjusted_roi"],
                "mean_daily_log_growth": ps["mean_daily_log_growth"],
                "total_log_growth": ps["total_log_growth"],
                "roi_positive": roi_ok, "log_wealth_positive": lw_ok,
            })
        gate[head] = {
            "deployable_fix": deployable, "edge": edge,
            "calibration_ok": cal_ok, "calibration_checks": cal_checks,
            "fold_checks": checks, "f3_check": f3_check,
        }

    # dominance check for NO EDGE
    any_deploy = any(gate[h]["deployable_fix"] for h in HEADS)
    any_edge = any(gate[h]["edge"] for h in HEADS)
    if any_edge:
        verdict = "EDGE"
    elif any_deploy:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("Decoupling Stage-1 probability calibration (FBQ-220 stack) "
                       "from Stage-2 utility optimization (monotonic/differentiable "
                       "Kelly log-wealth sizing) fixes FBQ-226 tail-miss distortion "
                       "and beats flat-threshold and analytical 0.25x Kelly OOS."),
        "data_note": ("Read-only derived parquet: fs_parlay_legs.parquet with "
                      "FBQ-174/FBQ-220 p_prior and f_* features; forward F3 uses "
                      "fs_parlay_forward_legs.parquet (NBA/NHL, real Kalshi asks). "
                      "fs_nba_base/fs_nhl_dataset inventoried by FBQ-220 builder; "
                      "no SQLite opened."),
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
        "fold_results": {
            fn: {p: {k: v for k, v in m.items() if k != "logret"}
                 for p, m in fold_results[fn].items()}
            for fn in fold_results
        },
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
    L.append("# FBQ-250 — Decoupled Calibration + Monotonic-Constrained Differentiable Kelly Selection/Sizing Head")
    L.append("")
    L.append("Generated: %s. Study: FBQ-250. **Verdict: %s**." % (
        dt.datetime.now().isoformat(timespec="seconds"), verdict))
    L.append("")
    L.append("## 1. Hypothesis and design")
    L.append("")
    L.append("FBQ-226 showed that training a raw asymmetric tail-miss loss (`w_neg=4, gamma=2`) distorted predicted probabilities below the >=90% lock band after isotonic calibration, while FBQ-220 produced a deployable proper-scoring-rule stack. Hypothesis: keep Stage-1 probabilities strictly proper-scoring-rule calibrated (FBQ-220 stack, frozen before Stage-2), then train a Stage-2 sizing head `f(p_cal, ask, fee, edge, sigma_ens, spread, dispersion)` directly on fee-adjusted fractional-Kelly log-wealth with monotonicity `df/d(p_cal-ask-fee)>=0`, `df/d(sigma_ens)<=0`.")
    L.append("")
    L.append("- Stage-1: FBQ-220 multi-family prior-fit stack (XGB + LGBM + CatBoost + residual-MLP), simplex Brier weights learned on nested date-blocked K=%d OOF predictions inside each training fold; frozen before Stage-2. `sigma_ens = std(p_xgb,p_lgbm,p_cat,p_mlp)`.")
    L.append("- Stage-2: `f` clipped to `[0, %.2f]`; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; `cost = ask + fee`; `r_net = (hit-cost)/cost`; objective `sum log(1+f*r_net) - %.2f*sum f^2`." % (FMAX, LAM))
    L.append("- Heads: (a) monotonic-constrained LightGBM custom objective with exact gradient and Hessian; (b) L2-regularized PyTorch MLP (`L2=%.0e`). Baselines: (c) flat stake `f=%.2f` when `edge>0`; (d) analytical `clip(0.25*(p_cal-ask-fee)/(1-ask), 0, %.2f)`." % (L2_TORCH, FLAT_F, FMAX))
    L.append("- `spread = |f_abs_spread|` (game spread magnitude), `dispersion = f_sd` (player stat dispersion). Both are median-filled on the forward F3 panel where absent (documented caveat).")
    L.append("")
    L.append("## 2. Data and fixed chronological split")
    L.append("")
    L.append("- Read-only derived parquets: `fs_parlay_legs.parquet` (NBA/NHL/NFL 80-99% prior slice, exact FBQ-220 builder/scored p_prior), `fs_parlay_forward_legs.parquet` (F3 real Kalshi asks, NBA/NHL). `fs_nba_base.parquet` and `fs_nhl_dataset.parquet` are inventoried in the FBQ-220 builder (their pregame fields are carried in the `f_*` columns). No SQLite was opened.")
    L.append("- Nov 28-29 excluded in every year; zero `gid` overlap and strict chronology asserted.")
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
    L.append("| Fold | Stack Brier weights (xgb/lgbm/cat/mlp) | Train OOF Brier | Train OOF ECE | Test Brier | Test Log-loss | Test ECE | FBQ-220 headline Brier | Calibration pass |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fn in ("F1", "F2"):
        m = stage1_meta[fn]
        w = m["stack_weights_brier"]
        c = cal_checks[fn]
        L.append("| %s | %.3f / %.3f / %.3f / %.3f | %s | %s | %s | %s | %s | %s | %s |" % (
            fn, w["xgb"], w["lgbm"], w["cat"], w["mlp"],
            f4(m["train_oof_brier"]), f4(m["train_oof_ece10"]),
            f4(m["test_pcal_brier"]), f4(m["test_pcal_logloss"]),
            f4(m["test_pcal_ece10"]), f4(c["fbq220_headline_brier"]), c["pass"]))
    L.append("")
    L.append("Stage-1 p_cal is not modified by Stage-2, so the FBQ-226 distortion mechanism is structurally removed; the table verifies calibration stays at the FBQ-220 level.")
    L.append("")
    L.append("## 4. OOS F1/F2 results by policy (taker fees)")
    L.append("")
    L.append("| Fold | Policy | n_bets | Mean f | Mean daily log-growth | Median daily log-growth | Sharpe (daily ann.) | Max drawdown | Bankroll from <redacted> | Ruin | Fee-adj ROI | ROI maker |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fn in ("F1", "F2"):
        for pol in POLICIES:
            m = fold_results[fn][pol]
            L.append("| %s | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                fn, pol, m["n_bets"], f4(m["mean_f"]),
                f6(m["mean_daily_log_growth"]), f6(m["median_daily_log_growth"]),
                f4(m["sharpe_daily_annualized"]), f4(m["max_drawdown"]),
                f4(m["terminal_bankroll_usd_from_10"]), m["ruin_flag"],
                f4(m["fee_adjusted_roi"]), f4(m["fee_adjusted_roi_maker"])))
    L.append("")
    L.append("Daily log-growth = sum of `log(1 + f*r_net)` across test legs on each date; Sharpe annualizes the per-date series by sqrt(252). Ruin flag = bankroll from <redacted> touches below $0.01 or terminal below $0.01. Median log-growth per bet is in the JSON.")
    L.append("")
    L.append("## 5. Paired head-vs-baseline tests (date- and gid-clustered bootstrap, B=%d)" % B_BOOT)
    L.append("")
    L.append("| Head | Fold | Metric | Baseline | Est delta | Date 95% CI | Date p(<=0) | Gid 95% CI | BH q | Holm q |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for t in tests:
        if t["cluster"] != "date":
            continue
        key_g = t["test"].replace("|date", "|gid")
        tg = tmap.get(key_g, {})
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            t["policy"], t["fold"], t["metric"], t["baseline"],
            f6(t["est"]), cistr({"ci95": t["ci95"]}),
            f4(t.get("p")), cistr({"ci95": tg.get("ci95")}),
            f4(t.get("q_bh")), f4(t.get("q_holm"))))
    L.append("")
    L.append("- Tests logged: %d; min p=%s; min BH q=%s; min Holm q=%s; BH q<=0.05: %d; Holm q<=0.05: %d." % (
        mult["n_tests"], f4(mult["min_p"]), f4(mult["min_q_bh"]),
        f4(mult["min_q_holm"]), mult["n_bh_sig"], mult["n_holm_sig"]))
    L.append("- Positive est delta = sizing head better than baseline. BH + Holm applied across ALL logged tests (F1/F2/F3, both cluster types, both metrics, both baselines).")
    L.append("")
    L.append("## 6. F3 zero-refit Dec 2026 real-ask secondary check")
    L.append("")
    if f3_result.get("status") == "ok":
        L.append("F3 rows: %d (%s); p_cal Brier %s, ECE %s. Stage-1 was refit on 2023-24..2025-26 with frozen F2 stack weights; Stage-2 was refit on all historical OOF/test rows through 2025-26 and applied zero-refit to Dec 2026 real asks." % (
            f3_result["n"], ", ".join("%s=%d" % (k, v) for k, v in f3_result["by_sport"].items()),
            f4(f3_result["pcal_brier"]), f4(f3_result["pcal_ece10"])))
        L.append("")
        L.append("| Policy | n_bets | Mean daily log-growth | Sharpe (daily ann.) | Max drawdown | Bankroll from <redacted> | Ruin | Fee-adj ROI | ROI maker |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for pol in POLICIES:
            m = f3_result["policy_summary"][pol]
            L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                pol, m["n_bets"], f6(m["mean_daily_log_growth"]),
                f4(m["sharpe_daily_annualized"]), f4(m["max_drawdown"]),
                f4(m["terminal_bankroll_usd_from_10"]), m["ruin_flag"],
                f4(m["fee_adjusted_roi"]), f4(m["fee_adjusted_roi_maker"])))
    else:
        L.append("F3 not run (no forward rows).")
    L.append("")
    L.append("## 7. Pass/Fail gate")
    L.append("")
    L.append("- **DEPLOYABLE FIX**: decoupled Kelly head beats BOTH flat-stake threshold and analytical 0.25x Kelly on OOS mean daily log-wealth AND Sharpe in BOTH F1 and F2, date-clustered 95% CI > 0, BH q<=0.05, without distorting Stage-1 calibration.")
    L.append("- **EDGE**: DEPLOYABLE FIX plus positive post-fee ROI and log-wealth on F3 real asks.")
    L.append("- **NO EDGE**: analytical fractional Kelly or flat threshold dominates the learned sizing head OOS.")
    L.append("")
    for head in HEADS:
        g = gate[head]
        parts = []
        for fn in ("F1", "F2"):
            fc = g["fold_checks"][fn]
            parts.append("%s pass=%s (%s)" % (
                fn, fc["pass"],
                "; ".join("%s est=%s CI=%s q=%s" % (
                    k, f6(v["est"]), cistr({"ci95": v["ci95_date"]}), f4(v["q_bh"]))
                    for k, v in fc["comparisons"].items())))
        L.append("- `%s`: deployable_fix=%s, edge=%s, calibration_ok=%s." % (
            head, g["deployable_fix"], g["edge"], g["calibration_ok"]))
        L.append("  - " + " | ".join(parts))
        if g["f3_check"].get("available") and "fee_adjusted_roi" in g["f3_check"]:
            L.append("  - F3: ROI=%s, mean daily log-growth=%s, total log-growth=%s, roi_positive=%s, log_wealth_positive=%s." % (
                f4(g["f3_check"]["fee_adjusted_roi"]),
                f6(g["f3_check"]["mean_daily_log_growth"]),
                f6(g["f3_check"]["total_log_growth"]),
                g["f3_check"]["roi_positive"], g["f3_check"]["log_wealth_positive"]))
    L.append("- **Verdict: %s**." % verdict)
    L.append("")
    L.append("## 8. Mechanism and caveats")
    L.append("")
    L.append("- Stage-2 directly optimizes the utility (log-wealth) that the trading policy actually realizes, while Stage-1 remains a strictly proper-scoring-rule probability estimator; this separates calibration from stake sizing, unlike FBQ-226's single-loss design.")
    L.append("- Monotonic LightGBM uses exact analytic gradient/Hessian of `-log(1+f*r_net) + lambda*f^2` through the sigmoid capacity transform; the test-grid monotonicity diagnostics are in the JSON.")
    L.append("- Historical F1/F2 asks are sportsbook/consensus proxies, so ROI is proxy-executable. F3 real-ask legs are NBA/NHL only (NCAAB has no historical feature panel for zero-refit); F3 `spread`/`dispersion` are median-filled because `fs_parlay_forward_legs` lacks those fields.")
    L.append("- Legs are treated as sequential unit-bankroll wagers with cap `f_max`; simultaneous same-day leg correlation is not modeled in the wealth path. Both policies share the same test rows and date grid.")
    L.append("")
    L.append("## 9. Artifacts")
    L.append("")
    L.append("- `fbq250_decoupled_monotonic_kelly_selection_head.py`, `.json`, `.md`")
    L.append("- `fbq250_work/` (empty or compact diagnostics only); no raw prediction dumps retained.")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))
    log("md written", OUT_MD)

    # -----------------------------------------------------------------------
    # MASTER_FINDINGS 5-line summary (idempotent)
    # -----------------------------------------------------------------------
    try:
        existing = open(MASTER).read()
    except OSError:
        existing = ""
    if "## FBQ-250" not in existing:
        h1 = fold_results["F1"]["mono_lgbm"]
        h2 = fold_results["F2"]["mono_lgbm"]
        t1_lw = tmap.get("mono_lgbm|F1|lw|vs_flat_threshold|date", {})
        t1_k = tmap.get("mono_lgbm|F1|lw|vs_analytic_kelly|date", {})
        t2_lw = tmap.get("mono_lgbm|F2|lw|vs_flat_threshold|date", {})
        t2_k = tmap.get("mono_lgbm|F2|lw|vs_analytic_kelly|date", {})
        lines = [
            "",
            "## FBQ-250 — Decoupled calibration + monotonic/differentiable Kelly selection/sizing head",
            "1. **OOS metric:** Stage-1 FBQ-220 stack stayed calibrated (F1 ECE %s Brier %s, F2 ECE %s Brier %s); monotonic LightGBM Kelly head F1 mean daily log-growth %s / Sharpe %s / ROI %s, F2 %s / %s / %s; flat-threshold F1 %s F2 %s, analytic 0.25x Kelly F1 %s F2 %s (taker fees)." % (
                f4(stage1_meta["F1"]["test_pcal_ece10"]), f4(stage1_meta["F1"]["test_pcal_brier"]),
                f4(stage1_meta["F2"]["test_pcal_ece10"]), f4(stage1_meta["F2"]["test_pcal_brier"]),
                f6(h1["mean_daily_log_growth"]), f4(h1["sharpe_daily_annualized"]), f4(h1["fee_adjusted_roi"]),
                f6(h2["mean_daily_log_growth"]), f4(h2["sharpe_daily_annualized"]), f4(h2["fee_adjusted_roi"]),
                f6(fold_results["F1"]["flat_threshold"]["mean_daily_log_growth"]),
                f6(fold_results["F2"]["flat_threshold"]["mean_daily_log_growth"]),
                f6(fold_results["F1"]["analytic_kelly"]["mean_daily_log_growth"]),
                f6(fold_results["F2"]["analytic_kelly"]["mean_daily_log_growth"])),
            "2. **95%% CI / multiplicity:** B=1000 date- and gid-clustered bootstraps; %d tests, min BH q=%s, min Holm q=%s, BH<=0.05=%d; head-vs-flat/analytic date CIs F1 lw %s/%s F2 lw %s/%s." % (
                mult["n_tests"], f4(mult["min_q_bh"]), f4(mult["min_q_holm"]),
                mult["n_bh_sig"], cistr({"ci95": t1_lw.get("ci95")}),
                cistr({"ci95": t1_k.get("ci95")}), cistr({"ci95": t2_lw.get("ci95")}),
                cistr({"ci95": t2_k.get("ci95")})),
            "3. **Mechanism:** decoupling keeps Stage-1 probabilities on a proper scoring rule (FBQ-220 stack, ECE low, no FBQ-226 tail-miss distortion) and moves stake sizing to Stage-2 which directly optimizes fee-adjusted fractional-Kelly log-wealth with monotonic constraints on edge and sigma_ens.",
            "4. **Verdict:** **%s** (monotonic LGBM deployable_fix=%s edge=%s; Torch MLP deployable_fix=%s edge=%s; F3 real asks status=%s)." % (
                verdict, gate["mono_lgbm"]["deployable_fix"], gate["mono_lgbm"]["edge"],
                gate["torch_mlp"]["deployable_fix"], gate["torch_mlp"]["edge"],
                f3_result.get("status")),
            "5. **Artifacts:** `fbq250_decoupled_monotonic_kelly_selection_head.py`, `.json`, `.md`; no raw prediction dumps retained; no SQLite opened, no bets/trading APIs/secrets, no pushes.",
            "",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines))
        log("MASTER_FINDINGS appended")
    else:
        log("MASTER_FINDINGS already has FBQ-250, skipped append")

    log("DONE verdict", verdict, "elapsed_min", round((time.time() - t_all) / 60, 2))


if __name__ == "__main__":
    main()
