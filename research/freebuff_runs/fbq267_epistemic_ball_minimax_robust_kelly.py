#!/usr/bin/env python3
"""FBQ-267: Epistemic-Ball Minimax Robust Kelly Sizing
(sigma_ens shrinkage in log-wealth optimization) vs analytic fractional Kelly.

Research only. Read-only derived parquet/json inputs in this directory; writes
only under research/freebuff_runs/. No SQLite, no network, no betting APIs.

Stage-1 (frozen before Stage-2): 4 diverse proper-scoring model families
strictly on train folds -- LightGBM, CatBoost, Logistic/Spline, Tabular MLP --
nested K=3 date-blocked OOF for train folds and full-train fit for test folds.
p_hat = simplex Brier-weighted stack; sigma_ens = cross-family std.

Stage-2 sizing policies:
  * robust_closed(k): closed-form epistemic-ball minimax Kelly
        f_rob = clip( max(0, ((p_hat - k*sigma_ens) - c) / (1 - c)), 0, FMAX )
    with c = ask + exact taker fee.
  * robust_lbfgs(k): joint-slate multi-bet counterpart, per date solves
        max_{0<=f_i<=FMAX, sum f_i<=B_DAY} sum_i E_{p_low}[log(1+f_i*r_i)]
        via scipy L-BFGS-B with analytic gradient.
    p_low_i = p_hat_i - k*sigma_ens_i.
  * fixed fractional Kelly baselines: frac in {0.1, 0.25, 0.5} of analytic
    full Kelly clip((p_hat - c)/(1-c), 0, FMAX).

k in {0.0, 0.25, 0.5, 1.0, 1.5, 2.0} is tuned strictly on nested train-OOF
dates (realized fee-adjusted log-wealth).

Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test
2025-26 (zero gid overlap, Nov 28-29 excluded). F3 = zero-refit Dec 2026 real
Kalshi asks (fs_parlay_forward_legs, NBA/NHL). Date- and gid-clustered 95%
bootstrap CIs (B=1000) and BH + Holm over all logged tests.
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
from catboost import CatBoostClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import SplineTransformer
from scipy.optimize import minimize
from scipy.special import expit, logit

import fbq220_multifamily_priorfit_stack_gate as f220

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-267"
SEED = 2672026
B_BOOT = 1000
FMAX = 0.25
K_OOF = 3
K_GRID = [0.0, 0.25, 0.5, 1.0, 1.5, 2.0]
FRACS = [0.1, 0.25, 0.5]
DAILY_BUDGET = 0.25   # max total stake fraction per date for robust_lbfgs
L2_JOINT = 0.0

FAMILIES = ["lgbm", "cat", "logit_spline", "mlp"]

OUT_JSON = os.path.join(HERE, "fbq267_epistemic_ball_minimax_robust_kelly.json")
OUT_MD = os.path.join(HERE, "fbq267_epistemic_ball_minimax_robust_kelly.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
WORK = os.path.join(HERE, "fbq267_work")
os.makedirs(WORK, exist_ok=True)

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]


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
# Stage-1: 4 diverse families (LGBM, CatBoost, Logistic/Spline, MLP)
# ---------------------------------------------------------------------------
def clip_probs(p, lo=1e-4):
    return np.clip(np.asarray(p, float), lo, 1.0 - lo)


def fit_families267(fit_df, pred_df, seed=SEED):
    Xtr, Xte = f220.make_matrices(fit_df, pred_df)
    ytr = fit_df["hit"].to_numpy(int)
    preds = {}
    meta = {}

    # LightGBM
    t0 = time.perf_counter()
    try:
        clf = lgb.LGBMClassifier(
            n_estimators=300, num_leaves=31, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, min_child_samples=50,
            reg_lambda=1.0, n_jobs=4, random_state=seed, verbose=-1)
        clf.fit(Xtr, ytr)
        preds["lgbm"] = clip_probs(clf.predict_proba(Xte)[:, 1])
        meta["lgbm"] = {"status": "ok", "fit_s": round(time.perf_counter() - t0, 2)}
    except Exception as e:
        meta["lgbm"] = {"status": "failed", "error": f"{type(e).__name__}: {e}"}
    log("  family lgbm", meta["lgbm"])

    # CatBoost
    t0 = time.perf_counter()
    try:
        clf = CatBoostClassifier(
            iterations=400, depth=5, learning_rate=0.05, l2_leaf_reg=3.0,
            loss_function="Logloss", verbose=0, allow_writing_files=False,
            random_seed=seed, thread_count=4)
        clf.fit(Xtr, ytr)
        preds["cat"] = clip_probs(clf.predict_proba(Xte)[:, 1])
        meta["cat"] = {"status": "ok", "fit_s": round(time.perf_counter() - t0, 2)}
    except Exception as e:
        meta["cat"] = {"status": "failed", "error": f"{type(e).__name__}: {e}"}
    log("  family cat", meta["cat"])

    # Logistic / Spline: spline basis on the core price/prior logits + line,
    # plus standardized remaining numeric features, L2 logistic regression.
    t0 = time.perf_counter()
    try:
        feat_names = list(f220.FEATURES)
        core = [feat_names.index(c) for c in
                ("logit_p_prior", "logit_fair", "logit_ask", "line", "alt_dist")
                if c in feat_names]
        base_mu = Xtr.mean(axis=0)
        base_sd = Xtr.std(axis=0)
        base_sd = np.where(base_sd > 1e-6, base_sd, 1.0)
        Ztr = (Xtr - base_mu) / base_sd
        Zte = (Xte - base_mu) / base_sd
        spl = SplineTransformer(n_knots=8, degree=3, include_bias=False)
        Str = spl.fit_transform(Ztr[:, core])
        Ste = spl.transform(Zte[:, core])
        other = [j for j in range(Xtr.shape[1]) if j not in core]
        Ftr = np.hstack([Str, Ztr[:, other]])
        Fte = np.hstack([Ste, Zte[:, other]])
        lr = LogisticRegression(C=1.0, max_iter=200, solver="lbfgs")
        lr.fit(Ftr, ytr)
        preds["logit_spline"] = clip_probs(lr.predict_proba(Fte)[:, 1])
        meta["logit_spline"] = {"status": "ok",
                                "fit_s": round(time.perf_counter() - t0, 2),
                                "n_features": int(Ftr.shape[1])}
    except Exception as e:
        meta["logit_spline"] = {"status": "failed",
                                "error": f"{type(e).__name__}: {e}"}
    log("  family logit_spline", meta["logit_spline"])

    # Tabular MLP (same architecture as FBQ-220)
    t0 = time.perf_counter()
    try:
        mu = Xtr.mean(axis=0)
        sd = Xtr.std(axis=0)
        sd = np.where(sd > 1e-6, sd, 1.0)
        Ztr = (Xtr - mu) / sd
        Zte = (Xte - mu) / sd
        mlp = MLPClassifier(
            hidden_layer_sizes=(64, 32), activation="relu", solver="adam",
            alpha=1e-3, batch_size=1024, learning_rate_init=1e-3,
            max_iter=50, early_stopping=True, validation_fraction=0.1,
            n_iter_no_change=5, random_state=seed)
        mlp.fit(Ztr, ytr)
        preds["mlp"] = clip_probs(mlp.predict_proba(Zte)[:, 1])
        meta["mlp"] = {"status": "ok",
                       "fit_s": round(time.perf_counter() - t0, 2),
                       "n_iter": getattr(mlp, "n_iter_", None)}
    except Exception as e:
        meta["mlp"] = {"status": "failed", "error": f"{type(e).__name__}: {e}"}
    log("  family mlp", meta["mlp"])

    # ensure all families available
    for fam in FAMILIES:
        if fam not in preds:
            preds[fam] = clip_probs(pd.to_numeric(pred_df["p_prior"],
                                                  errors="coerce").fillna(0.5))
            meta[fam] = {"status": "fallback_p_prior"}
    return preds, meta


def stage1_fold(tr, te, fold_name):
    tr = tr.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    te = te.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    blocks = f220.date_blocks(tr["date"].to_numpy(), K=K_OOF)
    P_oof = np.full((len(tr), len(FAMILIES)), np.nan)
    fit_meta = {}
    for k in range(K_OOF):
        m = blocks == k
        if m.sum() == 0:
            continue
        fit_df = tr.loc[~m]
        pred_df = tr.loc[m]
        log(fold_name, "Stage-1 inner OOF block", k, "n_fit", len(fit_df),
            "n_pred", len(pred_df))
        Pk, mk = fit_families267(fit_df, pred_df, seed=SEED + 10 + k)
        fit_meta[f"oof_block_{k}"] = mk
        for j, fam in enumerate(FAMILIES):
            P_oof[m, j] = Pk[fam]
    ok = np.isfinite(P_oof).all(axis=1)
    y = tr["hit"].to_numpy(float)
    lam = f220.fit_simplex_weights(P_oof[ok], y[ok], "brier")
    p_oof = np.full(len(tr), np.nan)
    sig_oof = np.full(len(tr), np.nan)
    p_oof[ok] = clip_probs(P_oof[ok] @ lam)
    sig_oof[ok] = P_oof[ok].std(axis=1, ddof=0)
    if (~ok).any():
        log(fold_name, "WARN OOF missing rows", int((~ok).sum()))
        p_oof[~ok] = tr.loc[~ok, "p_prior"].to_numpy(float)
        sig_oof[~ok] = np.nanmedian(sig_oof[ok])

    log(fold_name, "Stage-1 full-train fit")
    preds_test, mtest = fit_families267(tr, te, seed=SEED)
    fit_meta["full_train"] = mtest
    Pte = np.column_stack([preds_test[f] for f in FAMILIES])
    p_te = clip_probs(Pte @ lam)
    sig_te = Pte.std(axis=1, ddof=0)
    meta = {
        "fold": fold_name,
        "families": FAMILIES,
        "train_seasons": sorted(tr["season"].unique().tolist()),
        "test_season": sorted(te["season"].unique().tolist()),
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "n_oof_ok": int(ok.sum()),
        "stack_weights_brier": {f: float(w) for f, w in zip(FAMILIES, lam)},
        "test_pcal_brier": f220.brier(p_te, te["hit"].to_numpy(float)),
        "test_pcal_logloss": f220.logloss(p_te, te["hit"].to_numpy(float)),
        "test_pcal_ece10": f220.ece_10bin(p_te, te["hit"].to_numpy(float)),
        "train_oof_brier": f220.brier(p_oof[ok], y[ok]),
        "train_oof_logloss": f220.logloss(p_oof[ok], y[ok]),
        "train_oof_ece10": f220.ece_10bin(p_oof[ok], y[ok]),
        "test_sigma_mean": float(sig_te.mean()),
        "test_sigma_median": float(np.median(sig_te)),
        "train_oof_sigma_mean": float(np.nanmean(sig_oof)),
        "family_oof_brier": {f: f220.brier(P_oof[ok, j], y[ok])
                             for j, f in enumerate(FAMILIES)},
        "fit_meta": fit_meta,
    }
    return p_oof, sig_oof, p_te, sig_te, lam, meta


# ---------------------------------------------------------------------------
# Stage-2 policies
# ---------------------------------------------------------------------------
def close_form_kelly(p, sigma, k, c):
    p_low = np.clip(p - k * sigma, 1e-6, 1.0 - 1e-6)
    f = (p_low - c) / np.clip(1.0 - c, 1e-6, None)
    return np.clip(np.maximum(0.0, f), 0.0, FMAX)


def fixed_frac_kelly(p, c, frac):
    f = frac * (p - c) / np.clip(1.0 - c, 1e-6, None)
    return np.clip(np.maximum(0.0, f), 0.0, FMAX)


def joint_lbfgs_slate(p, sigma, c, k, dates, budget=DAILY_BUDGET):
    """Joint multi-bet robust slate allocator via L-BFGS-B per date.

    Uses worst-case p_low = p - k*sigma inside the expected log-wealth of
    each bet, with a per-slate total-stake budget coupling bets.
    """
    p_low = np.clip(p - k * sigma, 1e-4, 1.0 - 1e-4)
    n = len(p)
    out = np.zeros(n, float)
    order = np.argsort(dates, kind="mergesort")
    d_sorted = np.asarray(dates)[order]
    uniq, starts = np.unique(d_sorted, return_index=True)
    ends = np.append(starts[1:], n)
    win_ret = (1.0 - c) / np.clip(c, 1e-6, None)  # gross return per unit stake on win
    for st, en in zip(starts, ends):
        idx = order[st:en]
        pl = p_low[idx]
        ci = c[idx]
        wr = win_ret[idx]
        if len(idx) == 0:
            continue
        # only rows with positive worst-case edge can be active
        act = pl > ci
        if not act.any():
            continue
        ia = idx[act]
        pl_a = pl[act]
        wr_a = wr[act]
        f0 = np.clip((pl_a - ci[act]) / np.clip(1.0 - ci[act], 1e-6, None),
                     0.0, FMAX)
        s0 = f0.sum()
        if s0 > budget:
            f0 = f0 * (budget / s0)
        if len(ia) == 1:
            out[ia] = f0
            continue

        def obj_grad(f):
            f = np.clip(f, 0.0, FMAX)
            qw = 1.0 + f * wr_a
            ql = 1.0 - f
            # E_p[log wealth] = p_low*log(qw) + (1-p_low)*log(ql)
            val = -(np.sum(pl_a * np.log(qw) + (1.0 - pl_a) * np.log(ql))
                    - L2_JOINT * np.sum(f * f))
            g = -(pl_a * wr_a / qw - (1.0 - pl_a) / ql
                  - 2.0 * L2_JOINT * f)
            return val, g

        # smooth penalty for budget constraint
        pen = 1e3

        def obj(f):
            val, g = obj_grad(f)
            excess = float(np.sum(f) - budget)
            if excess > 0:
                val += pen * excess * excess
                g = g + 2.0 * pen * excess
            return val, g

        res = minimize(lambda x: obj(x)[0], f0, jac=lambda x: obj(x)[1],
                       method="L-BFGS-B",
                       bounds=[(0.0, FMAX)] * len(ia),
                       options={"maxiter": 200, "ftol": 1e-12, "gtol": 1e-8})
        f = np.clip(res.x, 0.0, FMAX)
        tot = f.sum()
        if tot > budget + 1e-9:
            f = f * (budget / tot)
        out[ia] = f
    return out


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

    def total_mean_ci(self, vals):
        s = self.daily_sums(vals)
        d = (self.W @ s) / self.W.sum(axis=1).astype(float)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)],
                "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def mean_ci(self, vals):
        d = self.mean_draws(vals)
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


def policy_metrics(df, f, r_net, r_maker, dates_all):
    f = np.asarray(f, float)
    r_net = np.asarray(r_net, float)
    logret = np.log1p(np.clip(f * r_net, -0.999999, None))
    date = df["date"].to_numpy(str)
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
    roi_maker = float(np.sum(f * r_maker) / stake) \
        if stake > 0 and r_maker is not None else None
    date_to_idx = {d: i for i, d in enumerate(dates_all)}
    di = np.array([date_to_idx[d] for d in date], int)
    daily = np.bincount(di, weights=logret, minlength=len(dates_all))
    counts = np.bincount(di, minlength=len(dates_all))
    daily_nz = daily[counts > 0]
    sharpe_day = float(daily_nz.mean() / daily_nz.std(ddof=1) * np.sqrt(252.0)) \
        if len(daily_nz) > 1 and daily_nz.std(ddof=1) > 0 else 0.0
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
        "fee_adjusted_roi_maker": roi_maker,
        "total_stake_fraction": stake,
    }, logret


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    qh = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, qh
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
    qh[ok] = oh
    return q, qh


# ---------------------------------------------------------------------------
def main():
    t_all = time.time()
    panel, fwd, verify = f220.build_panels()
    log("panel", len(panel), "fwd", len(fwd))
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

        # ---------- tuning on nested train-OOF dates ----------
        ask_tr = pd.to_numeric(tr["ask"], errors="coerce").to_numpy(float)
        c_tr = ask_tr + fee_taker(ask_tr)
        ok_tr = np.isfinite(c_tr) & (c_tr > 0) & np.isfinite(p_oof) & \
            np.isfinite(sig_oof) & tr["hit"].notna().to_numpy()
        r_tr = np.full(len(tr), np.nan)
        hit_tr = tr["hit"].to_numpy(float)
        r_tr[ok_tr] = (hit_tr[ok_tr] - c_tr[ok_tr]) / c_tr[ok_tr]
        dates_tr = tr["date"].to_numpy(str)
        ptr = p_oof[ok_tr]
        sgtr = sig_oof[ok_tr]
        ctr = c_tr[ok_tr]
        dtr = dates_tr[ok_tr]
        rv = r_tr[ok_tr]

        tune = {"closed": {}, "lbfgs": {}}
        for k in K_GRID:
            fk = close_form_kelly(ptr, sgtr, k, ctr)
            lw = float(np.sum(np.log1p(np.clip(fk * rv, -0.999999, None))))
            tune["closed"][str(k)] = lw
        for k in K_GRID:
            fk = joint_lbfgs_slate(ptr, sgtr, ctr, k, dtr)
            lw = float(np.sum(np.log1p(np.clip(fk * rv, -0.999999, None))))
            tune["lbfgs"][str(k)] = lw
        k_closed = float(max(K_GRID, key=lambda k: tune["closed"][str(k)]))
        k_lbfgs = float(max(K_GRID, key=lambda k: tune["lbfgs"][str(k)]))
        log(fn, "tuned k closed", k_closed, "lbfgs", k_lbfgs,
            "train lw closed", {k: round(v, 2) for k, v in tune["closed"].items()})

        # ---------- test policies ----------
        te = te.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
        p_te = p_te[np.argsort(np.argsort(te.index))] if False else p_te
        # re-align: stage1 already sorted tr/te in the same order
        # (te was sorted inside stage1_fold; re-sort deterministically)
        ask_te = pd.to_numeric(te["ask"], errors="coerce").to_numpy(float)
        fee_te = fee_taker(ask_te)
        c_te = ask_te + fee_te
        r_te = (te["hit"].to_numpy(float) - c_te) / c_te
        fee_m = fee_maker(ask_te)
        c_m = ask_te + fee_m
        r_maker = (te["hit"].to_numpy(float) - c_m) / c_m
        dates_all = np.sort(te["date"].unique())
        date_to_idx = {d: i for i, d in enumerate(dates_all)}
        di = np.array([date_to_idx[d] for d in te["date"].to_numpy(str)], int)
        cb_date = Cluster(te["date"].to_numpy(str), seed=SEED + 101)
        cb_gid = Cluster(te["gid"].to_numpy(str), seed=SEED + 102)

        policies = {}
        for k in K_GRID:
            policies[f"robust_closed_k{k:g}"] = close_form_kelly(
                p_te, sig_te, k, c_te)
        policies[f"robust_closed_k{k_closed:g}"] = policies[
            f"robust_closed_k{k_closed:g}"]
        policies[f"robust_lbfgs_k{k_lbfgs:g}"] = joint_lbfgs_slate(
            p_te, sig_te, c_te, k_lbfgs, te["date"].to_numpy(str))
        for frac in FRACS:
            policies[f"fixed_frac_{frac:g}"] = fixed_frac_kelly(p_te, c_te, frac)
        # full Kelly (k=0) is already robust_closed_k0

        mres = {}
        lr_by_policy = {}
        for pol, fvec in policies.items():
            fvec = np.clip(np.asarray(fvec, float), 0.0, FMAX)
            met, lr = policy_metrics(te, fvec, r_te, r_maker, dates_all)
            mres[pol] = met
            lr_by_policy[pol] = lr
        fold_results[fn] = mres

        tuned_pol_closed = f"robust_closed_k{k_closed:g}"
        tuned_pol_lbfgs = f"robust_lbfgs_k{k_lbfgs:g}"
        base_pols = [f"fixed_frac_{x:g}" for x in FRACS]

        # paired tests: tuned robust variants vs each fixed-frac baseline
        for pol in (tuned_pol_closed, tuned_pol_lbfgs):
            for base in base_pols:
                for met_name in ("lw", "sharpe"):
                    if met_name == "lw":
                        diff = lr_by_policy[pol] - lr_by_policy[base]
                        sa = cb_date.daily_sums(lr_by_policy[pol])
                        sb = cb_date.daily_sums(lr_by_policy[base])
                        est_date = float(np.mean(sa - sb))
                        cd = cb_date.total_mean_ci(diff)
                        est_gid = float(np.mean(diff))
                        cg = cb_gid.mean_ci(diff)
                    else:
                        est_date = float(mres[pol]["sharpe_daily_annualized"] -
                                         mres[base]["sharpe_daily_annualized"])
                        cd = cb_date.sharpe_pair_ci(lr_by_policy[pol],
                                                    lr_by_policy[base])
                        ga = cb_gid.daily_sums(lr_by_policy[pol])
                        gb_ = cb_gid.daily_sums(lr_by_policy[base])
                        est_gid = float(np.mean(ga) / np.std(ga, ddof=1) * np.sqrt(252.0) -
                                        np.mean(gb_) / np.std(gb_, ddof=1) * np.sqrt(252.0)) \
                            if np.std(ga, ddof=1) > 0 and np.std(gb_, ddof=1) > 0 else 0.0
                        cg = cb_gid.sharpe_pair_ci(lr_by_policy[pol],
                                                   lr_by_policy[base])
                    tests.append({
                        "test": f"{pol}|{fn}|{met_name}|vs_{base}|date",
                        "policy": pol, "baseline": base, "fold": fn,
                        "metric": met_name, "cluster": "date",
                        "est": est_date, "ci95": cd["ci95"], "p": cd["p_le0"]})
                    tests.append({
                        "test": f"{pol}|{fn}|{met_name}|vs_{base}|gid",
                        "policy": pol, "baseline": base, "fold": fn,
                        "metric": met_name, "cluster": "gid",
                        "est": est_gid, "ci95": cg["ci95"], "p": cg["p_le0"]})

        stage2_meta[fn] = {
            "k_grid": K_GRID,
            "tuned_k_closed": k_closed,
            "tuned_k_lbfgs": k_lbfgs,
            "train_oof_logwealth_by_k": tune,
            "f_max": FMAX,
            "daily_budget_lbfgs": DAILY_BUDGET,
            "policy_summary": {p: {k: v for k, v in mres[p].items()}
                               for p in policies},
        }
        log(fn, "policy summary:")
        for p in sorted(mres):
            log("  ", p, "bets", mres[p]["n_bets"],
                "LW", round(mres[p]["mean_daily_log_growth"], 6),
                "Sharpe", round(mres[p]["sharpe_daily_annualized"], 3),
                "MaxDD", round(mres[p]["max_drawdown"], 4),
                "ROI", None if mres[p]["fee_adjusted_roi"] is None
                else round(mres[p]["fee_adjusted_roi"], 4))

    # -----------------------------------------------------------------------
    # F3 zero-refit Dec 2026 real-ask check
    # -----------------------------------------------------------------------
    log("F3 forward rows", len(fwd))
    f3_result = {"status": "not_run"}
    if len(fwd) > 0:
        lam_all = stage1_data["F2"]["lam"]
        preds_fwd, mfwd = fit_families267(panel, fwd, seed=SEED)
        Pfwd = np.column_stack([preds_fwd[f] for f in FAMILIES])
        p_fwd = clip_probs(Pfwd @ lam_all)
        sig_fwd = Pfwd.std(axis=1, ddof=0)
        ask_f3 = pd.to_numeric(fwd["ask"], errors="coerce").to_numpy(float)
        fee_f3 = fee_taker(ask_f3)
        c_f3 = ask_f3 + fee_f3
        r_f3 = (fwd["hit"].to_numpy(float) - c_f3) / c_f3
        fee_m3 = fee_maker(ask_f3)
        r_maker3 = (fwd["hit"].to_numpy(float) - (ask_f3 + fee_m3)) / (ask_f3 + fee_m3)
        dates_all_f3 = np.sort(fwd["date"].unique())
        cb_date3 = Cluster(fwd["date"].to_numpy(str), seed=SEED + 301)
        cb_gid3 = Cluster(fwd["gid"].to_numpy(str), seed=SEED + 302)

        k_closed_f3 = stage2_meta["F2"]["tuned_k_closed"]
        k_lbfgs_f3 = stage2_meta["F2"]["tuned_k_lbfgs"]
        f3_policies = {}
        for k in K_GRID:
            f3_policies[f"robust_closed_k{k:g}"] = close_form_kelly(
                p_fwd, sig_fwd, k, c_f3)
        f3_policies[f"robust_lbfgs_k{k_lbfgs_f3:g}"] = joint_lbfgs_slate(
            p_fwd, sig_fwd, c_f3, k_lbfgs_f3, fwd["date"].to_numpy(str))
        for frac in FRACS:
            f3_policies[f"fixed_frac_{frac:g}"] = fixed_frac_kelly(
                p_fwd, c_f3, frac)

        f3_pol = {}
        lr3 = {}
        for pol, fv in f3_policies.items():
            fv = np.clip(np.asarray(fv, float), 0.0, FMAX)
            met, lr = policy_metrics(fwd, fv, r_f3, r_maker3, dates_all_f3)
            f3_pol[pol] = met
            lr3[pol] = lr
        tuned_pols_f3 = [f"robust_closed_k{k_closed_f3:g}",
                         f"robust_lbfgs_k{k_lbfgs_f3:g}"]
        for pol in tuned_pols_f3:
            for base in [f"fixed_frac_{x:g}" for x in FRACS]:
                for met_name in ("lw", "sharpe"):
                    if met_name == "lw":
                        diff = lr3[pol] - lr3[base]
                        sa = cb_date3.daily_sums(lr3[pol])
                        sb = cb_date3.daily_sums(lr3[base])
                        est_date = float(np.mean(sa - sb))
                        cd = cb_date3.total_mean_ci(diff)
                        est_gid = float(np.mean(diff))
                        cg = cb_gid3.mean_ci(diff)
                    else:
                        est_date = float(f3_pol[pol]["sharpe_daily_annualized"] -
                                         f3_pol[base]["sharpe_daily_annualized"])
                        cd = cb_date3.sharpe_pair_ci(lr3[pol], lr3[base])
                        ga = cb_gid3.daily_sums(lr3[pol])
                        gb_ = cb_gid3.daily_sums(lr3[base])
                        est_gid = float(np.mean(ga) / np.std(ga, ddof=1) * np.sqrt(252.0) -
                                        np.mean(gb_) / np.std(gb_, ddof=1) * np.sqrt(252.0)) \
                            if np.std(ga, ddof=1) > 0 and np.std(gb_, ddof=1) > 0 else 0.0
                        cg = cb_gid3.sharpe_pair_ci(lr3[pol], lr3[base])
                    tests.append({
                        "test": f"{pol}|F3|{met_name}|vs_{base}|date",
                        "policy": pol, "baseline": base, "fold": "F3",
                        "metric": met_name, "cluster": "date",
                        "est": est_date, "ci95": cd["ci95"], "p": cd["p_le0"]})
                    tests.append({
                        "test": f"{pol}|F3|{met_name}|vs_{base}|gid",
                        "policy": pol, "baseline": base, "fold": "F3",
                        "metric": met_name, "cluster": "gid",
                        "est": est_gid, "ci95": cg["ci95"], "p": cg["p_le0"]})
        f3_result = {
            "status": "ok", "n": int(len(fwd)),
            "by_sport": {k: int(v) for k, v in fwd["sport"].value_counts().items()},
            "by_season": {k: int(v) for k, v in fwd["season"].value_counts().items()},
            "pcal_brier": f220.brier(p_fwd, fwd["hit"].to_numpy(float)),
            "pcal_ece10": f220.ece_10bin(p_fwd, fwd["hit"].to_numpy(float)),
            "tuned_k_closed": k_closed_f3,
            "tuned_k_lbfgs": k_lbfgs_f3,
            "policy_summary": f3_pol,
        }
        log("F3 policy summary:")
        for p in sorted(f3_pol):
            log("  ", p, "bets", f3_pol[p]["n_bets"],
                "LW", round(f3_pol[p]["mean_daily_log_growth"], 6),
                "Sharpe", round(f3_pol[p]["sharpe_daily_annualized"], 3),
                "MaxDD", round(f3_pol[p]["max_drawdown"], 4),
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

    gate = {}
    for variant in ("robust_closed", "robust_lbfgs"):
        checks = {}
        ok_all = True
        for fn in ("F1", "F2"):
            k_t = stage2_meta[fn]["tuned_k_closed" if variant == "robust_closed"
                               else "tuned_k_lbfgs"]
            pol = f"{variant}_k{k_t:g}"
            mr = fold_results[fn]
            # best fixed fractional baseline by OOS Sharpe in this fold
            base_pols = [f"fixed_frac_{x:g}" for x in FRACS]
            best_base = max(base_pols,
                            key=lambda b: mr[b]["sharpe_daily_annualized"])
            best = mr[best_base]
            rob = mr[pol]
            sharpe_better = rob["sharpe_daily_annualized"] > best["sharpe_daily_annualized"]
            dd_better = rob["max_drawdown"] < best["max_drawdown"]
            # log-growth CI vs best baseline (date-clustered, BH q)
            key_lw = f"{pol}|{fn}|lw|vs_{best_base}|date"
            tt = tmap.get(key_lw)
            lw_sig = bool(tt and tt["ci95"][0] is not None and tt["ci95"][0] > 0
                          and tt["q_bh"] is not None and tt["q_bh"] <= 0.05)
            cond = bool((sharpe_better and dd_better) or lw_sig)
            comparisons = {}
            for base in base_pols:
                for met_name in ("lw", "sharpe"):
                    tkey = f"{pol}|{fn}|{met_name}|vs_{base}|date"
                    t2 = tmap.get(tkey)
                    comparisons[f"{met_name}_vs_{base}"] = {
                        "est": None if t2 is None else t2["est"],
                        "ci95_date": None if t2 is None else t2["ci95"],
                        "q_bh": None if t2 is None else t2["q_bh"],
                        "q_holm": None if t2 is None else t2["q_holm"],
                    }
            checks[fn] = {
                "policy": pol, "tuned_k": k_t,
                "sharpe": rob["sharpe_daily_annualized"],
                "best_baseline": best_base,
                "best_baseline_sharpe": best["sharpe_daily_annualized"],
                "max_drawdown": rob["max_drawdown"],
                "best_baseline_max_drawdown": best["max_drawdown"],
                "sharpe_better": bool(sharpe_better),
                "dd_better": bool(dd_better),
                "lw_sig_faster_than_best": lw_sig,
                "pass": cond, "comparisons": comparisons,
            }
            ok_all = ok_all and cond
        f3_nonneg = False
        f3_info = {"available": f3_result.get("status") == "ok"}
        if f3_result.get("status") == "ok":
            k3 = stage2_meta["F2"]["tuned_k_closed" if variant == "robust_closed"
                              else "tuned_k_lbfgs"]
            pol3 = f"{variant}_k{k3:g}"
            ps = f3_result["policy_summary"][pol3]
            roi_ok = ps["fee_adjusted_roi"] is not None and ps["fee_adjusted_roi"] >= 0
            lw_ok = ps["mean_daily_log_growth"] >= 0
            f3_nonneg = bool(roi_ok and lw_ok)
            f3_info.update({
                "policy": pol3,
                "fee_adjusted_roi": ps["fee_adjusted_roi"],
                "mean_daily_log_growth": ps["mean_daily_log_growth"],
                "max_drawdown": ps["max_drawdown"],
                "roi_nonneg": bool(roi_ok), "log_wealth_nonneg": bool(lw_ok),
            })
        deploy = bool(ok_all and f3_nonneg)
        gate[variant] = {
            "deployable_fix": deploy,
            "f1_f2_pass": bool(ok_all),
            "f3_nonnegative": f3_nonneg,
            "fold_checks": checks,
            "f3_check": f3_info,
        }

    any_deploy = any(gate[v]["deployable_fix"] for v in gate)
    verdict = "DEPLOYABLE FIX" if any_deploy else "NO EDGE"

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("Epistemic-ball minimax robust Kelly "
                       "f_rob(k)=max(0,((p_hat-k*sigma_ens)-c)/(1-c)) and its "
                       "L-BFGS joint-slate counterpart beat best fixed fractional "
                       "Kelly on OOS Sharpe and max drawdown across F1/F2 and stay "
                       "non-negative on F3 real asks."),
        "data_note": ("Read-only derived parquet: fs_parlay_legs.parquet with "
                      "FBQ-174/FBQ-220 features and p_prior; F3 uses "
                      "fs_parlay_forward_legs.parquet (Dec 2026 real Kalshi asks, "
                      "NBA/NHL). fs_nba_base.parquet supplies prior features via the "
                      "FBQ-220 builder. No SQLite opened."),
        "panel_verification": verify,
        "panel_counts": {
            "historical_rows": int(len(panel)),
            "historical_by_sport_season": {
                f"{k[0]}|{k[1]}": int(v)
                for k, v in panel.groupby(["sport", "season"]).size().items()},
            "forward_rows": int(len(fwd)),
        },
        "folds": fold_meta,
        "stage1_families": FAMILIES,
        "stage1_meta": stage1_meta,
        "stage2_meta": stage2_meta,
        "fold_results": fold_results,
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
    A = L.append
    A("# FBQ-267 - Epistemic-Ball Minimax Robust Kelly Sizing vs Analytic Fractional Kelly")
    A("")
    A("Generated: %s. Study: FBQ-267. **Verdict: %s**." % (
        dt.datetime.now().isoformat(timespec="seconds"), verdict))
    A("")
    A("## 1. Hypothesis and design")
    A("")
    A("FBQ-249 found cross-family ensemble disagreement `sigma_ens` did not improve "
      "90-99% tail ECE because Stage-1 probabilities were already calibrated on "
      "average; FBQ-250 found sizing is where epistemic uncertainty matters most. "
      "Hypothesis: maximizing worst-case log-wealth over the epistemic ball "
      "`p in [p_hat - k*sigma_ens, p_hat + k*sigma_ens]` yields the closed-form "
      "shrinkage stake `f_rob(k) = max(0, ((p_hat - k*sigma_ens) - c)/(1 - c))`, "
      "and its differentiable L-BFGS multi-bet joint-slate counterpart, which "
      "should beat fixed fractional Kelly (0.1x/0.25x/0.5x) OOS on Sharpe, max "
      "drawdown, and F3 real-ask transfer.")
    A("")
    A("- Stage-1 (frozen before Stage-2): 4 families -- LightGBM, CatBoost, "
      "Logistic/Spline (`SplineTransformer` on core price/prior logits + L2 "
      "logistic), Tabular MLP -- nested K=%d date-blocked OOF on train folds, "
      "full-train fit on test folds; simplex Brier stack; "
      "`sigma_ens = std(p_lgbm, p_cat, p_logit_spline, p_mlp)`." % K_OOF)
    A("- Stage-2: exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; `c = ask + fee`; "
      "`r_net = (hit - c)/c`; per-bet cap `f in [0, %.2f]`." % FMAX)
    A("- `robust_closed(k)`: `clip(max(0, ((p_hat - k*sigma_ens) - c)/(1 - c)), 0, FMAX)`.")
    A("- `robust_lbfgs(k)`: per-date L-BFGS-B joint allocation with worst-case "
      "`p_low = p_hat - k*sigma_ens`, per-slate stake budget %.2f and box bounds." % DAILY_BUDGET)
    A("- Baselines: fixed fractional Kelly `frac * clip((p_hat - c)/(1-c), 0, FMAX)` "
      "for `frac in {0.1, 0.25, 0.5}` (equivalent to analytic fractional Kelly).")
    A("- `k in %s` tuned ONLY on nested train-OOF dates by realized fee-adjusted "
      "log-wealth." % K_GRID)
    A("")
    A("## 2. Data and fixed chronological split")
    A("")
    A("- Read-only derived parquets: `fs_parlay_legs.parquet` (NBA/NFL/NHL, "
      "FBQ-220 builder features and `p_prior`), `fs_parlay_forward_legs.parquet` "
      "(F3 Dec 2026 real Kalshi asks, NBA/NHL); `fs_nba_base.parquet` prior "
      "features enter through the FBQ-220 builder. No SQLite opened.")
    A("- Nov 28-29 excluded in every season; zero `gid` overlap and strict "
      "chronology asserted.")
    A("")
    A("| Fold | Train seasons | Test season | n_train | n_test | Test by sport | Train window | Test window |")
    A("|---|---|---|---|---|---|---|---|")
    for fm in fold_meta:
        A("| %s | %s | %s | %d | %d | %s | %s to %s | %s to %s |" % (
            fm["name"], ",".join(fm["train_seasons"]), fm["test_season"],
            fm["n_train"], fm["n_test"],
            ", ".join("%s=%d" % (k, v) for k, v in fm["n_test_by_sport"].items()),
            fm["train_min_date"], fm["train_max_date"],
            fm["test_min_date"], fm["test_max_date"]))
    A("")
    A("## 3. Stage-1 calibration (frozen before Stage-2)")
    A("")
    A("| Fold | Stack Brier weights (lgbm/cat/logit_spline/mlp) | Train OOF Brier | Train OOF ECE | Test Brier | Test Log-loss | Test ECE | Mean sigma_ens |")
    A("|---|---|---|---|---|---|---|---|")
    for fn in ("F1", "F2"):
        m = stage1_meta[fn]
        w = m["stack_weights_brier"]
        A("| %s | %.3f / %.3f / %.3f / %.3f | %s | %s | %s | %s | %s | %s |" % (
            fn, w["lgbm"], w["cat"], w["logit_spline"], w["mlp"],
            f4(m["train_oof_brier"]), f4(m["train_oof_ece10"]),
            f4(m["test_pcal_brier"]), f4(m["test_pcal_logloss"]),
            f4(m["test_pcal_ece10"]), f4(m["test_sigma_mean"])))
    A("")
    A("## 4. Tuned k on nested train-OOF dates")
    A("")
    A("| Fold | Variant | k* | Train OOF log-wealth by k |")
    A("|---|---|---|---|")
    for fn in ("F1", "F2"):
        s2 = stage2_meta[fn]
        for variant, key in (("robust_closed", "closed"), ("robust_lbfgs", "lbfgs")):
            lw = s2["train_oof_logwealth_by_k"][key]
            A("| %s | %s | %g | %s |" % (
                fn, variant, s2["tuned_k_" + key],
                ", ".join("%s:%.2f" % (k, lw[k]) for k in lw)))
    A("")
    A("## 5. OOS F1/F2 policy results (taker fees)")
    A("")
    A("| Fold | Policy | n_bets | Mean f | Mean daily log-growth | Sharpe (daily ann.) | Max drawdown | Bankroll from <redacted> | Ruin | Fee-adj ROI | ROI maker |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for fn in ("F1", "F2"):
        for pol in sorted(fold_results[fn]):
            m = fold_results[fn][pol]
            A("| %s | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                fn, pol, m["n_bets"], f4(m["mean_f"]),
                f6(m["mean_daily_log_growth"]),
                f4(m["sharpe_daily_annualized"]), f4(m["max_drawdown"]),
                f4(m["terminal_bankroll_usd_from_10"]), m["ruin_flag"],
                f4(m["fee_adjusted_roi"]), f4(m["fee_adjusted_roi_maker"])))
    A("")
    A("## 6. Paired robust-vs-fixed-fraction tests (date- and gid-clustered bootstrap, B=%d)" % B_BOOT)
    A("")
    A("| Policy | Fold | Metric | Baseline | Est delta | Date 95% CI | Date p(<=0) | Gid 95% CI | BH q | Holm q |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for t in tests:
        if t["cluster"] != "date":
            continue
        key_g = t["test"].replace("|date", "|gid")
        tg = tmap.get(key_g, {})
        A("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            t["policy"], t["fold"], t["metric"], t["baseline"],
            f6(t["est"]), cistr({"ci95": t["ci95"]}),
            f4(t.get("p")), cistr({"ci95": tg.get("ci95")}),
            f4(t.get("q_bh")), f4(t.get("q_holm"))))
    A("")
    A("- Tests logged: %d; min p=%s; min BH q=%s; min Holm q=%s; BH q<=0.05: %d; Holm q<=0.05: %d." % (
        mult["n_tests"], f4(mult["min_p"]), f4(mult["min_q_bh"]),
        f4(mult["min_q_holm"]), mult["n_bh_sig"], mult["n_holm_sig"]))
    A("- Positive est delta = robust variant better than baseline.")
    A("")
    A("## 7. F3 zero-refit Dec 2026 real-ask secondary check")
    A("")
    if f3_result.get("status") == "ok":
        A("F3 rows: %d (%s); p_hat Brier %s, ECE %s. Stage-1 refit on "
          "2023-24..2025-26 with frozen F2 stack weights; k frozen from F2 training tune." % (
              f3_result["n"],
              ", ".join("%s=%d" % (k, v) for k, v in f3_result["by_sport"].items()),
              f4(f3_result["pcal_brier"]), f4(f3_result["pcal_ece10"])))
        A("")
        A("| Policy | n_bets | Mean daily log-growth | Sharpe (daily ann.) | Max drawdown | Bankroll from <redacted> | Ruin | Fee-adj ROI | ROI maker |")
        A("|---|---|---|---|---|---|---|---|---|")
        for pol in sorted(f3_result["policy_summary"]):
            m = f3_result["policy_summary"][pol]
            A("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                pol, m["n_bets"], f6(m["mean_daily_log_growth"]),
                f4(m["sharpe_daily_annualized"]), f4(m["max_drawdown"]),
                f4(m["terminal_bankroll_usd_from_10"]), m["ruin_flag"],
                f4(m["fee_adjusted_roi"]), f4(m["fee_adjusted_roi_maker"])))
    else:
        A("F3 not run (no forward rows).")
    A("")
    A("## 8. Pass/Fail gate")
    A("")
    A("- **DEPLOYABLE FIX**: tuned Minimax Robust Kelly beats the best fixed-fraction "
      "baseline on BOTH OOS Sharpe and max drawdown in both F1 and F2 (or has "
      "log-growth 95% CI > 0 with BH q<=0.05) AND stays non-negative (ROI and "
      "log-growth >= 0) on F3 real asks.")
    A("- **NO EDGE**: fixed fractional Kelly matches or beats the sigma_ens-based "
      "minimax shrinkage.")
    A("")
    for variant in ("robust_closed", "robust_lbfgs"):
        g = gate[variant]
        A("- `%s`: deployable_fix=%s, f1_f2_pass=%s, f3_nonnegative=%s." % (
            variant, g["deployable_fix"], g["f1_f2_pass"], g["f3_nonnegative"]))
        for fn in ("F1", "F2"):
            c = g["fold_checks"][fn]
            A("  - %s: policy=%s k=%g Sharpe=%s vs best baseline %s Sharpe=%s "
              "maxDD=%s vs %s; sharpe_better=%s dd_better=%s lw_sig=%s pass=%s." % (
                  fn, c["policy"], c["tuned_k"], f4(c["sharpe"]),
                  c["best_baseline"], f4(c["best_baseline_sharpe"]),
                  f4(c["max_drawdown"]), f4(c["best_baseline_max_drawdown"]),
                  c["sharpe_better"], c["dd_better"],
                  c["lw_sig_faster_than_best"], c["pass"]))
        f3c = g["f3_check"]
        if f3c.get("available"):
            A("  - F3: policy=%s ROI=%s mean daily LW=%s maxDD=%s roi_nonneg=%s lw_nonneg=%s." % (
                f3c.get("policy"), f4(f3c.get("fee_adjusted_roi")),
                f6(f3c.get("mean_daily_log_growth")), f4(f3c.get("max_drawdown")),
                f3c.get("roi_nonneg"), f3c.get("log_wealth_nonneg")))
    A("- **Verdict: %s**." % verdict)
    A("")
    A("## 9. Limitations")
    A("- F1/F2 asks are stored market-implied book/translated price proxies, not "
      "executable Kalshi asks; F3 is the only real-ask panel and is a zero-refit "
      "sanity check.")
    A("- `sigma_ens` measures cross-family ensemble disagreement, not true parameter "
      "estimation uncertainty; the epistemic ball is a proxy.")
    A("- The L-BFGS joint-slate variant adds a per-date stake budget (%.2f); the "
      "closed-form is unconstrained except the per-bet cap (%.2f)." % (DAILY_BUDGET, FMAX))
    A("- Log-wealth and drawdown use sequential per-row compounding in chronological "
      "order; Sharpe annualizes the per-date log-growth series by sqrt(252).")
    A("- No raw prediction dumps are retained.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log("md written", OUT_MD)

    # -----------------------------------------------------------------------
    # 5-line verified summary appended to MASTER_FINDINGS.md
    # -----------------------------------------------------------------------
    def pol_metric(fn, key):
        mr = fold_results[fn]
        return mr.get(key, {})

    A_lines = []
    A_lines.append("")
    A_lines.append("## FBQ-267 - Epistemic-ball minimax robust Kelly vs fractional Kelly (5-line summary)")
    f1_pol = gate["robust_closed"]["fold_checks"]["F1"]["policy"]
    f2_pol = gate["robust_closed"]["fold_checks"]["F2"]["policy"]
    if f3_result.get("status") == "ok":
        f3m = f3_result["policy_summary"].get(
            f"robust_closed_k{stage2_meta['F2']['tuned_k_closed']:g}", {})
        f3ss = "F3 real-ask ROI %s, mean daily LW %s, n=%d" % (
            f4(f3m.get("fee_adjusted_roi")), f6(f3m.get("mean_daily_log_growth")),
            f3_result["n"])
    else:
        f3ss = "F3 not available"
    A_lines.append(
        "1. OOS metric: closed-form robust Kelly tuned k* F1=%g/F2=%g; F1 Sharpe %s, maxDD %s; "
        "F2 Sharpe %s, maxDD %s; %s." % (
            stage2_meta["F1"]["tuned_k_closed"],
            stage2_meta["F2"]["tuned_k_closed"],
            f4(pol_metric("F1", f1_pol).get("sharpe_daily_annualized")),
            f4(pol_metric("F1", f1_pol).get("max_drawdown")),
            f4(pol_metric("F2", f2_pol).get("sharpe_daily_annualized")),
            f4(pol_metric("F2", f2_pol).get("max_drawdown")), f3ss))
    A_lines.append(
        "2. 95%% CI / multiplicity: %d paired tests, min BH q=%s, min Holm q=%s, BH-significant %d; "
        "best fixed-fraction F1 %s (Sharpe %s), F2 %s (Sharpe %s)." % (
            mult["n_tests"], f4(mult["min_q_bh"]), f4(mult["min_q_holm"]),
            mult["n_bh_sig"],
            gate["robust_closed"]["fold_checks"]["F1"]["best_baseline"],
            f4(gate["robust_closed"]["fold_checks"]["F1"]["best_baseline_sharpe"]),
            gate["robust_closed"]["fold_checks"]["F2"]["best_baseline"],
            f4(gate["robust_closed"]["fold_checks"]["F2"]["best_baseline_sharpe"])))
    A_lines.append(
        "3. Mechanism: worst-case probability p_hat - k*sigma_ens shrinks stake on "
        "high-disagreement rows; L-BFGS joint-slate variant tuned k F1=%g/F2=%g." % (
            stage2_meta["F1"]["tuned_k_lbfgs"],
            stage2_meta["F2"]["tuned_k_lbfgs"]))
    A_lines.append(
        "4. Verdict: **%s**; F1/F2 pass=%s, F3 non-negative=%s for robust_closed." % (
            verdict, gate["robust_closed"]["f1_f2_pass"],
            gate["robust_closed"]["f3_nonnegative"]))
    A_lines.append(
        "5. Artifacts: `fbq267_epistemic_ball_minimax_robust_kelly.py`, `.json`, `.md` "
        "(no raw prediction dumps retained).")
    with open(MASTER, "a") as fh:
        fh.write("\n".join(A_lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")
    log("done in %.1fs" % (time.time() - t_all))


if __name__ == "__main__":
    main()
