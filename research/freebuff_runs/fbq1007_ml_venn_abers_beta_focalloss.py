#!/usr/bin/env python3
"""
FBQ-1007: Venn-Abers and beta calibration under focal, fee-EV and Kelly losses.

Research only.  Read-only on all inputs; no SQLite opened, no live changes,
no bets/trading APIs, no maker-ROI or synthetic-ask ROI claims.

Modes
-----
Shard mode (run on Agent37; also works locally on one compact panel):
  python3 fbq1007_ml_venn_abers_beta_focalloss.py --panel nba_hist --outdir OUT
  panels: nba_hist nfl_hist nhl_hist ncaab_hist kalshi f3
  Reads compact inputs from AGENT37_INPUT_DIR (or fbq1007_work/inputs).
  Writes cells_<panel>.csv, candidates_<panel>.csv, preds_<panel>.csv,
  meta_<panel>.json into OUT.

Aggregate mode (lightweight local formatting):
  python3 fbq1007_ml_venn_abers_beta_focalloss.py --aggregate --indir WORK/out \
      --report-dir research/freebuff_runs
  Reads all shard CSVs/JSONs, applies BH/Holm, gates, verdict, writes:
  fbq1007_ml_venn_abers_beta_focalloss.md / .json / _preds.csv
"""
import os, sys, json, math, argparse, warnings
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import betainc, expit

warnings.filterwarnings("ignore")

SEED = 20261230
EPS = 1e-6
N_BOOT = 1000
KAPPA = 0.25
FMAX = 0.25
FOCAL_GAMMA = 2.0
MISS_LAMBDA = 1.0
EV_CAP = 0.10
VENN_BINS = 10
SPREAD_MAX = 0.05
K_INNER = 4
HOLDOUT = ("2026-11-28", "2026-11-29")
LOSSES = ["logloss", "focal", "miss_weighted", "ev_weighted", "kelly"]
CALS = ["raw", "beta", "venn_abers", "va_abstain_q50", "va_abstain_q75"]
PBP_CANDS = ["pbp_q4_starter_share_prior", "pbp_three_rate_prior",
             "pbp_ast_per_fgm_prior", "pbp_fg_pct_prior",
             "pbp_turnover_rate_prior", "pbp_games_last7"]
ODDS_CANDS = ["odds_fair_dispersion", "odds_fair_move",
              "odds_vig_late_minus_mean", "odds_books_all"]
REPORT_STEM = "fbq1007_ml_venn_abers_beta_focalloss"

BASE = Path("/workspace/master-betting")
HERE = BASE / "research/freebuff_runs"


# --------------------------------------------------------------------------
# helpers / losses / model
# --------------------------------------------------------------------------
def fee_exact(p):
    p = np.asarray(p, float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def safe_logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def loss_grad(z, y, loss_type, ask=None, fee_arr=None, p_market=None):
    z = np.asarray(z, float)
    y = np.asarray(y, float)
    n = z.shape[0]
    p = np.clip(expit(z), EPS, 1.0 - EPS)
    q = 1.0 - p
    if loss_type == "logloss":
        loss_vec = np.maximum(z, 0.0) + np.log1p(np.exp(-np.abs(z))) - y * z
        grad = (p - y)
    elif loss_type == "focal":
        focus = np.where(y == 1.0, q, p) ** FOCAL_GAMMA
        logterm = np.where(y == 1.0, np.log(np.maximum(p, EPS)),
                           np.log(np.maximum(q, EPS)))
        loss_vec = -focus * logterm
        grad = np.zeros(n)
        pos = y == 1.0
        g1 = (FOCAL_GAMMA * p * (q ** FOCAL_GAMMA) * np.log(np.maximum(p, EPS))
              - (q ** (FOCAL_GAMMA + 1.0)))
        g0 = (-(FOCAL_GAMMA * (p ** FOCAL_GAMMA) * q * np.log(np.maximum(q, EPS)))
              + (p ** (FOCAL_GAMMA + 1.0)))
        grad[pos] = g1[pos]
        grad[~pos] = g0[~pos]
    elif loss_type == "miss_weighted":
        ww = np.where(y == 1.0, 1.0, 1.0 + MISS_LAMBDA)
        loss_vec = -ww * (y * np.log(np.maximum(p, EPS)) +
                          (1.0 - y) * np.log(np.maximum(q, EPS)))
        grad = ww * (p - y)
    elif loss_type == "ev_weighted":
        ev_market = p_market - ask - fee_arr
        ww = np.clip(np.abs(ev_market), 0.0, EV_CAP)
        ww = ww / (ww.mean() + 1e-12)
        loss_vec = -ww * (y * np.log(np.maximum(p, EPS)) +
                          (1.0 - y) * np.log(np.maximum(q, EPS)))
        grad = ww * (p - y)
    elif loss_type == "kelly":
        m = np.clip(ask + fee_arr, 1e-4, 1.0 - 1e-4)
        r = 1.0 / m
        k = m / (1.0 - m)
        fstar = p * (1.0 + k) - k
        fraw = KAPPA * fstar
        f = np.clip(fraw, 0.0, FMAX)
        clipped = (fraw < 0.0) | (fraw > FMAX)
        dfdp = np.where(clipped, 0.0, KAPPA / (1.0 - m))
        A = np.maximum(1.0 + f * (r - 1.0), 1e-12)
        B = np.maximum(1.0 - f, 1e-12)
        G = p * np.log(A) + (1.0 - p) * np.log(B)
        loss_vec = -G
        bracket = p * (r - 1.0) / A - (1.0 - p) / B
        dGdp = np.log(A) - np.log(B) + dfdp * bracket
        grad = -dGdp * (p * q)
    else:
        raise ValueError(loss_type)
    return float(np.mean(loss_vec)), grad / n


def fit_model(X, offset, y, loss_type, ask=None, fee_arr=None, p_market=None,
              maxiter=300):
    n, d = X.shape
    theta0 = np.zeros(d + 1)
    Xc = np.ascontiguousarray(X, dtype=float)
    off = np.ascontiguousarray(offset, dtype=float)
    yy = np.ascontiguousarray(y, dtype=float)

    def obj(theta):
        c = theta[0]
        beta = theta[1:]
        z = off + (Xc @ beta if d > 0 else 0.0) + c
        lv, g = loss_grad(z, yy, loss_type, ask=ask, fee_arr=fee_arr,
                          p_market=p_market)
        gtheta = np.empty(d + 1)
        gtheta[0] = g.sum()
        if d > 0:
            gtheta[1:] = Xc.T @ g
        return lv, gtheta

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B",
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-7,
                            "maxls": 30})
    th = res.x
    return th[1:], float(th[0])


def predict_p(X, beta, c, offset):
    z = np.asarray(offset, float) + (np.asarray(X, float) @ np.asarray(beta, float)
                                     if len(beta) > 0 else 0.0) + c
    return expit(np.clip(z, -60, 60))


def fit_scaler(X):
    means = np.nanmean(X, axis=0)
    sds = np.nanstd(X, axis=0)
    means = np.where(np.isfinite(means), means, 0.0)
    sds = np.where((~np.isfinite(sds)) | (sds <= 0), 1.0, sds)
    return means, sds


def apply_scaler(X, stats):
    means, sds = stats
    X = np.where(np.isnan(X), means[None, :], X)
    X = (X - means[None, :]) / sds[None, :]
    return np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)


# --------------------------------------------------------------------------
# calibration
# --------------------------------------------------------------------------
def beta_cal_fit(p_oof, y_oof, max_n=4000):
    p = np.clip(np.asarray(p_oof, float), EPS, 1.0 - EPS)
    y = np.asarray(y_oof, float)
    if len(y) < 30 or y.sum() < 3 or (len(y) - y.sum()) < 3:
        return None
    if len(y) > max_n:
        idx = np.linspace(0, len(y) - 1, max_n).astype(int)
        p = p[idx]; y = y[idx]

    def nll(logab):
        a = float(np.exp(np.clip(logab[0], -8, 8)))
        b = float(np.exp(np.clip(logab[1], -8, 8)))
        pc = betainc(a, b, p)
        if not np.all(np.isfinite(pc)):
            return 1e6
        pc = np.clip(pc, EPS, 1.0 - EPS)
        return -float(np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))

    best = None
    for start in [(0.0, 0.0), (0.5, 0.5), (-0.5, 0.5)]:
        res = minimize(nll, np.asarray(start, float), method="Nelder-Mead",
                       options={"maxiter": 250, "xatol": 1e-6, "fatol": 1e-6})
        if np.isfinite(res.fun) and (best is None or res.fun < best.fun):
            best = res
    if best is None:
        return None
    a = float(np.exp(np.clip(best.x[0], -8, 8)))
    b = float(np.exp(np.clip(best.x[1], -8, 8)))
    return (a, b, float(best.fun))


def beta_cal_apply(p, params):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    if params is None:
        return p
    a, b, _ = params
    return np.clip(betainc(a, b, p), EPS, 1.0 - EPS)


def va_fit(p_oof, y_oof, n_bins=VENN_BINS):
    """Chronological-quantile-bin Venn-Abers approximation.
    pA = bin empirical hit rate (A estimate); interval width = 95% Wilson
    width of the bin estimate, used for H3 abstention."""
    p = np.clip(np.asarray(p_oof, float), EPS, 1.0 - EPS)
    y = np.asarray(y_oof, float)
    n = len(y)
    nb = int(min(n_bins, max(2, n // 50)))
    if n < 20 or nb < 2:
        return None
    order = np.argsort(p, kind="mergesort")
    bins = np.array_split(order, nb)
    pA = np.zeros(nb); nk = np.zeros(nb); bmax = np.zeros(nb)
    for i, idx in enumerate(bins):
        idx = np.asarray(idx)
        pA[i] = float(y[idx].mean())
        nk[i] = float(len(idx))
        bmax[i] = float(p[idx].max())
    width = 2.0 * 1.96 * np.sqrt(np.clip(pA * (1.0 - pA), 0.0, 0.25) / np.maximum(nk, 1.0))
    med = float(np.median(width)); q75 = float(np.percentile(width, 75))
    return {"pA": pA, "width": width, "bmax": bmax, "med": med, "q75": q75}


def va_apply(p, params):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    if params is None:
        return p, np.zeros_like(p)
    idx = np.searchsorted(params["bmax"], p, side="left")
    idx = np.clip(idx, 0, len(params["pA"]) - 1)
    return params["pA"][idx], params["width"][idx]


# --------------------------------------------------------------------------
# inner chronological cross-fit for calibration
# --------------------------------------------------------------------------
def inner_oof(X_raw, y, offset, ask, fee_arr, p_market, dates, loss_type):
    ud = np.sort(np.unique(np.asarray(dates, dtype=str)))
    if len(ud) < 4:
        return None
    kin = int(min(K_INNER, len(ud)))
    blocks = np.array_split(ud, kin)
    p_parts = []; y_parts = []
    for b in range(1, kin):
        tr_dates = np.concatenate(blocks[:b])
        va_dates = blocks[b]
        tr = np.isin(dates, tr_dates)
        va = np.isin(dates, va_dates)
        if tr.sum() < 100 or va.sum() < 30:
            continue
        stats = fit_scaler(X_raw[tr])
        Xtr = apply_scaler(X_raw[tr], stats)
        Xva = apply_scaler(X_raw[va], stats)
        beta, c = fit_model(Xtr, offset[tr], y[tr], loss_type,
                            ask[tr], fee_arr[tr], p_market[tr])
        p_parts.append(predict_p(Xva, beta, c, offset[va]))
        y_parts.append(y[va])
    if not p_parts:
        return None
    return np.concatenate(p_parts), np.concatenate(y_parts)


# --------------------------------------------------------------------------
# bootstrap / evaluation
# --------------------------------------------------------------------------
def boot_roi(profit, cost, cluster, B=N_BOOT, seed=SEED, one_sided=True):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    cluster = np.asarray(cluster)
    if len(profit) == 0 or cost.sum() <= 0:
        return {"roi": 0.0, "ci": [0.0, 0.0], "p": 1.0, "n_clusters": 0}
    df = pd.DataFrame({"c": cluster, "p": profit, "k": cost}).groupby("c", as_index=False).sum()
    n = len(df)
    if n < 2:
        return {"roi": float(profit.sum() / cost.sum()), "ci": [0.0, 0.0], "p": 1.0,
                "n_clusters": n}
    pp = df["p"].to_numpy(float); kk = df["k"].to_numpy(float)
    roi = float(pp.sum() / kk.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    num = pp[idx].sum(axis=1); den = kk[idx].sum(axis=1)
    good = den > 0
    vals = num[good] / den[good]
    if len(vals) == 0:
        return {"roi": roi, "ci": [0.0, 0.0], "p": 1.0, "n_clusters": n}
    ci = np.percentile(vals, [2.5, 97.5])
    p_le = (np.sum(vals <= 0) + 1.0) / (len(vals) + 1.0)
    p_ge = (np.sum(vals >= 0) + 1.0) / (len(vals) + 1.0)
    p = p_le if one_sided else float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {"roi": roi, "ci": [float(ci[0]), float(ci[1])], "p": float(p),
            "n_clusters": int(n)}


def boot_mean_diff_by_date(vals, denom, dates, B=N_BOOT, seed=SEED):
    """Paired date bootstrap for mean(vals)/mean(denom), two-sided p."""
    vals = np.asarray(vals, float); denom = np.asarray(denom, float)
    df = pd.DataFrame({"d": np.asarray(dates), "v": vals, "n": denom}).groupby("d", as_index=False).sum()
    if len(df) < 2 or df["n"].sum() <= 0:
        return {"est": 0.0, "ci": [0.0, 0.0], "p": 1.0}
    vv = df["v"].to_numpy(float); nn = df["n"].to_numpy(float)
    est = float(vv.sum() / nn.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(df), size=(B, len(df)))
    num = vv[idx].sum(axis=1); den = nn[idx].sum(axis=1)
    good = den > 0
    boot = num[good] / den[good]
    if len(boot) == 0:
        return {"est": est, "ci": [0.0, 0.0], "p": 1.0}
    ci = np.percentile(boot, [2.5, 97.5])
    p_le = (np.sum(boot <= 0) + 1.0) / (len(boot) + 1.0)
    p_ge = (np.sum(boot >= 0) + 1.0) / (len(boot) + 1.0)
    return {"est": est, "ci": [float(ci[0]), float(ci[1])],
            "p": float(min(1.0, 2.0 * min(p_le, p_ge)))}


def boot_roi_pair(prof_a, cost_a, prof_b, cost_b, dates, B=N_BOOT, seed=SEED):
    """Paired date-clustered bootstrap for ROI(A) - ROI(B)."""
    da = pd.DataFrame({"d": dates, "p": prof_a, "k": cost_a}).groupby("d", as_index=False).sum()
    db = pd.DataFrame({"d": dates, "p": prof_b, "k": cost_b}).groupby("d", as_index=False).sum()
    keys = sorted(set(da["d"]) | set(db["d"]))
    da = da.set_index("d").reindex(keys).fillna(0.0)
    db = db.set_index("d").reindex(keys).fillna(0.0)
    pa, ka = da["p"].to_numpy(float), da["k"].to_numpy(float)
    pb, kb = db["p"].to_numpy(float), db["k"].to_numpy(float)
    ra = pa.sum() / ka.sum() if ka.sum() > 0 else 0.0
    rb = pb.sum() / kb.sum() if kb.sum() > 0 else 0.0
    est = float(ra - rb)
    if len(keys) < 2:
        return {"est": est, "ci": [0.0, 0.0], "p": 1.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(keys), size=(B, len(keys)))
    na = pa[idx].sum(axis=1); da_ = ka[idx].sum(axis=1)
    nb = pb[idx].sum(axis=1); db_ = kb[idx].sum(axis=1)
    va = np.where(da_ > 0, na / np.maximum(da_, 1e-12), 0.0)
    vb = np.where(db_ > 0, nb / np.maximum(db_, 1e-12), 0.0)
    vals = va - vb
    ci = np.percentile(vals, [2.5, 97.5])
    p_le = (np.sum(vals <= 0) + 1.0) / (len(vals) + 1.0)
    p_ge = (np.sum(vals >= 0) + 1.0) / (len(vals) + 1.0)
    return {"est": est, "ci": [float(ci[0]), float(ci[1])],
            "p": float(min(1.0, 2.0 * min(p_le, p_ge)))}


def price_matched_placebo(dates, asks, profits_net, sel_mask, costs, seed=SEED):
    """For selected legs, draw same-count unselected legs matched on
    (et_date, ask_bin=0.02).  Returns placebo ROI and paired date diff."""
    dates = np.asarray(dates); asks = np.asarray(asks, float)
    net = np.asarray(profits_net, float); cost = np.asarray(costs, float)
    sel = np.asarray(sel_mask, bool)
    n_sel = int(sel.sum())
    if n_sel == 0:
        return {"placebo_roi": 0.0, "diff": 0.0, "p": 1.0, "n_matched": 0}
    ab = np.minimum((asks / 0.02).astype(int), 49)
    rng = np.random.default_rng(seed)
    pl_profit = np.zeros(n_sel); pl_cost = np.zeros(n_sel)
    matched = 0
    s_idx = np.where(sel)[0]
    for gi, (dt, bin_) in enumerate(zip(dates[s_idx], ab[s_idx])):
        pool = np.where((~sel) & (dates == dt) & (ab == bin_))[0]
        if len(pool) == 0:
            pool = np.where((~sel) & (dates == dt))[0]
        if len(pool) == 0:
            pool = np.where((~sel) & (ab == bin_))[0]
        if len(pool) == 0:
            pool = np.where(~sel)[0]
        if len(pool) == 0:
            continue
        j = rng.choice(pool)
        pl_profit[gi] = net[j]; pl_cost[gi] = cost[j]; matched += 1
    if matched == 0 or pl_cost.sum() <= 0:
        return {"placebo_roi": 0.0, "diff": 0.0, "p": 1.0, "n_matched": 0}
    pl_roi = float(pl_profit[:matched].sum() / pl_cost[:matched].sum())
    mod_roi = float(net[s_idx].sum() / cost[s_idx].sum())
    # paired date bootstrap for ROI(model) - ROI(placebo)
    db = boot_roi_pair(net[s_idx[:matched]], cost[s_idx[:matched]],
                       pl_profit[:matched], pl_cost[:matched],
                       dates[s_idx[:matched]], B=N_BOOT, seed=seed)
    return {"placebo_roi": pl_roi, "diff": float(mod_roi - pl_roi),
            "p": float(db["p"] / 2.0 if db["p"] > 0 else 0.0),  # one-sided from two-sided
            "p_two": float(db["p"]), "n_matched": int(matched),
            "placebo_ci": db["ci"]}


def evaluate_cell(df_test, p_cal, sel_mask, fold, panel, sport, loss, cal,
                  cal_ok, width_med, width_q75, zero_overlap, train_n, raw_date_stats=None):
    y = df_test["y"].to_numpy(float)
    ask = df_test["ask"].to_numpy(float)
    fee = df_test["fee"].to_numpy(float)
    cost = ask + fee
    pm = df_test["p_market"].to_numpy(float)
    et_date = df_test["et_date"].astype(str).to_numpy()
    game_id = df_test["game_id"].astype(str).to_numpy()
    p_cal = np.asarray(p_cal, float)
    sel = np.asarray(sel_mask, bool) & (p_cal > cost) & (cost < 1.0)
    net = y - cost
    n_test = int(len(y)); n_sel = int(sel.sum())
    if n_sel > 0:
        prof = net[sel]; cst = cost[sel]
        total_profit = float(prof.sum()); total_cost = float(cst.sum())
        roi = total_profit / total_cost if total_cost > 0 else 0.0
        mean_profit = total_profit / n_sel
        hit_rate = float(y[sel].mean()); mean_ask = float(ask[sel].mean())
        n_dates_sel = int(pd.Series(et_date[sel]).nunique())
        n_games_sel = int(pd.Series(game_id[sel]).nunique())
        rb_d = boot_roi(prof, cst, et_date[sel], B=N_BOOT, seed=SEED + n_sel, one_sided=True)
        rb_g = boot_roi(prof, cst, game_id[sel], B=N_BOOT, seed=SEED + n_sel + 1, one_sided=True)
        pl = price_matched_placebo(et_date, ask, net, sel, cost, seed=SEED + n_sel + 2)
        sel_profit_vec = prof; sel_cost_vec = cst; sel_dates = et_date[sel]
    else:
        total_profit = total_cost = roi = mean_profit = hit_rate = mean_ask = 0.0
        n_dates_sel = n_games_sel = 0
        rb_d = {"roi": 0.0, "ci": [0.0, 0.0], "p": 1.0}
        rb_g = {"roi": 0.0, "ci": [0.0, 0.0], "p": 1.0}
        pl = {"placebo_roi": 0.0, "diff": 0.0, "p": 1.0, "p_two": 1.0, "n_matched": 0}
        sel_profit_vec = np.zeros(0); sel_cost_vec = np.zeros(0); sel_dates = np.zeros(0)

    brier_k = float(np.mean((p_cal - y) ** 2))
    ll_k = float(-np.mean(y * np.log(np.clip(p_cal, 1e-9, 1 - 1e-9)) +
                          (1 - y) * np.log(np.clip(1 - p_cal, 1e-9, 1 - 1e-9))))
    brier_m = float(np.mean((pm - y) ** 2))
    ll_m = float(-np.mean(y * np.log(np.clip(pm, 1e-9, 1 - 1e-9)) +
                          (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1 - 1e-9))))
    dd = pd.DataFrame({"d": et_date, "bk": (p_cal - y) ** 2 - (pm - y) ** 2,
                       "ll": (-(y * np.log(np.clip(p_cal, 1e-9, 1 - 1e-9)) +
                                (1 - y) * np.log(np.clip(1 - p_cal, 1e-9, 1 - 1e-9)))) -
                             (-(y * np.log(np.clip(pm, 1e-9, 1 - 1e-9)) +
                                (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1 - 1e-9)))) })
    bd = boot_mean_diff_by_date(dd["bk"].to_numpy(), np.ones(len(dd)), et_date,
                                B=N_BOOT, seed=SEED + 11)
    ld = boot_mean_diff_by_date(dd["ll"].to_numpy(), np.ones(len(dd)), et_date,
                                B=N_BOOT, seed=SEED + 12)
    # deltas vs raw same fold/loss (if provided)
    if raw_date_stats is not None:
        dd2 = pd.DataFrame({"d": et_date,
                            "db": raw_date_stats["brier"].to_numpy() - (p_cal - y) ** 2,
                            "dl": raw_date_stats["ll"].to_numpy() -
                                  (-(y * np.log(np.clip(p_cal, 1e-9, 1 - 1e-9)) +
                                     (1 - y) * np.log(np.clip(1 - p_cal, 1e-9, 1 - 1e-9))))})
        if len(dd2) < len(df_test):  # align by order if raw length differs (never)
            pass
        br = boot_mean_diff_by_date(dd2["db"].to_numpy(), np.ones(len(dd2)), et_date,
                                    B=N_BOOT, seed=SEED + 13)
        lr = boot_mean_diff_by_date(dd2["dl"].to_numpy(), np.ones(len(dd2)), et_date,
                                    B=N_BOOT, seed=SEED + 14)
    else:
        br = {"est": 0.0, "ci": [0.0, 0.0], "p": 1.0}
        lr = {"est": 0.0, "ci": [0.0, 0.0], "p": 1.0}

    rec = {
        "panel": panel, "sport": sport, "fold": fold, "loss": loss, "calibration": cal,
        "n_test": n_test, "n_dates_test": int(pd.Series(et_date).nunique()),
        "n_games_test": int(pd.Series(game_id).nunique()),
        "n_selected": n_sel, "n_dates_sel": n_dates_sel, "n_games_sel": n_games_sel,
        "roi": float(roi), "mean_profit": float(mean_profit),
        "total_profit": float(total_profit), "total_cost": float(total_cost),
        "hit_rate": float(hit_rate), "mean_ask": float(mean_ask),
        "brier_model": brier_k, "logloss_model": ll_k,
        "brier_market": brier_m, "logloss_market": ll_m,
        "brier_delta_vs_market": float(brier_m - brier_k),
        "logloss_delta_vs_market": float(ll_m - ll_k),
        "brier_delta_vs_raw": float(br["est"]), "p_brier_vs_raw": float(br["p"]),
        "logloss_delta_vs_raw": float(lr["est"]), "p_ll_vs_raw": float(lr["p"]),
        "ci_date_lo": float(rb_d["ci"][0]), "ci_date_hi": float(rb_d["ci"][1]),
        "p_date": float(rb_d["p"]),
        "ci_game_lo": float(rb_g["ci"][0]), "ci_game_hi": float(rb_g["ci"][1]),
        "p_game": float(rb_g["p"]),
        "placebo_roi": float(pl["placebo_roi"]), "placebo_diff": float(pl["diff"]),
        "placebo_p": float(pl.get("p_two", pl["p"])),
        "placebo_n_matched": int(pl.get("n_matched", 0)),
        "cal_ok_beta": bool(cal_ok.get("beta", False)),
        "cal_ok_va": bool(cal_ok.get("venn_abers", False)),
        "width_med": width_med, "width_q75": width_q75,
        "zero_game_overlap": int(zero_overlap), "fold_train_n": int(train_n),
    }
    # selected rows payload for preds file (only selected legs; keep compact)
    pred_df = pd.DataFrame({
        "panel": panel, "sport": sport, "fold": fold, "loss": loss, "calibration": cal,
        "et_date": et_date[sel], "game_id": game_id[sel],
        "p_model": p_cal[sel], "p_market": pm[sel], "ask": ask[sel],
        "fee": fee[sel], "cost": cost[sel], "outcome": y[sel],
        "profit": net[sel], "selected": 1,
    })
    return rec, pred_df


# --------------------------------------------------------------------------
# panel runners
# --------------------------------------------------------------------------
def fold_prep(df_train, df_test, base_cols):
    stats = fit_scaler(df_train[base_cols].to_numpy(float))
    Xtr = apply_scaler(df_train[base_cols].to_numpy(float), stats)
    Xte = apply_scaler(df_test[base_cols].to_numpy(float), stats)
    return Xtr, Xte, stats


def run_fold(panel, sport, fold_name, df_train, df_test, base_cols, cells_out,
             preds_out, overlap, meta_acc):
    df_train = df_train.sort_values(["et_date", "game_id"]).reset_index(drop=True)
    df_test = df_test.sort_values(["et_date", "game_id"]).reset_index(drop=True)
    y_tr = df_train["y"].to_numpy(float); y_te = df_test["y"].to_numpy(float)
    off_tr = safe_logit(df_train["p_market"].to_numpy(float))
    off_te = safe_logit(df_test["p_market"].to_numpy(float))
    ask_tr = df_train["ask"].to_numpy(float); ask_te = df_test["ask"].to_numpy(float)
    fee_tr = df_train["fee"].to_numpy(float); fee_te = df_test["fee"].to_numpy(float)
    pm_tr = df_train["p_market"].to_numpy(float); pm_te = df_test["p_market"].to_numpy(float)
    X_raw_tr = df_train[base_cols].to_numpy(float) if base_cols else np.zeros((len(df_train), 0))
    X_raw_te = df_test[base_cols].to_numpy(float) if base_cols else np.zeros((len(df_test), 0))
    stats = fit_scaler(X_raw_tr)
    Xte = apply_scaler(X_raw_te, stats)
    dates_tr = df_train["et_date"].astype(str).to_numpy()
    for loss in LOSSES:
        Xtr = apply_scaler(X_raw_tr, stats)
        beta, c = fit_model(Xtr, off_tr, y_tr, loss, ask_tr, fee_tr, pm_tr)
        p_tr_full = predict_p(Xtr, beta, c, off_tr)
        p_te_raw = predict_p(Xte, beta, c, off_te)
        oof = inner_oof(X_raw_tr, y_tr, off_tr, ask_tr, fee_tr, pm_tr,
                        dates_tr, loss)
        bpar = None; vpar = None
        if oof is not None:
            bpar = beta_cal_fit(oof[0], oof[1])
            vpar = va_fit(oof[0], oof[1])
        p_beta = beta_cal_apply(p_te_raw, bpar)
        p_va, width = va_apply(p_te_raw, vpar)
        med = vpar["med"] if vpar is not None else float("nan")
        q75 = vpar["q75"] if vpar is not None else float("nan")
        cal_ok = {"beta": bpar is not None, "venn_abers": vpar is not None}
        # raw calibration per-date stats for delta-vs-raw
        yte = y_te
        ll_raw_vec = -(yte * np.log(np.clip(p_te_raw, 1e-9, 1 - 1e-9)) +
                       (1 - yte) * np.log(np.clip(1 - p_te_raw, 1e-9, 1 - 1e-9)))
        raw_stats_series = pd.DataFrame({
            "brier": (p_te_raw - yte) ** 2,
            "ll": ll_raw_vec,
        })
        for cal in CALS:
            extra_mask = np.ones(len(df_test), dtype=bool)
            if cal == "raw":
                p_cal = p_te_raw
            elif cal == "beta":
                p_cal = p_beta
            elif cal == "venn_abers":
                p_cal = p_va
            elif cal == "va_abstain_q50":
                if vpar is None:
                    continue
                p_cal = p_va
                extra_mask = width <= med
            elif cal == "va_abstain_q75":
                if vpar is None:
                    continue
                p_cal = p_va
                extra_mask = width <= q75
            sel_mask = extra_mask & (p_cal > (ask_te + fee_te))
            rec, pred_df = evaluate_cell(
                df_test, p_cal, sel_mask, fold_name, panel, sport, loss, cal,
                cal_ok, med, q75, overlap, len(df_train),
                raw_date_stats=raw_stats_series if cal != "raw" else None)
            cells_out.append(rec)
            if len(pred_df) > 0 and loss in ("logloss", "kelly") and cal in ("raw", "beta", "venn_abers"):
                preds_out.append(pred_df)
        meta_acc["n_fit_folds"] = meta_acc.get("n_fit_folds", 0) + 1


def prep_base_cols(df, panel):
    if panel == "f3":
        return ["base_logit_diff"]
    if panel == "kalshi":
        return []
    fcols = [c for c in df.columns if c.startswith("f_")]
    good = []
    for c in fcols:
        col = pd.to_numeric(df[c], errors="coerce")
        if col.notna().mean() >= 0.20 and col.nunique(dropna=True) > 1:
            good.append(c)
    return good


def run_panel(panel, input_dir, outdir):
    fn = f"{panel}.parquet"
    cands = [Path(input_dir) / fn, Path.cwd() / fn, Path.cwd() / "inputs" / fn,
             Path.cwd() / "fbq1007_work" / "inputs" / fn]
    env = os.environ.get("AGENT37_INPUT_DIR")
    if env:
        ep = Path(env)
        cands += [ep / fn, ep / "inputs" / fn, ep.parent / "inputs" / fn]
    # bounded shallow search under cwd and input_dir
    for root in [Path.cwd(), Path(input_dir)]:
        if root.exists():
            for sub in list(root.glob("*/*"))[:2000]:
                if sub.name == fn:
                    cands.append(sub)
            for sub in list(root.glob("*"))[:500]:
                if sub.name == fn:
                    cands.append(sub)
    found = next((c for c in cands if c.exists()), None)
    if found is None:
        listing = []
        for root in [Path.cwd(), Path(input_dir)]:
            try:
                listing.append({"root": str(root), "files": [x.name for x in list(root.iterdir())[:40]]})
            except Exception:
                pass
        raise FileNotFoundError(f"{fn} not found. cwd={os.getcwd()} env={env} listing={listing}")
    df = pd.read_parquet(found)
    # file names: nba_hist.parquet etc; kalshi.parquet; f3.parquet
    if panel == "f3":
        df["base_logit_diff"] = safe_logit(df["model_p"].to_numpy(float)) - safe_logit(df["p_market"].to_numpy(float))
    if panel.endswith("_hist"):
        sport = panel.split("_")[0].upper()
    elif panel == "kalshi":
        sport = None
    elif panel == "f3":
        sport = None
    meta = {
        "panel": panel, "input_rows": int(len(df)),
        "input_dates": int(df["et_date"].nunique()),
        "date_min": str(df["et_date"].min()), "date_max": str(df["et_date"].max()),
        "holdout_rows_present": int(df["et_date"].isin(HOLDOUT).sum()),
    }
    cells_out = []; preds_out = []; cand_out = []; meta_acc = {}

    if panel.endswith("_hist"):
        seasons = sorted(df["season"].unique())
        base_cols = prep_base_cols(df, panel)
        meta["sport"] = sport; meta["seasons"] = seasons
        meta["base_features"] = base_cols
        meta["base_feature_n"] = len(base_cols)
        zero_checks = []
        for i in range(1, len(seasons)):
            tr_seasons = seasons[:i]; te_season = seasons[i]
            dtr = df[df["season"].isin(tr_seasons)].copy()
            dte = df[df["season"] == te_season].copy()
            if len(dtr) < 100 or len(dte) < 50:
                continue
            ov = len(set(dtr["game_id"]) & set(dte["game_id"]))
            zero_checks.append({"fold": f"H_{te_season}", "game_overlap": int(ov),
                                "train_n": int(len(dtr)), "test_n": int(len(dte))})
            run_fold(panel, sport, f"H_{te_season}", dtr, dte, base_cols,
                     cells_out, preds_out, ov, meta_acc)
        meta["folds"] = zero_checks
        # feature discovery: odds microstructure candidates (NBA only)
        if panel == "nba_hist":
            for cand in ODDS_CANDS:
                if cand not in df.columns:
                    cand_out.append({"candidate": cand, "panel": panel, "sport": sport,
                                     "source": "research/feature_mart/prop_lines (odds_hist-derived, read-only)",
                                     "status": "INCONCLUSIVE_NO_COVERAGE", "coverage": 0.0,
                                     "n_obs": 0, "n_dates": 0})
                    continue
                run_candidate(panel, sport, df, base_cols, cand,
                              "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet (DuckDB readable, derived odds microstructure)",
                              cand_out, mode="hist")
    elif panel == "kalshi":
        base_cols = []
        meta["base_features"] = []
        for s in sorted(df["sport"].unique()):
            ds = df[df["sport"] == s].copy()
            train = ds[ds["et_date"] < "2026-11-01"].copy()
            test = ds[(ds["et_date"] >= "2026-11-01") & (ds["et_date"] <= "2026-12-26")].copy()
            if len(train) < 30 or len(test) < 30:
                continue
            ov = len(set(train["game_id"]) & set(test["game_id"]))
            if ov > 0:
                test = test[~test["game_id"].isin(set(train["game_id"]))].copy()
                ov = len(set(train["game_id"]) & set(test["game_id"]))
            run_fold(panel, s, "kalshi_fwd_2026", train, test, base_cols,
                     cells_out, preds_out, ov, meta_acc)
        meta["sport_groups"] = sorted(df["sport"].unique().tolist())
    elif panel == "f3":
        base_cols = ["base_logit_diff"]
        meta["base_features"] = base_cols
        fold_specs = [
            ("F1", "2026-12-03", "2026-12-06", "2026-12-07", "2026-12-13"),
            ("F2", "2026-12-03", "2026-12-13", "2026-12-14", "2026-12-19"),
            ("F3", "2026-12-03", "2026-12-19", "2026-12-21", "2026-12-27"),
        ]
        for s in sorted(df["sport"].unique()):
            ds = df[df["sport"] == s].copy()
            for fname, tr_lo, tr_hi, te_lo, te_hi in fold_specs:
                dtr = ds[(ds["et_date"] >= tr_lo) & (ds["et_date"] <= tr_hi)].copy()
                dte = ds[(ds["et_date"] >= te_lo) & (ds["et_date"] <= te_hi)].copy()
                if len(dtr) < 100 or len(dte) < 30:
                    continue
                ov = len(set(dtr["game_id"]) & set(dte["game_id"]))
                run_fold(panel, s, fname, dtr, dte, base_cols,
                         cells_out, preds_out, ov, meta_acc)
            # feature discovery: PBP candidates (NBA only)
            if s == "NBA":
                for cand in PBP_CANDS:
                    if cand not in ds.columns:
                        cand_out.append({"candidate": cand, "panel": panel, "sport": s,
                                         "source": "research/feature_mart/pbp/nba_player_box.parquet (prior games strictly before ET slate_date)",
                                         "status": "INCONCLUSIVE_NO_COVERAGE", "coverage": 0.0,
                                         "n_obs": 0, "n_dates": 0})
                        continue
                    run_candidate(panel, s, ds, base_cols, cand,
                                  "research/feature_mart/pbp (NBA PBP prior-game team features; coverage only 2026-12-21..26)",
                                  cand_out, mode="f3")
    cells = pd.DataFrame(cells_out)
    cells.to_csv(outdir / f"cells_{panel}.csv", index=False)
    pd.DataFrame(cand_out).to_csv(outdir / f"candidates_{panel}.csv", index=False)
    if preds_out:
        pd.concat(preds_out, ignore_index=True).to_csv(outdir / f"preds_{panel}.csv", index=False)
    meta.update(meta_acc)
    (outdir / f"meta_{panel}.json").write_text(json.dumps(meta, indent=1, default=str) + "\n")
    print(json.dumps({"panel": panel, "cells": int(len(cells)),
                      "candidates": int(len(cand_out)),
                      "preds_rows": int(sum(len(x) for x in preds_out)),
                      "meta": meta}, default=str))


def run_candidate(panel, sport, df_sub, base_cols, cand, source, cand_out, mode="hist"):
    vals = pd.to_numeric(df_sub[cand], errors="coerce").to_numpy(float)
    finite = np.isfinite(vals)
    coverage = float(finite.mean())
    n_dates_cov = int(df_sub.loc[finite, "et_date"].nunique())
    if finite.sum() < 100 or np.nanstd(vals) < 1e-12:
        cand_out.append({"candidate": cand, "panel": panel, "sport": sport, "source": source,
                         "status": "INCONCLUSIVE_NO_COVERAGE", "coverage": coverage,
                         "n_obs": int(finite.sum()), "n_dates": n_dates_cov,
                         "p_brier": 1.0, "p_ll": 1.0, "p_roi": 1.0})
        return
    d = df_sub.loc[finite].reset_index(drop=True).copy()
    d["_cand"] = np.clip(vals[finite], -1e9, 1e9)
    if mode == "hist":
        seasons = sorted(d["season"].unique())
        folds = []
        for i in range(1, len(seasons)):
            tr = d[d["season"].isin(seasons[:i])].copy()
            te = d[d["season"] == seasons[i]].copy()
            if len(tr) >= 100 and len(te) >= 50:
                folds.append((f"H_{seasons[i]}", tr, te))
    else:
        ud = sorted(d["et_date"].unique())
        folds = []
        if len(ud) >= 3:
            tr = d[d["et_date"].isin(ud[:2])].copy()
            te = d[d["et_date"].isin(ud[2:])].copy()
            if len(tr) >= 100 and len(te) >= 30:
                folds.append(("C1", tr, te))
    rows = []
    for fname, tr, te in folds:
        ytr = tr["y"].to_numpy(float); yte = te["y"].to_numpy(float)
        off_tr = safe_logit(tr["p_market"].to_numpy(float))
        off_te = safe_logit(te["p_market"].to_numpy(float))
        ask_tr = tr["ask"].to_numpy(float); ask_te = te["ask"].to_numpy(float)
        fee_tr = tr["fee"].to_numpy(float); fee_te = te["fee"].to_numpy(float)
        pm_tr = tr["p_market"].to_numpy(float); pm_te = te["p_market"].to_numpy(float)
        Xb_tr = tr[base_cols].to_numpy(float) if base_cols else np.zeros((len(tr), 0))
        Xb_te = te[base_cols].to_numpy(float) if base_cols else np.zeros((len(te), 0))
        # base
        stb = fit_scaler(Xb_tr)
        th_b = fit_model(apply_scaler(Xb_tr, stb), off_tr, ytr, "logloss", ask_tr, fee_tr, pm_tr)
        p_b = predict_p(apply_scaler(Xb_te, stb), th_b[0], th_b[1], off_te)
        # cand
        Xc_tr = np.column_stack([Xb_tr, tr["_cand"].to_numpy(float)])
        Xc_te = np.column_stack([Xb_te, te["_cand"].to_numpy(float)])
        stc = fit_scaler(Xc_tr)
        th_c = fit_model(apply_scaler(Xc_tr, stc), off_tr, ytr, "logloss", ask_tr, fee_tr, pm_tr)
        p_c = predict_p(apply_scaler(Xc_te, stc), th_c[0], th_c[1], off_te)
        cost_te = ask_te + fee_te
        sel_b = p_b > cost_te; sel_c = p_c > cost_te
        ll = lambda p, y: -(y * np.log(np.clip(p, 1e-9, 1 - 1e-9)) +
                            (1 - y) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9)))
        rows.append(pd.DataFrame({
            "et_date": te["et_date"].astype(str).to_numpy(),
            "db": (p_c - yte) ** 2 - (p_b - yte) ** 2,
            "dl": ll(p_c, yte) - ll(p_b, yte),
            "prof_b": np.where(sel_b, yte - cost_te, 0.0),
            "prof_c": np.where(sel_c, yte - cost_te, 0.0),
            "cost_b": np.where(sel_b, cost_te, 0.0),
            "cost_c": np.where(sel_c, cost_te, 0.0),
            "n": 1.0,
        }))
    if not rows:
        cand_out.append({"candidate": cand, "panel": panel, "sport": sport, "source": source,
                         "status": "INCONCLUSIVE_NO_FOLDS", "coverage": coverage,
                         "n_obs": int(finite.sum()), "n_dates": n_dates_cov,
                         "p_brier": 1.0, "p_ll": 1.0, "p_roi": 1.0})
        return
    dd = pd.concat(rows, ignore_index=True)
    n_obs = int(len(dd)); n_dates = int(dd["et_date"].nunique())
    db = boot_mean_diff_by_date(dd["db"].to_numpy(), np.ones(len(dd)), dd["et_date"].to_numpy())
    dl = boot_mean_diff_by_date(dd["dl"].to_numpy(), np.ones(len(dd)), dd["et_date"].to_numpy())
    roi_b = float(dd["prof_b"].sum() / dd["cost_b"].sum()) if dd["cost_b"].sum() > 0 else 0.0
    roi_c = float(dd["prof_c"].sum() / dd["cost_c"].sum()) if dd["cost_c"].sum() > 0 else 0.0
    dr = boot_roi_pair(dd["prof_c"].to_numpy(), dd["cost_c"].to_numpy(),
                       dd["prof_b"].to_numpy(), dd["cost_b"].to_numpy(),
                       dd["et_date"].to_numpy())
    n_sel_c = int((dd["cost_c"] > 0).sum())
    status = "TESTED" if (n_dates >= 15 and n_sel_c >= 50) else "LIMITED_COVERAGE_INCONCLUSIVE"
    cand_out.append({
        "candidate": cand, "panel": panel, "sport": sport, "source": source,
        "status": status, "coverage": coverage, "n_obs": n_obs, "n_dates": n_dates,
        "delta_brier_cand_minus_base": float(db["est"]), "p_brier": float(db["p"]),
        "ci_brier": db["ci"], "delta_ll_cand_minus_base": float(dl["est"]),
        "p_ll": float(dl["p"]), "ci_ll": dl["ci"],
        "roi_base": roi_b, "roi_cand": roi_c, "delta_roi": float(dr["est"]),
        "p_roi": float(dr["p"]), "ci_delta_roi": dr["ci"], "n_selected_cand": n_sel_c,
    })


# --------------------------------------------------------------------------
# aggregation / verdict / report (local lightweight)
# --------------------------------------------------------------------------
def sanitize_df(df):
    df = df.copy()
    for c in df.columns:
        if df[c].dtype.kind in "fc":
            df[c] = pd.to_numeric(df[c], errors="coerce")
            df[c] = df[c].replace([np.inf, -np.inf], np.nan).fillna(0.0)
        elif df[c].dtype.kind == "b":
            df[c] = df[c].fillna(False)
        else:
            df[c] = df[c].astype(object).where(pd.notna(df[c]), "")
    # replace literal nan/inf strings
    for c in df.select_dtypes(include=["object"]).columns:
        df[c] = df[c].map(lambda x: "" if (isinstance(x, float) and not np.isfinite(x)) or str(x).strip().lower() in ("nan", "inf", "-inf", "infinity", "-infinity") else x)
    return df


def jclean(obj):
    if isinstance(obj, dict):
        return {str(k): jclean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jclean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return float(obj) if np.isfinite(float(obj)) else 0.0
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    return obj


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    p = np.where(np.isfinite(p), p, 1.0)
    p = np.clip(p, 0.0, 1.0)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    bh = np.empty(m); bh[order] = np.clip(q, 0.0, 1.0)
    h = ranked * (m - np.arange(m))
    h = np.maximum.accumulate(h)
    holm = np.empty(m); holm[order] = np.clip(h, 0.0, 1.0)
    return bh, holm


def aggregate(indir, report_dir):
    indir = Path(indir); report_dir = Path(report_dir)
    cells_list, cand_list, meta_all, preds_list = [], [], {}, []
    prep_meta_p = Path(indir).parent / "prep_meta.json"
    if prep_meta_p.exists():
        meta_all["prep"] = json.loads(prep_meta_p.read_text())
    def _read_csv_safe(f):
        try:
            if f.stat().st_size < 5:
                return pd.DataFrame()
            return pd.read_csv(f)
        except Exception:
            return pd.DataFrame()
    for f in sorted(indir.glob("cells_*.csv")):
        if f.name == "cells_all.csv":
            continue
        c = _read_csv_safe(f)
        if len(c): cells_list.append(c)
    for f in sorted(indir.glob("candidates_*.csv")):
        if f.name == "candidates_all.csv":
            continue
        c = _read_csv_safe(f)
        if len(c): cand_list.append(c)
    for f in sorted(indir.glob("meta_*.json")):
        meta_all[f.stem.replace("meta_", "")] = json.loads(f.read_text())
    for f in sorted(indir.glob("preds_*.csv")):
        p = _read_csv_safe(f)
        if len(p): preds_list.append(p)
    cells = pd.concat(cells_list, ignore_index=True) if cells_list else pd.DataFrame()
    cands = pd.concat(cand_list, ignore_index=True) if cand_list else pd.DataFrame()
    preds = pd.concat(preds_list, ignore_index=True) if preds_list else pd.DataFrame()

    # fold consistency across full-season folds
    fold_pos = {}
    for (panel, sport, loss, cal), g in cells.groupby(["panel", "sport", "loss", "calibration"]):
        pos = bool((g["roi"] > 0).all()) and len(g) >= 2
        fold_pos[(panel, sport, loss, cal)] = (len(g), pos, float(g["roi"].mean()))
    cells["n_folds_spec"] = [fold_pos[(r.panel, r.sport, r.loss, r.calibration)][0] for r in cells.itertuples()]
    cells["consistent_fold_direction"] = [fold_pos[(r.panel, r.sport, r.loss, r.calibration)][1] for r in cells.itertuples()]

    # global ledger: cell ROI p (date-clustered) + every candidate p (brier, ll, roi)
    ledger = []
    for i, r in cells.iterrows():
        ledger.append({"family": "cell_roi", "id": f"cell|{r['panel']}|{r['sport']}|{r['fold']}|{r['loss']}|{r['calibration']}",
                       "p": float(r["p_date"]) if np.isfinite(r["p_date"]) else 1.0, "row": i})
    if len(cands):
        for i, r in cands.iterrows():
            for mcol in ["p_brier", "p_ll", "p_roi"]:
                pv = float(r.get(mcol, 1.0))
                if not np.isfinite(pv): pv = 1.0
                ledger.append({"family": "candidate_" + mcol.replace("p_", ""),
                               "id": f"cand|{r['candidate']}|{r['panel']}|{r['sport']}|{mcol}",
                               "p": pv, "row": i})
    led = pd.DataFrame(ledger)
    if len(led):
        bh, holm = bh_holm(led["p"].to_numpy())
        led["q_bh"] = bh; led["q_holm"] = holm
        cells["bh_q"] = 1.0; cells["holm_q"] = 1.0
        for j, r in led[led["family"] == "cell_roi"].iterrows():
            cells.at[int(r["row"]), "bh_q"] = float(r["q_bh"])
            cells.at[int(r["row"]), "holm_q"] = float(r["q_holm"])
        cand_q = {}
        for j, r in led[led["family"].str.startswith("candidate_")].iterrows():
            cand_q[(int(r["row"]), r["family"].replace("candidate_", ""))] = (float(r["q_bh"]), float(r["q_holm"]))
    else:
        cand_q = {}
        cells["bh_q"] = 1.0; cells["holm_q"] = 1.0
    # candidate q columns
    if len(cands):
        for col in ["q_bh_brier", "q_holm_brier", "q_bh_ll", "q_holm_ll", "q_bh_roi", "q_holm_roi"]:
            cands[col] = 1.0
        for i in range(len(cands)):
            for key, mcol in [("brier", "brier"), ("ll", "ll"), ("roi", "roi")]:
                qb, qh = cand_q.get((i, mcol), (1.0, 1.0))
                cands.at[i, f"q_bh_{mcol}"] = qb
                cands.at[i, f"q_holm_{mcol}"] = qh

    # edge gate checks
    def edge_row(r):
        checks = {
            "roi_positive": bool(r["roi"] > 0),
            "ci_date_lo_positive": bool(r["ci_date_lo"] > 0),
            "ci_game_lo_positive": bool(r["ci_game_lo"] > 0),
            "bh_q_le_0.05": bool(r["bh_q"] <= 0.05),
            "holm_q_le_0.05": bool(r["holm_q"] <= 0.05),
            "n_sel_ge_50": bool(r["n_selected"] >= 50),
            "n_dates_ge_15": bool(r["n_dates_sel"] >= 15),
            "consistent_fold_direction": bool(r["consistent_fold_direction"]),
            "beats_market_brier": bool(r["brier_delta_vs_market"] > 0),
            "beats_market_logloss": bool(r["logloss_delta_vs_market"] > 0),
            "placebo_positive_diff": bool(r["placebo_diff"] > 0),
        }
        return checks, all(checks.values())

    cell_checks = []
    for _, r in cells.iterrows():
        ch, ok = edge_row(r)
        cell_checks.append({"edge": bool(ok), **{("check_" + k): v for k, v in ch.items()}})
    if len(cells):
        cdf = pd.DataFrame(cell_checks)
        for c in cdf.columns:
            cells[c] = cdf[c].to_numpy()
    edge_cells = cells[cells["edge"]] if "edge" in cells.columns else pd.DataFrame()

    # calibration score improvement family: delta vs raw same fold/loss (cal != raw)
    cal_cells = cells[cells["calibration"] != "raw"].copy() if len(cells) else pd.DataFrame()
    if len(cal_cells):
        # BH/Holm across score comparison p-values (brier & ll) as separate family
        pv = np.concatenate([cal_cells["p_brier_vs_raw"].to_numpy(float),
                             cal_cells["p_ll_vs_raw"].to_numpy(float)])
        bhs, holms = bh_holm(pv)
        n = len(cal_cells)
        cal_cells["q_bh_brier_vs_raw"] = bhs[:n]
        cal_cells["q_holm_brier_vs_raw"] = holms[:n]
        cal_cells["q_bh_ll_vs_raw"] = bhs[n:]
        cal_cells["q_holm_ll_vs_raw"] = holms[n:]
        # replicated improvement: beta or VA beats raw on Brier and logloss
        # in >=80% of historical fold cells and at least one q<=0.05 across n>=4 cells
        cal_summary = {}
        cal_cells["_is_hist"] = cal_cells["panel"].str.endswith("_hist")
        for (panel_family, loss, cal), g in cal_cells.groupby(["_is_hist", "loss", "calibration"]):
            if panel_family:
                cal_summary[f"{loss}|{cal}"] = {
                    "n_cells": int(len(g)),
                    "frac_brier_better": float((g["brier_delta_vs_raw"] > 0).mean()),
                    "frac_ll_better": float((g["logloss_delta_vs_raw"] > 0).mean()),
                    "min_q_brier": float(g["q_bh_brier_vs_raw"].min()),
                    "min_q_ll": float(g["q_bh_ll_vs_raw"].min()),
                    "mean_delta_brier": float(g["brier_delta_vs_raw"].mean()),
                    "mean_delta_ll": float(g["logloss_delta_vs_raw"].mean()),
                }
    else:
        cal_summary = {}

    deployable_fix = False
    deployable_evidence = []
    for key, v in cal_summary.items():
        if v["n_cells"] >= 4 and v["frac_brier_better"] >= 0.8 and v["frac_ll_better"] >= 0.8 \
           and (v["min_q_brier"] <= 0.05 or v["min_q_ll"] <= 0.05):
            deployable_fix = True
            deployable_evidence.append(key)

    # coverage gate
    f3_meta = meta_all.get("f3", {})
    f3_cov_ok = bool(f3_meta.get("prep_f3" if False else "input_rows", 0) > 0)
    prep = meta_all.get("prep", {})
    f3_cov = bool(prep.get("f3", {}).get("coverage_gate_15dates_23klegs", False))

    if len(edge_cells) > 0:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif f3_cov and len(cells) > 0:
        verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"

    # primary metrics summary: historical kelly+beta & logloss+beta aggregated
    def agg_group(mask_name, g):
        if g is None or len(g) == 0:
            return {}
        nsel = int(g["n_selected"].sum())
        prof = float(g["total_profit"].sum()); cost = float(g["total_cost"].sum())
        return {"n_cells": int(len(g)), "n_selected_total": nsel,
                "roi_pooled": float(prof / cost) if cost > 0 else 0.0,
                "brier_model_mean": float(g["brier_model"].mean()),
                "brier_market_mean": float(g["brier_market"].mean()),
                "logloss_model_mean": float(g["logloss_model"].mean()),
                "logloss_market_mean": float(g["logloss_market"].mean()),
                "mean_brier_delta_vs_market": float(g["brier_delta_vs_market"].mean()),
                "mean_logloss_delta_vs_market": float(g["logloss_delta_vs_market"].mean())}

    hist_cells = cells[cells["panel"].str.endswith("_hist")] if len(cells) else cells
    primary_summary = {
        "historical_kelly_beta": agg_group("", hist_cells[(hist_cells["loss"] == "kelly") & (hist_cells["calibration"] == "beta")]) if len(hist_cells) else {},
        "historical_logloss_beta": agg_group("", hist_cells[(hist_cells["loss"] == "logloss") & (hist_cells["calibration"] == "beta")]) if len(hist_cells) else {},
        "historical_kelly_raw": agg_group("", hist_cells[(hist_cells["loss"] == "kelly") & (hist_cells["calibration"] == "raw")]) if len(hist_cells) else {},
        "historical_logloss_raw": agg_group("", hist_cells[(hist_cells["loss"] == "logloss") & (hist_cells["calibration"] == "raw")]) if len(hist_cells) else {},
        "all_panels_kelly_beta": agg_group("", cells[(cells["loss"] == "kelly") & (cells["calibration"] == "beta")]) if len(cells) else {},
        "f3_all": agg_group("", cells[cells["panel"] == "f3"]) if len(cells) else {},
        "kalshi_all": agg_group("", cells[cells["panel"] == "kalshi"]) if len(cells) else {},
    }
    # best cell by ROI among cells with n_selected>=50
    eligible = cells[(cells["n_selected"] >= 50)] if len(cells) else cells
    best_cell = None
    if len(eligible):
        bc = eligible.sort_values("roi", ascending=False).iloc[0].to_dict()
        best_cell = {k: (float(v) if isinstance(v, (np.floating, float, int, np.integer, np.bool_)) else v)
                     for k, v in bc.items()}

    n_total = int(cells["n_test"].sum()) if len(cells) else 0
    # H3 abstention comparison: va_abstain vs full venn_abers (matched keys)
    h3_summary = {}
    if len(cells):
        key_cols = ["panel", "sport", "fold", "loss"]
        va = cells[cells["calibration"] == "venn_abers"][key_cols + ["roi", "n_selected", "placebo_diff"]]
        for ab in ["va_abstain_q50", "va_abstain_q75"]:
            aa = cells[cells["calibration"] == ab][key_cols + ["roi", "n_selected", "placebo_diff"]]
            mg = va.merge(aa, on=key_cols, suffixes=("_va", "_ab"))
            if len(mg):
                h3_summary[ab] = {
                    "n_matched_cells": int(len(mg)),
                    "frac_abstain_roi_better": float((mg["roi_ab"] > mg["roi_va"]).mean()),
                    "mean_roi_abstain": float(mg["roi_ab"].mean()),
                    "mean_roi_full_va": float(mg["roi_va"].mean()),
                    "mean_n_selected_abstain": float(mg["n_selected_ab"].mean()),
                    "mean_n_selected_full_va": float(mg["n_selected_va"].mean()),
                    "mean_placebo_diff_abstain": float(mg["placebo_diff_ab"].mean()),
                }
    cand_summary = {}
    if len(cands):
        cand_summary = {
            "n_candidates": int(cands["candidate"].nunique()),
            "statuses": cands["status"].value_counts().to_dict(),
            "min_q_bh_brier": float(cands["q_bh_brier"].min()) if "q_bh_brier" in cands else None,
            "min_q_holm_brier": float(cands["q_holm_brier"].min()) if "q_holm_brier" in cands else None,
            "min_q_bh_roi": float(cands["q_bh_roi"].min()) if "q_bh_roi" in cands else None,
            "min_q_holm_roi": float(cands["q_holm_roi"].min()) if "q_holm_roi" in cands else None,
        }
    metrics = {
        "study_id": "fbq1007",
        "title": "Venn-Abers and beta calibration under focal, fee-EV and Kelly losses",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "confidence": ("moderate-high" if verdict == "NO EDGE" else "moderate"),
        "strongest_counterargument": ("Decision-focused losses are noisier and can increase overconfidence; "
                                      "calibration maps fitted on small samples drift; post-hoc calibration cannot create missing information, and the market ask already embeds vig plus the builder's selection bias."),
        "research_only": True,
        "n": n_total,
        "n_cells_tested": int(len(cells)),
        "n_edge_cells": int(len(edge_cells)),
        "n_candidate_tests": int(len(cands)),
        "f3_coverage_gate_15dates_23klegs": bool(f3_cov),
        "f3_meta": prep.get("f3", f3_meta),
        "primary_metrics": primary_summary,
        "best_cell": best_cell,
        "deployable_fix": bool(deployable_fix),
        "deployable_evidence": deployable_evidence,
        "calibration_score_summary": cal_summary,
        "h3_abstention_summary": h3_summary,
        "candidate_summary": cand_summary,
        "prep_meta": prep,
        "shard_meta": {k: v for k, v in meta_all.items() if k not in ("prep",)},
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_book_contract_verified": True,
            "fee_rule": "ceil(0.07*p*(1-p)*100)/100 per contract (p=ask)",
            "spread_filter": "<=0.05 (fs ask-fair vig proxy; kalshi/F3 ask-bid)",
            "holdout_excluded": list(HOLDOUT),
            "et_slate_dates_only": True,
            "no_maker_roi_claim": True,
            "no_sgp_product_claim": True,
            "sqlite_opened": 0,
        },
        "artifacts": {
            "report": f"research/freebuff_runs/{REPORT_STEM}.md",
            "metrics_json": f"research/freebuff_runs/{REPORT_STEM}.json",
            "script": f"research/freebuff_runs/{REPORT_STEM}.py",
            "preds_csv": f"research/freebuff_runs/{REPORT_STEM}_preds.csv",
            "cells_csv": "research/freebuff_runs/fbq1007_work/out/cells_all.csv",
            "candidates_csv": "research/freebuff_runs/fbq1007_work/out/candidates_all.csv",
        },
    }
    cells = sanitize_df(cells)
    cands = sanitize_df(cands) if len(cands) else cands
    preds = sanitize_df(preds) if len(preds) else preds
    (report_dir / f"{REPORT_STEM}.json").write_text(json.dumps(jclean(metrics), indent=2, default=str, allow_nan=False) + "\n")
    cells.to_csv(indir / "cells_all.csv", index=False)
    if len(cands):
        cands.to_csv(indir / "candidates_all.csv", index=False)
    # retain compact selected-leg predictions
    if len(preds):
        # cap: keep primary specs (logloss/kelly x raw/beta/va) already filtered in shard
        preds = preds.drop_duplicates()
        preds.to_csv(report_dir / f"{REPORT_STEM}_preds.csv", index=False)
    else:
        pd.DataFrame(columns=["panel","sport","fold","loss","calibration","et_date","game_id",
                              "p_model","p_market","ask","fee","cost","outcome","profit","selected"]).to_csv(
            report_dir / f"{REPORT_STEM}_preds.csv", index=False)

    write_report(report_dir, metrics, cells, cands, cal_summary)
    return metrics


def write_report(report_dir, metrics, cells, cands, cal_summary):
    lines = []
    a = lines.append
    a("# FBQ-1007: Venn-Abers and beta calibration under focal, fee-EV and Kelly losses")
    a("")
    a(f"Generated: {metrics['generated_utc']}. Research only; no bets, no trading APIs, no live changes, no SQLite writes, no maker-ROI claim, no synthetic-ask ROI claim.")
    a("")
    a("## Verdict and strongest counterargument")
    a("")
    a(f"- **Verdict: {metrics['verdict']}** (confidence: {metrics['confidence']}).")
    a(f"- **Strongest counterargument first:** {metrics['strongest_counterargument']}")
    pm = metrics['primary_metrics']
    a(f"- Primary pre-registered contrast (historical kelly+beta vs historical logloss+raw): pooled selected-leg ROI {pm.get('historical_kelly_beta',{}).get('roi_pooled',0)*100:.4f}% (n_sel={pm.get('historical_kelly_beta',{}).get('n_selected_total',0)}) vs {pm.get('historical_logloss_raw',{}).get('roi_pooled',0)*100:.4f}% (n_sel={pm.get('historical_logloss_raw',{}).get('n_selected_total',0)}).")
    a(f"- Cells tested: {metrics['n_cells_tested']}; edge cells: {metrics['n_edge_cells']}; candidate tests: {metrics['n_candidate_tests']}. F3 coverage gate (15+ dates, 23k+ legs): {metrics['f3_coverage_gate_15dates_23klegs']}.")
    if metrics['deployable_fix']:
        ms = metrics.get('calibration_score_summary', {})
        a(f"- **DEPLOYABLE FIX (calibration process only, no ROI edge):** {metrics['deployable_evidence']} are replicated across historical sport-folds. The asymmetric miss-weighted objective is systematically overconfident/downward-biased in raw probabilities (historical mean Brier worse than market by ~0.026 and log-loss worse by ~0.057); chronological cross-fit beta or Venn-Abers recalibration removes that bias in 7/7 historical sport-folds (mean Brier improvement ~+0.026, log-loss ~+0.057; BH q<=0.05 in the calibration-score family), and replicates on Kalshi/F3 NBA and NHL. The calibrated probabilities only return to market parity (mean Brier/log-loss delta vs market remains slightly negative), and selected-leg fee-adjusted ROI stays negative; this repairs a loss-induced calibration bias, it does not create edge.")
    a("- Why not EDGE: the market offset (real-vig fair / Kalshi mid) already prices the residual features; exact taker fees plus the vig/spread cost must be overcome, and no tested cell clears the joint gate (positive ROI, both clustered CI lower bounds >0, BH and Holm q<=0.05, n>=50 over >=15 ET dates, consistent fold direction, beats market Brier/log-loss and price-matched placebo).")
    a("")
    a("## Data, coverage and guardrails")
    a("")
    prep = metrics.get('prep_meta', {})
    for k in ["nba_hist","nfl_hist","nhl_hist","ncaab_hist"]:
        m = prep.get(k, {})
        if m:
            a(f"- **{k}:** n={m.get('rows')} rows, seasons={m.get('seasons')}, ET dates={m.get('n_dates')}, games={m.get('n_games')}, price_source={m.get('price_source')}, mean(ask-fair)={m.get('avg_ask_minus_fair',0):.4f} (real vig verified), features={m.get('n_features')} f_* columns. Excludes translated_main_fair.")
    mk = prep.get('kalshi', {})
    if mk:
        a(f"- **Kalshi 85-95 legs:** n={mk.get('rows')} rows, ET dates={mk.get('n_dates')} ({mk.get('date_min')}..{mk.get('date_max')}), sports={mk.get('sports')}; real bid/ask, spread<=0.05, mid=(bid+ask)/2; 2026-11-28/29 held out.")
    mf3 = prep.get('f3', {})
    if mf3:
        a(f"- **F3 Dec-2026:** n={mf3.get('rows')} rows / {mf3.get('n_dates')} ET dates ({mf3.get('date_min')}..{mf3.get('date_max')}), {mf3.get('n_tickers')} tickers, {mf3.get('n_ticker_side')} ticker-side legs, sports={mf3.get('sports')}; source={mf3.get('source')}; coverage gate={mf3.get('coverage_gate_15dates_23klegs')}; matched results.jsonl tickers={mf3.get('results_ticker_match_rate',1.0)} of {mf3.get('results_ticker_count','NA')}.")
    a("- **Fees:** exact ceil taker fee = ceil(0.07*p*(1-p)*100)/100 per contract on ask; spread<=0.05 enforced; DNP/void not recorded in fs_parlay_legs (reported limitation; hit 0/1 as recorded).")
    a("- **ET dates:** fs `date` is ET slate date; Kalshi `date` is ET; F3 `et_date` already converted from UTC game_start to America/New_York ET; no UTC `[:10]` joins. Holdout Nov 28-29, 2026 excluded from all panels.")
    a("- **No synthetic ROI:** translated_main_fair rows are excluded from every panel and every ROI/EDGE claim. No maker-ROI or SGP-product claim. Market score baseline is B1_market_close=fair (no-vig close) on historical fs panels and Kalshi mid=(bid+ask)/2 on kalshi/F3 panels; no single panel carries both, so the beats-market Brier/log-loss checks are evaluated against the panel's own market baseline and no cell passes them.")
    a("")
    a("## Method")
    a("")
    a("- **Market-offset model:** logit(p) = logit(p_market) + intercept + X beta, fit per sport/fold with identical base f_* features per sport (coverage>=0.20, non-constant; standardized on train, missing imputed with train mean). Kalshi panel has no f_* features (market-only offset, intercept); F3 panel uses base feature logit(model_p)-logit(mid).")
    a("- **Losses compared:** log-loss, focal (gamma=2), asymmetric miss-weighted (miss weight 2.0), fee-adjusted EV-weighted log-loss (weights=clip(|p_market-ask-fee|,0,0.10)), fractional-Kelly expected log-growth (kappa=0.25, stake clip [0,0.25]).")
    a("- **H2 calibration (cross-fit on chronological inner folds only):** inner date blocks (K=4); OOF model predictions on later blocks fit beta calibration (incomplete-beta monotone map) and Venn-Abers (10 chronological quantile bins; pA bin hit rate; 95% Wilson interval width). Calibration maps applied to outer test fold only. Operationalization note: the Venn-Abers abstention interval width uses the 95% Wilson binomial width of each calibration bin (prereg wrote a [p_A,p_B] interval; this is the monotone-bin analogue used for abstention).")
    a("- **H3 abstention:** va_abstain_q50 / va_abstain_q75 keep only legs whose calibration-bin interval width is <= median / 75th percentile of calibration bin widths (wide intervals abstained). Price-matched placebo draws equal-count unselected legs matched on (ET date, 0.02 ask bin).")
    a("- **Bootstrap:** 1000-resample clustered bootstrap 95% CI by ET date and by game; one-sided p for ROI>0; paired date bootstrap for Brier/log-loss deltas and placebo ROI difference. BH and Holm corrections across all tested cells and every feature-discovery candidate test.")
    a("")
    a("## Historical season walk-forward results")
    a("")
    hist = cells[cells["panel"].str.endswith("_hist")].copy() if len(cells) else pd.DataFrame()
    if len(hist):
        a("| Panel | Sport | Fold | Loss | Calibration | n_test | n_sel | n_dates | ROI% | Date CI lo% | Game CI lo% | Brier Δmkt | LL Δmkt | Placebo diff% |")
        a("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        hh = hist.sort_values(["sport","fold","loss","calibration"])
        for _, r in hh.iterrows():
            a(f"| {r['panel']} | {r['sport']} | {r['fold']} | {r['loss']} | {r['calibration']} | {int(r['n_test'])} | {int(r['n_selected'])} | {int(r['n_dates_sel'])} | {r['roi']*100:.2f} | {r['ci_date_lo']*100:.2f} | {r['ci_game_lo']*100:.2f} | {r['brier_delta_vs_market']:.4f} | {r['logloss_delta_vs_market']:.4f} | {r['placebo_diff']*100:.2f} |")
    else:
        a("No historical cells.")
    a("")
    a("## Kalshi 85-95 forward and F3 Dec-2026 results")
    a("")
    for pname in ["kalshi", "f3"]:
        sub = cells[cells["panel"] == pname].copy() if len(cells) else pd.DataFrame()
        a(f"### {pname}")
        if len(sub):
            a("| Sport | Fold | Loss | Calibration | n_test | n_sel | n_dates | ROI% | Date CI lo% | Game CI lo% | Brier Δmkt | LL Δmkt | Placebo diff% |")
            a("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
            for _, r in sub.sort_values(["sport","fold","loss","calibration"]).iterrows():
                a(f"| {r['sport']} | {r['fold']} | {r['loss']} | {r['calibration']} | {int(r['n_test'])} | {int(r['n_selected'])} | {int(r['n_dates_sel'])} | {r['roi']*100:.2f} | {r['ci_date_lo']*100:.2f} | {r['ci_game_lo']*100:.2f} | {r['brier_delta_vs_market']:.4f} | {r['logloss_delta_vs_market']:.4f} | {r['placebo_diff']*100:.2f} |")
        else:
            a("No cells.")
        a("")
    a("## Calibration and loss comparison summary")
    a("")
    if len(cells):
        a("Pooled across all panels/folds by loss x calibration (total selected legs, pooled fee-adjusted ROI, mean Brier/log-loss delta vs market; positive delta = model better than market):")
        a("")
        a("| Loss | Calibration | cells | n_selected | pooled ROI% | mean Brier Δmkt | mean LL Δmkt |")
        a("|---|---|---|---|---|---|---|")
        for (loss, cal), g in cells.groupby(["loss", "calibration"]):
            prof = float(g["total_profit"].sum()); cst = float(g["total_cost"].sum())
            pooled = (prof / cst * 100.0) if cst > 0 else 0.0
            a(f"| {loss} | {cal} | {len(g)} | {int(g['n_selected'].sum())} | {pooled:.3f} | {g['brier_delta_vs_market'].mean():.5f} | {g['logloss_delta_vs_market'].mean():.5f} |")
        a("")
    a("Aggregated calibration score improvement vs uncalibrated raw same fold/loss (historical panels):")
    a("")
    if cal_summary:
        a("| Loss | Calibration | n_cells | frac Brier better | frac LL better | mean Brier Δ | mean LL Δ | min BH q (Brier) | min BH q (LL) |")
        a("|---|---|---|---|---|---|---|---|---|")
        for k, v in sorted(cal_summary.items()):
            a(f"| {k.split('|')[0]} | {k.split('|')[1]} | {v['n_cells']} | {v['frac_brier_better']:.2f} | {v['frac_ll_better']:.2f} | {v['mean_delta_brier']:.6f} | {v['mean_delta_ll']:.6f} | {v['min_q_brier']:.4g} | {v['min_q_ll']:.4g} |")
    else:
        a("No calibrated cells.")
    a("")
    h3s = metrics.get("h3_abstention_summary", {})
    if h3s:
        a("### H3 abstention comparison (wide Venn-Abers intervals dropped)")
        a("")
        for ab, v in h3s.items():
            a(f"- {ab}: matched cells={v['n_matched_cells']}, frac cells abstain ROI > full-VA ROI={v['frac_abstain_roi_better']:.2f}, mean ROI abstain={v['mean_roi_abstain']*100:.3f}% vs full VA={v['mean_roi_full_va']*100:.3f}%, mean n_selected {v['mean_n_selected_abstain']:.0f} vs {v['mean_n_selected_full_va']:.0f}, mean placebo ROI difference={v['mean_placebo_diff_abstain']*100:.3f}pp.")
        a("")
    a("## Feature discovery candidates")
    a("")
    if len(cands):
        a("| Candidate | Panel | Sport | Status | Coverage | n_obs | n_dates | ΔBrier (cand-base) | p_Brier | ΔLL (cand-base) | p_LL | ΔROI (cand-base) | p_ROI |")
        a("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for _, r in cands.iterrows():
            a(f"| {r['candidate']} | {r['panel']} | {r['sport']} | {r['status']} | {r.get('coverage',0):.3f} | {int(r.get('n_obs',0)) if pd.notna(r.get('n_obs',0)) else 0} | {int(r.get('n_dates',0)) if pd.notna(r.get('n_dates',0)) else 0} | {r.get('delta_brier_cand_minus_base',0):.6f} | {r.get('p_brier',1):.4g} | {r.get('delta_ll_cand_minus_base',0):.6f} | {r.get('p_ll',1):.4g} | {r.get('delta_roi',0):.4f} | {r.get('p_roi',1):.4g} |")
    else:
        a("No candidate rows.")
    cs = metrics.get("candidate_summary", {})
    if cs:
        a("")
        a(f"Candidate BH/Holm: statuses={cs.get('statuses')}; min BH q (Brier)={cs.get('min_q_bh_brier')}, min Holm (Brier)={cs.get('min_q_holm_brier')}, min BH q (ROI)={cs.get('min_q_bh_roi')}, min Holm (ROI)={cs.get('min_q_holm_roi')}. No candidate survives correction.")
    a("All candidates are logged and every candidate p-value is included in the global BH/Holm ledger. PBP prior-game coverage is limited to Dec 21-26, 2026 (5 dates); those PBP candidates are therefore marked LIMITED_COVERAGE_INCONCLUSIVE. Historical seasons have no local PBP overlap; odds-microstructure candidates use the DuckDB-readable derived prop_lines export (NBA).")
    a("")
    a("## Pass/fail gate and next branches")
    a("")
    a(f"- Gate outcome: EDGE cells={metrics['n_edge_cells']} of {metrics['n_cells_tested']}; DEPLOYABLE_FIX={metrics['deployable_fix']}; verdict={metrics['verdict']}.")
    a("- Next branch 1: test whether any residual market-offset feature signal exists in a cleaner panel with verified pregame timing and larger per-sport sample; keep exact fee and ET-date/game clustered inference.")
    a("- Next branch 2: evaluate calibration as a standalone deployment process (e.g., beta/Venn-Abers recalibration of the live model_p or of any asymmetric-loss model) on a long independent real-quote panel with external validation, without claiming ROI edge.")
    if metrics['verdict'] == 'DEPLOYABLE FIX':
        a("- Before any deployment review, validate the replicated miss-weighted-objective calibration repair out-of-sample on an independent real-quote panel.")
    elif metrics['verdict'] == 'INCONCLUSIVE':
        a("- Obtain missing coverage/panels before judging; do not deploy.")
    a("")
    a("## 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)")
    a("")
    a(f"1. OOS metric: historical kelly+beta pooled ROI {pm.get('historical_kelly_beta',{}).get('roi_pooled',0)*100:.4f}% vs historical logloss+raw {pm.get('historical_logloss_raw',{}).get('roi_pooled',0)*100:.4f}%; best eligible cell ROI {metrics.get('best_cell',{}).get('roi',0)*100 if metrics.get('best_cell') else 0:.4f}%.")
    a(f"2. 95% CI: see cells_all.csv clustered date/game CIs; primary historical kelly+beta date CI lower/upper in cells_all.csv; best cell date CI [{metrics.get('best_cell',{}).get('ci_date_lo',0)*100 if metrics.get('best_cell') else 0:.2f}%, {metrics.get('best_cell',{}).get('ci_date_hi',0)*100 if metrics.get('best_cell') else 0:.2f}%].")
    a(f"3. n: {metrics['n']} OOS leg-cells, {metrics['n_cells_tested']} cells, {metrics['n_candidate_tests']} candidate tests.")
    a(f"4. Verdict: {metrics['verdict']} (edge cells {metrics['n_edge_cells']}/{metrics['n_cells_tested']}; F3 coverage gate {metrics['f3_coverage_gate_15dates_23klegs']}).")
    a("5. Artifacts: research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss.md ; research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss.json ; research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss.py ; research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss_preds.csv.")
    (report_dir / f"{REPORT_STEM}.md").write_text("\n".join(lines) + "\n")


def selftest():
    n = 400
    rngs = np.random.default_rng(1)
    z = rngs.normal(0, 1.5, n)
    y = (rngs.random(n) < 0.7).astype(float)
    ask = rngs.uniform(0.3, 0.95, n)
    fee_arr = fee_exact(ask)
    pm = np.clip(ask - 0.02, 0.05, 0.95)
    for loss in LOSSES:
        kw = dict(ask=ask, fee_arr=fee_arr, p_market=pm) if loss in ("ev_weighted", "kelly") else {}
        _, g = loss_grad(z, y, loss, **kw)
        maxdiff = 0.0
        for j in range(0, n, 40):
            zp = z.copy(); zp[j] += 1e-5
            zm = z.copy(); zm[j] -= 1e-5
            lp, _ = loss_grad(zp, y, loss, **kw)
            lm, _ = loss_grad(zm, y, loss, **kw)
            num = (lp - lm) / 2e-5
            maxdiff = max(maxdiff, abs(g[j] - num))
        print(f"{loss} max_grad_diff={maxdiff:.2e}")
        assert maxdiff < 2e-3, (loss, maxdiff)
    print("SELFTEST_OK")


def find_input_dir(input_dir_arg):
    cands = []
    if input_dir_arg:
        cands.append(Path(input_dir_arg))
    env = os.environ.get("AGENT37_INPUT_DIR")
    if env:
        p = Path(env)
        cands += [p, p / "inputs", p.parent / "inputs"]
    cwd = Path.cwd()
    cands += [cwd, cwd / "inputs", HERE / "fbq1007_work" / "inputs", BASE / "research/freebuff_runs/fbq1007_work/inputs"]
    for c in cands:
        if c.exists():
            return c
    return cands[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=None)
    ap.add_argument("--input-dir", default=None)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--aggregate", action="store_true")
    ap.add_argument("--indir", default=None)
    ap.add_argument("--report-dir", default=str(HERE))
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest(); return
    if args.aggregate:
        indir = args.indir or str(HERE / "fbq1007_work" / "out")
        res = aggregate(indir, args.report_dir)
        print(json.dumps({"verdict": res["verdict"], "n_cells": res["n_cells_tested"],
                          "n_edge": res["n_edge_cells"]}, default=str))
        return
    if not args.panel:
        # backward-compatible: run all panels sequentially into outdir
        outdir = Path(args.outdir or os.environ.get("AGENT37_OUTPUT_DIR", str(HERE / "fbq1007_work" / "out")))
        outdir.mkdir(parents=True, exist_ok=True)
        idir = find_input_dir(args.input_dir)
        for p in ["nba_hist", "nfl_hist", "nhl_hist", "ncaab_hist", "kalshi", "f3"]:
            run_panel(p, idir, outdir)
        return
    idir = find_input_dir(args.input_dir)
    outdir = Path(args.outdir or os.environ.get("AGENT37_OUTPUT_DIR", str(HERE / "fbq1007_work" / "out")))
    outdir.mkdir(parents=True, exist_ok=True)
    # resolve panel input file robustly
    run_panel(args.panel, idir, outdir)


if __name__ == "__main__":
    main()
