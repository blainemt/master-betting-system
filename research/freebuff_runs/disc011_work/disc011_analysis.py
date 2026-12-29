#!/usr/bin/env python3
"""DISC-011: Time-to-tip bucketed calibration of Kalshi sports legs vs real asks.

Runs on Agent37 Tier-2 sandbox (or locally with env vars).
Reads compact prepared panels from AGENT37_INPUT_DIR, writes results JSON to
AGENT37_OUTPUT_DIR. No SQLite, no live calls, no writes outside output dir.

Panels:
  f3_selected.parquet    - Dec-2026 real Kalshi asks (quote_time_log) + results.jsonl,
                           ET slate_date, one snapshot per (ticker, side, TTE bucket).
  multi_selected.parquet - multi-season real-vig consensus prop prices (FBQ-137 export),
                           one snapshot per prop-line/bucket.
  parlay_calib_v1.json   - current production calibration map (through 2026-10-20).

Primary metrics:
  * logit calibration slope per TTE bucket in OOS folds, and late-minus-early slope gaps
    (signed b_late - b_early; abs |b-1| miscalibration gap) with date-clustered bootstrap CIs.
  * walk-forward OOS Brier/log-loss for raw price, global calibration, bucket calibration,
    and the production calibration map.
  * fee-adjusted taker ROI per bucket and for OOS-selected legs, with fee and +1c RFQ haircut.
  * leg-count (multi-leg ticket) interaction on the Dec-2026 real-ask panel.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/freebuff_runs/disc011_work/agent37_in"))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/disc011_work/agent37_out"))
OUT_DIR.mkdir(parents=True, exist_ok=True)


def in_path(name):
    for p in (IN_DIR / name, IN_DIR / "agent37_in" / name, Path(name)):
        if p.exists():
            return p
    return IN_DIR / name

SEED = 20261228
B = int(os.environ.get("DISC011_B", "1000"))
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"2026-11-28", "2026-11-29"}
T0 = time.time()


def log(msg):
    print(f"[disc011 {time.time() - T0:7.1f}s] {msg}", flush=True)


def expit(z):
    z = np.clip(np.asarray(z, float), -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit_clip(p, eps=0.005):
    p = np.clip(np.asarray(p, float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def irls(X, y, w, max_iter=25, tol=1e-8, ridge=1e-5):
    k = X.shape[1]
    beta = np.zeros(k)
    for _ in range(max_iter):
        eta = X @ beta
        p = expit(eta)
        W = w * p * (1.0 - p)
        grad = X.T @ (w * (y - p))
        H = (X * W[:, None]).T @ X
        H.flat[:: k + 1] += ridge
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            return beta, False
        beta_new = beta + step
        if np.max(np.abs(step)) < tol:
            return beta_new, True
        beta = beta_new
    return beta, False


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.ndarray,)):
        return sanitize(o.tolist())
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def ci_p(draws, null=0.0):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return {"estimate": None, "ci_lo": None, "ci_hi": None, "p_two": None, "p_pos": None, "n_boot": 0}
    lo, hi = np.percentile(d, [2.5, 97.5])
    n_le = int((d <= null).sum())
    n_ge = int((d >= null).sum())
    p_two = min(1.0, 2.0 * (1 + min(n_le, n_ge)) / (len(d) + 1))
    p_pos = (1 + n_le) / (len(d) + 1)
    return {"ci_lo": float(lo), "ci_hi": float(hi), "p_two": float(p_two), "p_pos": float(p_pos), "n_boot": int(len(d))}


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    q_sorted = ranked * len(pp) / np.arange(1, len(pp) + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    qq = np.empty(len(pp))
    qq[order] = q_sorted
    out[ok] = qq
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    holm = np.minimum(1.0, ranked * (len(pp) - np.arange(len(pp))))
    holm = np.maximum.accumulate(holm)
    hh = np.empty(len(pp))
    hh[order] = holm
    out[ok] = hh
    return out


# ---------------------------------------------------------------------------
# Aggregated bucket-slope specification + cluster bootstrap
# ---------------------------------------------------------------------------
class BucketSpec:
    """Aggregated logistic spec with bucket-specific slopes (reference=early if present)."""

    def __init__(self, df, cluster_col, bucket_col, price_col, y_col, pbin=400):
        d = df[[cluster_col, bucket_col, price_col, y_col]].dropna().copy()
        d[bucket_col] = d[bucket_col].astype(str)
        d[cluster_col] = d[cluster_col].astype(str)
        d["pbin"] = np.round(np.clip(pd.to_numeric(d[price_col], errors="coerce").values, 0.005, 0.995) * pbin).astype(int)
        d = d.dropna(subset=[y_col])
        d["yi"] = np.round(pd.to_numeric(d[y_col], errors="coerce").values).astype(int)
        self.scale = float(pbin)
        g = d.groupby([cluster_col, bucket_col, "pbin", "yi"], sort=False).size().reset_index(name="cnt")
        self.clusters = sorted(d[cluster_col].unique().tolist())
        cl_map = {c: i for i, c in enumerate(self.clusters)}
        cats = sorted(g[bucket_col].unique().tolist())
        if "early" in cats:
            ref = "early"
        else:
            ref = cats[0]
        others = [c for c in ["mid", "late"] if c in cats and c != ref] + [c for c in cats if c not in ("early", "mid", "late") and c != ref]
        self.ref = ref
        self.others = others
        self.cats = cats
        self.cl_code = g[cluster_col].map(cl_map).to_numpy(int)
        self.K = len(self.clusters)
        self.cnt = g["cnt"].to_numpy(float)
        x = logit_clip(g["pbin"].to_numpy(float) / self.scale)
        cols = [np.ones(len(g))]
        for c in others:
            cols.append((g[bucket_col].to_numpy() == c).astype(float))
        cols.append(x)
        for c in others:
            cols.append((g[bucket_col].to_numpy() == c).astype(float) * x)
        self.X = np.column_stack(cols)
        self.y = g["yi"].to_numpy(float)
        self.n_raw = int(len(d))
        self.n_days = int(d[cluster_col].nunique())
        self.n_tickers = int(d["ticker"].nunique()) if "ticker" in d.columns else None
        self.beta, self.converged = irls(self.X, self.y, self.cnt)

    def slopes_from_beta(self, beta):
        k = len(self.others)
        if k == 0:
            b_ref = beta[1]
            return {self.ref: b_ref}
        b_ref = beta[k + 1]
        out = {self.ref: b_ref}
        for i, c in enumerate(self.others):
            out[c] = b_ref + beta[k + 1 + 1 + i]
        return out

    def boot_betas(self, rng, B):
        betas = np.empty((B, self.X.shape[1]))
        conv = np.zeros(B, dtype=bool)
        for b in range(B):
            idx = rng.integers(0, self.K, size=self.K)
            mult = np.bincount(idx, minlength=self.K).astype(float)
            w = self.cnt * mult[self.cl_code]
            beta, c = irls(self.X, self.y, w)
            betas[b] = beta
            conv[b] = c
        return betas, conv

    def boot_betas_with_mult(self, mult):
        w = self.cnt * mult[self.cl_code]
        beta, _ = irls(self.X, self.y, w)
        return beta


class BucketLegCountSpec:
    """Bucket-specific slopes with a log(leg_count) interaction on the late gap."""

    def __init__(self, df, cluster_col, bucket_col, price_col, y_col, leg_col, pbin=400):
        d = df[[cluster_col, bucket_col, price_col, y_col, leg_col]].dropna().copy()
        d[bucket_col] = d[bucket_col].astype(str)
        d[cluster_col] = d[cluster_col].astype(str)
        d["pbin"] = np.round(np.clip(pd.to_numeric(d[price_col], errors="coerce").values, 0.005, 0.995) * pbin).astype(int)
        d["yi"] = np.round(pd.to_numeric(d[y_col], errors="coerce").values).astype(int)
        med = float(np.nanmedian(pd.to_numeric(d[leg_col], errors="coerce").values))
        d["z"] = np.log(np.clip(pd.to_numeric(d[leg_col], errors="coerce").values, 1.0, None) / med)
        self.scale = float(pbin)
        self.z_center = med
        g = d.groupby([cluster_col, bucket_col, "pbin", "yi"], sort=False).agg(cnt=("z", "size"), zmean=("z", "mean")).reset_index()
        self.clusters = sorted(d[cluster_col].unique().tolist())
        cl_map = {c: i for i, c in enumerate(self.clusters)}
        self.K = len(self.clusters)
        self.cl_code = g[cluster_col].map(cl_map).to_numpy(int)
        self.cnt = g["cnt"].to_numpy(float)
        x = logit_clip(g["pbin"].to_numpy(float) / self.scale)
        z = g["zmean"].to_numpy(float)
        late = (g[bucket_col].to_numpy() == "late").astype(float)
        mid = (g[bucket_col].to_numpy() == "mid").astype(float)
        # [1, mid, late, x, mid*x, late*x, z, z*x, late*z*x]
        self.X = np.column_stack([np.ones(len(g)), mid, late, x, mid * x, late * x, z, z * x, late * z * x])
        self.y = g["yi"].to_numpy(float)
        self.n_raw = int(len(d))
        self.n_days = int(d[cluster_col].nunique())
        self.beta, self.converged = irls(self.X, self.y, self.cnt)

    def boot_betas(self, rng, B):
        betas = np.empty((B, self.X.shape[1]))
        for b in range(B):
            idx = rng.integers(0, self.K, size=self.K)
            mult = np.bincount(idx, minlength=self.K).astype(float)
            w = self.cnt * mult[self.cl_code]
            beta, _ = irls(self.X, self.y, w)
            betas[b] = beta
        return betas


def gap_tests_from_betas(beta, betas, ref="early"):
    """Return signed and absolute miscalibration gap tests for late/mid vs early."""
    out = {}
    k = len(beta)

    def slopes(b):
        # design: [1, (mid?), (late?), x, ...interactions] handled by caller? not used here
        pass
    return out


def slopes_gaps_from_bucket_spec(spec: BucketSpec, betas=None):
    """Compute slope point/draw arrays for a BucketSpec."""
    def extract(b):
        b_ref = b[len(spec.others) + 1] if spec.others else b[1]
        out = {spec.ref: b_ref}
        for i, c in enumerate(spec.others):
            out[c] = b_ref + b[len(spec.others) + 2 + i]
        return out

    def finite_or_none(arr):
        return arr

    point = extract(spec.beta)
    if betas is None:
        return point, None
    draws = {c: np.empty(len(betas)) for c in point}
    for i in range(len(betas)):
        s = extract(betas[i])
        for c in draws:
            draws[c][i] = s[c]
    return point, draws


def bucket_gap_report(spec: BucketSpec, betas, seed=SEED, prefix=""):
    """Build the 6-test family (signed + abs miscalibration) for mid/late vs early."""
    point, draws = slopes_gaps_from_bucket_spec(spec, betas)
    ref = spec.ref
    tests = []
    contrasts = []
    if "late" in spec.cats and ref != "late":
        contrasts.append(("late_vs_" + ref, "late", ref))
    if "mid" in spec.cats and ref != "mid":
        contrasts.append(("mid_vs_" + ref, "mid", ref))
    if "late" in spec.cats and "mid" in spec.cats:
        contrasts.append(("late_vs_mid", "late", "mid"))
    for name, a, b in contrasts:
        d_signed = draws[a] - draws[b]
        est_signed = point[a] - point[b]
        r = ci_p(d_signed, 0.0)
        r["estimate"] = est_signed
        r["null"] = 0.0
        tests.append({"test": f"{prefix}slope_gap_signed|{name}", "definition": f"b_{a} - b_{b}", **{k: r[k] for k in ("estimate", "ci_lo", "ci_hi", "p_two", "p_pos")}})
        d_abs = np.abs(draws[a] - 1.0) - np.abs(draws[b] - 1.0)
        est_abs = abs(point[a] - 1.0) - abs(point[b] - 1.0)
        r2 = ci_p(d_abs, 0.0)
        r2["estimate"] = est_abs
        tests.append({"test": f"{prefix}miscal_gap_abs|{name}", "definition": f"|b_{a}-1| - |b_{b}-1|", **{k: r2[k] for k in ("estimate", "ci_lo", "ci_hi", "p_two", "p_pos")}})
    pv = [t["p_two"] for t in tests]
    q = bh_adjust(pv)
    h = holm_adjust(pv)
    for i, t in enumerate(tests):
        t["bh_q"] = float(q[i]) if np.isfinite(q[i]) else None
        t["holm_p"] = float(h[i]) if np.isfinite(h[i]) else None
    return point, tests


# ---------------------------------------------------------------------------
# Date-cluster bootstrap for losses and ROI
# ---------------------------------------------------------------------------
def date_codes(dates, clusters=None):
    s = pd.Series(dates).astype(str)
    if clusters is None:
        clusters = sorted(s.unique().tolist())
    mp = {c: i for i, c in enumerate(clusters)}
    return s.map(mp).to_numpy(int), clusters


def cluster_boot_mean(diff, dcode, K, B, seed, null=0.0):
    diff = np.asarray(diff, float)
    ok = np.isfinite(diff)
    diff, dcode = diff[ok], dcode[ok]
    if len(diff) == 0:
        return {"estimate": None, "ci_lo": None, "ci_hi": None, "p_two": None, "p_pos": None, "n_boot": 0}
    sums = np.bincount(dcode, weights=diff, minlength=K)
    cnts = np.bincount(dcode, minlength=K).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(B, K))
    num = sums[idx].sum(axis=1)
    den = cnts[idx].sum(axis=1)
    draws = np.where(den > 0, num / den, np.nan)
    r = ci_p(draws, null)
    r["estimate"] = float(np.sum(diff) / len(diff))
    return r


def cluster_boot_ratio(net, cost, dcode, K, B, seed, null=0.0):
    net = np.asarray(net, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(net) & np.isfinite(cost)
    net, cost, dcode = net[ok], cost[ok], dcode[ok]
    if len(net) == 0:
        return {"estimate": None, "ci_lo": None, "ci_hi": None, "p_two": None, "p_pos": None, "n_boot": 0, "n": 0}
    sn = np.bincount(dcode, weights=net, minlength=K)
    sc = np.bincount(dcode, weights=cost, minlength=K)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(B, K))
    num = sn[idx].sum(axis=1)
    den = sc[idx].sum(axis=1)
    draws = np.where(den > 1e-12, num / np.where(den > 1e-12, den, 1.0), np.nan)
    r = ci_p(draws, null)
    tot_c = float(np.sum(cost))
    r["estimate"] = float(np.sum(net) / tot_c) if tot_c > 0 else None
    r["n"] = int(len(net))
    return r


# ---------------------------------------------------------------------------
# Production calibration map
# ---------------------------------------------------------------------------
SERIES_KEY = {
    "KXNBAPTS": "nba:player_points",
    "KXNBAREB": "nba:player_rebounds",
    "KXNBAAST": "nba:player_assists",
    "KXNBA3PT": "nba:player_threes",
    "KXNHLPTS": "nhl:player_points",
}


def apply_prod_map(p, keys, calib):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    out = p.copy()
    for i, key in enumerate(keys):
        ent = calib.get("markets", {}).get(key) if key else None
        if not ent:
            continue
        if ent.get("gate_passed") and str(ent.get("selected_method")) == "platt":
            z = float(ent.get("intercept", 0.0)) + float(ent.get("slope", 1.0)) * logit_clip(p[i])
            out[i] = float(expit(z))
    return out


# ---------------------------------------------------------------------------
# F3 (Dec-2026 real Kalshi asks)
# ---------------------------------------------------------------------------
def analyze_f3(calib):
    log("loading f3 panel ...")
    df = pd.read_parquet(in_path("f3_selected.parquet"))
    df = df[df["bucket"].isin(["early", "mid", "late"])].copy()
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df = df[df["y"].notna()].copy()
    df["ticker_y"] = df["y"]
    df["hit"] = np.where(df["side"].eq("yes"), df["y"], 1.0 - df["y"])
    # calibration/ROI target is the side outcome (1 = the quoted side wins)
    df["y"] = df["hit"]
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["mid"] = pd.to_numeric(df["mid"], errors="coerce")
    df = df[np.isfinite(df["ask"]) & np.isfinite(df["mid"]) & (df["ask"] > 0) & (df["ask"] < 1)].copy()
    df["fee"] = fee_ceil(df["ask"].values)
    df["market_key"] = df["series"].map(SERIES_KEY)
    df["ask"] = df["ask"].round(4)
    df["mid"] = df["mid"].round(4)
    log(f"F3 rows={len(df)}, tickers={df['ticker'].nunique()}, dates={df['slate_date'].nunique()}, "
        f"buckets={df['bucket'].value_counts().to_dict()}")

    dates = sorted(df["slate_date"].unique().tolist())
    MIN_TRAIN = 5
    BLOCK = 4
    folds = []
    oos_parts = []
    fold_slopes = []
    for start in range(MIN_TRAIN, len(dates), BLOCK):
        test_dates = dates[start:start + BLOCK]
        if not test_dates:
            break
        train_dates = dates[:start]
        test_min = min(test_dates)
        tr = df[df["slate_date"].isin(train_dates)].copy()
        te = df[df["slate_date"].isin(test_dates)].copy()
        if len(tr) < 200 or len(te) < 50:
            continue
        # fit global + per-bucket calibration on train (ask and mid)
        def fit_one(sub, price_col):
            x = logit_clip(sub[price_col].values)
            X = np.column_stack([np.ones(len(sub)), x])
            beta, _ = irls(X, sub["y"].values.astype(float), np.ones(len(sub)))
            return beta

        def fit_buckets(sub, price_col):
            out = {}
            for b in ["early", "mid", "late"]:
                s = sub[sub["bucket"] == b]
                if len(s) >= 100 and s["y"].nunique() >= 2:
                    out[b] = fit_one(s, price_col)
                else:
                    out[b] = None
            return out

        g_ask = fit_one(tr, "ask")
        g_mid = fit_one(tr, "mid")
        b_ask = fit_buckets(tr, "ask")
        b_mid = fit_buckets(tr, "mid")
        # test predictions
        x_ask = logit_clip(te["ask"].values)
        x_mid = logit_clip(te["mid"].values)
        p_g_ask = expit(g_ask[0] + g_ask[1] * x_ask)
        p_g_mid = expit(g_mid[0] + g_mid[1] * x_mid)
        p_b_ask = np.empty(len(te))
        p_b_mid = np.empty(len(te))
        for i, (b, xa, xm) in enumerate(zip(te["bucket"].values, x_ask, x_mid)):
            ba = b_ask.get(b)
            if ba is None:
                ba = g_ask
            bm = b_mid.get(b)
            if bm is None:
                bm = g_mid
            p_b_ask[i] = float(expit(ba[0] + ba[1] * xa))
            p_b_mid[i] = float(expit(bm[0] + bm[1] * xm))
        te["p_raw_ask"] = te["ask"].values
        te["p_raw_mid"] = te["mid"].values
        te["p_global_ask"] = p_g_ask
        te["p_bucket_ask"] = p_b_ask
        te["p_global_mid"] = p_g_mid
        te["p_bucket_mid"] = p_b_mid
        te["p_prod_ask"] = apply_prod_map(te["ask"].values, te["market_key"].values, calib)
        te["p_prod_mid"] = apply_prod_map(te["mid"].values, te["market_key"].values, calib)
        te["fold"] = len(folds)
        oos_parts.append(te)
        # training-fit slopes per bucket
        def slope_of(beta):
            return float(beta[1]) if beta is not None else None
        fold_slopes.append({
            "fold": len(folds),
            "train_dates": [train_dates[0], train_dates[-1]],
            "train_n": int(len(tr)),
            "test_dates": [test_dates[0], test_dates[-1]],
            "test_n": int(len(te)),
            "train_slopes_ask": {
                "global": slope_of(g_ask),
                **{b: slope_of(b_ask.get(b)) for b in ["early", "mid", "late"]},
            },
            "train_slopes_mid": {
                "global": slope_of(g_mid),
                **{b: slope_of(b_mid.get(b)) for b in ["early", "mid", "late"]},
            },
        })
        folds.append({"train_dates": train_dates, "test_dates": test_dates})
    oos = pd.concat(oos_parts, ignore_index=True)
    oos_dates = sorted(oos["slate_date"].unique().tolist())
    log(f"F3 OOS folds={len(folds)}, rows={len(oos)}, test dates={len(oos_dates)}")

    # ---------- OOS calibration slope gaps (pooled held-out legs) ----------
    log("F3 OOS slope-gap interaction models + bootstrap ...")
    rng = np.random.default_rng(SEED)
    spec_ask = BucketSpec(oos, "slate_date", "bucket", "ask", "y")
    betas_ask, conv_ask = spec_ask.boot_betas(rng, B)
    point_ask, tests_ask = bucket_gap_report(spec_ask, betas_ask, prefix="f3_ask|")
    # mid sensitivity (B=500)
    spec_mid = BucketSpec(oos, "slate_date", "bucket", "mid", "y")
    betas_mid, conv_mid = spec_mid.boot_betas(rng, B // 2)
    point_mid, tests_mid = bucket_gap_report(spec_mid, betas_mid, prefix="f3_mid|")
    # yes-only ask sensitivity (one side per leg)
    oos_yes = oos[oos["side"].eq("yes")]
    spec_yes = BucketSpec(oos_yes, "slate_date", "bucket", "ask", "y")
    betas_yes, conv_yes = spec_yes.boot_betas(rng, B // 2)
    point_yes, tests_yes = bucket_gap_report(spec_yes, betas_yes, prefix="f3_ask_yes_only|")

    # Descriptive OOS bucket table
    desc = []
    for b in ["early", "mid", "late"]:
        s = oos[oos["bucket"] == b]
        desc.append({
            "bucket": b, "n": int(len(s)), "tickers": int(s["ticker"].nunique()),
            "dates": int(s["slate_date"].nunique()),
            "mean_mtt": float(s["minutes_to_tip"].mean()),
            "mean_ask": float(s["ask"].mean()), "mean_mid": float(s["mid"].mean()),
            "hit_rate": float(s["hit"].mean()), "y_mean": float(s["y"].mean()),
            "mean_ask_minus_y": float((s["ask"] - s["y"]).mean()),
            "mean_mid_minus_y": float((s["mid"] - s["y"]).mean()),
        })

    # ---------- OOS Brier / log-loss ----------
    log("F3 OOS Brier/log-loss deltas ...")
    yv = oos["y"].values.astype(float)
    dcode, dclusters = date_codes(oos["slate_date"].values)
    K = len(dclusters)

    def losses(p):
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        return (p - yv) ** 2, -(yv * np.log(p) + (1 - yv) * np.log(1 - p))

    loss_cols = {
        "ask_raw": oos["ask"].values,
        "ask_global": oos["p_global_ask"].values,
        "ask_bucket": oos["p_bucket_ask"].values,
        "ask_prod": oos["p_prod_ask"].values,
        "mid_raw": oos["mid"].values,
        "mid_bucket": oos["p_bucket_mid"].values,
        "mid_prod": oos["p_prod_mid"].values,
        "mid_global": oos["p_global_mid"].values,
    }
    loss_metrics = {k: losses(v) for k, v in loss_cols.items()}
    brier_tab = {}
    for k, (br, ll) in loss_metrics.items():
        brier_tab[k] = {"brier": float(np.mean(br)), "logloss": float(np.mean(ll)), "n": int(len(br))}
    brier_deltas = []

    def add_loss_delta(name, a, b, metric_idx=0):
        (bra, lla), (brb, llb) = loss_metrics[a], loss_metrics[b]
        diff = (bra - brb) if metric_idx == 0 else (lla - llb)
        r = cluster_boot_mean(diff, dcode, K, B, SEED + 17 + len(brier_deltas), 0.0)
        brier_deltas.append({
            "comparison": f"{a}_minus_{b}",
            "metric": "brier" if metric_idx == 0 else "logloss",
            "estimate": r["estimate"], "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"],
            "p_two": r["p_two"], "p_pos": r["p_pos"], "n": int(len(diff)), "n_days": K,
            "better": bool(r["estimate"] is not None and r["estimate"] < 0),
        })

    for a, b in [("ask_bucket", "ask_raw"), ("ask_bucket", "ask_prod"), ("ask_prod", "ask_raw"),
                 ("ask_global", "ask_raw"), ("ask_bucket", "ask_global"),
                 ("mid_bucket", "mid_raw"), ("mid_prod", "mid_raw"), ("mid_bucket", "mid_prod")]:
        add_loss_delta("", a, b, 0)
        add_loss_delta("", a, b, 1)

    # ---------- ROI ----------
    log("F3 OOS ROI tables + bootstrap ...")
    def roi_block(sub, label, h=0.0):
        if len(sub) == 0:
            return {"label": label, "n": 0, "n_days": 0, "hit_rate": None, "mean_ask": None,
                    "roi_gross": None, "roi_gross_ci": [None, None],
                    "roi_fee": None, "roi_fee_ci": [None, None],
                    "roi_fee_p_pos": None, "roi_fee_p_two": None, "haircut": h}
        ask = sub["ask"].values
        fee = sub["fee"].values
        hit = sub["hit"].values.astype(float)
        net_g = hit - ask
        cost_g = ask
        net = hit - ask - fee - h
        cost = ask + fee + h
        dc, clust = date_codes(sub["slate_date"].values, dclusters)
        rg = cluster_boot_ratio(net_g, cost_g, dc, K, B, SEED + 101)
        rf = cluster_boot_ratio(net, cost, dc, K, B, SEED + 102)
        return {
            "label": label, "n": int(len(sub)), "n_days": int(sub["slate_date"].nunique()),
            "hit_rate": float(hit.mean()), "mean_ask": float(ask.mean()),
            "roi_gross": rg["estimate"], "roi_gross_ci": [rg["ci_lo"], rg["ci_hi"]],
            "roi_fee": rf["estimate"], "roi_fee_ci": [rf["ci_lo"], rf["ci_hi"]],
            "roi_fee_p_pos": rf["p_pos"], "roi_fee_p_two": rf["p_two"], "haircut": h,
        }

    roi_tables = {"all_leg": [], "selected_bucket_h0": [], "selected_bucket_h1c": [],
                  "selected_prod_h0": [], "selected_prod_h1c": [],
                  "selected_rawedge_h0": [], "selected_rawedge_h1c": [],
                  "selected_prod_rawedge_h0": [], "selected_prod_rawedge_h1c": [],
                  "overall": []}
    for b in ["early", "mid", "late"]:
        s = oos[oos["bucket"] == b]
        roi_tables["all_leg"].append(roi_block(s, f"all_leg|{b}", 0.0))
        # bucket-calibrated selection: edge > 0 after fee+haircut
        for h, key in [(0.0, "selected_bucket_h0"), (0.01, "selected_bucket_h1c")]:
            sel = s[(s["p_bucket_ask"].values - s["ask"].values - s["fee"].values - h) > 0]
            roi_tables[key].append(roi_block(sel, f"{key}|{b}", h))
        for h, key in [(0.0, "selected_prod_h0"), (0.01, "selected_prod_h1c")]:
            sel = s[(s["p_prod_ask"].values - s["ask"].values - s["fee"].values - h) > 0]
            roi_tables[key].append(roi_block(sel, f"{key}|{b}", h))
        # raw positive-edge selections (p_cal > ask before fee), then fee/haircut survival
        sel_b = s[s["p_bucket_ask"].values > s["ask"].values]
        for h, key in [(0.0, "selected_rawedge_h0"), (0.01, "selected_rawedge_h1c")]:
            roi_tables[key].append(roi_block(sel_b, f"{key}|{b}", h))
        sel_p = s[s["p_prod_ask"].values > s["ask"].values]
        for h, key in [(0.0, "selected_prod_rawedge_h0"), (0.01, "selected_prod_rawedge_h1c")]:
            roi_tables[key].append(roi_block(sel_p, f"{key}|{b}", h))
    roi_tables["all_leg"].append(roi_block(oos, "all_leg|ALL", 0.0))
    roi_tables["overall"].append(roi_block(oos, "all_f3", 0.0))
    for h, key in [(0.0, "selected_bucket_h0"), (0.01, "selected_bucket_h1c")]:
        sel = oos[(oos["p_bucket_ask"].values - oos["ask"].values - oos["fee"].values - h) > 0]
        roi_tables["overall"].append(roi_block(sel, f"{key}|ALL", h))
    # BH across 6 selected bucket ROI tests (2 haircut levels x 3 buckets)
    pv = []
    for key in ["selected_bucket_h0", "selected_bucket_h1c"]:
        for row in roi_tables[key]:
            pv.append(row.get("roi_fee_p_two"))
    q = bh_adjust(pv)
    i = 0
    for key in ["selected_bucket_h0", "selected_bucket_h1c"]:
        for row in roi_tables[key]:
            row["bh_q_two"] = float(q[i]) if i < len(q) and np.isfinite(q[i]) else None
            i += 1

    # ---------- Fee / RFQ haircut survival summary ----------
    surv = []
    for b in ["early", "mid", "late"]:
        s = oos[oos["bucket"] == b]
        surv.append({
            "bucket": b, "n": int(len(s)),
            "all_roi_gross": roi_block(s, b, 0.0)["roi_gross"],
            "all_roi_fee": roi_block(s, b, 0.0)["roi_fee"],
            "all_roi_fee_1c": roi_block(s, b, 0.01)["roi_fee"],
            "n_selected_fee": int(((s["p_bucket_ask"].values - s["ask"].values - s["fee"].values) > 0).sum()),
            "n_selected_fee_1c": int(((s["p_bucket_ask"].values - s["ask"].values - s["fee"].values - 0.01) > 0).sum()),
        })

    # ---------- Leg-count (multi-leg ticket) analysis ----------
    log("F3 leg-count interaction tests ...")
    cov_mask = oos["legs_med"].notna()
    cov = oos[cov_mask].copy()
    uncov = oos[~cov_mask].copy()
    leg_res = {
        "coverage": {
            "covered_rows": int(len(cov)), "uncovered_rows": int(len(uncov)),
            "covered_tickers": int(cov["ticker"].nunique()),
            "covered_dates": int(cov["slate_date"].nunique()),
            "covered_by_bucket": {k: int(v) for k, v in cov.groupby("bucket").size().items()},
            "note": "covered = ticker appears in data/real_kalshi_combos.jsonl ticket legs lists (all multi-leg, n>=2); uncovered is not proven single-leg.",
        }
    }
    leg_tests = []

    def get_test(tests, name):
        for t in tests:
            if str(t.get("test", "")).endswith(name):
                return t
        return None

    if len(cov) >= 200 and cov["bucket"].nunique() >= 2:
        oos_clusters = sorted(oos["slate_date"].unique().tolist())
        cl_map = {c: i for i, c in enumerate(oos_clusters)}
        Kc = len(oos_clusters)

        class SubSpec(BucketSpec):
            pass

        # build specs with the same cluster list for joint bootstrap
        def make_spec_with_clusters(sub, pbin=400):
            sp = BucketSpec(sub, "slate_date", "bucket", "ask", "y", pbin=pbin)
            # remap clusters to oos_clusters
            sp2 = BucketSpec.__new__(BucketSpec)
            sp2.scale = sp.scale
            sp2.ref = sp.ref
            sp2.others = sp.others
            sp2.cats = sp.cats
            # map old cluster codes via Self clusters strings
            old_to_new = np.array([cl_map[c] for c in sp.clusters], int)
            sp2.clusters = oos_clusters
            sp2.K = Kc
            sp2.cl_code = old_to_new[sp.cl_code]
            sp2.cnt = sp.cnt
            sp2.X = sp.X
            sp2.y = sp.y
            sp2.n_raw = sp.n_raw
            sp2.n_days = sp.n_days
            sp2.beta = sp.beta
            sp2.converged = sp.converged
            return sp2

        sp_cov = make_spec_with_clusters(cov)
        sp_unc = make_spec_with_clusters(uncov) if len(uncov) >= 200 else None
        rng2 = np.random.default_rng(SEED + 200)
        betas_cov = np.empty((B, sp_cov.X.shape[1]))
        betas_unc = np.empty((B, sp_unc.X.shape[1])) if sp_unc is not None else None
        for b in range(B):
            idx = rng2.integers(0, Kc, size=Kc)
            mult = np.bincount(idx, minlength=Kc).astype(float)
            betas_cov[b] = sp_cov.boot_betas_with_mult(mult)
            if sp_unc is not None:
                betas_unc[b] = sp_unc.boot_betas_with_mult(mult)
        point_cov, tests_cov = bucket_gap_report(sp_cov, betas_cov, prefix="f3_legs_covered|")
        # extract late-vs-early signed gap from tests_cov
        t_cov = get_test(tests_cov, "slope_gap_signed|late_vs_early") or {}
        rec = {k: t_cov.get(k) for k in ("estimate", "ci_lo", "ci_hi", "p_two", "p_pos")}
        rec.update({"test": "covered_late_gap>0", "definition": "b_late-b_early within multi-leg ticket coverage"})
        leg_tests.append(rec)
        if sp_unc is not None:
            point_unc, tests_unc = bucket_gap_report(sp_unc, betas_unc, prefix="f3_legs_uncovered|")
            # joint diff of late gaps
            def late_gap_draws(sp, betas):
                k = len(sp.others)
                b_ref = betas[:, k + 1]
                b_late = b_ref + betas[:, k + 1 + 1 + sp.others.index("late")]
                return b_late - b_ref
            try:
                g_c = late_gap_draws(sp_cov, betas_cov)
                g_u = late_gap_draws(sp_unc, betas_unc)
                d = g_c - g_u
                r = ci_p(d, 0.0)
                r["estimate"] = float((point_cov["late"] - point_cov[sp_cov.ref]) - (point_unc["late"] - point_unc[sp_unc.ref]))
                leg_tests.append({"test": "diff_gap_covered_minus_uncovered>0", "definition": "late gap covered - late gap uncovered (not single-leg)", **{k: r[k] for k in ("estimate", "ci_lo", "ci_hi", "p_two", "p_pos")}})
            except Exception as e:
                leg_tests.append({"test": "diff_gap_covered_minus_uncovered>0", "status": f"skipped:{e}"})
        # high vs low leg count within covered
        med_legs = float(np.nanmedian(cov["legs_med"].values))
        hi = cov[cov["legs_med"] >= med_legs]
        lo = cov[cov["legs_med"] < med_legs]
        sp_hi = make_spec_with_clusters(hi) if len(hi) >= 100 and hi["bucket"].nunique() >= 2 else None
        sp_lo = make_spec_with_clusters(lo) if len(lo) >= 100 and lo["bucket"].nunique() >= 2 else None
        if sp_hi is not None and sp_lo is not None:
            rng3 = np.random.default_rng(SEED + 201)
            bh = np.empty((B, sp_hi.X.shape[1]))
            bl = np.empty((B, sp_lo.X.shape[1]))
            for b in range(B):
                idx = rng3.integers(0, Kc, size=Kc)
                mult = np.bincount(idx, minlength=Kc).astype(float)
                bh[b] = sp_hi.boot_betas_with_mult(mult)
                bl[b] = sp_lo.boot_betas_with_mult(mult)
            ph = slopes_gaps_from_bucket_spec(sp_hi, None)[0]
            pl = slopes_gaps_from_bucket_spec(sp_lo, None)[0]
            try:
                def lg(sp, betas):
                    k = len(sp.others)
                    b_ref = betas[:, k + 1]
                    b_late = b_ref + betas[:, k + 1 + 1 + sp.others.index("late")]
                    return b_late - b_ref
                d = lg(sp_hi, bh) - lg(sp_lo, bl)
                r = ci_p(d, 0.0)
                r["estimate"] = float((ph["late"] - ph[sp_hi.ref]) - (pl["late"] - pl[sp_lo.ref]))
                leg_tests.append({"test": "diff_gap_high_minus_low_legcount>0", "definition": f"late gap legs>={med_legs:.1f} minus legs<{med_legs:.1f}", **{k: r[k] for k in ("estimate", "ci_lo", "ci_hi", "p_two", "p_pos")}})
            except Exception as e:
                leg_tests.append({"test": "diff_gap_high_minus_low_legcount>0", "status": f"skipped:{e}"})
        # continuous log-legcount interaction on late gap
        sp_lc = BucketLegCountSpec(cov, "slate_date", "bucket", "ask", "y", "legs_med")
        # remap clusters to common for bootstrap
        old_to_new = np.array([cl_map[c] for c in sp_lc.clusters], int)
        betas_lc = np.empty((B, sp_lc.X.shape[1]))
        rng4 = np.random.default_rng(SEED + 202)
        for b in range(B):
            idx = rng4.integers(0, Kc, size=Kc)
            mult = np.bincount(idx, minlength=Kc).astype(float)
            w = sp_lc.cnt * mult[old_to_new[sp_lc.cl_code]]
            beta, _ = irls(sp_lc.X, sp_lc.y, w)
            betas_lc[b] = beta
        # coefficient index 8 = late*z*x (change in late gap per log unit leg count)
        coef_i = 8
        r = ci_p(betas_lc[:, coef_i], 0.0)
        r["estimate"] = float(sp_lc.beta[coef_i])
        r["per_doubling"] = float(sp_lc.beta[coef_i] * np.log(2))
        leg_tests.append({"test": "continuous_late_gap_x_log_legcount>0", "definition": "change in late slope gap per 1 log unit leg count (z=log(legs/median))", **{k: r[k] for k in ("estimate", "ci_lo", "ci_hi", "p_two", "p_pos", "per_doubling")}})
    # BH over confirmatory leg-count tests
    pv = [t.get("p_two") for t in leg_tests]
    q = bh_adjust(pv)
    h = holm_adjust(pv)
    for i, t in enumerate(leg_tests):
        t["bh_q"] = float(q[i]) if i < len(q) and np.isfinite(q[i]) else None
        t["holm_p"] = float(h[i]) if i < len(h) and np.isfinite(h[i]) else None
    # descriptive leg-count bins
    leg_bins = []
    if len(cov) > 0:
        bins = [(2, 20, "2-19"), (20, 40, "20-39"), (40, 70, "40-69"), (70, 10000, "70+")]
        for lo, hi_, lab in bins:
            sub = cov[(cov["legs_med"] >= lo) & (cov["legs_med"] < hi_)]
            row = {"bin": lab, "n": int(len(sub)), "tickers": int(sub["ticker"].nunique()),
                   "dates": int(sub["slate_date"].nunique()),
                   "by_bucket": {k: int(v) for k, v in sub.groupby("bucket").size().items()}}
            if len(sub) >= 100 and sub["bucket"].nunique() >= 2:
                try:
                    spb = BucketSpec(sub, "slate_date", "bucket", "ask", "y")
                    if "late" in spb.cats and spb.ref == "early":
                        bsd, _ = spb.boot_betas(np.random.default_rng(SEED + 300 + lo), B // 2)
                        pb, tests_b = bucket_gap_report(spb, bsd, prefix=f"legbin_{lab}|")
                        t = get_test(tests_b, "slope_gap_signed|late_vs_early")
                        row.update({"late_gap": (t or {}).get("estimate"), "ci": [(t or {}).get("ci_lo"), (t or {}).get("ci_hi")],
                                    "p_two": (t or {}).get("p_two"), "slopes": pb})
                except Exception as e:
                    row["status"] = f"skipped:{e}"
            leg_bins.append(row)
    leg_res["tests"] = leg_tests
    leg_res["bins"] = leg_bins

    # ---------- Full-window descriptive slopes (not verdict) ----------
    full_point = {}
    for price_col in ["ask", "mid"]:
        try:
            spf = BucketSpec(df, "slate_date", "bucket", price_col, "y")
            full_point[price_col] = spf.slopes_from_beta(spf.beta)
        except Exception as e:
            full_point[price_col] = {"error": str(e)}

    return {
        "coverage": {
            "n_rows": int(len(df)), "n_tickers": int(df["ticker"].nunique()),
            "n_dates": int(df["slate_date"].nunique()),
            "date_min": str(df["slate_date"].min()), "date_max": str(df["slate_date"].max()),
            "rows_by_bucket": {k: int(v) for k, v in df["bucket"].value_counts().items()},
            "tickers_by_bucket": {k: int(v) for k, v in df.groupby("bucket")["ticker"].nunique().items()},
            "rows_by_sport": {k: int(v) for k, v in df["sport"].value_counts().items()},
            "rows_by_series": {k: int(v) for k, v in df["series"].value_counts().items()},
            "n_oos_folds": len(folds), "n_oos_rows": int(len(oos)),
            "n_oos_dates": int(len(oos_dates)),
            "n_oos_tickers": int(oos["ticker"].nunique()),
        },
        "folds": fold_slopes,
        "oos_desc": desc,
        "oos_slopes_ask": {"slopes": point_ask, "tests": tests_ask, "n": spec_ask.n_raw, "n_days": spec_ask.n_days,
                           "n_boot": int(conv_ask.sum()), "pbin": 1.0 / spec_ask.scale},
        "oos_slopes_mid": {"slopes": point_mid, "tests": tests_mid, "n": spec_mid.n_raw, "n_days": spec_mid.n_days,
                           "n_boot": int(conv_mid.sum()), "pbin": 1.0 / spec_mid.scale},
        "oos_slopes_ask_yes_only": {"slopes": point_yes, "tests": tests_yes, "n": spec_yes.n_raw, "n_days": spec_yes.n_days,
                                    "n_boot": int(conv_yes.sum()), "pbin": 1.0 / spec_yes.scale},
        "full_window_descriptive_slopes": full_point,
        "brier_logloss": {"metrics": brier_tab, "deltas": brier_deltas},
        "roi": roi_tables,
        "fee_haircut_survival": surv,
        "leg_count": leg_res,
    }


# ---------------------------------------------------------------------------
# Multi-season real-vig consensus panel
# ---------------------------------------------------------------------------
def analyze_multi():
    log("loading multi-season panel ...")
    m = pd.read_parquet(in_path("multi_selected.parquet"))
    m["y"] = pd.to_numeric(m["y"], errors="coerce")
    m["p"] = pd.to_numeric(m["p"], errors="coerce")
    m = m[m["y"].notna() & np.isfinite(m["p"]) & (m["p"] > 0) & (m["p"] < 1)].copy()
    m = m[~m["date"].astype(str).isin(NOV_EXCL)].copy()
    m_all_counts = {f"{s}|{b}": int(n) for (s, b), n in m.groupby(["season", "bucket"]).size().items()}
    n_mid_total = int((m["bucket"] == "mid").sum())
    # Mid bucket is severely under-covered in the multi-season book snapshot export
    # (n<50 in every test season); exclude from confirmatory bucket-gap tests.
    m = m[m["bucket"].isin(["early", "late"])].copy()
    log(f"multi rows={len(m)}, dates={m['date'].nunique()}, seasons={m['season'].value_counts().to_dict()}")

    folds_def = [
        (["2023-24", "2024-25"], "2025-26"),
        (["2023-24", "2024-25", "2025-26"], "2026-27"),
    ]
    folds = []
    oos_parts = []
    fold_slopes = []
    for fi, (train_seasons, test_season) in enumerate(folds_def):
        tr = m[m["season"].isin(train_seasons)].copy()
        te = m[m["season"].eq(test_season)].copy()
        if len(tr) < 100 or len(te) < 50:
            continue

        def fit_one(sub):
            x = logit_clip(sub["p"].values)
            beta, _ = irls(np.column_stack([np.ones(len(sub)), x]), sub["y"].values.astype(float), np.ones(len(sub)))
            return beta

        g = fit_one(tr)
        bs = {}
        for b in ["early", "mid", "late"]:
            s = tr[tr["bucket"] == b]
            bs[b] = fit_one(s) if len(s) >= 100 and s["y"].nunique() >= 2 else None
        xt = logit_clip(te["p"].values)
        te["p_raw"] = te["p"].values
        te["p_global"] = expit(g[0] + g[1] * xt)
        p_b = np.empty(len(te))
        for i, (b, xv) in enumerate(zip(te["bucket"].values, xt)):
            bb = bs.get(b)
            if bb is None:
                bb = g
            p_b[i] = float(expit(bb[0] + bb[1] * xv))
        te["p_bucket"] = p_b
        te["fold"] = fi
        oos_parts.append(te)
        fold_slopes.append({
            "fold": fi, "train_seasons": train_seasons, "test_season": test_season,
            "train_n": int(len(tr)), "test_n": int(len(te)),
            "train_slopes": {"global": float(g[1]), **{b: (float(bs[b][1]) if bs.get(b) is not None else None) for b in ["early", "mid", "late"]}},
            "test_dates": int(te["date"].nunique()),
            "test_by_bucket": {k: int(v) for k, v in te["bucket"].value_counts().items()},
        })
    oos = pd.concat(oos_parts, ignore_index=True)
    oos_dates = sorted(oos["date"].astype(str).unique().tolist())
    log(f"multi OOS folds={len(folds_def)}, rows={len(oos)}, dates={len(oos_dates)}")

    # OOS slope gaps (over-side fair consensus price)
    log("multi OOS slope gaps + bootstrap ...")
    rng = np.random.default_rng(SEED + 1)
    # cluster by sport|date to keep cross-sport date clusters separate? use date
    spec = BucketSpec(oos, "date", "bucket", "p", "y", pbin=400)
    betas, conv = spec.boot_betas(rng, B)
    point, tests = bucket_gap_report(spec, betas, prefix="multi_")

    # per-sport OOS late gap descriptive
    by_sport = []
    for sp, sub in oos.groupby("sport"):
        row = {"sport": sp, "n": int(len(sub)), "dates": int(sub["date"].nunique()),
               "by_bucket": {k: int(v) for k, v in sub["bucket"].value_counts().items()}}
        if sub["bucket"].nunique() >= 2 and len(sub) >= 200:
            try:
                spsp = BucketSpec(sub, "date", "bucket", "p", "y", pbin=400)
                if "late" in spsp.cats and spsp.ref == "early":
                    bsps, _ = spsp.boot_betas(np.random.default_rng(SEED + 50 + len(by_sport)), B // 2)
                    pb, tb = bucket_gap_report(spsp, bsps, prefix=f"multi_{sp}|")
                    t = next((x for x in tb if x["test"].endswith("slope_gap_signed|late_vs_early")), None)
                    row.update({"slopes": pb, "late_gap": (t or {}).get("estimate"),
                                "ci": [(t or {}).get("ci_lo"), (t or {}).get("ci_hi")], "p_two": (t or {}).get("p_two")})
            except Exception as e:
                row["status"] = f"skipped:{e}"
        by_sport.append(row)

    # descriptive OOS by bucket
    desc = []
    for b in ["early", "mid", "late"]:
        s = oos[oos["bucket"] == b]
        desc.append({
            "bucket": b, "n": int(len(s)), "dates": int(s["date"].nunique()),
            "mean_mtt": float(s["mtt"].mean()), "mean_p": float(s["p"].mean()),
            "hit_rate": float(s["y"].mean()), "mean_p_minus_y": float((s["p"] - s["y"]).mean()),
        })

    # OOS Brier / log-loss deltas
    yv = oos["y"].values.astype(float)
    dcode, dclusters = date_codes(oos["date"].values)
    K = len(dclusters)

    def losses(p):
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        return (p - yv) ** 2, -(yv * np.log(p) + (1 - yv) * np.log(1 - p))

    lm = {k: losses(oos[v].values) for k, v in [("raw", "p_raw"), ("global", "p_global"), ("bucket", "p_bucket")]}
    btab = {k: {"brier": float(np.mean(br)), "logloss": float(np.mean(ll)), "n": int(len(br))} for k, (br, ll) in lm.items()}
    bd = []
    for a, b in [("bucket", "raw"), ("bucket", "global"), ("global", "raw")]:
        for mi, met in [(0, "brier"), (1, "logloss")]:
            diff = lm[a][mi] - lm[b][mi]
            r = cluster_boot_mean(diff, dcode, K, B, SEED + 500 + len(bd), 0.0)
            bd.append({"comparison": f"{a}_minus_{b}", "metric": met,
                       "estimate": r["estimate"], "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"],
                       "p_two": r["p_two"], "p_pos": r["p_pos"], "n": int(len(diff)), "n_days": K,
                       "better": bool(r["estimate"] is not None and r["estimate"] < 0)})

    return {
        "coverage": {
            "n_rows": int(len(m)), "n_dates": int(m["date"].nunique()),
            "date_min": str(m["date"].min()), "date_max": str(m["date"].max()),
            "rows_by_season_bucket": {f"{s}|{b}": int(n) for (s, b), n in m.groupby(["season", "bucket"]).size().items()},
            "rows_by_season_bucket_before_mid_excl": m_all_counts,
            "mid_bucket_total_rows_excluded_under_50": n_mid_total,
            "rows_by_sport": {k: int(v) for k, v in m["sport"].value_counts().items()},
        },
        "folds": fold_slopes,
        "oos_coverage": {"n_rows": int(len(oos)), "n_dates": len(oos_dates),
                         "n_sports": int(oos["sport"].nunique()),
                         "by_season_bucket": {f"{s}|{b}": int(n) for (s, b), n in oos.groupby(["season", "bucket"]).size().items()}},
        "oos_desc": desc,
        "oos_slopes": {"slopes": point, "tests": tests, "n": spec.n_raw, "n_days": spec.n_days,
                       "n_boot": int(conv.sum()), "pbin": 1.0 / spec.scale},
        "by_sport": by_sport,
        "brier_logloss": {"metrics": btab, "deltas": bd},
    }


def main():
    calib = json.load(open(in_path("parlay_calib_v1.json")))
    res = {
        "study_id": "DISC-011",
        "seed": SEED,
        "bootstrap_B": B,
        "taker_fee_rate": TAKER_RATE,
        "filters": {"spread_max": SPREAD_MAX, "excluded_dates": sorted(NOV_EXCL), "logit_clip": 0.005},
        "f3": analyze_f3(calib),
        "multi": analyze_multi(),
    }
    res = sanitize(res)
    out_path = OUT_DIR / "results_disc011.json"
    with open(out_path, "w") as fh:
        json.dump(res, fh, indent=2)
    log(f"wrote {out_path} ({out_path.stat().st_size/1e3:.1f} KB)")

    # concise printed summary
    f3 = res["f3"]
    log("F3 OOS ask slopes: " + json.dumps(f3["oos_slopes_ask"]["slopes"]))
    for t in f3["oos_slopes_ask"]["tests"]:
        log(f"  {t['test']}: est={t['estimate']} ci=[{t['ci_lo']},{t['ci_hi']}] p={t['p_two']} q={t['bh_q']}")
    log("MULTI OOS slopes: " + json.dumps(res["multi"]["oos_slopes"]["slopes"]))
    for t in res["multi"]["oos_slopes"]["tests"]:
        log(f"  {t['test']}: est={t['estimate']} ci=[{t['ci_lo']},{t['ci_hi']}] p={t['p_two']} q={t['bh_q']}")
    log("done")


if __name__ == "__main__":
    main()
