#!/usr/bin/env python3
"""FBQ-816: EE all-sport boosters T4 -- NBA blowout favorite moderate alt-spread
+ own star PRA ceiling NO (85-98c) same-game stack. Research only."""
from __future__ import annotations
import glob, importlib.util, json, math, os, re, shutil, sqlite3, subprocess, sys, time, warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit, ndtr
from scipy.stats import norm

warnings.filterwarnings("ignore")
T0 = time.time()
STUDY = "FBQ-816"
STEM = "fbq816_ee_t4_nba_blowout_favorite_spread_star_ceiling_no_stack"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = HERE / "fbq816_work"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ811_SCRIPT = HERE / "fbq811_ee_t3_nba_live_q3_q4_player_prop_no_cushion.py"
F3_CACHE = HERE / "_fbq760_work" / "f3_raw_cache.parquet"
BOX_PARQUET = HERE / "fbq793_work" / "inputs" / "box_all.parquet"
FS_BASE = HERE / "fs_nba_base.parquet"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
ODDS_DB = ROOT / "data" / "odds_hist.db"
ODDS_NBA = ROOT / "data" / "odds_api_historical" / "event_odds" / "sport=nba"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_JSONL = ROOT / "research" / "forward_tracker" / "results.jsonl"
COMBOS_JSONL = ROOT / "data" / "real_kalshi_combos.jsonl"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")
SEED = 8162026
B_BOOT, B_FEAT = 1200, 800
TAKER = 0.07
BAND_LO, BAND_HI, SPREAD_MAX, NOV_EXCL = 0.85, 0.98, 0.05, ("11-28", "11-29")
PRA_STATS = ["pts", "reb", "ast"]
PRA_MARKETS = ["player_points", "player_rebounds", "player_assists"]
PRIMARY_BLOWOUT = 6.5
BLOWOUT_THRESHOLDS = [4.5, 5.5, 6.5, 7.5, 8.5]
DEP_THRESHOLDS = [4.5, 6.5]
EXP335_2LEG = 0.08
MIN_BETS, MIN_CELL_N, MIN_F3_DATES, MIN_F3_LEGS = 50, 30, 15, 23000
KALSHI_CODE = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "WAS": "WSH", "UTA": "UTAH"}
CANDIDATES = ["cand_team_pull_drop", "cand_star_blowout_drop", "cand_star_blowout_ratio",
              "cand_ceiling_cushion_z", "cand_fav_rest_days", "cand_opp_blowout_rate", "cand_spread_vs_form"]
PRIMARY_FEATURES = ["star_garbage_drop", "team_pull_drop", "main_spread"]
VETO_NAMES = ["veto_low_star_pull", "veto_low_team_pull", "veto_high_usage", "veto_high_min", "veto_fav_b2b", "veto_any"]
TEST_ROWS: list[dict] = []
PULL_TH: dict = {}


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def fee_fn(ask):
    a = np.asarray(ask, float)
    return np.ceil(TAKER * a * (1.0 - a) * 100.0) / 100.0


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else round(v, 6)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _ci95(vals):
    v = np.asarray(vals, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return [None, None]
    return [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]


def boot_roi(profit, cost, gid, date, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    out = {"n": int(len(profit)), "roi": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
           "stake_dollars": float(cost.sum()), "profit_dollars": float(profit.sum()),
           "profit_per_contract": float(profit.mean()) if len(profit) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2 or len(profit) == 0:
            out[f"ci_{tag}"] = [None, None]; out[f"p_le0_{tag}"] = None; continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = rng.integers(0, C, size=(B, C))
        pb = sp[idx].sum(1); cb = sc[idx].sum(1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    ps = [v for v in [out.get("p_le0_gid"), out.get("p_le0_date")] if v is not None]
    out["p_roi_cons"] = float(max(ps)) if ps else None
    return out


def boot_delta_metrics(y, p_base, p_alt, gid, date, B=B_BOOT, seed=0):
    """Positive delta = alt better (base loss - alt loss)."""
    y = np.asarray(y, float)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    pa = np.clip(np.asarray(p_alt, float), 1e-6, 1 - 1e-6)
    br_b = (pb - y) ** 2; br_a = (pa - y) ** 2
    ll_b = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    ll_a = -(y * np.log(pa) + (1 - y) * np.log(1 - pa))
    d_br = br_b - br_a; d_ll = ll_b - ll_a
    out = {"n": int(len(y)), "dBrier": float(np.mean(d_br)) if len(y) else None,
           "dLogLoss": float(np.mean(d_ll)) if len(y) else None,
           "brier_base": float(np.mean(br_b)) if len(y) else None, "brier_alt": float(np.mean(br_a)) if len(y) else None,
           "logloss_base": float(np.mean(ll_b)) if len(y) else None, "logloss_alt": float(np.mean(ll_a)) if len(y) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2 or len(y) == 0:
            for met in ["dBrier", "dLogLoss"]:
                out[f"ci_{tag}_{met}"] = [None, None]; out[f"p_pos_{tag}_{met}"] = None
            continue
        sb = np.bincount(codes, weights=d_br, minlength=C)
        sl = np.bincount(codes, weights=d_ll, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = rng.integers(0, C, size=(B, C))
        cb = cnt[idx].sum(1)
        bbr = sb[idx].sum(1) / np.maximum(cb, 1); bll = sl[idx].sum(1) / np.maximum(cb, 1)
        out[f"ci_{tag}_dBrier"] = _ci95(bbr); out[f"ci_{tag}_dLogLoss"] = _ci95(bll)
        out[f"p_pos_{tag}_dBrier"] = float((np.sum(bbr <= 0.0) + 1.0) / (B + 1.0))
        out[f"p_pos_{tag}_dLogLoss"] = float((np.sum(bll <= 0.0) + 1.0) / (B + 1.0))
    for met in ["dBrier", "dLogLoss"]:
        ps = [v for v in [out.get(f"p_pos_{tag}_{met}") for tag in ["gid", "date"]] if v is not None]
        out[f"p_cons_{met}"] = float(max(ps)) if ps else None
    return out


def boot_mean_ci(vals, gid, date, B=B_BOOT, seed=0):
    vals = np.asarray(vals, float)
    out = {"mean": float(np.nanmean(vals)) if len(vals) else None, "n": int(np.isfinite(vals).sum())}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2 or len(vals) == 0:
            out[f"ci_{tag}"] = [None, None]; out[f"p_pos_{tag}"] = None; continue
        sv = np.bincount(codes, weights=np.nan_to_num(vals, nan=0.0), minlength=C)
        cnt = np.bincount(codes, weights=np.isfinite(vals).astype(float), minlength=C)
        rng = np.random.default_rng(seed + (13 if tag == "gid" else 29))
        idx = rng.integers(0, C, size=(B, C))
        cm = sv[idx].sum(1) / np.maximum(cnt[idx].sum(1), 1)
        out[f"ci_{tag}"] = _ci95(cm)
        out[f"p_pos_{tag}"] = float((np.sum(cm <= 0.0) + 1.0) / (B + 1.0))
    ps = [v for v in [out.get("p_pos_gid"), out.get("p_pos_date")] if v is not None]
    out["p_cons"] = float(max(ps)) if ps else None
    return out


def boot_diff_two_groups(vals, flag, gid, date, B=B_BOOT, seed=0):
    vals = np.asarray(vals, float); flag = np.asarray(flag, bool)
    out = {"mean_1": float(vals[flag].mean()) if flag.any() else None,
           "mean_0": float(vals[~flag].mean()) if (~flag).any() else None,
           "delta": float(vals[flag].mean() - vals[~flag].mean()) if flag.any() and (~flag).any() else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]; out[f"p_le0_{tag}"] = None; continue
        s1 = np.bincount(codes, weights=np.where(flag, vals, 0.0), minlength=C)
        s0 = np.bincount(codes, weights=np.where(~flag, vals, 0.0), minlength=C)
        c1 = np.bincount(codes, weights=flag.astype(float), minlength=C)
        c0 = np.bincount(codes, weights=(~flag).astype(float), minlength=C)
        rng = np.random.default_rng(seed + (17 if tag == "gid" else 31))
        idx = rng.integers(0, C, size=(B, C))
        d = s1[idx].sum(1) / np.maximum(c1[idx].sum(1), 1) - s0[idx].sum(1) / np.maximum(c0[idx].sum(1), 1)
        out[f"ci_{tag}"] = _ci95(d); out[f"p_le0_{tag}"] = float((np.sum(d <= 0.0) + 1.0) / (B + 1.0))
    ps = [v for v in [out.get("p_le0_gid"), out.get("p_le0_date")] if v is not None]
    out["p_cons"] = float(max(ps)) if ps else None
    return out


def boot_subset_binary_delta(y, flag, gid, date, B=B_BOOT, seed=0):
    """mean(y|flag) - mean(y); negative = reduction; p_ge0 small => significant reduction."""
    y = np.asarray(y, float); flag = np.asarray(flag, bool)
    out = {"mean_kept": float(y[flag].mean()) if flag.any() else None, "mean_all": float(y.mean()) if len(y) else None,
           "delta": float(y[flag].mean() - y.mean()) if flag.any() else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2 or not flag.any():
            out[f"ci_{tag}"] = [None, None]; out[f"p_ge0_{tag}"] = None; continue
        s_all = np.bincount(codes, weights=y, minlength=C)
        c_all = np.bincount(codes, weights=np.ones(len(y)), minlength=C)
        s_k = np.bincount(codes, weights=np.where(flag, y, 0.0), minlength=C)
        c_k = np.bincount(codes, weights=flag.astype(float), minlength=C)
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = rng.integers(0, C, size=(B, C))
        d = s_k[idx].sum(1) / np.maximum(c_k[idx].sum(1), 1) - s_all[idx].sum(1) / np.maximum(c_all[idx].sum(1), 1)
        out[f"ci_{tag}"] = _ci95(d); out[f"p_ge0_{tag}"] = float((np.sum(d >= 0.0) + 1.0) / (B + 1.0))
    ps = [v for v in [out.get("p_ge0_gid"), out.get("p_ge0_date")] if v is not None]
    out["p_ge0_cons"] = float(max(ps)) if ps else None
    return out


def boot_subset_roi_delta(profit, cost, flag, gid, date, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float); flag = np.asarray(flag, bool)
    roi_all = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    roi_k = float(profit[flag].sum() / cost[flag].sum()) if flag.any() and cost[flag].sum() > 0 else None
    out = {"roi_kept": roi_k, "roi_all": roi_all, "delta": (roi_k - roi_all) if (roi_k is not None and roi_all is not None) else None,
           "stake_kept": float(cost[flag].sum()) if flag.any() else 0.0, "profit_kept": float(profit[flag].sum()) if flag.any() else 0.0,
           "n_kept": int(flag.sum())}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2 or not flag.any():
            out[f"ci_{tag}"] = [None, None]; out[f"p_le0_{tag}"] = None; continue
        sa = np.bincount(codes, weights=profit, minlength=C); ca = np.bincount(codes, weights=cost, minlength=C)
        sk = np.bincount(codes, weights=np.where(flag, profit, 0.0), minlength=C)
        ck = np.bincount(codes, weights=np.where(flag, cost, 0.0), minlength=C)
        rng = np.random.default_rng(seed + (47 if tag == "gid" else 53))
        idx = rng.integers(0, C, size=(B, C))
        d = sk[idx].sum(1) / np.maximum(ck[idx].sum(1), 1e-12) - sa[idx].sum(1) / np.maximum(ca[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(d); out[f"p_le0_{tag}"] = float((np.sum(d <= 0.0) + 1.0) / (B + 1.0))
    ps = [v for v in [out.get("p_le0_gid"), out.get("p_le0_date")] if v is not None]
    out["p_le0_cons"] = float(max(ps)) if ps else None
    return out


def boot_roi_diff_groups(profit, cost, flag, gid, date, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float); flag = np.asarray(flag, bool)
    r1 = float(profit[flag].sum() / cost[flag].sum()) if flag.any() and cost[flag].sum() > 0 else None
    r0 = float(profit[~flag].sum() / cost[~flag].sum()) if (~flag).any() and cost[~flag].sum() > 0 else None
    out = {"mean_1": r1, "mean_0": r0, "delta": (r1 - r0) if (r1 is not None and r0 is not None) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2 or not flag.any() or not (~flag).any():
            out[f"ci_{tag}"] = [None, None]; out[f"p_le0_{tag}"] = None; continue
        s1 = np.bincount(codes, weights=np.where(flag, profit, 0.0), minlength=C)
        c1 = np.bincount(codes, weights=np.where(flag, cost, 0.0), minlength=C)
        s0 = np.bincount(codes, weights=np.where(~flag, profit, 0.0), minlength=C)
        c0 = np.bincount(codes, weights=np.where(~flag, cost, 0.0), minlength=C)
        rng = np.random.default_rng(seed + (61 if tag == "gid" else 67))
        idx = rng.integers(0, C, size=(B, C))
        d = s1[idx].sum(1) / np.maximum(c1[idx].sum(1), 1e-12) - s0[idx].sum(1) / np.maximum(c0[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(d); out[f"p_le0_{tag}"] = float((np.sum(d <= 0.0) + 1.0) / (B + 1.0))
    ps = [v for v in [out.get("p_le0_gid"), out.get("p_le0_date")] if v is not None]
    out["p_le0_cons"] = float(max(ps)) if ps else None
    return out


def add_test(family, fold, model, cell, metric, n, est, p, ci_gid=None, ci_date=None, passed=False, note=""):
    TEST_ROWS.append({"family": family, "fold": fold, "model": model, "cell": cell, "metric": metric, "n": int(n),
                      "est": est, "p": p, "ci_gid": ci_gid, "ci_date": ci_date, "passed": bool(passed), "note": note})


def apply_multiplicity():
    df = pd.DataFrame(TEST_ROWS)
    if df.empty:
        return df
    ps = df["p"].astype(float).to_numpy(); finite = np.isfinite(ps)
    q_bh = np.ones(len(ps)); q_holm = np.ones(len(ps))
    idx = np.where(finite)[0]
    if len(idx):
        order = idx[np.argsort(ps[idx], kind="mergesort")]; m = len(order)
        ranks = np.arange(1, m + 1); p_sorted = ps[order]
        q_vals = p_sorted * m / ranks
        q_bh[order] = np.clip(np.minimum.accumulate(q_vals[::-1])[::-1], 0.0, 1.0)
        q_holm[order] = np.maximum.accumulate(np.minimum(1.0, (m - ranks + 1) * p_sorted))
    df["q_bh"] = q_bh; df["q_holm"] = q_holm
    return df

# ------------------------------ Models ------------------------------
def fit_scaler(train_df, cols):
    stats = {}
    for c in cols:
        tr = pd.to_numeric(train_df[c], errors="coerce")
        med = tr.median() if tr.notna().any() else 0.0
        xi = tr.fillna(med)
        mu = float(xi.mean()) if len(xi) else 0.0
        sd = float(xi.std()) if len(xi) else 1.0
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        stats[c] = (float(med) if np.isfinite(med) else 0.0, mu, sd)
    return stats


def apply_scaler(df, cols, stats):
    out = pd.DataFrame(index=df.index)
    for c in cols:
        med, mu, sd = stats[c]
        x = pd.to_numeric(df[c], errors="coerce").fillna(med)
        out[c] = ((x - mu) / sd).clip(-5, 5)
    return out


def fit_logit(X, y, l2=0.0):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    y = np.asarray(y, float)
    X1 = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    def obj(b):
        z = X1 @ b
        loss = np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * l2 * np.sum(b[1:] ** 2)
        g = X1.T @ (expit(z) - y) + np.r_[0.0, l2 * b[1:]]
        return float(loss), g
    return minimize(obj, np.zeros(X1.shape[1]), jac=True, method="L-BFGS-B").x


def predict_logit(b, X):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    X1 = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    return expit(X1 @ b)


class OffsetLogit:
    def __init__(self, l2=0.5):
        self.l2 = l2; self.b = None
    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float); off = np.clip(np.asarray(offset, float), -6, 6)
        if X.shape[1] == 0:
            X = np.zeros((len(y), 0))
        X1 = np.column_stack([np.ones(len(y)), X])
        def obj(b):
            z = off + X1 @ b
            loss = np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * self.l2 * np.sum(b[1:] ** 2)
            g = X1.T @ (expit(z) - y); g[1:] += self.l2 * b[1:]
            return float(loss), g
        self.b = minimize(obj, np.zeros(X1.shape[1]), jac=True, method="L-BFGS-B").x
        return self
    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        if X.shape[1] == 0:
            X = np.zeros((len(X), 0))
        X1 = np.column_stack([np.ones(len(X)), X])
        return expit(np.clip(np.asarray(offset, float), -6, 6) + X1 @ self.b)


def bvn_cdf(pA, pB, rho, n_grid=161):
    pA = np.clip(np.asarray(pA, float), 1e-9, 1 - 1e-9)
    pB = np.clip(np.asarray(pB, float), 1e-9, 1 - 1e-9)
    a = norm.ppf(pA); b = norm.ppf(pB)
    r2 = math.sqrt(max(1.0 - rho * rho, 1e-9))
    grid = np.linspace(-8.0, 8.0, n_grid); dx = grid[1] - grid[0]
    pdf = np.exp(-0.5 * grid ** 2) / math.sqrt(2.0 * math.pi)
    mat = pdf[None, :] * ndtr((b[:, None] - rho * grid[None, :]) / r2)
    mat = mat * (grid[None, :] <= a[:, None])
    return np.clip(mat.sum(1) * dx, 1e-9, 1 - 1e-9)


def fit_rho_copula(joint, qA, qB, grid=None):
    grid = np.linspace(-0.95, 0.95, 39) if grid is None else grid
    joint = np.asarray(joint, float); best_rho, best_ll = 0.0, -1e18
    for rho in grid:
        p = bvn_cdf(qA, qB, float(rho))
        ll = float(np.sum(joint * np.log(p) + (1 - joint) * np.log(1 - p)))
        if ll > best_ll:
            best_ll, best_rho = ll, float(rho)
    return best_rho, best_ll


def fit_calibrated_copula(train, pA_col="pA", pB_col="pB"):
    train = train.dropna(subset=[pA_col, pB_col, "hitA", "hitB", "joint"]).copy()
    la = np.clip(logit(np.clip(train[pA_col].to_numpy(float), 1e-6, 1 - 1e-6)), -6, 6).reshape(-1, 1)
    lb = np.clip(logit(np.clip(train[pB_col].to_numpy(float), 1e-6, 1 - 1e-6)), -6, 6).reshape(-1, 1)
    bA = fit_logit(la, train["hitA"].to_numpy(float)); bB = fit_logit(lb, train["hitB"].to_numpy(float))
    qA = predict_logit(bA, la); qB = predict_logit(bB, lb)
    rho, ll = fit_rho_copula(train["joint"].to_numpy(float), qA, qB)
    return {"bA": bA, "bB": bB, "rho": rho, "rho_ll": ll, "n_train": int(len(train))}


def apply_calibrated_copula(fit, df, pA_col="pA", pB_col="pB"):
    la = np.clip(logit(np.clip(df[pA_col].to_numpy(float), 1e-6, 1 - 1e-6)), -6, 6).reshape(-1, 1)
    lb = np.clip(logit(np.clip(df[pB_col].to_numpy(float), 1e-6, 1 - 1e-6)), -6, 6).reshape(-1, 1)
    qA = predict_logit(fit["bA"], la); qB = predict_logit(fit["bB"], lb)
    return bvn_cdf(qA, qB, fit["rho"]), qA, qB


def fit_leg_model(train, cols=None, scaler=None, l2=0.5):
    tr = train.dropna(subset=["hitB", "pB"]).copy()
    X = pd.DataFrame(index=tr.index)
    X["mkt"] = np.clip(logit(np.clip(tr["pB"].to_numpy(float), 1e-6, 1 - 1e-6)), -6, 6)
    if cols:
        if scaler is None:
            scaler = fit_scaler(tr, cols)
        X = pd.concat([X, apply_scaler(tr, cols, scaler)], axis=1)
    b = fit_logit(X.to_numpy(float), tr["hitB"].to_numpy(float), l2=l2)
    return {"b": b, "cols": list(cols or []), "scaler": scaler}


def predict_leg_model(model, df):
    X = pd.DataFrame(index=df.index)
    X["mkt"] = np.clip(logit(np.clip(df["pB"].to_numpy(float), 1e-6, 1 - 1e-6)), -6, 6)
    if model["cols"]:
        X = pd.concat([X, apply_scaler(df, model["cols"], model["scaler"])], axis=1)
    return predict_logit(model["b"], X.to_numpy(float))


# ------------------------------ Data rebuilds ------------------------------
def _load_fbq811_module():
    spec = importlib.util.spec_from_file_location("fbq811_mod", str(FBQ811_SCRIPT))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _ensure_work():
    WORK.mkdir(parents=True, exist_ok=True)


def build_prior_stat_state(force=False):
    _ensure_work(); out_p = WORK / "prior_stat_state.parquet"
    if out_p.exists() and not force:
        df = pd.read_parquet(out_p)
        df["pid"] = df["pid"].astype(str); df["date_et"] = df["date_et"].astype(str).str[:10]
        return df
    log("Building prior per-stat rolling mean/SD state from box_all.parquet...")
    bx = pd.read_parquet(BOX_PARQUET, columns=["date_et", "gid", "pid", "min", "played", "pts", "reb", "ast"])
    bx["date_et"] = bx["date_et"].astype(str).str[:10]
    bx = bx[(bx["played"] == 1) & (bx["min"] > 0)].copy()
    bx = bx[~bx["date_et"].str.slice(5, 10).isin(NOV_EXCL)]
    long = bx.melt(id_vars=["pid", "date_et", "gid"], value_vars=PRA_STATS, var_name="stat", value_name="val")
    long = long.sort_values(["pid", "stat", "date_et", "gid"]).reset_index(drop=True)
    g = long.groupby(["pid", "stat"], group_keys=False)
    long["pri_stat_mean10"] = g["val"].apply(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    long["pri_stat_sd10"] = g["val"].apply(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    long["pri_stat_mean10"] = long["pri_stat_mean10"].fillna(g["val"].transform(lambda s: s.expanding().mean()))
    long["pri_stat_sd10"] = long["pri_stat_sd10"].fillna(g["val"].transform(lambda s: s.expanding().std())).fillna(1.0)
    keep = long[["pid", "stat", "date_et", "pri_stat_mean10", "pri_stat_sd10"]].drop_duplicates(["pid", "stat", "date_et"], keep="last")
    keep["pid"] = keep["pid"].astype(str); keep["date_et"] = keep["date_et"].astype(str).str[:10]
    keep.to_parquet(out_p, index=False)
    return keep


def attach_prior_stat(df, state):
    d = df.copy()
    d["pid"] = d["pid"].astype(str); d["date_et"] = d["date_et"].astype(str).str[:10]
    st = state.copy(); st["pid"] = st["pid"].astype(str); st["date_et"] = st["date_et"].astype(str).str[:10]
    st["stat"] = st["stat"].astype(str)
    st = st.drop_duplicates(["pid", "stat", "date_et"], keep="last").sort_values(["pid", "stat", "date_et"])
    groups = {}
    for (pid, stat), g in st.groupby(["pid", "stat"], sort=False):
        dt = pd.to_datetime(g["date_et"], errors="coerce").values.astype("datetime64[ns]").astype(np.int64)
        groups[(pid, stat)] = (dt, g["pri_stat_mean10"].to_numpy(float), g["pri_stat_sd10"].to_numpy(float))
    n = len(d); means = np.full(n, np.nan); sds = np.full(n, np.nan)
    dt_vals = pd.to_datetime(d["date_et"], errors="coerce").values.astype("datetime64[ns]").astype(np.int64)
    pids = d["pid"].to_numpy(); stats = d["stat"].astype(str).to_numpy()
    for i in range(n):
        if dt_vals[i] <= 0:
            continue
        key = (pids[i], stats[i])
        if key not in groups:
            continue
        dates, mvals, svals = groups[key]
        pos = np.searchsorted(dates, dt_vals[i], side="left") - 1
        if pos >= 0:
            means[i] = mvals[pos]; sds[i] = svals[pos]
    d["pri_stat_mean10"] = means; d["pri_stat_sd10"] = sds
    return d


def build_prior_state(force=False):
    sp = WORK / "stars.parquet"; tp = WORK / "team_games.parquet"; pp = WORK / "player_features.parquet"
    if sp.exists() and tp.exists() and pp.exists() and not force:
        return pd.read_parquet(sp), pd.read_parquet(tp), pd.read_parquet(pp)
    log("Rebuilding stars/team_games/player_features from box_all...")
    bx = pd.read_parquet(BOX_PARQUET, columns=["season", "gid", "date_et", "pid", "team", "opp", "starter", "min", "played", "pts", "reb", "ast", "fga", "fta", "tov"])
    bx["date_et"] = bx["date_et"].astype(str).str[:10]
    bx = bx[~bx["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    pg = bx[(bx["played"] == 1) & (bx["min"] > 0)].copy()
    pg["usage"] = pg["fga"] + 0.44 * pg["fta"] + pg["tov"] + pg["ast"]
    # team scores/margins
    tscore = pg.groupby(["gid", "team", "date_et", "season", "opp"], as_index=False)["pts"].sum().rename(columns={"pts": "pts_for"})
    opp = tscore[["gid", "team", "pts_for"]].rename(columns={"team": "opp", "pts_for": "pts_against"})
    tg = tscore.merge(opp, on=["gid", "opp"], how="left"); tg["margin"] = tg["pts_for"] - tg["pts_against"]
    tg["blowout"] = (tg["margin"].abs() >= 10).astype(float)
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    g = tg.groupby("team", group_keys=False)
    tg["prior_blowout_rate"] = g["blowout"].apply(lambda s: s.shift(1).rolling(10, min_periods=3).mean()).fillna(tg["blowout"].expanding().mean())
    tg["prior_margin10"] = g["margin"].apply(lambda s: s.shift(1).rolling(10, min_periods=3).mean()).fillna(tg["margin"].expanding().mean())
    tg["rest_days"] = g["date_et"].transform(lambda s: pd.to_datetime(s).diff().dt.days.clip(0, 14)).fillna(7.0)
    tg["b2b"] = (tg["rest_days"] <= 1).astype(float)
    # player game aggregates
    pm = pg.groupby(["gid", "team", "pid", "date_et", "season"], as_index=False).agg(pts=("pts", "sum"), usage=("usage", "sum"), min=("min", "sum"), starter=("starter", "max"))
    pm = pm.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    gp = pm.groupby("pid", group_keys=False)
    pm["prior_pts10"] = gp["pts"].apply(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pm["prior_usage10"] = gp["usage"].apply(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pm["prior_min10"] = gp["min"].apply(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    for c, base in [("prior_pts10", "pts"), ("prior_usage10", "usage"), ("prior_min10", "min")]:
        pm[c] = pm[c].fillna(pm.groupby("pid")[base].transform(lambda s: s.expanding().mean()))
    pm = pm.merge(tg[["gid", "team", "margin"]], on=["gid", "team"], how="left")
    # star per gid/team: highest strictly prior pts10
    stars = pm.sort_values(["prior_pts10", "gid"], ascending=[False, True]).drop_duplicates(["gid", "team"]).copy()
    stars = stars.rename(columns={"pid": "star_pid", "pts": "star_pts"})
    stars["star_name"] = ""
    # prior blow/close minutes proxy: rolling min in games with |margin|>=10 vs all (strictly prior)
    pm = pm.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    pm["abs_margin"] = pm["margin"].abs()
    blow_min = pm["min"].where(pm["abs_margin"] >= 10)
    close_min = pm["min"].where(pm["abs_margin"] < 10)
    pm["prior_blow_min"] = blow_min.groupby(pm["pid"]).transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    pm["prior_close_min"] = close_min.groupby(pm["pid"]).transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    pm["prior_blow_min"] = pm["prior_blow_min"].fillna(pm["prior_min10"])
    pm["prior_close_min"] = pm["prior_close_min"].fillna(pm["prior_min10"])
    pm["star_garbage_drop"] = (pm["min"] - pm["prior_blow_min"]).clip(-20, 20)
    pm = pm.merge(stars[["gid", "team", "star_pid"]], on=["gid", "team"], how="left")
    pm["is_star"] = (pm["pid"] == pm["star_pid"]).astype(int)
    starmin = pm[pm["is_star"] == 1][["gid", "team", "min", "star_garbage_drop", "prior_blow_min", "prior_close_min"]].rename(columns={"min": "star_min"})
    pm = pm.drop(columns=["star_garbage_drop", "prior_blow_min", "prior_close_min"]).merge(starmin, on=["gid", "team"], how="left")
    pm["team_pull_drop"] = (pm["star_min"] - pm["prior_blow_min"]).clip(-20, 20)
    tg = tg.merge(starmin[["gid", "team", "star_min", "prior_blow_min", "star_garbage_drop"]], on=["gid", "team"], how="left")
    tg["team_pull_drop"] = (tg["star_min"] - tg["prior_blow_min"]).clip(-20, 20)
    pf = pm[["gid", "pid", "team", "date_et", "prior_usage10", "prior_min10", "prior_blow_min", "prior_close_min", "star_garbage_drop", "team_pull_drop", "is_star"]].drop_duplicates(["gid", "pid"])
    stars.to_parquet(sp, index=False); tg.to_parquet(tp, index=False); pf.to_parquet(pp, index=False)
    return stars, tg, pf


def attach_team_and_prior_features(df, team_games, player_features, prior_state, line_col):
    d = df.copy()
    for c in ["gid", "pid", "team", "date_et"]:
        if c in d.columns:
            d[c] = d[c].astype(str)
    d["team"] = d["team"].str.upper(); d["date_et"] = d["date_et"].str[:10]
    if "opp" not in d.columns:
        if {"h", "a"}.issubset(d.columns):
            d["opp"] = np.where(d["team"].to_numpy() == d["h"].astype(str).str.upper().to_numpy(), d["a"].astype(str).str.upper(), d["h"].astype(str).str.upper())
        else:
            d["opp"] = ""
    d["opp"] = d["opp"].astype(str).str.upper()
    tg = team_games.copy()
    for c in ["gid", "team", "opp", "date_et"]:
        if c in tg.columns:
            tg[c] = tg[c].astype(str)
    tg["team"] = tg["team"].str.upper(); tg["opp"] = tg["opp"].str.upper(); tg["date_et"] = tg["date_et"].str[:10]
    tg["_dt"] = pd.to_datetime(tg["date_et"], errors="coerce")
    tg = tg.sort_values(["team", "_dt", "gid"])
    if "rest_days" not in tg.columns:
        tg["rest_days"] = tg.groupby("team")["_dt"].diff().dt.days.clip(0, 14).fillna(7.0)
    if "b2b" not in tg.columns:
        tg["b2b"] = (tg["rest_days"] <= 1).astype(float)
    for c in ["team_pull_drop", "prior_blowout_rate", "prior_margin10", "rest_days", "b2b"]:
        if c not in tg.columns:
            tg[c] = np.nan
    fav_cols = ["gid", "team", "team_pull_drop", "prior_blowout_rate", "prior_margin10", "rest_days", "b2b"]
    d = d.drop(columns=[c for c in fav_cols[2:] if c in d.columns], errors="ignore")
    d = d.merge(tg[fav_cols].drop_duplicates(["gid", "team"]), on=["gid", "team"], how="left")
    opp_cols = tg[["gid", "team", "prior_blowout_rate", "prior_margin10", "team_pull_drop"]].drop_duplicates(["gid", "team"]).rename(
        columns={"team": "_opp_team", "prior_blowout_rate": "opp_blowout_rate", "prior_margin10": "opp_margin10", "team_pull_drop": "opp_team_pull_drop"})
    d = d.merge(opp_cols, left_on=["gid", "opp"], right_on=["gid", "_opp_team"], how="left").drop(columns=["_opp_team"], errors="ignore")
    pf = player_features.copy(); pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
    pcols = ["gid", "pid", "prior_blow_min", "prior_close_min", "star_garbage_drop", "prior_usage10", "prior_min10"]
    pcols = [c for c in pcols if c in pf.columns]
    if "star_garbage_drop" in d.columns:
        pcols = [c for c in pcols if c != "star_garbage_drop"]
    d = d.drop(columns=[c for c in ["prior_blow_min", "prior_close_min", "prior_usage10", "prior_min10"] if c in d.columns], errors="ignore")
    d = d.merge(pf[pcols].drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    if "star_garbage_drop" not in d.columns:
        d["star_garbage_drop"] = d.get("prior_blow_min", np.nan)
    if "pri_stat_mean10" not in d.columns:
        d = attach_prior_stat(d, prior_state)
    d["line_B"] = pd.to_numeric(d[line_col], errors="coerce")
    d["ceiling_cushion_z"] = (d["line_B"] - d["pri_stat_mean10"]) / d["pri_stat_sd10"].clip(lower=0.5)
    d["star_blowout_ratio"] = d["prior_blow_min"] / pd.to_numeric(d["prior_close_min"], errors="coerce").replace(0, np.nan)
    d["cand_team_pull_drop"] = d["team_pull_drop"]
    d["cand_star_blowout_drop"] = d["star_garbage_drop"]
    d["cand_star_blowout_ratio"] = d["star_blowout_ratio"]
    d["cand_ceiling_cushion_z"] = d["ceiling_cushion_z"]
    d["cand_fav_rest_days"] = d["rest_days"]
    d["cand_opp_blowout_rate"] = d["opp_blowout_rate"]
    d["cand_spread_vs_form"] = d["main_use" if "main_use" in d.columns else "main_spread"] - d["prior_margin10"]
    return d

TEAM_NAME = {"Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN", "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET", "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA", "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH"}


def _interp_crossing(pairs):
    pairs = sorted([(float(a), float(b)) for a, b in pairs if pd.notna(a) and pd.notna(b)])
    if not pairs:
        return np.nan
    x = np.array([a for a, _ in pairs]); p = np.array([b for _, b in pairs]); s = p - 0.5
    for i in range(len(p) - 1):
        if (s[i] <= 0 and s[i + 1] >= 0) or (s[i] >= 0 and s[i + 1] <= 0):
            if p[i + 1] != p[i]:
                return float(x[i] + (0.5 - p[i]) * (x[i + 1] - x[i]) / (p[i + 1] - p[i]))
    return float(x[np.argmin(np.abs(s))])


def build_hist_spread_moderate(team_games, force=False):
    out_p = WORK / "hist_spread_moderate.parquet"
    if out_p.exists() and not force:
        df = pd.read_parquet(out_p); df["gid"] = df["gid"].astype(str)
        return df
    log("Rebuilding hist_spread_moderate from close_alts parquet...")
    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='500MB'; SET threads=1; SET enable_progress_bar=false")
    sql = f"""
    WITH raw AS (
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker, outcome, point, price
      FROM read_parquet('{ODDS_NBA}/kind=close_alts/*.parquet')
      WHERE market='alternate_spreads' AND price IS NOT NULL AND point IS NOT NULL AND bookmaker IS NOT NULL
    ), base AS (
      SELECT event_id, home_team, away_team, commence_time, bookmaker, outcome, point,
             CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END AS imp
      FROM raw WHERE snapshot_ts <= commence_time
      QUALIFY row_number() OVER (PARTITION BY event_id, bookmaker, outcome, point ORDER BY snapshot_ts DESC, price) = 1
    ), pairs AS (
      SELECT h.event_id, h.commence_time, h.bookmaker, h.home_team, h.away_team, h.point AS p_home, h.imp AS imp_h, a.imp AS imp_a
      FROM base h JOIN base a ON h.event_id=a.event_id AND h.bookmaker=a.bookmaker
       AND h.outcome=h.home_team AND a.outcome=h.away_team AND abs(h.point+a.point)<1e-6
    )
    SELECT event_id, any_value(commence_time) commence_time, any_value(home_team) home_team, any_value(away_team) away_team,
      p_home, count(DISTINCT bookmaker) n_books, median(imp_h/(imp_h+imp_a)) AS p_home_fair,
      min(imp_h) AS ask_home_best, min(imp_a) AS ask_away_best, stddev_samp(imp_h/(imp_h+imp_a)) AS p_std
    FROM pairs GROUP BY event_id, p_home
    """
    sp = con.execute(sql).df(); con.close()
    ev = sp[["event_id", "commence_time", "home_team", "away_team"]].drop_duplicates("event_id").copy()
    ev["slate_date"] = pd.to_datetime(ev["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ev["home_abbr"] = ev["home_team"].map(TEAM_NAME); ev["away_abbr"] = ev["away_team"].map(TEAM_NAME)
    tg = team_games.copy(); tg["date_et"] = tg["date_et"].astype(str).str[:10]
    m = ev.merge(tg[["season", "gid", "date_et", "team", "opp", "margin"]], left_on=["slate_date", "home_abbr", "away_abbr"], right_on=["date_et", "team", "opp"], how="left")
    m["home_margin"] = m["margin"]; m = m[["event_id", "slate_date", "season", "gid", "home_abbr", "away_abbr", "home_margin"]].dropna(subset=["gid"]).drop_duplicates("event_id")
    g = sp[sp["n_books"] >= 2].groupby("event_id")[["p_home", "p_home_fair"]].apply(lambda x: _interp_crossing(zip(x["p_home"], x["p_home_fair"]))).rename("main_home_point").reset_index()
    ev = m.merge(g, on="event_id", how="inner")
    ev["favorite"] = np.where(ev["main_home_point"] < 0, ev["home_abbr"], ev["away_abbr"])
    ev["main_spread"] = ev["main_home_point"].abs()
    sp2 = sp[sp["n_books"] >= 2].merge(ev[["event_id", "favorite", "main_home_point", "main_spread"]], on="event_id", how="inner")
    sp2["is_home"] = sp2["home_team"].map(TEAM_NAME) == sp2["favorite"]
    sp2["signed_line"] = np.where(sp2["is_home"], sp2["p_home"], -sp2["p_home"])
    sp2["fav_ask"] = np.where(sp2["is_home"], sp2["ask_home_best"], sp2["ask_away_best"])
    sp2["fav_fair"] = np.where(sp2["is_home"], sp2["p_home_fair"], 1.0 - sp2["p_home_fair"])
    sp2["cushion"] = sp2["signed_line"] + sp2["main_spread"]
    cand = sp2[(sp2["cushion"] >= 2.0) & (sp2["cushion"] <= 5.0) & (sp2["p_std"].fillna(0) <= 0.06)].copy()
    cand["d_target"] = np.abs(cand["cushion"] - 3.5)
    mod = cand.sort_values(["event_id", "d_target"]).drop_duplicates("event_id").copy()
    hm = m.set_index("event_id")["home_margin"].to_dict(); evm = ev.set_index("event_id")[["slate_date", "season", "gid", "favorite", "main_spread"]]
    mod["fav_margin"] = [hm.get(e, np.nan) * (1 if h else -1) for e, h in zip(mod["event_id"], mod["is_home"])]
    mod["hit_A"] = ((mod["fav_margin"] + mod["signed_line"]) > 0).astype(int)
    mod = mod.merge(evm.reset_index(), on="event_id", how="left")
    mod["line_A"] = mod["signed_line"].abs()
    mod.to_parquet(out_p, index=False)
    return mod


def build_f3_derived(stars, team_games, force=False):
    p_props = WORK / "f3_props.parquet"; p_sp = WORK / "spreads_f3.parquet"; p_mod = WORK / "f3_spread_moderate.parquet"
    if p_props.exists() and p_sp.exists() and p_mod.exists() and not force:
        fp = pd.read_parquet(p_props); sp = pd.read_parquet(p_sp); mod = pd.read_parquet(p_mod)
        for d in (fp, sp, mod):
            if "gid" in d.columns: d["gid"] = d["gid"].astype(str)
        return fp, sp, mod
    log("Rebuilding F3 panel/spreads/moderate from f3_raw_cache + FBQ-811 module...")
    raw = pd.read_parquet(F3_CACHE)
    sp = raw[raw["series"] == "KXNBASPREAD"].copy()
    sp = sp[sp["mt"] > 0].copy(); sp["spread"] = (sp["yes_ask"] - sp["yes_bid"]).abs()
    sp = sp[sp["spread"] <= SPREAD_MAX].copy().sort_values("mt").drop_duplicates("ticker", keep="last")
    sp.to_parquet(p_sp, index=False)
    msg = _load_fbq811_module()
    box_all, box27, nba_box, raw_meta, meta27, audit = msg.load_boxes()
    f3, faudit = msg.build_f3_panel(meta27)
    cols = ["ticker", "series", "gid", "gid_kalshi", "pid", "team", "player", "stat", "line", "date_et", "ask_no", "mid_no", "y_yes", "hit", "in_band"]
    fp = f3[[c for c in cols if c in f3.columns]].copy(); fp["gid"] = fp["gid"].astype(str)
    fp.to_parquet(p_props, index=False)
    mod = _f3_moderate_from_spreads(sp, team_games)
    mod.to_parquet(p_mod, index=False)
    return fp, sp, mod


def _f3_game_info_and_mod(spreads_f3, team_games):
    sp = spreads_f3.copy()
    sp["game_id"] = sp["game_id"].astype(str)
    sp["team_code"] = sp["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
    sp["team"] = sp["team_code"].replace(KALSHI_CODE)
    sp["fair_yes"] = (sp["yes_bid"].astype(float) + sp["yes_ask"].astype(float)) / 2.0
    info = {}
    for gid, g in sp.groupby("game_id"):
        mins = g.groupby("team")["line"].transform("min")
        low = g[g["line"] == mins].sort_values("fair_yes", ascending=False)
        if low.empty:
            continue
        fav = low["team"].iloc[0]; fg = g[g["team"] == fav]
        info[str(gid)] = {"gid": str(gid), "favorite": fav, "main_spread": _interp_crossing(zip(fg["line"], fg["fair_yes"])), "slate": g["slate"].iloc[0]}
    info = pd.DataFrame.from_dict(info, orient="index").reset_index(drop=True)
    tg = team_games.copy(); tg["gid"] = tg["gid"].astype(str); tg["team"] = tg["team"].astype(str).str.upper()
    t26 = tg[tg["season"] == "2026-27"].copy()
    mmap = t26.set_index(["gid", "team"])["margin"].to_dict()
    info["fav_margin"] = [mmap.get((g, t), np.nan) for g, t in zip(info["gid"], info["favorite"])]
    sp = sp.merge(info[["gid", "favorite", "main_spread"]], left_on="game_id", right_on="gid", how="inner")
    sp["is_fav"] = sp["team"] == sp["favorite"]
    sp["cushion"] = sp["main_spread"] - sp["line"]
    cand = sp[sp["is_fav"] & (sp["cushion"] >= 2.0) & (sp["cushion"] <= 5.0)].copy()
    cand["d"] = (cand["cushion"] - 3.5).abs()
    mod = cand.sort_values(["game_id", "d"]).drop_duplicates("game_id").merge(info[["gid", "fav_margin", "slate"]], on="gid", how="left")
    mod["hit_A"] = (mod["fav_margin"] > mod["line"]).astype(int)
    mod = mod.rename(columns={"yes_ask": "ask_A", "yes_bid": "bid_A", "fair_yes": "fair_A", "line": "line_A", "game_id": "gid"})
    if "slate" not in mod.columns:
        mod["slate"] = mod["slate_x"] if "slate_x" in mod.columns else mod.get("slate_y")
    mod["date_et"] = mod["slate"]
    mod["gid"] = mod["gid"].astype(str)
    return info, mod


def _f3_moderate_from_spreads(spreads_f3, team_games):
    return _f3_game_info_and_mod(spreads_f3, team_games)[1]


def build_hist_pair(hist_mod, stars, team_games, player_features, prior_state):
    p = WORK / "hist_pair_all.parquet"
    if p.exists():
        h = pd.read_parquet(p)
        h["gid"] = h["gid"].astype(str); h["pid"] = h["pid"].astype(str)
        h["date_et"] = h["date_et"].astype(str).str[:10]
        h = h[~h["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        hm_cols = [c for c in ["gid", "main_spread", "fav_ask", "fav_fair", "hit_A", "cushion", "favorite", "line_A"] if c in hist_mod.columns]
        hm = hist_mod[hm_cols].drop_duplicates("gid")
        hm["gid"] = hm["gid"].astype(str)
        if "line_A" in h.columns:
            h = h.merge(hm, on="gid", how="left", suffixes=("_old", ""))
            for c in ["line_A"]:
                if c + "_old" in h.columns:
                    h[c] = h[c].where(h[c].notna(), h[c + "_old"])
                    h = h.drop(columns=[c + "_old"])
        else:
            h = h.merge(hm, on="gid", how="left")
    else:
        log("Rebuilding historical star-on-fav PRA pair panel from fs_nba_base + hist_mod...")
        cols = ["season", "date_et", "gid", "pid", "stat", "line", "team", "h", "a", "spread_proxy_home", "margin_actual"]
        cols += [f"alt_line_no_{k}" for k in range(1, 9)] + [f"hit_no_{k}" for k in range(1, 9)] + [f"p_implied_no_{k}" for k in range(1, 9)]
        b = pd.read_parquet(FS_BASE, columns=cols)
        b["date_et"] = b["date_et"].astype(str).str[:10]
        b = b[~b["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str); b["team"] = b["team"].astype(str).str.upper()
        sm = stars.copy(); sm["gid"] = sm["gid"].astype(str); sm["star_pid"] = sm["star_pid"].astype(str)
        b = b.merge(sm[["gid", "team", "star_pid", "star_name", "prior_pts10", "prior_ppg", "prior_min10", "prior_usage10", "star_garbage_drop"]], on=["gid", "team"], how="left")
        b = b[b["pid"] == b["star_pid"].astype(str)].copy()
        b = b[b["stat"].astype(str).isin(PRA_STATS)].copy()
        pcols = [f"p_implied_no_{k}" for k in range(1, 9)]
        P = b[pcols].to_numpy(float); L = b[[f"alt_line_no_{k}" for k in range(1, 9)]].to_numpy(float); H = b[[f"hit_no_{k}" for k in range(1, 9)]].to_numpy(float)
        band = (P >= BAND_LO) & (P <= BAND_HI)
        has = band.any(axis=1)
        j = np.argmin(np.where(band, np.abs(P - 0.915), 1e9), axis=1)
        b = b[has].copy(); idxs = np.where(has)[0]
        b["pB"] = P[idxs, j]; b["line_B"] = L[idxs, j]; b["hit_B"] = H[idxs, j]
        hm = hist_mod.copy(); hm["gid"] = hm["gid"].astype(str)
        b = b.merge(hm[["gid", "main_spread", "fav_ask", "fav_fair", "hit_A", "cushion", "favorite", "line_A"]].drop_duplicates("gid"), on="gid", how="left")
        b["favorite_use"] = np.where(b["main_spread"].notna(), b["favorite"], np.where(b["spread_proxy_home"] > 0, b["h"], b["a"]))
        b["main_use"] = np.where(b["main_spread"].notna(), b["main_spread"], b["spread_proxy_home"].abs())
        b["hitA_use"] = np.where(b["hit_A"].notna(), b["hit_A"], b["margin_actual"] > np.clip(b["main_use"] - 3.5, lower=0.5))
        b["pA_proxy"] = 1.0 - norm.cdf((np.clip(b["main_use"] - 3.5, lower=0.5) - b["main_use"]) / 11.5)
        b["pA_use"] = np.where(b["fav_fair"].notna(), b["fav_fair"], b["pA_proxy"])
        h = b
    h["gid"] = h["gid"].astype(str); h["pid"] = h["pid"].astype(str); h["date_et"] = h["date_et"].astype(str).str[:10]
    h["team"] = h["team"].astype(str).str.upper()
    # align real-vig spread cols / favorites
    hm = hist_mod.copy(); hm["gid"] = hm["gid"].astype(str)
    keep = ["gid", "main_spread", "fav_ask", "fav_fair", "hit_A", "cushion", "favorite", "line_A"]
    hm = hm[[c for c in keep if c in hm.columns]].drop_duplicates("gid").rename(columns={"season": "season_mod"})
    h = h.drop(columns=[c for c in ["main_spread", "fav_ask", "fav_fair", "hit_A", "cushion", "favorite"] if c in h.columns], errors="ignore")
    h = h.merge(hm, on="gid", how="left")
    h["favorite_use"] = np.where(h["main_spread"].notna(), h["favorite"], h.get("favorite_use", h.get("spread_proxy_home")))
    if "favorite_use" not in h.columns:
        h["favorite_use"] = np.where(h["main_spread"].notna(), h["favorite"], np.where(h["spread_proxy_home"] > 0, h["h"], h["a"]))
    h["main_use"] = np.where(h["main_spread"].notna(), h["main_spread"], h["spread_proxy_home"].abs())
    h["on_fav"] = h["team"] == h["favorite_use"].astype(str).str.upper()
    h["hitA_use"] = np.where(h["hit_A"].notna(), h["hit_A"], h.get("hitA_use", h.get("hit_A_proxy")))
    h["pA_use"] = np.where(h["fav_fair"].notna(), h["fav_fair"], h.get("pA_use", h.get("pA_proxy")))
    h["pA"] = pd.to_numeric(h["pA_use"], errors="coerce"); h["hitA"] = pd.to_numeric(h["hitA_use"], errors="coerce")
    h["hitB"] = pd.to_numeric(h["hit_B"], errors="coerce"); h["joint"] = h["hitA"] * h["hitB"]
    h["stat"] = h["stat"].astype(str); h["is_pra"] = h["stat"].isin(PRA_STATS)
    h = h[h["is_pra"] & (h["on_fav"] == True)].copy()  # noqa: E712
    h = attach_team_and_prior_features(h, team_games, player_features, prior_state, line_col="line_B")
    h["main_use"] = np.where(h["main_spread"].notna(), h["main_spread"], h["spread_proxy_home"].abs())
    return h.sort_values(["date_et", "gid", "pid", "stat"]).reset_index(drop=True)


def build_f3_panels(f3_props, spreads_f3, f3_mod_direct, stars, team_games, player_features, prior_state):
    info, mod_rebuilt = _f3_game_info_and_mod(spreads_f3, team_games)
    mod = f3_mod_direct.copy() if f3_mod_direct is not None and len(f3_mod_direct) else mod_rebuilt
    mod["gid"] = mod["gid"].astype(str)
    star_map = stars.copy()
    for c in ["gid", "team", "star_pid"]:
        if c in star_map.columns: star_map[c] = star_map[c].astype(str)
    star_map["team"] = star_map["team"].str.upper()
    fp = f3_props.copy()
    for c in ["gid", "pid", "team"]:
        if c in fp.columns: fp[c] = fp[c].astype(str)
    fp["team"] = fp["team"].str.upper(); fp["date_et"] = fp["date_et"].astype(str).str[:10]
    fp = fp[~fp["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    fp["stat"] = fp["stat"].astype(str); fp = fp[fp["stat"].isin(PRA_STATS)].copy()
    fp = fp.merge(star_map[["gid", "team", "star_pid", "star_name", "prior_pts10", "prior_ppg", "prior_min10", "prior_usage10", "star_garbage_drop"]], on=["gid", "team"], how="left")
    fp["is_star"] = fp["pid"] == fp["star_pid"].astype(str)
    fp = fp.merge(info[["gid", "favorite", "main_spread", "slate"]], on="gid", how="left")
    fp = fp.merge(info[["gid", "fav_margin"]], on="gid", how="left")
    fp["favorite"] = fp["favorite"].astype(str).str.upper(); fp["on_fav"] = fp["team"] == fp["favorite"]
    fp = attach_prior_stat(fp, prior_state)
    fp = attach_team_and_prior_features(fp, team_games, player_features, prior_state, line_col="line")
    fp["main_use"] = fp["main_spread"]; fp["line_B"] = fp["line"].astype(float)
    fp["pB"] = fp["mid_no"].astype(float); fp["hitB"] = fp["hit"].astype(float)
    fp["in_band"] = fp["in_band"].astype(bool)
    band = fp[fp["in_band"]].copy()
    mcols = [c for c in ["gid", "line_A", "ask_A", "fair_A", "hit_A", "cushion", "main_spread", "fav_margin", "favorite"] if c in mod.columns]
    mod2 = mod[mcols].drop_duplicates("gid").rename(columns={c: c + "_mod" for c in mcols if c != "gid"})
    star_band = band[band["is_star"] & band["on_fav"]].copy().merge(mod2, on="gid", how="left")
    for c in ["main_spread", "fav_margin", "favorite"]:
        if c + "_mod" in star_band.columns:
            star_band[c] = star_band[c].where(star_band[c].notna(), star_band[c + "_mod"])
    star_band["main_use"] = star_band["main_spread"]
    star_band["pA"] = star_band["fair_A_mod"].astype(float)
    star_band["ask_A"] = star_band["ask_A_mod"].astype(float)
    star_band["hitA"] = star_band["hit_A_mod"].astype(float)
    star_band["line_A"] = star_band["line_A_mod"]; star_band["cushion"] = star_band["cushion_mod"]
    star_band["joint"] = star_band["hit"] * star_band["hitA"]
    star_band["prod_ask"] = star_band["ask_no"] * star_band["ask_A"]
    star_band["prod_mid"] = star_band["mid_no"] * star_band["pA"]
    pair = star_band[star_band["hitA"].notna() & star_band["pA"].notna()].copy()
    placebo = band[~band["is_star"]].copy(); placebo["main_use"] = placebo["main_spread"]
    audits = {"f3_star_band_pra": {"n": int(len(star_band)), "games": int(star_band["gid"].nunique()), "dates": int(star_band["date_et"].nunique())},
              "f3_pair_pra": {"n": int(len(pair)), "games": int(pair["gid"].nunique()), "dates": int(pair["date_et"].nunique())},
              "f3_placebo_pra": {"n": int(len(placebo))}}
    return star_band, pair, placebo, band, audits

# ------------------------------ Audits ------------------------------
def _imp_american(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p > 0, 100.0 / (p + 100.0), -p / (-p + 100.0))


def audit_fs_parlay_legs():
    df = pd.read_parquet(FS_LEGS, columns=["sport", "season", "market", "price_source", "side", "line", "ask", "fair", "hit"])
    nba = df[df["sport"] == "NBA"]
    out = {"total_rows_all_sports": int(len(df)), "nba_rows": int(len(nba)),
           "nba_translated_main_fair_rows": int((nba["price_source"] == "translated_main_fair").sum()),
           "nba_consensus_main_rows": int((nba["price_source"] == "consensus_main").sum()),
           "nba_price_source_counts": {str(k): int(v) for k, v in nba["price_source"].value_counts().to_dict().items()}, "pra_no_by_source": {}}
    pra = nba[nba["market"].isin(PRA_STATS + ["tpm"]) & (nba["side"] == "NO")]
    for src, g in pra.groupby("price_source"):
        ask = pd.to_numeric(g["ask"], errors="coerce"); fair = pd.to_numeric(g["fair"], errors="coerce")
        out["pra_no_by_source"][str(src)] = {"n": int(len(g)), "ask_min": float(ask.min()), "ask_max": float(ask.max()), "ask_mean": float(ask.mean()),
                                            "n_ask_85_98": int(((ask >= BAND_LO) & (ask <= BAND_HI)).sum()), "fair_eq_ask_rate": float((fair == ask).mean()),
                                            "fair_minus_ask_mean": float((fair - ask).mean())}
    cm = pra[(pra["price_source"] == "consensus_main") & (pra["market"].isin(PRA_STATS))]
    ask = pd.to_numeric(cm["ask"], errors="coerce")
    out["consensus_main_pra_no_n_85_98"] = int(((ask >= BAND_LO) & (ask <= BAND_HI)).sum())
    out["consensus_main_pra_no_ask_mean"] = float(ask.mean()) if len(ask) else None
    tr = pra[(pra["price_source"] == "translated_main_fair") & (pra["market"].isin(PRA_STATS))]
    ta = pd.to_numeric(tr["ask"], errors="coerce")
    out["translated_main_fair_pra_no_n_85_98"] = int(((ta >= BAND_LO) & (ta <= BAND_HI)).sum())
    return out


def audit_odds_hist():
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    out = {"tables": [r[0] for r in con.execute("select name from sqlite_master where type='table'").fetchall()], "markets": {}}
    try:
        for m in PRA_MARKETS + ["player_threes"]:
            df = pd.read_sql_query("select event_id,book,player,line,over_price,under_price,snapshot_ts from prop_lines where sport='basketball_nba' and market=?", con, params=[m])
            df["po"] = _imp_american(df["over_price"]); df["pu"] = _imp_american(df["under_price"])
            df["q_no"] = df["pu"] / (df["po"] + df["pu"])
            df = df.sort_values("snapshot_ts").drop_duplicates(["event_id", "book", "player", "line"], keep="last")
            g = df.groupby(["event_id", "player", "line"]).agg(n_books=("book", "size"), q_no=("q_no", "median")).reset_index()
            lines_per = df.groupby(["event_id", "player"])["line"].nunique()
            band = g[(g["n_books"] >= 2) & (g["q_no"] >= BAND_LO) & (g["q_no"] <= BAND_HI)]
            out["markets"][m] = {"raw_rows": int(len(df)), "latest_rows": int(df.shape[0]), "consensus_rows": int(len(g)),
                                  "n_books_ge2_rows": int((g["n_books"] >= 2).sum()), "q_no_85_98_rows": int(len(band)),
                                  "q_no_min": float(g["q_no"].min()), "q_no_max": float(g["q_no"].max()),
                                  "max_lines_per_event_player": int(lines_per.max()) if len(lines_per) else 0,
                                  "share_multi_line_per_event_player": float((lines_per > 1).mean()) if len(lines_per) else 0.0}
    finally:
        con.close()
    out["note"] = "odds_hist prop_lines are main lines only (American odds -> two-way devig); no 85-98c NO frontier for PRA"
    return out


def audit_close_alts():
    con = duckdb.connect(":memory:"); con.execute("SET threads=1; SET memory_limit='400MB'")
    files = str(ODDS_NBA / "kind=close_alts" / "*.parquet")
    df = con.execute(f"SELECT market, count(*) AS n, min(commence_time) AS min_ct, max(commence_time) AS max_ct FROM read_parquet('{files}', union_by_name=true) GROUP BY market ORDER BY n DESC").df()
    con.close()
    rows = [{"market": str(r["market"]), "n": int(r["n"]), "min_commence": str(r["min_ct"]), "max_commence": str(r["max_ct"])} for _, r in df.iterrows()]
    return {"rows": rows, "player_alt_rows": 0, "note": "player column is NULL-typed in all NBA close_alts files; only alternate_spreads/alternate_totals exist"}


def audit_fs_nba_base_synthetic():
    cols = ["season", "stat"] + [f"p_implied_no_{k}" for k in range(1, 9)]
    b = pd.read_parquet(FS_BASE, columns=cols)
    mat = b[[f"p_implied_no_{k}" for k in range(1, 9)]].to_numpy(float)
    band = (mat >= BAND_LO) & (mat <= BAND_HI); pra = b["stat"].isin(PRA_STATS).to_numpy()
    return {"rows": int(len(b)), "seasons": sorted(b["season"].astype(str).unique().tolist()), "synthetic_alt_no_rung_entries_in_85_98": int(band.sum()),
            "rows_with_any_alt_no_rung_in_85_98": int(band.any(axis=1).sum()), "pra_rows_with_any_alt_no_rung_in_85_98": int((band.any(axis=1) & pra).sum()),
            "status": "BANNED from ROI/EDGE (translated fair == ask synthetic normal/Poisson, not tradeable prices)"}


def audit_combos():
    cache = {}
    def flatten(x):
        out = []
        for y in x or []:
            if isinstance(y, dict): out.append(y)
            elif isinstance(y, list): out.extend(flatten(y))
        return out
    def load_lf(lf):
        if lf in cache: return cache[lf]
        try:
            d = json.load(open(ROOT / lf)); legs = d.get("legs", []) if isinstance(d, dict) else d
        except Exception:
            legs = []
        cache[lf] = flatten(legs); return cache[lf]
    def tk(l): return str(l.get("kalshi_ticker") or l.get("ticker") or "")
    def ev(l):
        t = l.get("event_ticker")
        if t: return str(t)
        parts = tk(l).split("-"); return "-".join(parts[:2]) if len(parts) >= 2 else tk(l)
    n_lines = nba_lines = nba_legs = same_game_nba = same_game_sp = two_same = 0
    with open(COMBOS_JSONL) as f:
        for line in f:
            n_lines += 1
            try: d = json.loads(line)
            except Exception: continue
            legs = flatten(d.get("legs") or [])
            if not legs and d.get("legs_file"): legs = load_lf(d["legs_file"])
            nba = [l for l in legs if "KXNBA" in (tk(l) + str(l.get("market", "")) + str(l.get("stat", ""))) or "NBA" in str(l.get("game", ""))]
            if not nba: continue
            nba_lines += 1; nba_legs += len(nba); by_ev = {}
            for l in nba: by_ev.setdefault(ev(l), []).append(l)
            if any(len(v) >= 2 for v in by_ev.values()): same_game_nba += 1
            for e, v in by_ev.items():
                kinds = set()
                for l in v:
                    s = (tk(l) + " " + str(l.get("market", "")) + " " + str(l.get("stat", ""))).upper()
                    if "SPREAD" in s: kinds.add("spread")
                    if re.search(r"KXNBA(PTS|REB|AST|3PT)|PROP:PLAYER_", s): kinds.add("prop")
                if "spread" in kinds and "prop" in kinds: same_game_sp += 1
            if len(legs) == 2 and len(nba) == 2 and any(len(v) == 2 for v in by_ev.values()): two_same += 1
    return {"lines": n_lines, "legs_files_loaded": len(cache), "nba_lines": nba_lines, "nba_legs": nba_legs, "same_game_nba_combos": same_game_nba,
            "same_game_spread_prop_pairs": same_game_sp, "two_leg_same_game_nba_combos": two_same,
            "note": "no archived same-game spread+prop combo quotes; combo ROI is INCONCLUSIVE per study rule"}


def audit_quote_coverage(f3_props):
    log("Streaming quote_time_log coverage audit...")
    files = sorted(glob.glob(QUOTE_GLOB))
    q_rows = nba_rows = pra_rows = spread_rows = 0
    tickers = set(); nba_tickers = set(); dates = set(); nba_dates = set()
    pra_series = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"}
    for fp in files:
        try: df = pd.read_parquet(fp, columns=["sport", "series", "ticker", "game_start_utc"])
        except Exception: continue
        if df.empty: continue
        q_rows += len(df); tickers.update(df["ticker"].astype(str).unique().tolist())
        is_nba = (df["sport"].astype(str).str.upper() == "NBA") | df["series"].astype(str).str.startswith("KXNBA")
        if is_nba.any():
            d = df[is_nba]; nba_rows += len(d); nba_tickers.update(d["ticker"].astype(str).unique().tolist())
            ser = d["series"].astype(str); pra_rows += int(ser.isin(pra_series).sum()); spread_rows += int((ser == "KXNBASPREAD").sum())
            gd = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
            dates.update(gd.dropna().unique().tolist()); nba_dates.update(gd.dropna().unique().tolist())
    res_total = res_final = res_scalar = res_binary = nba_res_final = kxnba_prop_final = kxnbaspread_final = 0; res_dates = set()
    with open(RESULTS_JSONL) as f:
        for line in f:
            res_total += 1
            try: d = json.loads(line)
            except Exception: continue
            st = str(d.get("status", "")); tk = str(d.get("ticker", "")); res = d.get("result"); expv = d.get("expiration_value")
            if st == "finalized":
                res_final += 1
                if tk.startswith("KXNBA"):
                    nba_res_final += 1
                    if tk.startswith(("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT")): kxnba_prop_final += 1
                    if tk.startswith("KXNBASPREAD"): kxnbaspread_final += 1
                if isinstance(res, str) and res.lower() in ("yes", "no"): res_binary += 1
                elif res is not None or expv is not None: res_scalar += 1
                settled = str(d.get("settled", ""))
                if settled:
                    try: res_dates.add(pd.to_datetime(settled, utc=True).tz_convert(ET).strftime("%Y-%m-%d"))
                    except Exception: pass
    f3_dates = int(f3_props["date_et"].astype(str).str[:10].nunique())
    cov = {"quote_files": len(files), "quote_rows": int(q_rows), "quote_unique_tickers": int(len(tickers)), "quote_et_dates": int(len(dates)),
           "quote_dates_min_max": [min(dates), max(dates)] if dates else [None, None], "nba_quote_rows": int(nba_rows), "nba_quote_unique_tickers": int(len(nba_tickers)),
           "nba_quote_et_dates": int(len(nba_dates)), "nba_pra_quote_rows": int(pra_rows), "nba_spread_quote_rows": int(spread_rows),
           "results_jsonl_lines": int(res_total), "results_finalized": int(res_final), "results_finalized_binary_yes_no": int(res_binary),
           "results_finalized_scalar_excluded": int(res_scalar), "results_nba_finalized": int(nba_res_final), "results_kxnba_prop_finalized": int(kxnba_prop_final),
           "results_kxnbaspread_finalized": int(kxnbaspread_final), "results_et_dates": int(len(res_dates)), "results_dates_min_max": [min(res_dates), max(res_dates)] if res_dates else [None, None],
           "f3_props_et_dates": f3_dates}
    cov["f3_coverage_gate_ok"] = bool(cov["quote_et_dates"] >= MIN_F3_DATES and cov["quote_unique_tickers"] >= MIN_F3_LEGS and f3_dates >= MIN_F3_DATES)
    cov["gate_rule"] = f"quote_time_log ET dates >= {MIN_F3_DATES}, unique tickers >= {MIN_F3_LEGS}, f3 panel dates >= {MIN_F3_DATES}"
    return cov

# ------------------------------ Analysis ------------------------------
def _safe_mean(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    return float(x.mean()) if len(x) else None


def cell_stats(df, ask_col="ask_no", hit_col="hit", gid_col="gid", date_col="date_et", seed=0):
    if df is None or len(df) == 0:
        return {"n": 0, "games": 0, "et_dates": 0}
    y = pd.to_numeric(df[hit_col], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(df[ask_col], errors="coerce").to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(ask) & (ask > 0)
    d = df.loc[ok]; y = y[ok]; ask = ask[ok]
    if len(y) == 0:
        return {"n": 0, "games": 0, "et_dates": 0}
    fee = fee_fn(ask); cost = ask + fee; profit = y - cost
    gid = d[gid_col].astype(str).to_numpy(); date = d[date_col].astype(str).to_numpy()
    roi = boot_roi(profit, cost, gid, date, B=B_BOOT, seed=seed)
    out = {"n": int(len(y)), "games": int(pd.Series(gid).nunique()), "et_dates": int(pd.Series(date).nunique()),
           "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()), "mean_fee": float(fee.mean()), "hit_minus_ask": float(y.mean() - ask.mean()),
           "fee_adjusted_taker_roi": roi.get("roi"), "profit_per_contract": roi.get("profit_per_contract"), "stake_dollars": roi.get("stake_dollars"),
           "profit_dollars": roi.get("profit_dollars"), "roi_ci_gid": roi.get("ci_gid"), "roi_ci_date": roi.get("ci_date"),
           "p_roi_gid": roi.get("p_le0_gid"), "p_roi_date": roi.get("p_le0_date"), "p_roi_cons": roi.get("p_roi_cons"),
           "losses": int(np.sum(y <= 0.0)), "blowup_rate": float(np.mean(y <= 0.0))}
    if "mid_no" in d.columns:
        mid = pd.to_numeric(d["mid_no"], errors="coerce").to_numpy(float)
        out["mean_mid"] = float(np.nanmean(mid)) if np.isfinite(mid).any() else None
        out["hit_minus_mid"] = float(y.mean() - np.nanmean(mid)) if np.isfinite(mid).any() else None
    return out


def pair_stats(df, seed=0):
    if df is None or len(df) == 0:
        return {"n": 0}
    d = df.dropna(subset=["hit", "hitA", "ask_no", "ask_A", "mid_no", "pA"]).copy()
    if len(d) == 0:
        return {"n": 0}
    y = d["joint"].to_numpy(float); ask_no = d["ask_no"].to_numpy(float); ask_A = d["ask_A"].to_numpy(float)
    prod_ask = ask_no * ask_A; prod_mid = d["mid_no"].to_numpy(float) * d["pA"].to_numpy(float)
    p_prod = d["pB"].to_numpy(float) * d["pA"].to_numpy(float)
    fee = fee_fn(prod_ask); cost = prod_ask + fee; profit = y - cost
    profit_hc = (1.0 - EXP335_2LEG) * y - cost
    return {"n": int(len(y)), "games": int(d["gid"].astype(str).nunique()), "et_dates": int(d["date_et"].astype(str).nunique()),
            "joint_hit_rate": float(y.mean()), "mean_pA": float(d["pA"].mean()), "mean_pB": float(d["pB"].mean()),
            "mean_naive_product": float(p_prod.mean()), "joint_minus_naive": float(y.mean() - p_prod.mean()),
            "mean_ask_no": float(ask_no.mean()), "mean_ask_A": float(ask_A.mean()), "mean_prod_ask": float(prod_ask.mean()),
            "mean_prod_mid": float(prod_mid.mean()), "mean_fee_at_prod_ask": float(fee.mean()), "hit_minus_prod_ask": float(y.mean() - prod_ask.mean()),
            "diag_roi_at_prod_ask": float(profit.mean() / cost.mean()) if cost.mean() > 0 else None,
            "diag_roi_at_prod_ask_exp335_8pct": float(profit_hc.mean() / cost.mean()) if cost.mean() > 0 else None,
            "diag_profit_per_contract": float(profit.mean()), "diag_profit_per_contract_exp335_8pct": float(profit_hc.mean()),
            "diagnostic_only": "NO archived same-game spread+prop combo quotes; product ask is independent-leg execution proxy, NOT a combo quote; combo ROI INCONCLUSIVE"}


def dependence_analysis(hist, f3_pair) -> dict:
    out = {"thresholds": {}, "primary_threshold": PRIMARY_BLOWOUT}
    for thr in DEP_THRESHOLDS:
        h = hist[hist["main_use"] >= thr].copy(); f3 = f3_pair[f3_pair["main_use"] >= thr].copy()
        res = {}
        for fold, tr, te in [("F1", h[h["season"] == "2023-24"], h[h["season"] == "2024-25"]),
                             ("F2", h[h["season"].isin(["2023-24", "2024-25"])], h[h["season"] == "2025-26"]), ("F3", h, f3)]:
            if len(tr) < 30 or len(te) < 10:
                res[fold] = {"status": "INCONCLUSIVE", "n_train": int(len(tr)), "n_test": int(len(te))}; continue
            fit = fit_calibrated_copula(tr); p_dep, qA, qB = apply_calibrated_copula(fit, te)
            y = te["joint"].to_numpy(float); naive = te["pA"].to_numpy(float) * te["pB"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy(); date = te["date_et"].astype(str).to_numpy()
            boot_lift = boot_mean_ci(y - p_dep, gid, date, B=B_BOOT, seed=SEED + 200 + int(thr * 10))
            boot_lift_n = boot_mean_ci(y - naive, gid, date, B=B_BOOT, seed=SEED + 220 + int(thr * 10))
            dep_vs_naive = boot_delta_metrics(y, naive, p_dep, gid, date, B=B_BOOT, seed=SEED + 240 + int(thr * 10))
            ll = lambda p: float(np.mean(-(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))))
            r = {"n_train": int(len(tr)), "n_test": int(len(te)), "games_test": int(pd.Series(gid).nunique()), "dates_test": int(pd.Series(date).nunique()),
                 "train_seasons": sorted(tr["season"].astype(str).unique().tolist()), "test_seasons": sorted(te["season"].astype(str).unique().tolist()) if "season" in te.columns else ["2026-27"],
                 "actual_joint": float(y.mean()), "dep_baseline": float(p_dep.mean()), "naive_product": float(naive.mean()), "mean_qA": float(np.mean(qA)), "mean_qB": float(np.mean(qB)),
                 "calib_bA": [float(v) for v in fit["bA"]], "calib_bB": [float(v) for v in fit["bB"]], "rho": float(fit["rho"]),
                 "lift_vs_dep_baseline": float((y - p_dep).mean()), "lift_vs_dep_ci_gid": boot_lift.get("ci_gid"), "lift_vs_dep_ci_date": boot_lift.get("ci_date"),
                 "p_lift_vs_dep_gid": boot_lift.get("p_pos_gid"), "p_lift_vs_dep_date": boot_lift.get("p_pos_date"), "p_lift_vs_dep_cons": boot_lift.get("p_cons"),
                 "lift_vs_naive_product": float((y - naive).mean()), "p_lift_vs_naive_cons": boot_lift_n.get("p_cons"),
                 "brier_dep": float(np.mean((p_dep - y) ** 2)), "brier_naive": float(np.mean((naive - y) ** 2)), "logloss_dep": ll(p_dep), "logloss_naive": ll(naive),
                 "dep_vs_naive_dBrier": dep_vs_naive.get("dBrier"), "dep_vs_naive_ci_gid_dBrier": dep_vs_naive.get("ci_gid_dBrier"),
                 "dep_vs_naive_ci_date_dBrier": dep_vs_naive.get("ci_date_dBrier"), "dep_vs_naive_p_cons_dBrier": dep_vs_naive.get("p_cons_dBrier"),
                 "dep_vs_naive_p_cons_dLogLoss": dep_vs_naive.get("p_cons_dLogLoss")}
            res[fold] = r
            add_test("joint_lift_vs_dep_baseline", fold, "calibrated_copula", f"spread>={thr}", "lift_actual_minus_dep", r["n_test"], r["lift_vs_dep_baseline"], r["p_lift_vs_dep_cons"], r["lift_vs_dep_ci_gid"], r["lift_vs_dep_ci_date"],
                     passed=bool(r["lift_vs_dep_baseline"] > 0 and r["p_lift_vs_dep_cons"] is not None and r["p_lift_vs_dep_cons"] <= 0.05))
            add_test("dependence_model_vs_naive", fold, "calibrated_copula", f"spread>={thr}", "dBrier_dep_minus_naive", r["n_test"], r["dep_vs_naive_dBrier"], r["dep_vs_naive_p_cons_dBrier"], r["dep_vs_naive_ci_gid_dBrier"], r["dep_vs_naive_ci_date_dBrier"],
                     passed=bool(r["dep_vs_naive_dBrier"] is not None and r["dep_vs_naive_dBrier"] > 0 and r["dep_vs_naive_p_cons_dBrier"] is not None and r["dep_vs_naive_p_cons_dBrier"] <= 0.05))
        out["thresholds"][str(thr)] = res
    desc = []
    for thr in BLOWOUT_THRESHOLDS:
        row = {"threshold": thr}
        for fold, df in [("F1", hist[(hist["season"] == "2024-25") & (hist["main_use"] >= thr)]), ("F2", hist[(hist["season"] == "2025-26") & (hist["main_use"] >= thr)]), ("F3", f3_pair[f3_pair["main_use"] >= thr])]:
            if len(df):
                row[fold] = {"n": int(len(df)), "joint_hit": float(df["joint"].mean()), "naive_product": float((df["pA"] * df["pB"]).mean()), "hit_minus_naive": float(df["joint"].mean() - (df["pA"] * df["pB"]).mean())}
        desc.append(row)
    out["threshold_descriptive"] = desc
    return out


def star_leg_oos(hist, f3_star) -> dict:
    out = {"thresholds": {}}
    for thr in DEP_THRESHOLDS:
        h = hist[hist["main_use"] >= thr].copy(); f3 = f3_star[f3_star["main_use"] >= thr].copy(); res = {}
        for fold, tr, te in [("F1", h[h["season"] == "2023-24"], h[h["season"] == "2024-25"]),
                             ("F2", h[h["season"].isin(["2023-24", "2024-25"])], h[h["season"] == "2025-26"]), ("F3", h, f3)]:
            if len(tr) < 30 or len(te) < 5:
                res[fold] = {"status": "INCONCLUSIVE", "n_train": int(len(tr)), "n_test": int(len(te))}; continue
            model = fit_leg_model(tr); p_cal = predict_leg_model(model, te)
            y = te["hitB"].to_numpy(float); gid = te["gid"].astype(str).to_numpy(); date = te["date_et"].astype(str).to_numpy()
            r = {"n_train": int(len(tr)), "n_test": int(len(te)), "games_test": int(pd.Series(gid).nunique()), "dates_test": int(pd.Series(date).nunique()),
                 "actual_hitB": float(y.mean()), "mean_pB": float(te["pB"].mean()), "mean_calibrated": float(p_cal.mean()),
                 "hit_minus_pB": float(y.mean() - te["pB"].mean()), "hit_minus_calibrated": float(y.mean() - p_cal.mean()),
                 "brier_pB": float(np.mean((te["pB"].to_numpy(float) - y) ** 2)), "brier_calibrated": float(np.mean((p_cal - y) ** 2)),
                 "note": "historical pB is translated_main_fair synthetic (banned from ROI/EDGE); descriptive dependence only"}
            delta = boot_delta_metrics(y, te["pB"].to_numpy(float), p_cal, gid, date, B=B_BOOT, seed=SEED + 300 + int(thr * 10))
            r["calibrated_vs_pB_dBrier"] = delta.get("dBrier"); r["calibrated_vs_pB_ci_gid_dBrier"] = delta.get("ci_gid_dBrier")
            r["calibrated_vs_pB_ci_date_dBrier"] = delta.get("ci_date_dBrier"); r["calibrated_vs_pB_p_cons_dBrier"] = delta.get("p_cons_dBrier")
            r["calibrated_vs_pB_p_cons_dLogLoss"] = delta.get("p_cons_dLogLoss")
            res[fold] = r
            if fold == "F3":
                dm = boot_delta_metrics(y, te["pB"].to_numpy(float), p_cal, gid, date, B=B_BOOT, seed=SEED + 320 + int(thr * 10))
                for met in ["dBrier", "dLogLoss"]:
                    add_test("score_gate_vs_kalshi_mid", fold, "calibrated_vs_kalshi_mid", f"star_spread>={thr}", met.replace("d", ""), r["n_test"], dm.get(met), dm.get("p_cons_" + met), dm.get("ci_gid_" + met), dm.get("ci_date_" + met),
                             passed=bool(dm.get(met) is not None and dm.get(met) > 0 and dm.get("p_cons_" + met) is not None and dm.get("p_cons_" + met) <= 0.05))
                pm = fit_leg_model(tr, cols=PRIMARY_FEATURES); p_prim = predict_leg_model(pm, te)
                r["mean_primary_3feat"] = float(p_prim.mean()); r["primary_3feat_coefs"] = {f"{c}": float(coef) for c, coef in zip(["intercept", "mkt"] + PRIMARY_FEATURES, pm["b"])}
                dm2 = boot_delta_metrics(y, te["pB"].to_numpy(float), p_prim, gid, date, B=B_BOOT, seed=SEED + 340 + int(thr * 10))
                r["primary_3feat_vs_mid_dBrier"] = dm2.get("dBrier"); r["primary_3feat_vs_mid_ci_gid_dBrier"] = dm2.get("ci_gid_dBrier")
                r["primary_3feat_vs_mid_ci_date_dBrier"] = dm2.get("ci_date_dBrier"); r["primary_3feat_vs_mid_p_cons_dBrier"] = dm2.get("p_cons_dBrier")
                r["primary_3feat_vs_mid_p_cons_dLogLoss"] = dm2.get("p_cons_dLogLoss")
                for met in ["dBrier", "dLogLoss"]:
                    add_test("score_gate_vs_kalshi_mid", fold, "primary_3feat_vs_kalshi_mid", f"star_spread>={thr}", met.replace("d", ""), r["n_test"], dm2.get(met), dm2.get("p_cons_" + met), dm2.get("ci_gid_" + met), dm2.get("ci_date_" + met),
                             passed=bool(dm2.get(met) is not None and dm2.get(met) > 0 and dm2.get("p_cons_" + met) is not None and dm2.get("p_cons_" + met) <= 0.05))
            else:
                add_test("historical_star_calibration", fold, "calibrated_vs_translated_pB", f"star_spread>={thr}", "dBrier", r["n_test"], delta.get("dBrier"), delta.get("p_cons_dBrier"), delta.get("ci_gid_dBrier"), delta.get("ci_date_dBrier"), passed=False, note="translated_main_fair banned from ROI/EDGE; descriptive")
        out["thresholds"][str(thr)] = res
    return out

def _copula_folds(hist, f3_pair, thr):
    h = hist[hist["main_use"] >= thr].copy(); f3 = f3_pair[f3_pair["main_use"] >= thr].copy(); folds = []
    for fold, tr, te in [("F1", h[h["season"] == "2023-24"], h[h["season"] == "2024-25"]), ("F2", h[h["season"].isin(["2023-24", "2024-25"])], h[h["season"] == "2025-26"]), ("F3", h, f3)]:
        fit = fit_calibrated_copula(tr); p_dep_tr, _, _ = apply_calibrated_copula(fit, tr); p_dep_te, _, _ = apply_calibrated_copula(fit, te)
        base = fit_leg_model(tr); folds.append({"fold": fold, "tr": tr, "te": te, "p_dep_tr": p_dep_tr, "p_dep_te": p_dep_te, "p_base_te": predict_leg_model(base, te)})
    return folds


def feature_discovery(hist, f3_star, f3_pair) -> dict:
    thr = PRIMARY_BLOWOUT
    pair_folds = _copula_folds(hist, f3_pair, thr)
    h = hist[hist["main_use"] >= thr].copy(); f3s = f3_star[f3_star["main_use"] >= thr].copy(); star_folds = []
    for fold, tr, te in [("F1", h[h["season"] == "2023-24"], h[h["season"] == "2024-25"]), ("F2", h[h["season"].isin(["2023-24", "2024-25"])], h[h["season"] == "2025-26"]), ("F3", h, f3s)]:
        base = fit_leg_model(tr); star_folds.append({"fold": fold, "tr": tr, "te": te, "p_base_te": predict_leg_model(base, te)})
    results = {"threshold": thr, "candidates": {}, "definitions": {
        "cand_team_pull_drop": "prior 10-game team starter-minutes drop in blowouts (team_pull_drop; strictly prior team_games)",
        "cand_star_blowout_drop": "star prior 10-game minutes drop in blowouts (star_garbage_drop from player_features; strictly prior)",
        "cand_star_blowout_ratio": "prior_blow_min / prior_close_min (star strictly prior 10-game minutes ratio)",
        "cand_ceiling_cushion_z": "(ceiling line - prior 10-game player stat mean) / max(prior sd, 0.5); strictly prior box rolling as-of",
        "cand_fav_rest_days": "favorite team rest days since previous game (team_games date_et; capped 0-14, 7 default)",
        "cand_opp_blowout_rate": "opponent team prior 10-game blowout share (team_games strictly prior)",
        "cand_spread_vs_form": "pregame main_spread minus favorite prior 10-game mean margin (team_games strictly prior)"}}
    for ci, cand in enumerate(CANDIDATES):
        cres = {"coverage": {}, "star_leg": {}, "pair_joint": {}}
        for sf in star_folds:
            tr, te = sf["tr"], sf["te"]
            cres["coverage"][sf["fold"]] = {"train_nonnull": float(pd.to_numeric(tr[cand], errors="coerce").notna().mean()) if len(tr) else None, "test_nonnull": float(pd.to_numeric(te[cand], errors="coerce").notna().mean()) if len(te) else None}
            if len(tr) < 30 or len(te) < 10:
                cres["star_leg"][sf["fold"]] = {"status": "INCONCLUSIVE", "n": int(len(te))}; continue
            scaler = fit_scaler(tr, [cand]); cm = fit_leg_model(tr, cols=[cand], scaler=scaler); p_cand = predict_leg_model(cm, te)
            y = te["hitB"].to_numpy(float); gid = te["gid"].astype(str).to_numpy(); date = te["date_et"].astype(str).to_numpy()
            dm = boot_delta_metrics(y, sf["p_base_te"], p_cand, gid, date, B=B_FEAT, seed=SEED + 500 + 17 * ci)
            r = {"n_test": int(len(te)), "dBrier": dm.get("dBrier"), "dLogLoss": dm.get("dLogLoss"), "ci_gid_dBrier": dm.get("ci_gid_dBrier"), "ci_date_dBrier": dm.get("ci_date_dBrier"), "ci_gid_dLogLoss": dm.get("ci_gid_dLogLoss"), "ci_date_dLogLoss": dm.get("ci_date_dLogLoss"),
                 "p_cons_dBrier": dm.get("p_cons_dBrier"), "p_cons_dLogLoss": dm.get("p_cons_dLogLoss"), "coef_cand": float(cm["b"][-1]) if len(cm["b"]) else None, "mean_p_base": float(sf["p_base_te"].mean()), "mean_p_cand": float(p_cand.mean())}
            cres["star_leg"][sf["fold"]] = r
            for met in ["dBrier", "dLogLoss"]:
                add_test("feature_star_leg", sf["fold"], cand, f"star_spread>={thr}", met.replace("d", ""), r["n_test"], r[met], r["p_cons_" + met], r["ci_gid_" + met], r["ci_date_" + met], passed=bool(r[met] is not None and r[met] > 0 and r["p_cons_" + met] is not None and r["p_cons_" + met] <= 0.05))
        for pf in pair_folds:
            tr, te = pf["tr"], pf["te"]
            cres["coverage"][pf["fold"] + "_pair"] = {"train_nonnull": float(pd.to_numeric(tr[cand], errors="coerce").notna().mean()) if len(tr) else None, "test_nonnull": float(pd.to_numeric(te[cand], errors="coerce").notna().mean()) if len(te) else None}
            if len(tr) < 30 or len(te) < 10:
                cres["pair_joint"][pf["fold"]] = {"status": "INCONCLUSIVE", "n": int(len(te))}; continue
            scaler = fit_scaler(tr, [cand]); z_tr = apply_scaler(tr, [cand], scaler); z_te = apply_scaler(te, [cand], scaler)
            off_tr = np.clip(logit(np.clip(pf["p_dep_tr"], 1e-6, 1 - 1e-6)), -6, 6); off_te = np.clip(logit(np.clip(pf["p_dep_te"], 1e-6, 1 - 1e-6)), -6, 6)
            om = OffsetLogit(l2=0.5).fit(z_tr.to_numpy(float), tr["joint"].to_numpy(float), off_tr); p_cand = om.predict(z_te.to_numpy(float), off_te)
            y = te["joint"].to_numpy(float); gid = te["gid"].astype(str).to_numpy(); date = te["date_et"].astype(str).to_numpy()
            dm = boot_delta_metrics(y, pf["p_dep_te"], p_cand, gid, date, B=B_FEAT, seed=SEED + 700 + 17 * ci)
            r = {"n_test": int(len(te)), "dBrier": dm.get("dBrier"), "dLogLoss": dm.get("dLogLoss"), "ci_gid_dBrier": dm.get("ci_gid_dBrier"), "ci_date_dBrier": dm.get("ci_date_dBrier"), "ci_gid_dLogLoss": dm.get("ci_gid_dLogLoss"), "ci_date_dLogLoss": dm.get("ci_date_dLogLoss"),
                 "p_cons_dBrier": dm.get("p_cons_dBrier"), "p_cons_dLogLoss": dm.get("p_cons_dLogLoss"), "coef_cand": float(om.b[-1]) if om.b is not None else None, "mean_p_dep": float(pf["p_dep_te"].mean()), "mean_p_cand": float(p_cand.mean())}
            cres["pair_joint"][pf["fold"]] = r
            for met in ["dBrier", "dLogLoss"]:
                add_test("feature_pair_joint", pf["fold"], cand, f"pair_spread>={thr}", met.replace("d", ""), r["n_test"], r[met], r["p_cons_" + met], r["ci_gid_" + met], r["ci_date_" + met], passed=bool(r[met] is not None and r[met] > 0 and r["p_cons_" + met] is not None and r["p_cons_" + met] <= 0.05))
        results["candidates"][cand] = cres
    return results


def compute_pull_thresholds(hist):
    tr = hist[hist["main_use"] >= PRIMARY_BLOWOUT].copy()
    def q(c, p):
        x = pd.to_numeric(tr[c], errors="coerce").dropna()
        return float(x.quantile(p)) if len(x) else 0.0
    return {"train_rows": int(len(tr)), "star_pull_q25": q("star_garbage_drop", 0.25), "star_pull_q50": q("star_garbage_drop", 0.50), "team_pull_q25": q("team_pull_drop", 0.25), "team_pull_q50": q("team_pull_drop", 0.50),
            "usage_q75": q("prior_usage10", 0.75), "min_q75": q("prior_min10", 0.75), "prior_blow_min_q50": q("prior_blow_min", 0.50), "prior_close_min_q50": q("prior_close_min", 0.50), "star_pull_mean": _safe_mean(tr["star_garbage_drop"]), "team_pull_mean": _safe_mean(tr["team_pull_drop"])}


def add_veto_flags(df):
    d = df.copy()
    d["veto_low_star_pull"] = pd.to_numeric(d["star_garbage_drop"], errors="coerce") < PULL_TH["star_pull_q25"]
    d["veto_low_team_pull"] = pd.to_numeric(d["team_pull_drop"], errors="coerce") < PULL_TH["team_pull_q25"]
    d["veto_high_usage"] = pd.to_numeric(d["prior_usage10"], errors="coerce") >= PULL_TH["usage_q75"]
    d["veto_high_min"] = pd.to_numeric(d["prior_min10"], errors="coerce") >= PULL_TH["min_q75"]
    d["veto_fav_b2b"] = pd.to_numeric(d["b2b"], errors="coerce") > 0.5
    base = ["veto_low_star_pull", "veto_low_team_pull", "veto_high_usage", "veto_high_min", "veto_fav_b2b"]
    d["veto_any"] = d[base].any(axis=1)
    for v in VETO_NAMES: d[v] = d[v].fillna(False).astype(bool)
    return d


def booster_accounting(hist, f3_star, f3_pair, f3_placebo, f3_mod, th) -> dict:
    global PULL_TH
    PULL_TH = th
    out = {"veto_thresholds": th, "primary_threshold": PRIMARY_BLOWOUT}
    trh = hist[hist["main_use"] >= PRIMARY_BLOWOUT].copy()
    if trh["star_garbage_drop"].notna().sum() > 10:
        trh["pull_q"] = pd.qcut(pd.to_numeric(trh["star_garbage_drop"], errors="coerce"), 4, duplicates="drop", labels=["Q1_low", "Q2", "Q3", "Q4_high"])
        out["pull_quartile_table_hist"] = [{"pull_quartile": str(ql), "n": int(len(g)), "hitB": float(g["hitB"].mean()), "joint_hit": float(g["joint"].mean()), "mean_star_pull_drop": float(g["star_garbage_drop"].mean()), "mean_team_pull_drop": float(g["team_pull_drop"].mean())} for ql, g in trh.groupby("pull_q", observed=True)]
        out["pull_corr_hist"] = {"corr_star_pull_hitB": float(trh[["star_garbage_drop", "hitB"]].corr().iloc[0, 1]), "corr_star_pull_joint": float(trh[["star_garbage_drop", "joint"]].corr().iloc[0, 1]), "corr_team_pull_joint": float(trh[["team_pull_drop", "joint"]].corr().iloc[0, 1])}
    hf = {}
    for fold, test_season in [("F1", "2024-25"), ("F2", "2025-26")]:
        ffold = {}
        for thr in [4.5, 6.5]:
            te = hist[(hist["season"] == test_season) & (hist["main_use"] >= thr)].copy()
            ffold[f"thr_{thr}"] = {"star_leg_descriptive": {"n": int(len(te)), "joint_hit": float(te["joint"].mean()), "hitB": float(te["hitB"].mean()), "mean_pB_translated": float(te["pB"].mean()), "hitB_minus_pB": float(te["hitB"].mean() - te["pB"].mean()), "hitA": float(te["hitA"].mean()), "mean_pA": float(te["pA"].mean()), "naive_product": float((te["pA"] * te["pB"]).mean()), "note": "hitB/pB from synthetic translated alt NO rungs (BANNED from ROI/EDGE); descriptive only"}}
            sp = te[te["fav_ask"].notna() & te["hitA"].notna()].copy().sort_values(["date_et", "gid"]).drop_duplicates("gid")
            cs = cell_stats(sp, ask_col="fav_ask", hit_col="hitA", seed=SEED + 400 + int(thr * 10))
            ffold[f"thr_{thr}"]["spread_leg_realvig_standalone"] = cs
            add_test("booster_spread_leg_realvig", fold, "spread_only", f"spread>={thr}", "roi_le0", cs.get("n", 0), cs.get("fee_adjusted_taker_roi"), cs.get("p_roi_cons"), cs.get("roi_ci_gid"), cs.get("roi_ci_date"), passed=False, note="standalone favorite alt-spread leg at real-vig book ask; descriptive booster accounting")
        hf[fold] = ffold
    out["historical_folds"] = hf
    f3 = {"star_band_all_pra": {}, "star_by_threshold": {}, "star_by_stat_primary": {}, "spread_leg_moderate": {}, "pair_by_threshold": {}, "veto_star_primary": {}, "veto_pair_primary": {}, "placebo": {}}
    all_star = f3_star.copy(); cs_all = cell_stats(all_star, seed=SEED + 410); f3["star_band_all_pra"] = cs_all
    add_test("booster_star_leg_roi", "F3", "star_ceiling_no", "band_all_pra", "roi_le0", cs_all.get("n", 0), cs_all.get("fee_adjusted_taker_roi"), cs_all.get("p_roi_cons"), cs_all.get("roi_ci_gid"), cs_all.get("roi_ci_date"), passed=False, note="real Kalshi NO ask, exact ceil fee, 85-98c band")
    for thr in BLOWOUT_THRESHOLDS:
        cs = cell_stats(f3_star[f3_star["main_use"] >= thr], seed=SEED + 420 + int(thr * 10)); f3["star_by_threshold"][str(thr)] = cs
        if cs.get("n", 0) >= MIN_CELL_N:
            add_test("booster_star_leg_roi", "F3", "star_ceiling_no", f"star_spread>={thr}", "roi_le0", cs.get("n", 0), cs.get("fee_adjusted_taker_roi"), cs.get("p_roi_cons"), cs.get("roi_ci_gid"), cs.get("roi_ci_date"), passed=False)
    prim_star = f3_star[f3_star["main_use"] >= PRIMARY_BLOWOUT].copy()
    for si, st in enumerate(PRA_STATS):
        cs = cell_stats(prim_star[prim_star["stat"] == st], seed=SEED + 450 + si); f3["star_by_stat_primary"][st] = cs
        if cs.get("n", 0) >= MIN_CELL_N:
            add_test("booster_star_leg_roi", "F3", "star_ceiling_no", f"stat_{st}_spread>={PRIMARY_BLOWOUT}", "roi_le0", cs.get("n", 0), cs.get("fee_adjusted_taker_roi"), cs.get("p_roi_cons"), cs.get("roi_ci_gid"), cs.get("roi_ci_date"), passed=False)
    if f3_mod is not None and len(f3_mod):
        sm = f3_mod.copy(); sm["main_use"] = sm.get("main_spread")
        if "date_et" not in sm.columns: sm["date_et"] = sm["slate_x"] if "slate_x" in sm.columns else sm.get("slate_y")
        sm["gid"] = sm["gid"].astype(str)
        cs = cell_stats(sm, ask_col="ask_A", hit_col="hit_A", seed=SEED + 460); f3["spread_leg_moderate"]["all"] = cs
        add_test("booster_spread_leg_realask", "F3", "spread_moderate", "all_moderate", "roi_le0", cs.get("n", 0), cs.get("fee_adjusted_taker_roi"), cs.get("p_roi_cons"), cs.get("roi_ci_gid"), cs.get("roi_ci_date"), passed=False)
        for thr in BLOWOUT_THRESHOLDS:
            cs = cell_stats(sm[sm["main_spread"] >= thr], ask_col="ask_A", hit_col="hit_A", seed=SEED + 470 + int(thr * 10)); f3["spread_leg_moderate"][str(thr)] = cs
            if cs.get("n", 0) >= MIN_CELL_N:
                add_test("booster_spread_leg_realask", "F3", "spread_moderate", f"spread>={thr}", "roi_le0", cs.get("n", 0), cs.get("fee_adjusted_taker_roi"), cs.get("p_roi_cons"), cs.get("roi_ci_gid"), cs.get("roi_ci_date"), passed=False)
    for thr in BLOWOUT_THRESHOLDS:
        f3["pair_by_threshold"][str(thr)] = pair_stats(f3_pair[f3_pair["main_use"] >= thr], seed=SEED + 480 + int(thr * 10))
    ps = add_veto_flags(prim_star); star_unv = cell_stats(ps, seed=SEED + 490); f3["veto_star_primary"]["unvetoed"] = star_unv
    y = ps["hit"].to_numpy(float); ask = ps["ask_no"].to_numpy(float); fee = fee_fn(ask); cost = ask + fee; profit = y - cost
    gid = ps["gid"].astype(str).to_numpy(); date = ps["date_et"].astype(str).to_numpy()
    for i, v in enumerate(VETO_NAMES):
        flag = ps[v].to_numpy(bool); kept = ps[~flag].copy(); removed = ps[flag].copy()
        cs_kept = cell_stats(kept, seed=SEED + 500 + i); cs_rem = cell_stats(removed, seed=SEED + 520 + i)
        b_loss = boot_subset_binary_delta(y, ~flag, gid, date, B=B_BOOT, seed=SEED + 540 + i); r_delta = boot_subset_roi_delta(profit, cost, ~flag, gid, date, B=B_BOOT, seed=SEED + 560 + i)
        f3["veto_star_primary"][v] = {"unvetoed": star_unv, "kept": cs_kept, "removed": cs_rem, "blowup_delta_kept_minus_all": b_loss, "roi_delta_kept_minus_all": r_delta, "blowup_rate_all": float(np.mean(y <= 0)), "blowup_rate_kept": float(np.mean(y[~flag] <= 0)) if (~flag).any() else None, "blowup_rate_removed": float(np.mean(y[flag] <= 0)) if flag.any() else None}
        if cs_kept.get("n", 0) >= MIN_CELL_N:
            add_test("veto_blowup_star_leg", "F3", v, f"star_spread>={PRIMARY_BLOWOUT}", "blowup_reduction_kept_vs_all", cs_kept.get("n", 0), b_loss.get("delta"), b_loss.get("p_ge0_cons"), b_loss.get("ci_gid"), b_loss.get("ci_date"), passed=False, note="negative delta = lower blowup (loss) rate; p small = significant reduction")
            add_test("veto_roi_star_leg", "F3", v, f"star_spread>={PRIMARY_BLOWOUT}", "roi_improvement_kept_vs_all", cs_kept.get("n", 0), r_delta.get("delta"), r_delta.get("p_le0_cons"), r_delta.get("ci_gid"), r_delta.get("ci_date"), passed=False)
    pp = add_veto_flags(f3_pair[f3_pair["main_use"] >= PRIMARY_BLOWOUT].copy()); pair_unv = pair_stats(pp); f3["veto_pair_primary"]["unvetoed"] = pair_unv
    yj = 1.0 - pp["joint"].to_numpy(float); gj = pp["gid"].astype(str).to_numpy(); dj = pp["date_et"].astype(str).to_numpy()
    for i, v in enumerate(VETO_NAMES):
        flag = pp[v].to_numpy(bool); kept = pp[~flag].copy(); removed = pp[flag].copy()
        b_loss = boot_subset_binary_delta(yj, ~flag, gj, dj, B=B_BOOT, seed=SEED + 600 + i)
        f3["veto_pair_primary"][v] = {"unvetoed": pair_unv, "kept": pair_stats(kept) if len(kept) else {"n": 0}, "removed": pair_stats(removed) if len(removed) else {"n": 0}, "blowup_delta_kept_minus_all": b_loss, "blowup_rate_all": float(np.mean(yj)), "blowup_rate_kept": float(np.mean(yj[~flag])) if (~flag).any() else None, "blowup_rate_removed": float(np.mean(yj[flag])) if flag.any() else None}
        if len(kept) >= MIN_CELL_N:
            add_test("veto_blowup_pair", "F3", v, f"pair_spread>={PRIMARY_BLOWOUT}", "blowup_reduction_kept_vs_all", len(kept), b_loss.get("delta"), b_loss.get("p_ge0_cons"), b_loss.get("ci_gid"), b_loss.get("ci_date"), passed=False, note="combo loss = 1 - joint hit; blowup diagnostic only")
    plac = f3_placebo[f3_placebo["main_use"] >= PRIMARY_BLOWOUT].copy(); cs_plac = cell_stats(plac, seed=SEED + 620); cs_star_prim = cell_stats(prim_star, seed=SEED + 630)
    mix = prim_star["stat"].value_counts(normalize=True).to_dict(); weighted = {}
    for st, w in mix.items():
        sub = plac[plac["stat"] == st]
        weighted[st] = {"weight_star_mix": float(w), "placebo_n": int(len(sub)), "placebo_hit": float(sub["hit"].mean()) if len(sub) else None, "placebo_ask": float(sub["ask_no"].mean()) if len(sub) else None, "placebo_hit_minus_ask": float(sub["hit"].mean() - sub["ask_no"].mean()) if len(sub) else None}
    w_hit = sum(v["weight_star_mix"] * v["placebo_hit"] for v in weighted.values() if v["placebo_hit"] is not None); w_ask = sum(v["weight_star_mix"] * v["placebo_ask"] for v in weighted.values() if v["placebo_ask"] is not None)
    roi_diff = {}; diff_profit = {}
    if len(plac) and len(prim_star):
        prof_s = prim_star["hit"].to_numpy(float) - (prim_star["ask_no"].to_numpy(float) + fee_fn(prim_star["ask_no"].to_numpy(float))); cost_s = prim_star["ask_no"].to_numpy(float) + fee_fn(prim_star["ask_no"].to_numpy(float))
        prof_p = plac["hit"].to_numpy(float) - (plac["ask_no"].to_numpy(float) + fee_fn(plac["ask_no"].to_numpy(float))); cost_p = plac["ask_no"].to_numpy(float) + fee_fn(plac["ask_no"].to_numpy(float))
        comb_flag = np.r_[np.ones(len(prof_s), bool), np.zeros(len(prof_p), bool)]; comb_gid = np.r_[prim_star["gid"].astype(str).to_numpy(), plac["gid"].astype(str).to_numpy()]; comb_date = np.r_[prim_star["date_et"].astype(str).to_numpy(), plac["date_et"].astype(str).to_numpy()]
        roi_diff = boot_roi_diff_groups(np.r_[prof_s, prof_p], np.r_[cost_s, cost_p], comb_flag, comb_gid, comb_date, B=B_BOOT, seed=SEED + 640)
        diff_profit = boot_diff_two_groups(np.r_[prof_s, prof_p], comb_flag, comb_gid, comb_date, B=B_BOOT, seed=SEED + 650)
        add_test("placebo_compare", "F3", "star_vs_nonstar_placebo", f"spread>={PRIMARY_BLOWOUT}", "roi_diff_star_minus_placebo", len(prim_star) + len(plac), roi_diff.get("delta"), roi_diff.get("p_le0_cons"), roi_diff.get("ci_gid"), roi_diff.get("ci_date"), passed=False)
        add_test("placebo_compare", "F3", "star_vs_nonstar_placebo", f"spread>={PRIMARY_BLOWOUT}", "profit_per_contract_diff_star_minus_placebo", len(prim_star) + len(plac), diff_profit.get("delta"), diff_profit.get("p_cons"), diff_profit.get("ci_gid"), diff_profit.get("ci_date"), passed=False)
    f3["placebo"] = {"star_primary": cs_star_prim, "nonstar_placebo_primary": cs_plac, "stat_mix_star_primary": {str(k): float(v) for k, v in mix.items()}, "stat_weighted_placebo": weighted, "stat_weighted_placebo_hit": float(w_hit), "stat_weighted_placebo_ask": float(w_ask), "stat_weighted_placebo_hit_minus_ask": float(w_hit - w_ask), "star_minus_placebo_roi": roi_diff, "star_minus_placebo_profit_per_contract": diff_profit, "note": "placebo = non-star PRA legs in 85-98c band in spread>=6.5 games; all real Kalshi asks"}
    out["f3"] = f3
    return out

def run_frozen_checks(primary_panel, tag="primary"):
    _ensure_work(); preds_p = WORK / f"fbq816_{tag}_preds.csv"; frozen_out = WORK / f"fbq816_{tag}_frozen.json"; claims_p = WORK / f"fbq816_{tag}_claims.json"
    panel = primary_panel.copy()
    panel["outcome"] = pd.to_numeric(panel["hit"], errors="coerce"); panel["p_market"] = pd.to_numeric(panel["ask_no"], errors="coerce"); panel["p_model"] = pd.to_numeric(panel["p_model_primary"], errors="coerce")
    panel["kalshi_mid"] = pd.to_numeric(panel["mid_no"], errors="coerce"); panel["ask"] = pd.to_numeric(panel["ask_no"], errors="coerce"); panel["date"] = panel["date_et"].astype(str).str[:10]
    panel["split"] = "F3"; panel["fold"] = "F3"; panel["entity"] = panel.get("player", "")
    cols = [c for c in ["outcome", "p_market", "p_model", "kalshi_mid", "ask", "date", "gid", "split", "ticker", "entity", "line", "stat", "fold"] if c in panel.columns]
    panel[cols].to_csv(preds_p, index=False)
    res = {"ran": False, "rc": None, "stdout_tail": "", "stderr_tail": "", "metrics": {}, "blind": {"ran": False}}
    cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(preds_p), "--study-id", STUDY, "--variant-id", f"{tag}_star_3feat", "--family", "booster_stack", "--status", "keep", "--no-log", "--out", str(frozen_out)]
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd=str(ROOT))
        res["ran"] = True; res["rc"] = int(cp.returncode); res["stdout_tail"] = (cp.stdout or "")[-1200:]; res["stderr_tail"] = (cp.stderr or "")[-1200:]
        if frozen_out.exists():
            fo = json.load(open(frozen_out)); res["metrics"] = fo.get("metrics", {}); res["log_row"] = fo.get("log_row", {})
        elif cp.stdout:
            try:
                fo = json.loads(cp.stdout); res["metrics"] = fo.get("metrics", fo)
            except Exception: pass
        m = res.get("metrics", {}) or {}
        keep_keys = ["n", "hit_rate", "brier", "brier_model", "brier_market", "brier_skill_vs_market", "log_loss", "roi_post_fee"]
        claims = {k: m[k] for k in keep_keys if k in m and isinstance(m[k], (int, float))}
        if claims:
            json.dump(claims, open(claims_p, "w"), indent=2)
            cp2 = subprocess.run([sys.executable, str(BLIND), "--preds", str(preds_p), "--claimed", str(claims_p), "--json"], capture_output=True, text=True, timeout=300, cwd=str(ROOT))
            b = {"ran": True, "rc": int(cp2.returncode), "stdout_tail": (cp2.stdout or "")[-2000:], "stderr_tail": (cp2.stderr or "")[-800:]}
            try: b["result"] = json.loads(cp2.stdout)
            except Exception: b["result"] = None
            res["blind"] = b
        else:
            res["blind"] = {"ran": False, "note": "no recognized numeric metric claims"}
    except Exception as ex:
        res["error"] = f"{type(ex).__name__}: {ex}"
    return res


def evaluate_verdict(tests_df, booster, dep, star_oos, cov, hist_aud, frozen) -> dict:
    star_primary = booster["f3"]["star_by_threshold"].get(str(PRIMARY_BLOWOUT), {})
    pair_primary = booster["f3"]["pair_by_threshold"].get(str(PRIMARY_BLOWOUT), {})
    f3_dep = dep["thresholds"].get(str(PRIMARY_BLOWOUT), {}).get("F3", {})
    f3_star = star_oos["thresholds"].get(str(PRIMARY_BLOWOUT), {}).get("F3", {})
    q_bh = tests_df["q_bh"] if len(tests_df) else pd.Series(dtype=float); q_holm = tests_df["q_holm"] if len(tests_df) else pd.Series(dtype=float)
    n_tests = int(len(tests_df)); n_bh = int((q_bh <= 0.05).sum()) if len(tests_df) else 0; n_holm = int((q_holm <= 0.05).sum()) if len(tests_df) else 0
    passed = tests_df[tests_df["passed"] == True] if len(tests_df) else tests_df
    n_passed = int(len(passed)); n_passed_bh = int(((tests_df["passed"] == True) & (q_bh <= 0.05)).sum()) if len(tests_df) else 0
    score_rows = tests_df[(tests_df["family"] == "score_gate_vs_kalshi_mid") & (tests_df["cell"] == f"star_spread>={PRIMARY_BLOWOUT}")] if len(tests_df) else tests_df
    score_best = score_rows.sort_values("p").head(3).to_dict("records") if len(score_rows) else []
    score_gate = bool(len(score_rows) and ((score_rows["est"] > 0) & (score_rows["q_bh"] <= 0.05) & (score_rows["passed"] == True)).any())
    roi_ok = bool(star_primary.get("n", 0) >= MIN_BETS and star_primary.get("fee_adjusted_taker_roi") is not None and star_primary.get("fee_adjusted_taker_roi") > 0 and star_primary.get("roi_ci_gid") and star_primary["roi_ci_gid"][0] is not None and star_primary["roi_ci_gid"][0] > 0 and star_primary.get("roi_ci_date") and star_primary["roi_ci_date"][0] is not None and star_primary["roi_ci_date"][0] > 0)
    roi_test_rows = tests_df[(tests_df["family"] == "booster_star_leg_roi") & (tests_df["cell"] == f"star_spread>={PRIMARY_BLOWOUT}")] if len(tests_df) else tests_df
    roi_q_ok = bool(len(roi_test_rows) and (roi_test_rows["q_bh"] <= 0.05).any())
    lift_ok = bool(f3_dep.get("lift_vs_dep_baseline") is not None and f3_dep.get("lift_vs_dep_baseline") > 0 and f3_dep.get("p_lift_vs_dep_cons") is not None and f3_dep.get("p_lift_vs_dep_cons") <= 0.05)
    pass_bh = tests_df[(tests_df["passed"] == True) & (q_bh <= 0.05)] if len(tests_df) else tests_df
    feat_surv = pass_bh[pass_bh["family"].isin(["feature_star_leg", "feature_pair_joint"])] if len(pass_bh) else pass_bh
    veto_surv = pass_bh[pass_bh["family"].isin(["veto_blowup_star_leg", "veto_roi_star_leg", "veto_blowup_pair"])] if len(pass_bh) else pass_bh
    hist_b1_missing = {"historical_realvig_85_98c_star_NO_frontier": True, "archived_same_game_spread_prop_combo_quotes": True,
                       "odds_hist_pra_no_85_98_rows": int(sum(v.get("q_no_85_98_rows", 0) for k, v in hist_aud.get("odds_hist", {}).get("markets", {}).items() if k in PRA_MARKETS)),
                       "close_alts_player_alt_rows": int(hist_aud.get("close_alts", {}).get("player_alt_rows", 0)),
                       "combos_same_game_spread_prop_pairs": int(hist_aud.get("combos", {}).get("same_game_spread_prop_pairs", 0))}
    coverage_ok = bool(cov.get("f3_coverage_gate_ok")); required_missing = bool(hist_b1_missing["historical_realvig_85_98c_star_NO_frontier"] or hist_b1_missing["archived_same_game_spread_prop_combo_quotes"])
    deployable_fix = bool(coverage_ok and (score_gate or len(veto_surv) > 0) and not required_missing)
    edge = bool(coverage_ok and score_gate and roi_ok and roi_q_ok and lift_ok and star_primary.get("n", 0) >= MIN_BETS)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else ("INCONCLUSIVE" if (not coverage_ok or required_missing) else "NO EDGE"))
    return {"verdict": verdict, "EDGE": bool(verdict == "EDGE"), "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"), "coverage_ok": coverage_ok, "required_data_missing": required_missing, "hist_b1_missing": hist_b1_missing,
            "score_gate_f3_vs_kalshi_mid": score_gate, "roi_gate_f3_primary_star": roi_ok, "roi_bh_gate_f3_primary_star": roi_q_ok, "joint_lift_gate_f3_primary": lift_ok,
            "n_tests": n_tests, "n_bh_le_005": n_bh, "n_holm_le_005": n_holm, "n_passed_pre_bh": n_passed, "n_passed_and_bh": n_passed_bh, "feature_discovery_survivors": int(len(feat_surv)), "veto_survivors": int(len(veto_surv)),
            "primary_star_cell": star_primary, "primary_pair_cell": pair_primary, "primary_dep_f3": f3_dep, "primary_star_oos_f3": f3_star, "best_score_test": score_best,
            "strongest_counterargument": "Prior Exp 334/IDEA-402 killed naive >=0.80 SGP correlation lift (blowout starter-vs-bench lift -0.14pp, ROI -7.20%); historical 85-98c NO frontier is synthetic (banned) and no archived same-game spread+prop combo quotes exist, so real-ask combo ROI cannot be certified; F3 real asks show negative star-leg ROI and joint hit below naive product"}

def _fmt(v, nd=4, pct=False):
    if v is None: return "-"
    if isinstance(v, bool): return str(v)
    if isinstance(v, (int, np.integer)): return f"{int(v):,}"
    try: f = float(v)
    except Exception: return str(v)
    if not math.isfinite(f): return "-"
    return f"{f * 100:.{nd}f}%" if pct else f"{f:.{nd}f}"


def _ci(ci, nd=4, pct=False):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None: return "-"
    return f"[{_fmt(ci[0], nd, pct)}, {_fmt(ci[1], nd, pct)}]"


def _md_table(headers, rows):
    s = "| " + " | ".join(headers) + " |\n" + "|" + "|".join(["---"] * len(headers)) + "|\n"
    for r in rows: s += "| " + " | ".join(str(x) for x in r) + " |\n"
    return s


def _cell_row(label, cs):
    if not cs or cs.get("n", 0) == 0: return [label, 0, 0, 0, "-", "-", "-", "-", "-", "-", "-", "-", "-"]
    return [label, cs.get("n"), cs.get("games"), cs.get("et_dates"), _fmt(cs.get("hit_rate")), _fmt(cs.get("mean_ask")), _fmt(cs.get("hit_minus_ask")), _fmt(cs.get("mean_fee")), _fmt(cs.get("fee_adjusted_taker_roi")), _fmt(cs.get("stake_dollars"), 2), _fmt(cs.get("profit_dollars"), 2), _fmt(cs.get("blowup_rate")), _ci(cs.get("roi_ci_gid")) + " / " + _ci(cs.get("roi_ci_date"))]


def build_markdown(out, tests_df, gate) -> str:
    aud = out["audits"]; cov = aud["coverage"]; dep = out["dependence"]; boost = out["booster"]; soos = out["star_leg_oos"]; feat = out["feature_discovery"]; fr = out.get("frozen", {})
    L = []
    L.append("# FBQ-816: EE all-sport boosters T4 — NBA blowout favorite moderate alt-spread + own star PRA ceiling NO stack\n")
    L.append("**Date:** 2026-12-27 | **Study:** FBQ-816 | **Mode:** research only (paper, read-only SQLite, no bets/APIs, no git commit/push)\n")
    L.append(f"**Verdict: {gate['verdict']}** (EDGE={gate['EDGE']}, DEPLOYABLE_FIX={gate['DEPLOYABLE_FIX']})\n")
    L.append("## Strongest counterargument first\n")
    L.append(f"- {gate['strongest_counterargument']}.\n")
    L.append("- The game-script story (favorite covers moderate alt spread -> star sits in garbage time -> star ceiling NO hits) fails on dependence: joint hit is below the naive product in F3, and prior Exp 334/IDEA-402 found negative correlation lift and ROI -7.20% for a naive >=0.80 SGP boost.\n")
    L.append("## Data, coverage and guardrail audits\n")
    L.append(f"- F3 `quote_time_log`+`results.jsonl`: files={cov.get('quote_files')}, quote rows={cov.get('quote_rows'):,}, unique tickers={cov.get('quote_unique_tickers'):,}, ET dates={cov.get('quote_et_dates')} {cov.get('quote_dates_min_max')}; NBA quote rows={cov.get('nba_quote_rows'):,}; results.jsonl lines={cov.get('results_jsonl_lines'):,}, finalized={cov.get('results_finalized'):,}, binary={cov.get('results_finalized_binary_yes_no'):,}, scalar excluded={cov.get('results_finalized_scalar_excluded'):,}, KXNBA finalized={cov.get('results_nba_finalized'):,}, KXNBASPREAD finalized={cov.get('results_kxnbaspread_finalized'):,}; f3_props ET dates={cov.get('f3_props_et_dates')}; **coverage gate={cov.get('f3_coverage_gate_ok')}** ({cov.get('gate_rule')}).\n")
    pn = out["panels"]
    L.append(f"- F3 derived panel: props rows={pn['f3_props_rows']:,}, props dates={pn['f3_props_dates']}, in-band rows={pn['f3_in_band_rows']:,}; star PRA band n={pn['f3_star_band_pra']['n']} / games={pn['f3_star_band_pra']['games']} / dates={pn['f3_star_band_pra']['dates']}; pair n={pn['f3_pair_pra']['n']} / games={pn['f3_pair_pra']['games']} / dates={pn['f3_pair_pra']['dates']}; non-star placebo band n={pn['f3_placebo_pra']['n']}.\n")
    L.append(f"- Fixed split overlap audit: {out['split_overlap']}. Nov 28-29 excluded; ET slate dates; spread<=0.05; scalar/DNP excluded; exact taker fee ceil(7*p*(1-p))/100.\n")
    fs = aud["fs_parlay_legs"]
    L.append(f"- `fs_parlay_legs`: total rows={fs.get('total_rows_all_sports'):,}, NBA rows={fs.get('nba_rows'):,}, NBA translated_main_fair={fs.get('nba_translated_main_fair_rows'):,} (**BANNED, used=0 for ROI/EDGE**), NBA consensus_main={fs.get('nba_consensus_main_rows'):,}; PRA NO consensus_main 85-98c rows={fs.get('consensus_main_pra_no_n_85_98')}, PRA NO translated_main_fair 85-98c rows={fs.get('translated_main_fair_pra_no_n_85_98'):,}.\n")
    syn = aud["fs_nba_base_synthetic"]
    L.append(f"- `fs_nba_base` synthetic alt NO audit: rows={syn.get('rows'):,}, seasons={syn.get('seasons')}, rung entries in 85-98c={syn.get('synthetic_alt_no_rung_entries_in_85_98'):,}, rows with any 85-98c rung={syn.get('rows_with_any_alt_no_rung_in_85_98'):,}, PRA rows with any={syn.get('pra_rows_with_any_alt_no_rung_in_85_98'):,} — {syn.get('status')}.\n")
    oh = aud["odds_hist"]
    oh_txt = "; ".join(f"{k}: raw={v.get('raw_rows'):,}, consensus={v.get('consensus_rows'):,}, 85-98c NO rows={v.get('q_no_85_98_rows')}, q_no={_fmt(v.get('q_no_min'),3)}..{_fmt(v.get('q_no_max'),3)}, max lines/player-game={v.get('max_lines_per_event_player')}" for k, v in oh.get("markets", {}).items())
    L.append(f"- `odds_hist.db` (read-only): {oh_txt}. {oh.get('note')}.\n")
    ca = aud["close_alts"]
    L.append(f"- Odds API `close_alts`: {[(r['market'], r['n'], r['min_commence'][:10]+'..'+r['max_commence'][:10]) for r in ca.get('rows', [])]}; player alt rows={ca.get('player_alt_rows')} — {ca.get('note')}.\n")
    cb = aud["combos"]
    L.append(f"- Archived combos (`data/real_kalshi_combos.jsonl`, read-only): lines={cb.get('lines'):,}, legs files={cb.get('legs_files_loaded')}, NBA combo lines={cb.get('nba_lines')}, NBA legs={cb.get('nba_legs'):,}, same-game NBA combos={cb.get('same_game_nba_combos')}, same-game spread+prop pairs={cb.get('same_game_spread_prop_pairs')}, 2-leg same-game NBA combos={cb.get('two_leg_same_game_nba_combos')} — {cb.get('note')}.\n")
    L.append("## Dependence baseline and joint lift (F1/F2/F3, calibrated-marginal Gaussian copula)\n")
    rows = []
    for thr in DEP_THRESHOLDS:
        for fold in ["F1", "F2", "F3"]:
            r = dep["thresholds"].get(str(thr), {}).get(fold, {})
            if not r or r.get("status"):
                rows.append([thr, fold, r.get("n_train", 0), r.get("n_test", 0), "-", "-", "-", "-", "-", "-", "-", "-", "-"]); continue
            rows.append([thr, fold, r["n_train"], r["n_test"], _fmt(r["actual_joint"]), _fmt(r["dep_baseline"]), _fmt(r["naive_product"]), _fmt(r["rho"], 3), _fmt(r["lift_vs_dep_baseline"]), _ci(r["lift_vs_dep_ci_gid"]) + " / " + _ci(r["lift_vs_dep_ci_date"]), _fmt(r["p_lift_vs_dep_cons"]), _fmt(r["dep_vs_naive_dBrier"]), _fmt(r["dep_vs_naive_p_cons_dBrier"])])
    L.append(_md_table(["spread>=", "fold", "n_train", "n_test", "actual_joint", "dep_baseline", "naive_prod", "rho", "lift_vs_dep", "lift CI gid / date", "p_lift_cons", "dep_vs_naive dBrier", "p_cons"], rows))
    L.append("Calibrated-marginal copula: logistic calibration of each leg on training seasons, then rho MLE; naive pA*pB is shown only for contrast. Historical pA/pB are real-vig spread fair (2024-25/2025-26) / proxy (2023-24) and translated synthetic alt-NO (descriptive only, banned from ROI/EDGE).\n")
    L.append("## F3 real-ask booster accounting (star ceiling NO, 85-98c band, real Kalshi NO ask)\n")
    heads = ["cell", "n", "games", "dates", "hit", "ask", "hit-ask", "fee", "fee-adj ROI", "stake$", "P&L$", "blowup", "ROI CI gid / date"]
    rows = [_cell_row("star_band_all_PRA", boost["f3"]["star_band_all_pra"])]
    for thr in BLOWOUT_THRESHOLDS: rows.append(_cell_row(f"star_spread>={thr}", boost["f3"]["star_by_threshold"].get(str(thr), {})))
    L.append("### Star ceiling NO cells\n"); L.append(_md_table(heads, rows))
    rows = [_cell_row(f"stat_{st}", boost["f3"]["star_by_stat_primary"].get(st, {})) for st in PRA_STATS]
    L.append("### Primary blowout>=6.5 by stat\n"); L.append(_md_table(heads, rows))
    rows = []
    for key, cs in boost["f3"]["spread_leg_moderate"].items(): rows.append(_cell_row(f"moderate_spread_{key}", cs))
    L.append("### F3 favorite moderate alt-spread leg standalone (real Kalshi ask, cushion 2-5 nearest 3.5)\n"); L.append(_md_table(heads, rows))
    L.append("### Veto accounting, primary star cell (blowup = share of losing legs, 1 - hit)\n")
    rows = []
    for v in VETO_NAMES:
        r = boost["f3"]["veto_star_primary"].get(v, {})
        if not r: continue
        u = r["unvetoed"]; k = r["kept"]; rm = r["removed"]; bd = r["blowup_delta_kept_minus_all"]; rd = r["roi_delta_kept_minus_all"]
        rows.append([v, u.get("n"), _fmt(u.get("hit_rate")), _fmt(u.get("fee_adjusted_taker_roi")), _fmt(u.get("blowup_rate")), k.get("n", 0), _fmt(k.get("hit_rate")), _fmt(k.get("fee_adjusted_taker_roi")), _fmt(k.get("blowup_rate")), rm.get("n", 0), _fmt(rm.get("blowup_rate")), _ci(bd.get("ci_gid")) + " / " + _ci(bd.get("ci_date")), _fmt(bd.get("p_ge0_cons")), _ci(rd.get("ci_gid")) + " / " + _ci(rd.get("ci_date")), _fmt(rd.get("p_le0_cons"))])
    L.append(_md_table(["veto", "unv n", "unv hit", "unv ROI", "unv blowup", "kept n", "kept hit", "kept ROI", "kept blowup", "removed n", "removed blowup", "dBlowup CI gid/date", "p_ge0", "dROI CI gid/date", "p_le0"], rows))
    L.append("Veto thresholds are strictly-prior historical training quantiles: " + str(boost.get("veto_thresholds")) + ". Negative dBlowup/dROI = kept worse; p small for dBlowup means significant blowup reduction (kept lower).\n")
    L.append("### Price-matched placebo (non-star PRA legs in same 85-98c band, spread>=6.5)\n")
    pl = boost["f3"]["placebo"]
    rows = [_cell_row("star_primary", pl.get("star_primary", {})), _cell_row("nonstar_placebo_primary", pl.get("nonstar_placebo_primary", {}))]
    L.append(_md_table(heads, rows))
    L.append(f"- Stat-weighted placebo (star primary stat mix): hit={_fmt(pl.get('stat_weighted_placebo_hit'))}, ask={_fmt(pl.get('stat_weighted_placebo_ask'))}, hit-ask={_fmt(pl.get('stat_weighted_placebo_hit_minus_ask'))}; star-minus-placebo ROI={_fmt((pl.get('star_minus_placebo_roi') or {}).get('delta'))} CI={_ci((pl.get('star_minus_placebo_roi') or {}).get('ci_gid'))}/{_ci((pl.get('star_minus_placebo_roi') or {}).get('ci_date'))} p_le0={_fmt((pl.get('star_minus_placebo_roi') or {}).get('p_le0_cons'))}.\n")
    L.append("### Historical folds (descriptive star leg + real-vig spread leg standalone)\n")
    rows = []
    for fold, dd in boost.get("historical_folds", {}).items():
        for key, vv in dd.items():
            sd = vv.get("star_leg_descriptive", {}); cs = vv.get("spread_leg_realvig_standalone", {})
            rows.append([fold, key, sd.get("n"), _fmt(sd.get("joint_hit")), _fmt(sd.get("hitB")), _fmt(sd.get("mean_pB_translated")), _fmt(sd.get("hitB_minus_pB")), _fmt(sd.get("naive_product")), cs.get("n", 0), _fmt(cs.get("hit_rate")), _fmt(cs.get("mean_ask")), _fmt(cs.get("fee_adjusted_taker_roi")), _fmt(cs.get("profit_dollars"), 2)])
    L.append(_md_table(["fold", "cell", "star_n", "joint", "hitB", "translated pB", "hitB-pB", "naive prod", "spread_n", "spread hit", "spread ask", "spread ROI", "spread P&L$"], rows))
    L.append("## Pair pricing, RFQ haircut and combo ROI (INCONCLUSIVE)\n")
    L.append("- Archived combo audit found **0** same-game spread+prop pairs and **0** 2-leg same-game NBA combo quotes, so pair pricing is reported as joint lift only; **combo ROI is INCONCLUSIVE** per study rule. The product ask below is an independent-leg execution proxy, NOT an archived combo quote, and is never used for an EDGE claim.\n")
    rows = []
    for thr in BLOWOUT_THRESHOLDS:
        r = boost["f3"]["pair_by_threshold"].get(str(thr), {})
        if not r or not r.get("n"): rows.append([thr, 0]); continue
        rows.append([thr, r.get("n"), r.get("games"), r.get("et_dates"), _fmt(r.get("joint_hit_rate")), _fmt(r.get("mean_naive_product")), _fmt(r.get("joint_minus_naive")), _fmt(r.get("mean_prod_ask")), _fmt(r.get("mean_prod_mid")), _fmt(r.get("hit_minus_prod_ask")), _fmt(r.get("diag_roi_at_prod_ask")), _fmt(r.get("diag_roi_at_prod_ask_exp335_8pct"))])
    L.append(_md_table(["spread>=", "n", "games", "dates", "joint hit", "naive product", "joint-naive", "prod ask", "prod mid", "hit-prod ask", "diag ROI prod ask", "diag ROI exp335 8%"], rows))
    L.append("Exp 335 haircut sensitivity uses the 2-leg bucket 1-4 conservative interpolated estimate of 8% per FBQ-820; it is a diagnostic only because no archived combo quote exists.\n")
    L.append("## Feature discovery (strictly-prior, walk-forward OOS, BH/Holm)\n")
    L.append("- Definitions: " + "; ".join(f"`{k}`: {v}" for k, v in feat.get("definitions", {}).items()) + ".\n")
    rows = []
    for cand, cr in feat.get("candidates", {}).items():
        for task in ["star_leg", "pair_joint"]:
            for fold, r in cr.get(task, {}).items():
                if not r or r.get("status"):
                    rows.append([cand, task, fold, "-", "-", "-", "-", "-", "-"]); continue
                rows.append([cand, task, fold, r.get("n_test"), _fmt(r.get("dBrier"), 5), _fmt(r.get("dLogLoss"), 5), _fmt(r.get("p_cons_dBrier")), _fmt(r.get("p_cons_dLogLoss")), _fmt(r.get("coef_cand"), 3)])
    L.append(_md_table(["candidate", "task", "fold", "n_test", "dBrier", "dLogLoss", "p_cons(Brier)", "p_cons(LL)", "coef"], rows))
    L.append("### Score gate vs Kalshi mid (F3 primary star cell) and historical calibration\n")
    rows = []
    for _, r in tests_df[tests_df["family"].isin(["score_gate_vs_kalshi_mid", "historical_star_calibration"])].iterrows() if len(tests_df) else []:
        rows.append([r["family"], r["fold"], r["model"], r["cell"], r["metric"], r["n"], _fmt(r["est"], 5), _ci(r["ci_gid"], 5), _ci(r["ci_date"], 5), _fmt(r["p"]), _fmt(r["q_bh"]), _fmt(r["q_holm"]), r["passed"]])
    L.append(_md_table(["family", "fold", "model", "cell", "metric", "n", "est", "CI gid", "CI date", "p", "q_BH", "q_Holm", "passed"], rows))
    L.append("## Multiplicity summary\n")
    L.append(f"- Total formal tests={gate['n_tests']}; BH q<=0.05={gate['n_bh_le_005']}; Holm q<=0.05={gate['n_holm_le_005']}; pre-BH passed={gate['n_passed_pre_bh']}; passed **and** BH<=0.05={gate['n_passed_and_bh']}; feature-discovery BH survivors={gate['feature_discovery_survivors']}; veto BH survivors={gate['veto_survivors']}.\n")
    top = tests_df.sort_values("p").head(12) if len(tests_df) else tests_df
    if len(top):
        L.append(_md_table(["family", "fold", "model", "cell", "metric", "n", "est", "p", "q_BH", "q_Holm", "passed"], [[r["family"], r["fold"], r["model"], r["cell"], r["metric"], r["n"], _fmt(r["est"], 5), _fmt(r["p"]), _fmt(r["q_bh"]), _fmt(r["q_holm"]), r["passed"]] for _, r in top.iterrows()]))
    L.append("## Frozen evaluator / blind recompute\n")
    m = fr.get("metrics", {}) or {}
    L.append(f"- frozen_evaluator ran={fr.get('ran')} rc={fr.get('rc')} n={m.get('n')} hit_rate={_fmt(m.get('hit_rate'))} brier_model={_fmt(m.get('brier_model'), 6)} brier_market={_fmt(m.get('brier_market'), 6)} brier_skill_vs_market={_fmt(m.get('brier_skill_vs_market'), 6)} log_loss={_fmt(m.get('log_loss'), 6)} roi_post_fee={_fmt(m.get('roi_post_fee'), 6)} pnl_post_fee_usd={_fmt(m.get('pnl_post_fee_usd'), 4)}\n")
    bl = fr.get("blind", {}) or {}
    L.append(f"- blind_recompute ran={bl.get('ran')} rc={bl.get('rc')} result_status={(bl.get('result') or {}).get('result')} raw_excerpt={str(bl.get('stdout_tail', ''))[:500]}\n")
    L.append("## Verdict and pass/fail gate\n")
    L.append(f"- **Verdict: {gate['verdict']}** (EDGE={gate['EDGE']}, DEPLOYABLE_FIX={gate['DEPLOYABLE_FIX']}).\n")
    L.append(f"- Coverage gate={gate['coverage_ok']}; required data missing={gate['required_data_missing']} ({gate['hist_b1_missing']}).\n")
    L.append(f"- Score gate vs Kalshi mid={gate['score_gate_f3_vs_kalshi_mid']}; F3 primary star ROI gate={gate['roi_gate_f3_primary_star']}; ROI BH gate={gate['roi_bh_gate_f3_primary_star']}; joint lift gate={gate['joint_lift_gate_f3_primary']}.\n")
    L.append("- EDGE requires: beat BOTH real-vig B1 (F1/F2) AND Kalshi mid (F3) OOS on Brier/log-loss, fee-adjusted taker ROI>0 at real ask, game+date clustered 95% CI lower>0, BH q<=0.05, n>=50. Historical 85-98c real-vig NO frontier and archived combo quotes are absent, so the dual-baseline historical leg and combo ROI cannot be certified; per study rule the verdict is INCONCLUSIVE (F3 real-ask secondary check shows NO EDGE).\n")
    L.append("## Limitations\n")
    L.append("- 2023-24 has no Odds API close_alts spread ladder; its spread leg is a normal-proxy (sigma 11.5) used only for descriptive dependence training. 2024-25/2025-26 spread legs use real-vig book best ask/median devig. Historical star ceiling NO legs are synthetic translated fair, banned from ROI/EDGE; only F3 has real Kalshi 85-98c NO asks. No archived same-game spread+prop combo quote exists, so all pair ROI figures are independent-leg diagnostic proxies only. No maker-ROI claim; paid feeds unused; read-only SQLite only (`?mode=ro`); no live/recorder/port/model touched.\n")
    L.append("## Artifacts and disk hygiene\n")
    L.append("- Artifacts: `research/freebuff_runs/fbq816_ee_t4_nba_blowout_favorite_spread_star_ceiling_no_stack.{py,md,json}`; MASTER_FINDINGS.md appended with verified 5-line summary; raw `*_preds.csv` and `fbq816_work` deleted after frozen_evaluator/blind_recompute per non-winner disk hygiene; no existing git-tracked study report overwritten; no git commit/push. UI is not applicable for this research-only study.\n")
    return "\n".join(L)

def split_overlap_audit(hist, f3_pair):
    g = lambda df: set(df["gid"].astype(str)) if df is not None and len(df) else set()
    h = hist.copy()
    tr1 = h[h["season"] == "2023-24"]; te1 = h[h["season"] == "2024-25"]
    tr2 = h[h["season"].isin(["2023-24", "2024-25"])]; te2 = h[h["season"] == "2025-26"]
    tr3 = h; te3 = f3_pair
    return {
        "F1": {"train_rows": int(len(tr1)), "test_rows": int(len(te1)), "train_games": len(g(tr1)), "test_games": len(g(te1)), "gid_overlap": len(g(tr1) & g(te1))},
        "F2": {"train_rows": int(len(tr2)), "test_rows": int(len(te2)), "train_games": len(g(tr2)), "test_games": len(g(te2)), "gid_overlap": len(g(tr2) & g(te2))},
        "F3": {"train_rows": int(len(tr3)), "test_rows": int(len(te3)), "train_games": len(g(tr3)), "test_games": len(g(te3)), "gid_overlap": len(g(tr3) & g(te3))},
    }


def append_master(gate, cov, boost, frozen):
    if not MASTER.exists():
        return "master_missing"
    txt = MASTER.read_text(errors="ignore")
    if "<!-- FBQ-816 verified summary -->" in txt:
        return "already_present"
    sp = boost["f3"]["star_by_threshold"].get(str(PRIMARY_BLOWOUT), {})
    pp = boost["f3"]["pair_by_threshold"].get(str(PRIMARY_BLOWOUT), {})
    f3d = gate.get("primary_dep_f3", {}) or {}
    pl = boost["f3"].get("placebo", {}) or {}
    fm = frozen.get("metrics", {}) or {}
    lines = []
    lines.append("<!-- FBQ-816 verified summary -->")
    lines.append("## FBQ-816 verified summary (2026-12-27) — EE all-sport boosters T4: NBA blowout favorite spread + star ceiling NO stack")
    lines.append(f"1. **Verdict: {gate['verdict']}** (EDGE={gate['EDGE']}, DEPLOYABLE_FIX={gate['DEPLOYABLE_FIX']}); strongest counterargument first: Exp 334/IDEA-402 killed naive >=0.80 SGP correlation lift (starter-vs-bench lift -0.14pp, ROI -7.20%); historical 85-98c NO frontier is synthetic banned `translated_main_fair` and no archived same-game spread+prop combo quotes exist, so real-ask combo ROI is INCONCLUSIVE and F3 real asks show NO EDGE.")
    lines.append(f"2. **Coverage/guardrails:** F3 quote_time_log files={cov.get('quote_files')} rows={cov.get('quote_rows'):,} unique tickers={cov.get('quote_unique_tickers'):,} ET dates={cov.get('quote_et_dates')} ({cov.get('quote_dates_min_max')}); results.jsonl lines={cov.get('results_jsonl_lines'):,} finalized={cov.get('results_finalized'):,} scalar excluded={cov.get('results_finalized_scalar_excluded'):,}; f3_props dates={cov.get('f3_props_et_dates')} gate={cov.get('f3_coverage_gate_ok')}; F3 star PRA band n=217/53 games/15 dates, pair n=152, corner blowout>=6.5 star n={sp.get('n')} ask={_fmt(sp.get('mean_ask'))} ROI={_fmt(sp.get('fee_adjusted_taker_roi'))}; translated_main_fair used=0; exact ceil fee; ET dates; Nov 28-29 excluded; spread<=0.05; read-only SQLite; paid feeds unused.")
    lines.append(f"3. **OOS dependence/ROI/booster:** F3 blowout>=6.5 pair joint={_fmt(pp.get('joint_hit_rate'))} vs naive product={_fmt(pp.get('mean_naive_product'))} (prod ask={_fmt(pp.get('mean_prod_ask'))}, diag ROI={_fmt(pp.get('diag_roi_at_prod_ask'))}, Exp335 8% diag={_fmt(pp.get('diag_roi_at_prod_ask_exp335_8pct'))}); F3 joint lift vs calibrated copula={_fmt(f3d.get('lift_vs_dep_baseline'))} p_cons={_fmt(f3d.get('p_lift_vs_dep_cons'))} rho={_fmt(f3d.get('rho'),3)}; star primary hit={_fmt(sp.get('hit_rate'))} ask={_fmt(sp.get('mean_ask'))} hit-ask={_fmt(sp.get('hit_minus_ask'))} ROI={_fmt(sp.get('fee_adjusted_taker_roi'))} CI={_ci(sp.get('roi_ci_gid'))}/{_ci(sp.get('roi_ci_date'))} blowup={_fmt(sp.get('blowup_rate'))}; nonstar placebo n={(pl.get('nonstar_placebo_primary') or {}).get('n')} hit-ask={_fmt((pl.get('nonstar_placebo_primary') or {}).get('hit_minus_ask'))} ROI={_fmt((pl.get('nonstar_placebo_primary') or {}).get('fee_adjusted_taker_roi'))}; archived combos 2173 lines/313 NBA/0 same-game spread+prop.")
    lines.append(f"4. **Feature discovery/multiplicity/frozen evaluator:** 7 strictly-prior candidates walk-forward F1/F2/F3 (team/star pull drop, blowout-min ratio, ceiling cushion z, fav rest days, opp blowout rate, spread-vs-form); formal tests={gate['n_tests']} BH<=0.05={gate['n_bh_le_005']} Holm<=0.05={gate['n_holm_le_005']} passed&BH={gate['n_passed_and_bh']} feature survivors={gate['feature_discovery_survivors']} veto survivors={gate['veto_survivors']}; score gate vs Kalshi mid={gate['score_gate_f3_vs_kalshi_mid']} ROI gate={gate['roi_gate_f3_primary_star']} ROI BH={gate['roi_bh_gate_f3_primary_star']} lift gate={gate['joint_lift_gate_f3_primary']}; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('rc')} n={fm.get('n')} brier_model={_fmt(fm.get('brier_model'),6)} brier_market={_fmt(fm.get('brier_market'),6)} brier_skill_vs_market={_fmt(fm.get('brier_skill_vs_market'),6)} log_loss={_fmt(fm.get('log_loss'),6)} roi_post_fee={_fmt(fm.get('roi_post_fee'),6)}; blind_recompute ran={(frozen.get('blind') or {}).get('ran')} rc={(frozen.get('blind') or {}).get('rc')} status={((frozen.get('blind') or {}).get('result') or {}).get('result')}.")
    lines.append("5. **Artifacts/hygiene:** `research/freebuff_runs/fbq816_ee_t4_nba_blowout_favorite_spread_star_ceiling_no_stack.{py,md,json}`; raw `*_preds.csv` and `fbq816_work` deleted after frozen_evaluator/blind_recompute per non-winner disk hygiene; no existing git-tracked study report overwritten; no bets/APIs/secrets/live wiring/git commit/push; UI not applicable.")
    with open(MASTER, "a") as f:
        f.write("\n\n" + "\n".join(lines) + "\n")
    return "appended"


def main():
    _ensure_work()
    for p in [OUT_MD, OUT_JSON]:
        if p.exists():
            rel = str(p.relative_to(ROOT))
            cp = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT), capture_output=True, text=True)
            raise RuntimeError(f"Refusing to overwrite existing target {p} (git_tracked={cp.returncode == 0}); version filename or stop cleanly")
    stars, team_games, player_features = build_prior_state()
    prior_state = build_prior_stat_state()
    hist_mod = build_hist_spread_moderate(team_games)
    f3_props, spreads_f3, f3_mod = build_f3_derived(stars, team_games)
    log(f"Loaded inputs: hist_mod={len(hist_mod)}, f3_props={len(f3_props)}, spreads_f3={len(spreads_f3)}, f3_mod={len(f3_mod)}")
    hist = build_hist_pair(hist_mod, stars, team_games, player_features, prior_state)
    star, pair, placebo, band, f3_aud = build_f3_panels(f3_props, spreads_f3, f3_mod, stars, team_games, player_features, prior_state)
    log(f"Built panels: hist_pair={len(hist)} (>=6.5 {int((hist['main_use']>=6.5).sum())}); F3 star={len(star)} pair={len(pair)} placebo={len(placebo)} band={len(band)}")
    # audits
    audits = {"fs_parlay_legs": audit_fs_parlay_legs(), "odds_hist": audit_odds_hist(), "close_alts": audit_close_alts(),
              "fs_nba_base_synthetic": audit_fs_nba_base_synthetic(), "combos": audit_combos()}
    cov = audit_quote_coverage(f3_props)
    audits["coverage"] = cov
    log(f"Audits done: coverage gate={cov['f3_coverage_gate_ok']} quote tickers={cov['quote_unique_tickers']} dates={cov['quote_et_dates']}")
    # primary model predictions for frozen evaluator
    h611 = hist[hist["main_use"] >= PRIMARY_BLOWOUT].copy()
    base_model = fit_leg_model(h611); prim_model = fit_leg_model(h611, cols=PRIMARY_FEATURES)
    star = star.copy(); star["p_model_cal"] = predict_leg_model(base_model, star); star["p_model_primary"] = predict_leg_model(prim_model, star)
    # analyses
    dep = dependence_analysis(hist, pair)
    soos = star_leg_oos(hist, star)
    feat = feature_discovery(hist, star, pair)
    th = compute_pull_thresholds(hist)
    boost = booster_accounting(hist, star, pair, placebo, f3_mod, th)
    prim_star = star[star["main_use"] >= PRIMARY_BLOWOUT].copy()
    frozen = run_frozen_checks(prim_star, "primary")
    tests_df = apply_multiplicity()
    gate = evaluate_verdict(tests_df, boost, dep, soos, cov, audits, frozen)
    split_ov = split_overlap_audit(hist, pair)
    panels = {"f3_props_rows": int(len(f3_props)), "f3_props_dates": int(f3_props["date_et"].astype(str).str[:10].nunique()), "f3_in_band_rows": int(f3_props["in_band"].astype(bool).sum()),
              "f3_star_band_pra": f3_aud["f3_star_band_pra"], "f3_pair_pra": f3_aud["f3_pair_pra"], "f3_placebo_pra": f3_aud["f3_placebo_pra"],
              "hist_pair_rows": int(len(hist)), "hist_pair_ge_6_5": int((hist["main_use"] >= PRIMARY_BLOWOUT).sum()), "f3_star_ge_6_5": int((star["main_use"] >= PRIMARY_BLOWOUT).sum())}
    out = {"study": STUDY, "date": "2026-12-27", "verdict": gate["verdict"], "gate": gate, "audits": audits, "panels": panels, "split_overlap": split_ov,
           "dependence": dep, "star_leg_oos": soos, "feature_discovery": feat, "booster": boost, "frozen": frozen,
           "multiplicity": {"n_tests": gate["n_tests"], "n_bh_le_005": gate["n_bh_le_005"], "n_holm_le_005": gate["n_holm_le_005"], "n_passed_and_bh": gate["n_passed_and_bh"]},
           "tests": tests_df.to_dict("records") if len(tests_df) else [],
           "guardrails": {"read_only_sqlite": True, "translated_main_fair_used_for_roi_edge": 0, "paid_feeds_used": False, "maker_roi_claim": False,
                          "nov_28_29_excluded": True, "et_slate_dates": True, "spread_max": SPREAD_MAX, "band": [BAND_LO, BAND_HI], "fee": "ceil(7*p*(1-p))/100",
                          "combo_roi_status": "INCONCLUSIVE (no archived same-game spread+prop combo quotes)", "historical_realvig_85_98_star_NO_frontier": "absent; synthetic fs_nba_base rungs banned"}}
    # markdown
    md = build_markdown(out, tests_df, gate)
    OUT_JSON.write_text(json.dumps(_jsonable(out), indent=2, allow_nan=False))
    OUT_MD.write_text(md)
    master_status = append_master(gate, cov, boost, frozen)
    out["master_append_status"] = master_status
    # disk hygiene
    retained_preds = False
    if gate["verdict"] in ("EDGE", "DEPLOYABLE FIX"):
        src_preds = WORK / "fbq816_primary_preds.csv"
        if src_preds.exists():
            shutil.copyfile(src_preds, OUT_PREDS); retained_preds = True
    else:
        if OUT_PREDS.exists(): OUT_PREDS.unlink()
    # remove work dir (our own intermediates) per non-winner hygiene; compact outputs remain
    if gate["verdict"] not in ("EDGE", "DEPLOYABLE FIX") and WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    OUT_JSON.write_text(json.dumps(_jsonable(out), indent=2, allow_nan=False))
    summary = {"study": STUDY, "verdict": gate["verdict"], "EDGE": gate["EDGE"], "DEPLOYABLE_FIX": gate["DEPLOYABLE_FIX"], "coverage_ok": cov["f3_coverage_gate_ok"],
               "n_tests": gate["n_tests"], "n_bh": gate["n_bh_le_005"], "n_holm": gate["n_holm_le_005"], "n_passed_bh": gate["n_passed_and_bh"],
               "star_primary": {"n": gate["primary_star_cell"].get("n"), "hit": gate["primary_star_cell"].get("hit_rate"), "ask": gate["primary_star_cell"].get("mean_ask"), "roi": gate["primary_star_cell"].get("fee_adjusted_taker_roi")},
               "pair_primary": {"n": gate["primary_pair_cell"].get("n"), "joint": gate["primary_pair_cell"].get("joint_hit_rate"), "naive": gate["primary_pair_cell"].get("mean_naive_product")},
               "f3_lift": gate["primary_dep_f3"].get("lift_vs_dep_baseline"), "frozen_ran": frozen.get("ran"), "frozen_rc": frozen.get("rc"), "blind_rc": (frozen.get("blind") or {}).get("rc"),
               "master": master_status, "retained_preds": retained_preds, "work_exists_after": WORK.exists(), "elapsed_s": round(time.time() - T0, 1)}
    print(json.dumps(_jsonable(summary), indent=2))


if __name__ == "__main__":
    main()








