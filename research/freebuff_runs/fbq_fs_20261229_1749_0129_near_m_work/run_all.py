#!/usr/bin/env python3
"""FBQ-FS-20261229-1749-0129 near_m — NBA near-miss line inversion (fresh replication, F3 through 2026-12-26).

For lines that barely missed (losing by the minimum 0.5 unit on half-point NBA player
prop main lines), evaluate the inverse side, measure whether inverse-side selection would
have hit, and test whether it is predictable pregame. Extends the prior-game gap rule with
last-2-game gap, repeat near-miss streak, +/-1.5 gap, injury-status, and team pace /
opponent-allowed features.

Research only. Read-only derived inputs; no databases opened; no bets/APIs; no git changes.
Designed for Agent37 Tier 2 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).

Inputs:
  hist_panel.parquet   NBA historical YES props (real-vig consensus_main; 4 markets)
  box_compact.parquet  NBA player-game box scores (prior-game features + actuals)
  f3_panel.parquet     Dec-2026 real Kalshi NBA props (ET slate dates)
  batch19_box.parquet  Dec-2026 NBA box scores incl. 12-25 (actuals for F3)

Outputs (AGENT37_OUTPUT_DIR):
  results.json
  multiple_testing_ledger.csv
  calibration_summary.csv
  oos_canonical_prior_nm_inverse_rows.parquet
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

SEED = 2026122917
HOLDOUT_MAX = "2026-12-26"
MARKETS = ["pts", "reb", "ast", "tpm"]
NOV_EXCL = {"11-28", "11-29"}
MIN_N_BH = 30
PRICE_LO, PRICE_HI = 0.10, 0.90
SMOKE = "--smoke" in sys.argv
B_BOOT = 60 if SMOKE else 1500
HGB_ITERS = 20 if SMOKE else 150
T0 = time.time()


def log(msg):
    print(f"[run {time.time() - T0:6.1f}s] {msg}", flush=True)


def resolve_dirs():
    arg_in = arg_out = None
    for i, a in enumerate(sys.argv):
        if a == "--input-dir" and i + 1 < len(sys.argv):
            arg_in = sys.argv[i + 1]
        if a == "--out-dir" and i + 1 < len(sys.argv):
            arg_out = sys.argv[i + 1]
    base_in = Path(arg_in or os.environ.get("AGENT37_INPUT_DIR", "."))
    out = Path(arg_out or os.environ.get("AGENT37_OUTPUT_DIR", str(base_in / "out")))
    out.mkdir(parents=True, exist_ok=True)
    return base_in, out


IN_BASE, OUT = resolve_dirs()
log(f"IN_BASE={IN_BASE} OUT={OUT} smoke={SMOKE}")


def find_file(name):
    for c in [IN_BASE / name, IN_BASE / "inputs" / name]:
        if c.exists():
            return str(c)
    for root, dirs, files in os.walk(IN_BASE):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)


# ------------------------------------------------------------------ helpers
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    if isinstance(o, (np.ndarray,)):
        return clean(o.tolist())
    return o


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [float(c - h), float(c + h)]


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    adj = ranked * len(pp) / np.arange(1, len(pp) + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty_like(adj)
    tmp[order] = adj
    out[ok] = tmp
    out[~ok] = 1.0
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    k = len(ranked)
    adj = ranked * (k - np.arange(k))
    adj = np.minimum(1.0, np.maximum.accumulate(adj))
    tmp = np.empty_like(adj)
    tmp[order] = adj
    out[ok] = tmp
    out[~ok] = 1.0
    return out


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -40, 40)
    return 1.0 / (1.0 + np.exp(-z))


def fee_share_per_dollar(price):
    """Exact Kalshi taker fee dollars per $1 staked (flat-$1 stake, contracts=1/p)."""
    p = np.asarray(price, dtype=float)
    return np.ceil(np.round(7.0 * (1.0 - p), 6) - 1e-9) / 100.0


def oe_roi(hit, price):
    hit = np.asarray(hit, dtype=float)
    p = np.asarray(price, dtype=float)
    c = 1.0 / p
    fee = np.ceil(np.round(0.07 * c * p * (1 - p) * 100.0, 6) - 1e-9) / 100.0
    profit_pre = c * (hit - p)
    cap_pre = c * p
    profit_post = profit_pre - fee
    cap_post = cap_pre + fee
    return profit_pre, cap_pre, profit_post, cap_post


def bootstrap_roi_cluster(hit, price, clusters, B=B_BOOT, seed=SEED):
    hit = np.asarray(hit, dtype=float)
    p = np.asarray(price, dtype=float)
    if len(hit) == 0:
        return {"roi_pre": None, "roi_post": None, "ci_game": [None, None],
                "p_le0": None, "n_clusters": 0}
    pre, cap_pre, post, cap_post = oe_roi(hit, p)
    roi_pre = float(pre.sum() / cap_pre.sum())
    roi_post = float(post.sum() / cap_post.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    num = np.bincount(codes, weights=post, minlength=C)
    den = np.bincount(codes, weights=cap_post, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        stats_b[b] = num[ii].sum() / d if d > 0 else np.nan
    stats_b = stats_b[np.isfinite(stats_b)]
    lo, hi = np.percentile(stats_b, [2.5, 97.5]) if len(stats_b) else (None, None)
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1)) if len(stats_b) else None
    return {"roi_pre": roi_pre, "roi_post": roi_post,
            "ci_game": [float(lo), float(hi)] if lo is not None else [None, None],
            "p_le0": p_le0, "n_clusters": int(C)}


def boot_mean_cluster(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    if len(vals) == 0:
        return {"mean": None, "ci": [None, None], "p_two": None}
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    s = np.bincount(codes, weights=vals, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed + C * 7)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        nn = n[ii].sum()
        out[b] = s[ii].sum() / nn if nn > 0 else np.nan
    out = out[np.isfinite(out)]
    obs = float(vals.mean())
    if len(out) == 0:
        return {"mean": obs, "ci": [None, None], "p_two": None}
    lo, hi = np.percentile(out, [2.5, 97.5])
    p_le0 = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    p_ge0 = float((np.sum(out >= 0) + 1) / (len(out) + 1))
    p = 2 * min(p_le0, p_ge0)
    return {"mean": obs, "ci": [float(lo), float(hi)], "p_two": float(min(1.0, p)),
            "p_le0": p_le0, "p_ge0": p_ge0}


def boot_mean_diff_cluster(v_treat, cl_treat, v_ctrl, cl_ctrl, B=B_BOOT, seed=SEED):
    vt = np.asarray(v_treat, dtype=float)
    vc = np.asarray(v_ctrl, dtype=float)
    if len(vt) == 0 or len(vc) == 0:
        return {"diff": None, "ci": [None, None], "p_two": None}
    rng = np.random.default_rng(seed + 17)

    def boot(v, cl):
        codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str))
        C = len(uniq)
        s = np.bincount(codes, weights=v, minlength=C)
        n = np.bincount(codes, minlength=C).astype(float)
        out = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, C, C)
            nn = n[ii].sum()
            out[b] = s[ii].sum() / nn if nn > 0 else np.nan
        return out

    bt = boot(vt, cl_treat)
    bc = boot(vc, cl_ctrl)
    diff_b = bt - bc
    diff_b = diff_b[np.isfinite(diff_b)]
    obs = float(vt.mean() - vc.mean())
    if len(diff_b) == 0:
        return {"diff": obs, "ci": [None, None], "p_two": None}
    lo, hi = np.percentile(diff_b, [2.5, 97.5])
    p = 2 * min(float(np.mean(diff_b <= 0)), float(np.mean(diff_b >= 0)))
    return {"diff": obs, "ci": [float(lo), float(hi)], "p_two": float(min(1.0, p))}


def calibration_stats(p, y, n_bins=10):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) == 0:
        return None
    edges = np.linspace(0, 1, n_bins + 1)
    bins = []
    ece = 0.0
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p < hi if i < n_bins - 1 else p <= hi)
        if m.sum() == 0:
            continue
        mp = float(p[m].mean())
        hr = float(y[m].mean())
        bins.append({"bin": f"[{lo:.1f},{hi:.1f})", "n": int(m.sum()),
                     "mean_pred": round(mp, 6), "hit_rate": round(hr, 6)})
        ece += (m.sum() / len(p)) * abs(mp - hr)
    eps = 1e-12
    ll = float(-np.mean(y * np.log(np.clip(p, eps, 1 - eps)) +
                        (1 - y) * np.log(np.clip(1 - p, eps, 1 - eps))))
    cal_int = cal_slope = None
    auc = None
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import roc_auc_score
        if len(np.unique(y)) == 2:
            auc = float(roc_auc_score(y, p))
            x = logit(p).reshape(-1, 1)
            lr = LogisticRegression(C=1e6, max_iter=1000, solver="lbfgs")
            lr.fit(x, y.astype(int))
            cal_int = float(lr.intercept_[0])
            cal_slope = float(lr.coef_[0][0])
    except Exception:
        pass
    return {"n": int(len(p)), "mean_pred": float(p.mean()), "hit_rate": float(y.mean()),
            "brier": float(np.mean((p - y) ** 2)), "log_loss": ll,
            "ece_10bin": float(ece), "cal_intercept": cal_int, "cal_slope": cal_slope,
            "auc": auc, "bins": bins}


def fit_logit_offset(X, y, offset, l2=1e-4, iters=30):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        z = offset + X @ b
        p = sigmoid(z)
        w = p * (1 - p)
        g = X.T @ (p - y) + l2 * b
        H = X.T @ (X * w[:, None]) + l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        b = b - step
        if np.max(np.abs(step)) < 1e-7:
            break
    return b


# ------------------------------------------------------------------ ledger
LEDGER = []


def add_ledger(variant_id, family, description, split, n, n_games=None, n_dates=None,
               hit_rate=None, mean_price=None, mean_fair=None, roi_pre=None, roi_post=None,
               brier=None, brier_base=None, dbrier=None, p_value=None,
               insufficient_n=False, test_type="hypothesis_test", note=""):
    LEDGER.append({
        "variant_id": variant_id, "family": family, "description": description,
        "split": split, "n": int(n), "n_games": (int(n_games) if n_games is not None else None),
        "n_dates": (int(n_dates) if n_dates is not None else None),
        "hit_rate": hit_rate, "mean_price": mean_price, "mean_fair": mean_fair,
        "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
        "brier": brier, "brier_base": brier_base, "dbrier": dbrier,
        "p_value": p_value, "insufficient_n": bool(insufficient_n),
        "test_type": test_type, "note": note,
    })


# ------------------------------------------------------------------ data build
def build_hist():
    h = pd.read_parquet(find_file("hist_panel.parquet"))
    h["date"] = h["date"].astype(str).str[:10]
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    h["market"] = h["market"].astype(str)
    h["season"] = h["season"].astype(str)
    h = h[h["market"].isin(MARKETS)].copy()
    h["y"] = pd.to_numeric(h["y"], errors="coerce")
    h = h[h["y"].isin([0, 1])].copy()
    h["min_actual"] = pd.to_numeric(h["min_actual"], errors="coerce")
    h = h[h["min_actual"] > 0].copy()
    h = h[~h["date"].str[5:].isin(list(NOV_EXCL))].copy()
    h["line"] = pd.to_numeric(h["line"], errors="coerce")
    h = h[h["line"].notna()].copy()
    h = h[np.isclose((h["line"] * 2) % 2, 1)].copy()  # half-point lines
    h["actual"] = pd.to_numeric(h["actual"], errors="coerce")
    h["y"] = h["y"].astype(float)
    h["p_market"] = pd.to_numeric(h["p_market"], errors="coerce")
    h["yes_ask"] = pd.to_numeric(h["yes_ask"], errors="coerce")
    h["no_ask"] = pd.to_numeric(h["no_ask"], errors="coerce")
    h["spread_proxy"] = pd.to_numeric(h.get("spread_proxy"), errors="coerce")
    h["market_width"] = pd.to_numeric(h.get("market_width"), errors="coerce")
    h["player"] = h.get("player", "").astype(str)
    h["team"] = h.get("team", "").astype(str)
    h["ticker"] = ""
    h["source"] = "hist"
    h["main_flag"] = True
    h["margin"] = h["actual"] - h["line"]
    h["near_miss_any"] = np.isclose(np.abs(h["margin"]), 0.5).astype(int)
    h["nm_over_loss"] = ((h["y"] == 0) & np.isclose(h["margin"], -0.5)).astype(int)
    h["nm_under_loss"] = ((h["y"] == 1) & np.isclose(h["margin"], 0.5)).astype(int)
    y_consistent = float(((h["actual"] > h["line"]).astype(int) == h["y"].astype(int)).mean())
    dup = int(h.duplicated(["gid", "pid", "market", "line"]).sum())
    audit = {
        "rows": int(len(h)), "dates": int(h["date"].nunique()), "gids": int(h["gid"].nunique()),
        "pids": int(h["pid"].nunique()), "seasons": h["season"].value_counts().to_dict(),
        "markets": h["market"].value_counts().to_dict(),
        "date_min": h["date"].min(), "date_max": h["date"].max(),
        "y_consistency": y_consistent, "duplicates": dup,
        "near_miss_any_n": int(h["near_miss_any"].sum()),
        "fair_eq_ask_rate": float(np.isclose(h["p_market"], h["yes_ask"], atol=1e-9).mean()),
        "nov28_29_rows": int(h["date"].str[5:].isin(list(NOV_EXCL)).sum()),
    }
    log(f"hist rows={len(h)} seasons={audit['seasons']} y_cons={y_consistent:.4f}")
    return h, audit


def build_f3():
    f = pd.read_parquet(find_file("f3_panel.parquet"))
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["market"] = f["market"].astype(str)
    f["date"] = f["date"].astype(str).str[:10]
    f["slate_date"] = f.get("slate_date", f["date"]).astype(str).str[:10]
    f = f[f["market"].isin(MARKETS)].copy()
    f["line"] = pd.to_numeric(f["line"], errors="coerce")
    f = f[f["line"].notna()].copy()
    f = f[np.isclose((f["line"] * 2) % 2, 1)].copy()
    f["y"] = pd.to_numeric(f["y"], errors="coerce")
    f = f[f["y"].isin([0, 1])].copy()
    f["p_market"] = pd.to_numeric(f.get("mid_yes", f.get("p_market")), errors="coerce")
    f["yes_ask"] = pd.to_numeric(f["yes_ask"], errors="coerce")
    f["no_ask"] = pd.to_numeric(f["no_ask"], errors="coerce")
    f["spread_proxy"] = pd.to_numeric(f.get("spread_proxy"), errors="coerce")
    f["market_width"] = pd.to_numeric(f.get("market_width"), errors="coerce")
    f["player"] = f.get("player", "").astype(str)
    f["team"] = f.get("team", "").astype(str)
    f["ticker"] = f.get("ticker", "").astype(str)
    f["season"] = "2026-27"
    f["source"] = "f3"

    # ET slate-date check using game_start_ts
    et_mismatch = None
    if "game_start_ts" in f.columns:
        try:
            gs = pd.to_datetime(f["game_start_ts"])
            etd = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            et_mismatch = int((etd != f["date"]).sum())
        except Exception:
            et_mismatch = None

    # actuals: batch19 (incl 12-25) preferred, fallback box_compact 2026-27
    b19 = pd.read_parquet(find_file("batch19_box.parquet"))
    b19 = b19.rename(columns={"game_id": "gid", "minutes": "min"})
    b19["gid"] = b19["gid"].astype(str)
    b19["pid"] = b19["pid"].astype(str)
    b19["date"] = b19["date"].astype(str).str[:10]
    for c in ["min", "pts", "reb", "ast", "tpm"]:
        b19[c] = pd.to_numeric(b19[c], errors="coerce")
    b19 = b19[["gid", "pid", "date", "min", "pts", "reb", "ast", "tpm"]].drop_duplicates(["gid", "pid"], keep="last")

    bc = pd.read_parquet(find_file("box_compact.parquet"))
    bc["gid"] = bc["gid"].astype(str)
    bc["pid"] = bc["pid"].astype(str)
    bc["season_label"] = bc["season_label"].astype(str)
    bc["date"] = bc["date_et"].astype(str).str[:10]
    for c in ["min", "pts", "reb", "ast", "tpm"]:
        bc[c] = pd.to_numeric(bc[c], errors="coerce")
    b26 = bc[bc["season_label"] == "2026-27"][["gid", "pid", "date", "min", "pts", "reb", "ast", "tpm"]].drop_duplicates(["gid", "pid"], keep="last")
    bmap = pd.concat([b26, b19], ignore_index=True).drop_duplicates(["gid", "pid"], keep="last")
    bmap = bmap.rename(columns={"date": "box_date"})

    n_before = len(f)
    f = f.merge(bmap, on=["gid", "pid"], how="left")
    unmatched = int(f["min"].isna().sum())
    date_mismatch = int(((f["min"].notna()) & (f["box_date"].astype(str) != f["date"])).sum())
    f = f[f["min"].notna()].copy()
    f = f[(f["box_date"].astype(str) == f["date"])].copy()
    dnp_excl = int((f["min"] <= 0).sum())
    f = f[f["min"] > 0].copy()
    # actual per market
    f["actual"] = np.nan
    for mk in MARKETS:
        m = f["market"] == mk
        f.loc[m, "actual"] = f.loc[m, mk]
    f["actual"] = pd.to_numeric(f["actual"], errors="coerce")
    f = f[f["actual"].notna()].copy()
    pred_hit = (f["actual"] > f["line"]).astype(int)
    mismatch_outcome = int((pred_hit != f["y"].astype(int)).sum())
    f = f[pred_hit == f["y"].astype(int)].copy()
    f["y"] = f["y"].astype(float)
    f["margin"] = f["actual"] - f["line"]
    f["near_miss_any"] = np.isclose(np.abs(f["margin"]), 0.5).astype(int)
    f["nm_over_loss"] = ((f["y"] == 0) & np.isclose(f["margin"], -0.5)).astype(int)
    f["nm_under_loss"] = ((f["y"] == 1) & np.isclose(f["margin"], 0.5)).astype(int)
    # main line per (gid, pid, market): closest to 50c mid
    f["absdev"] = (f["p_market"] - 0.5).abs()
    f = f.sort_values(["gid", "pid", "market", "absdev", "line", "ticker"]).copy()
    f["main_flag"] = True
    first_idx = f.groupby(["gid", "pid", "market"], sort=False).head(1).index
    f["main_flag"] = False
    f.loc[first_idx, "main_flag"] = True
    f = f.drop(columns=["absdev"]).reset_index(drop=True)
    audit = {
        "rows_raw": int(n_before), "rows_scored": int(len(f)),
        "excluded_unmatched_box": unmatched, "excluded_date_mismatch": date_mismatch,
        "excluded_dnp": dnp_excl, "excluded_outcome_mismatch": mismatch_outcome,
        "dates": int(f["date"].nunique()), "date_min": f["date"].min(), "date_max": f["date"].max(),
        "gids": int(f["gid"].nunique()), "pids": int(f["pid"].nunique()),
        "tickers": int(f["ticker"].nunique()),
        "markets": f["market"].value_counts().to_dict(),
        "main_rows": int(f["main_flag"].sum()),
        "main_dates": int(f.loc[f["main_flag"], "date"].nunique()),
        "main_gids": int(f.loc[f["main_flag"], "gid"].nunique()),
        "main_markets": f.loc[f["main_flag"], "market"].value_counts().to_dict(),
        "et_date_mismatch_vs_game_start_ts": et_mismatch,
        "near_miss_any_n_all": int(f["near_miss_any"].sum()),
        "near_miss_any_n_main": int(f.loc[f["main_flag"], "near_miss_any"].sum()),
    }
    log(f"f3 rows={len(f)} dates={audit['dates']} main={audit['main_rows']} "
        f"excl_unmatched={unmatched} dnp={dnp_excl} outcome_mismatch={mismatch_outcome}")
    return f, audit


def compute_prior_features(legs, box):
    """Strictly-prior-game features from box scores (date_et < leg date)."""
    feat_cols = ["r5_mean", "r10_mean", "r10_std", "r5_min_mean", "last_stat", "last_min",
                 "rest_days", "b2b", "games_7d", "over_rate5_at_line", "over_rate10_at_line",
                 "line_gap5", "line_z10", "prior_minus_line", "prior_nm_low", "prior_nm_high",
                 "starter_rate5", "starter_last", "prev2_stat", "last2_mean", "last2_gap",
                 "last2_nm_low", "last2_nm_high", "both_nm_low", "both_nm_high", "far15_low",
                 "far15_high", "min_trend5", "team_pace10", "opp_allowed_m10",
                 "opp_allowed_gap_m10"]
    out = {c: np.full(len(legs), np.nan) for c in feat_cols}
    for c in ["b2b", "games_7d", "prior_nm_low", "prior_nm_high", "last2_nm_low",
              "last2_nm_high", "both_nm_low", "both_nm_high", "far15_low", "far15_high"]:
        out[c] = np.zeros(len(legs), dtype=float)
    out["has_prior"] = np.zeros(len(legs), dtype=float)
    posg = np.full(len(legs), "UNK", dtype=object)

    box = box.copy()
    box["date_et"] = box["date_et"].astype(str).str[:10]
    box["pid"] = box["pid"].astype(str)
    box["gid"] = box["gid"].astype(str)
    box["min"] = pd.to_numeric(box["min"], errors="coerce")
    box = box[box["min"] > 0].copy()
    for c in ["pts", "reb", "ast", "tpm"]:
        box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
    box["starter"] = pd.to_numeric(box.get("starter"), errors="coerce").fillna(0.0)
    box["posg"] = box.get("posg", "UNK").astype(str).fillna("UNK")
    box["day"] = pd.to_datetime(box["date_et"], errors="coerce").values.astype("datetime64[D]").astype(np.int64)
    box = box.dropna(subset=["day"]).drop_duplicates(["pid", "day"]).sort_values(["pid", "day"])

    bg = {}
    for pid, g in box.groupby("pid", sort=False):
        bg[pid] = {
            "days": g["day"].to_numpy(np.int64),
            "stats": {mk: g[mk].to_numpy(float) for mk in MARKETS},
            "min": g["min"].to_numpy(float),
            "starter": g["starter"].to_numpy(float),
            "posg": g["posg"].astype(str).to_numpy(),
        }

    legs = legs.reset_index(drop=True)
    leg_days = pd.to_datetime(legs["date"], errors="coerce").values.astype("datetime64[D]").astype(np.int64)

    # team-level prior pace and opponent-allowed stat, strictly prior dates from box
    tg = box.groupby(["gid", "team"], as_index=False).agg(
        day=("day", "first"), opp=("opp", "first"),
        team_pts=("pts", "sum"), team_reb=("reb", "sum"),
        team_ast=("ast", "sum"), team_tpm=("tpm", "sum"))
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].astype(str)
    tg["opp"] = tg["opp"].astype(str)
    pts_map = {(str(r.gid), str(r.team)): float(r.team_pts) for r in tg.itertuples()}
    tg["opp_pts"] = [pts_map.get((str(g), str(o)), np.nan) for g, o in zip(tg["gid"], tg["opp"])]
    tg["pace"] = tg["team_pts"] + tg["opp_pts"]
    tg = tg.sort_values(["team", "day"]).drop_duplicates(["team", "day"])
    team_arr = {}
    for team, g in tg.groupby("team", sort=False):
        team_arr[str(team)] = {
            "days": g["day"].to_numpy(np.int64),
            "pace": g["pace"].to_numpy(float),
            "produced": {mk2: g["team_" + mk2].to_numpy(float) for mk2 in MARKETS},
        }
    gid_team_opp = {(str(r.gid), str(r.team)): str(r.opp) for r in tg.itertuples()}
    legs_team = legs["team"].astype(str).to_numpy()
    legs_gid = legs["gid"].astype(str).to_numpy()

    violations = 0
    n_prior_used = 0
    for mk in MARKETS:
        idx_mk = np.where(legs["market"].astype(str).to_numpy() == mk)[0]
        if len(idx_mk) == 0:
            continue
        lines_mk = legs["line"].to_numpy(float)
        pids_mk = legs["pid"].astype(str).to_numpy()
        pos_map = {}
        for i in idx_mk:
            pos_map.setdefault(pids_mk[i], []).append(i)
        for pid, ii in pos_map.items():
            arr = bg.get(pid)
            if arr is None:
                continue
            ii = np.asarray(ii, dtype=np.int64)
            days_b = arr["days"]
            stat_b = arr["stats"][mk]
            mins_b = arr["min"]
            starter_b = arr["starter"]
            posg_b = arr["posg"]
            dleg = leg_days[ii]
            lleg = lines_mk[ii]
            p = np.searchsorted(days_b, dleg, side="left")
            valid = p > 0
            if not valid.any():
                continue
            iv = ii[valid]
            pv = p[valid]
            lv = lleg[valid]
            dv = dleg[valid]
            if np.any(days_b[pv - 1] >= dv):
                violations += int(np.sum(days_b[pv - 1] >= dv))
            n_prior_used += len(iv)
            last = stat_b[pv - 1]
            prev2 = np.where(pv >= 2, stat_b[np.clip(pv - 2, 0, len(stat_b) - 1)], np.nan)
            offs5 = pv[:, None] - 1 - np.arange(5)[None, :]
            m5 = offs5 >= 0
            idx5 = np.clip(offs5, 0, len(stat_b) - 1)
            vals5 = np.where(m5, stat_b[idx5], np.nan)
            offs10 = pv[:, None] - 1 - np.arange(10)[None, :]
            m10 = offs10 >= 0
            idx10 = np.clip(offs10, 0, len(stat_b) - 1)
            vals10 = np.where(m10, stat_b[idx10], np.nan)
            r5m = np.nanmean(vals5, axis=1)
            r10m = np.nanmean(vals10, axis=1)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                r10s = np.nanstd(vals10, axis=1, ddof=1)
            r10s = np.where(np.isfinite(r10s), r10s, 0.0)
            min5 = np.nanmean(np.where(m5, mins_b[idx5], np.nan), axis=1)
            starter5 = np.nanmean(np.where(m5, starter_b[idx5], np.nan), axis=1)
            ov5 = np.nanmean(np.where(m5, stat_b[idx5] > lv[:, None], np.nan), axis=1)
            ov10 = np.nanmean(np.where(m10, stat_b[idx10] > lv[:, None], np.nan), axis=1)
            rest = (dv - days_b[pv - 1]).astype(float)
            games7 = (pv - np.searchsorted(days_b, dv - 7, side="left")).astype(float)
            gap_prior = last - lv
            low = (np.abs(gap_prior + 0.5) < 1e-6).astype(float)
            high = (np.abs(gap_prior - 0.5) < 1e-6).astype(float)
            far15_low = (np.abs(gap_prior + 1.5) < 1e-6).astype(float)
            far15_high = (np.abs(gap_prior - 1.5) < 1e-6).astype(float)
            gap_prev2 = prev2 - lv
            both_low = ((np.abs(gap_prior + 0.5) < 1e-6) & (np.abs(gap_prev2 + 0.5) < 1e-6)).astype(float)
            both_high = ((np.abs(gap_prior - 0.5) < 1e-6) & (np.abs(gap_prev2 - 0.5) < 1e-6)).astype(float)
            last2_mean = (last + prev2) / 2.0
            last2_gap = last2_mean - lv
            last2_nm_low = (np.abs(last2_gap + 0.5) < 1e-6).astype(float)
            last2_nm_high = (np.abs(last2_gap - 0.5) < 1e-6).astype(float)
            z10 = np.where(r10s > 1e-6, (lv - r10m) / np.where(r10s > 1e-6, r10s, 1.0), 0.0)
            # team pace and opponent allowed stat (strictly prior team-game dates)
            pace_vals = np.full(len(iv), np.nan)
            opp_allowed = np.full(len(iv), np.nan)
            for jj in range(len(iv)):
                tname = legs_team[iv[jj]]
                ta = team_arr.get(tname)
                if ta is not None and len(ta["days"]):
                    kk = int(np.searchsorted(ta["days"], dv[jj], side="left"))
                    if kk > 0:
                        pace_vals[jj] = float(np.mean(ta["pace"][max(0, kk - 10):kk]))
                oname = gid_team_opp.get((legs_gid[iv[jj]], tname))
                if oname is not None:
                    oa = team_arr.get(oname)
                    if oa is not None and len(oa["days"]):
                        k2 = int(np.searchsorted(oa["days"], dv[jj], side="left"))
                        if k2 > 0:
                            opp_allowed[jj] = float(np.mean(oa["produced"][mk][max(0, k2 - 10):k2]))

            out["r5_mean"][iv] = r5m
            out["r10_mean"][iv] = r10m
            out["r10_std"][iv] = r10s
            out["r5_min_mean"][iv] = min5
            out["last_stat"][iv] = last
            out["last_min"][iv] = mins_b[pv - 1]
            out["rest_days"][iv] = rest
            out["b2b"][iv] = (rest <= 1.0).astype(float)
            out["games_7d"][iv] = games7
            out["over_rate5_at_line"][iv] = ov5
            out["over_rate10_at_line"][iv] = ov10
            out["line_gap5"][iv] = lv - r5m
            out["line_z10"][iv] = z10
            out["prior_minus_line"][iv] = gap_prior
            out["prior_nm_low"][iv] = low
            out["prior_nm_high"][iv] = high
            out["far15_low"][iv] = far15_low
            out["far15_high"][iv] = far15_high
            out["both_nm_low"][iv] = both_low
            out["both_nm_high"][iv] = both_high
            out["prev2_stat"][iv] = prev2
            out["last2_mean"][iv] = last2_mean
            out["last2_gap"][iv] = last2_gap
            out["last2_nm_low"][iv] = last2_nm_low
            out["last2_nm_high"][iv] = last2_nm_high
            out["min_trend5"][iv] = mins_b[pv - 1] - min5
            out["team_pace10"][iv] = pace_vals
            out["opp_allowed_m10"][iv] = opp_allowed
            out["opp_allowed_gap_m10"][iv] = opp_allowed - lv
            out["starter_rate5"][iv] = starter5
            out["starter_last"][iv] = starter_b[pv - 1]
            out["has_prior"][iv] = 1.0
            for j, i in enumerate(iv):
                posg[i] = posg_b[pv[j] - 1]
    feats = pd.DataFrame(out, index=legs.index)
    feats["posg"] = [str(x) if x not in ("nan", "None", "") else "UNK" for x in posg]
    feats["posg"] = feats["posg"].where(feats["posg"].isin(["G", "F", "C"]), "UNK")
    causal = {"prior_box_violations": int(violations), "legs_with_prior_box": int(n_prior_used),
              "legs_total": int(len(legs))}
    return feats, causal


# ------------------------------------------------------------------ main
def main():
    log("loading data")
    hist, hist_audit = build_hist()
    f3, f3_audit = build_f3()

    bc = pd.read_parquet(find_file("box_compact.parquet"))
    bc["gid"] = bc["gid"].astype(str)
    bc["pid"] = bc["pid"].astype(str)
    bc["date_et"] = bc["date_et"].astype(str).str[:10]

    # common columns
    common = ["source", "gid", "pid", "date", "season", "market", "line", "y", "actual",
              "margin", "near_miss_any", "nm_over_loss", "nm_under_loss", "p_market",
              "yes_ask", "no_ask", "spread_proxy", "market_width", "team", "player", "ticker",
              "main_flag", "min_actual", "injury_status"]
    for c in common:
        if c not in hist.columns:
            hist[c] = np.nan
        if c not in f3.columns:
            f3[c] = np.nan
    hist["min_actual"] = np.nan  # only max date/coverage checks; avoid leakage confusion
    legs = pd.concat([hist[common], f3[common]], ignore_index=True)
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["main_flag"] = legs["main_flag"].astype(bool)
    legs["injury_status"] = legs.get("injury_status", "").fillna("").astype(str)
    legs["injury_flag"] = legs["injury_status"].isin(["Day-To-Day", "Questionable"]).astype(float)
    legs["has_injury_info"] = (legs["source"] == "f3").astype(float)

    if SMOKE:
        # lightweight smoke subset: reduce rows but keep chrono structure
        rng = np.random.default_rng(SEED)
        keep_idx = []
        for (src, season), g in legs.groupby(["source", "season"], sort=False):
            idx = g.index.to_numpy()
            if len(idx) > 2500:
                idx = rng.choice(idx, size=2500, replace=False)
            keep_idx.extend(idx.tolist())
        legs = legs.sort_index().loc[sorted(keep_idx)].reset_index(drop=True)
        log(f"SMOKE subset legs={len(legs)}")

    log("computing strictly-prior box features")
    feats, causal_audit = compute_prior_features(legs, bc)
    legs = pd.concat([legs, feats], axis=1)
    log(f"features done; prior rows={causal_audit['legs_with_prior_box']}/{causal_audit['legs_total']} "
        f"violations={causal_audit['prior_box_violations']}")

    # splits
    hist_all = legs[legs["source"] == "hist"].copy()
    f3_all = legs[(legs["source"] == "f3")].copy()
    f3_main = f3_all[f3_all["main_flag"]].copy()
    f3_allrows = f3_all  # all rungs
    f3_mainrows = f3_main
    hist_by_season = {s: hist_all[hist_all["season"] == s].copy() for s in ["2023-24", "2024-25", "2025-26"]}

    # ------------------------------------------------------------------ near-miss diagnostics
    def nm_block(d):
        n = len(d)
        if n == 0:
            return {"n": 0}
        ng = int(d["gid"].nunique())
        nd = int(d["date"].nunique())
        y = d["y"].to_numpy(float)
        nm = d["near_miss_any"].to_numpy(float)
        nm_over = d["nm_over_loss"].to_numpy(float)
        nm_under = d["nm_under_loss"].to_numpy(float)
        n_over_loss = int((y == 0).sum())
        n_under_loss = int((y == 1).sum())
        # inverse side conditional on near-miss loss (post-game-selected diagnostic)
        # over bet near-miss loss -> inverse is under at no_ask
        # under bet near-miss loss -> inverse is over at yes_ask
        inv_mask_over = nm_over.astype(bool)
        inv_mask_under = nm_under.astype(bool)
        inv_price = np.concatenate([
            d.loc[inv_mask_over, "no_ask"].to_numpy(float),
            d.loc[inv_mask_under, "yes_ask"].to_numpy(float),
        ])
        inv_n = len(inv_price)
        inv_ok = np.isfinite(inv_price) & (inv_price > 0.01) & (inv_price < 0.99)
        inv_price_ok = inv_price[inv_ok]
        inv_roi = None
        if len(inv_price_ok) > 0:
            pre, cap_pre, post, cap_post = oe_roi(np.ones(len(inv_price_ok)), inv_price_ok)
            inv_roi = {
                "n": int(len(inv_price_ok)), "hit_rate": 1.0,
                "mean_price": float(inv_price_ok.mean()),
                "roi_pre_fee": float(pre.sum() / cap_pre.sum()),
                "roi_post_fee": float(post.sum() / cap_post.sum()),
            }
        return {
            "n": n, "n_games": ng, "n_dates": nd,
            "near_miss_any_n": int(nm.sum()),
            "near_miss_any_share": float(nm.mean()),
            "nm_over_loss_n": int(nm_over.sum()),
            "nm_over_loss_share_of_all": float(nm_over.mean()),
            "nm_under_loss_n": int(nm_under.sum()),
            "nm_under_loss_share_of_all": float(nm_under.mean()),
            "over_loss_n": n_over_loss, "under_loss_n": n_under_loss,
            "over_loss_near_miss_share": float(nm_over.sum() / n_over_loss) if n_over_loss else None,
            "under_loss_near_miss_share": float(nm_under.sum() / n_under_loss) if n_under_loss else None,
            "inverse_conditional_near_miss_n": inv_n,
            "inverse_conditional_near_miss": inv_roi,
        }

    diag_splits = [
        ("hist_all", hist_all),
        ("hist_2023-24", hist_by_season["2023-24"]),
        ("hist_2024-25", hist_by_season["2024-25"]),
        ("hist_2025-26", hist_by_season["2025-26"]),
        ("oos_hist", hist_all[hist_all["season"].isin(["2024-25", "2025-26"])]),
        ("f3_main", f3_mainrows),
        ("f3_all", f3_allrows),
    ]
    nm_diag = {}
    for name, d in diag_splits:
        blk = nm_block(d)
        nm_diag[name] = blk
        add_ledger(f"nm_diag_{name}", "near_miss_diagnostic",
                   f"near-miss diagnostics {name}", name, blk.get("n", 0),
                   blk.get("n_games"), blk.get("n_dates"),
                   hit_rate=blk.get("near_miss_any_share"),
                   test_type="diagnostic",
                   note=f"nm_any_share={blk.get('near_miss_any_share')} "
                        f"over_loss_nm_share={blk.get('over_loss_near_miss_share')} "
                        f"under_loss_nm_share={blk.get('under_loss_near_miss_share')} "
                        f"inv_roi_post={((blk.get('inverse_conditional_near_miss') or {}).get('roi_post_fee'))}")
    nm_diag_by_market = {}
    for name, d in [("hist_all", hist_all), ("oos_hist", hist_all[hist_all["season"].isin(["2024-25", "2025-26"])]),
                    ("f3_main", f3_mainrows), ("f3_all", f3_allrows)]:
        nm_diag_by_market[name] = {}
        for mk in MARKETS:
            blk = nm_block(d[d["market"] == mk])
            nm_diag_by_market[name][mk] = blk
            add_ledger(f"nm_diag_{name}_{mk}", "near_miss_diagnostic",
                       f"near-miss diagnostics {name} market={mk}", name, blk.get("n", 0),
                       blk.get("n_games"), blk.get("n_dates"),
                       hit_rate=blk.get("near_miss_any_share"),
                       test_type="diagnostic",
                       note=f"over_loss_nm_share={blk.get('over_loss_near_miss_share')} "
                            f"under_loss_nm_share={blk.get('under_loss_near_miss_share')}")

    # near-miss by market x line
    nm_by_line = []
    for src_name, d, min_n in [("hist_all", hist_all, 200), ("f3_main", f3_mainrows, 50)]:
        grp = d.groupby(["market", "line"]).agg(
            n=("y", "size"), near_miss_share=("near_miss_any", "mean"),
            over_hit=("y", "mean"), fair_over=("p_market", "mean"),
            nm_over_loss_n=("nm_over_loss", "sum"), nm_under_loss_n=("nm_under_loss", "sum")
        ).reset_index()
        grp = grp[grp["n"] >= min_n].sort_values("near_miss_share", ascending=False)
        for _, r in grp.iterrows():
            nm_by_line.append({"source": src_name, "market": r["market"], "line": float(r["line"]),
                               "n": int(r["n"]), "near_miss_share": float(r["near_miss_share"]),
                               "over_hit": float(r["over_hit"]), "fair_over": float(r["fair_over"]),
                               "nm_over_loss_n": int(r["nm_over_loss_n"]),
                               "nm_under_loss_n": int(r["nm_under_loss_n"])})
    log("near-miss diagnostics done")

    # pregame-observable inverse rules: prior stat(s) vs today's line
    # rule map: which -> (low_col, high_col, extra_mask_kind, display_prefix)
    RULE_MAP = {
        "low": ("prior_nm_low", "prior_nm_high", None, "R1"),
        "high": ("prior_nm_low", "prior_nm_high", None, "R1"),
        "any": ("prior_nm_low", "prior_nm_high", None, "R1"),
        "tight_low": ("prior_nm_low", "prior_nm_high", "tight", "R1t"),
        "tight_high": ("prior_nm_low", "prior_nm_high", "tight", "R1t"),
        "tight_any": ("prior_nm_low", "prior_nm_high", "tight", "R1t"),
        "last2_low": ("last2_nm_low", "last2_nm_high", None, "R2"),
        "last2_high": ("last2_nm_low", "last2_nm_high", None, "R2"),
        "last2_any": ("last2_nm_low", "last2_nm_high", None, "R2"),
        "both_low": ("both_nm_low", "both_nm_high", None, "R3"),
        "both_high": ("both_nm_low", "both_nm_high", None, "R3"),
        "both_any": ("both_nm_low", "both_nm_high", None, "R3"),
        "far15_low": ("far15_low", "far15_high", None, "R4"),
        "far15_high": ("far15_low", "far15_high", None, "R4"),
        "far15_any": ("far15_low", "far15_high", None, "R4"),
        "injury_nm_low": ("prior_nm_low", "prior_nm_high", "injury", "R5"),
        "injury_nm_high": ("prior_nm_low", "prior_nm_high", "injury", "R5"),
        "injury_nm_any": ("prior_nm_low", "prior_nm_high", "injury", "R5"),
    }
    ALL_RULES = list(RULE_MAP.keys())

    def rule_label(which):
        pre = RULE_MAP[which][3]
        return f"{pre}_{which}"

    def prior_gap_bets(d, which):
        low_col, high_col, extra, _ = RULE_MAP[which]
        d = d[np.isfinite(d["spread_proxy"]) & (d["spread_proxy"] <= 0.0501)]
        if extra == "tight":
            d = d[d["spread_proxy"] <= 0.0301]
        elif extra == "injury":
            d = d[d["injury_flag"] == 1]
        frames = []
        if which in ("low", "any") or which.endswith("_low") or which.endswith("_any"):
            s = d[d[low_col] == 1].copy()
            if len(s):
                s["side"] = "under"
                s["hit"] = 1.0 - s["y"]
                s["price"] = s["no_ask"]
                s["fair"] = 1.0 - s["p_market"]
                frames.append(s)
        if which in ("high", "any") or which.endswith("_high") or which.endswith("_any"):
            s = d[d[high_col] == 1].copy()
            if len(s):
                s["side"] = "over"
                s["hit"] = s["y"]
                s["price"] = s["yes_ask"]
                s["fair"] = s["p_market"]
                frames.append(s)
        if not frames:
            return pd.DataFrame(columns=["hit", "price", "fair", "gid", "date", "market", "side"])
        s = pd.concat(frames, ignore_index=True)
        s = s[np.isfinite(s["price"]) & (s["price"] >= PRICE_LO) & (s["price"] <= PRICE_HI)]
        return s[["hit", "price", "fair", "gid", "date", "market", "side"]].reset_index(drop=True)

    def eval_simple_bets(s, seed_off):
        n = len(s)
        if n == 0:
            return {"n": 0, "insufficient_n": True}
        br = bootstrap_roi_cluster(s["hit"].to_numpy(float), s["price"].to_numpy(float),
                                   s["gid"].to_numpy(), B=B_BOOT, seed=SEED + seed_off)
        hf = boot_mean_cluster(s["hit"].to_numpy(float) - s["fair"].to_numpy(float),
                               s["gid"].to_numpy(), B=B_BOOT, seed=SEED + seed_off + 12)
        return {
            "n": int(n), "n_games": int(s["gid"].nunique()), "n_dates": int(s["date"].nunique()),
            "hit_rate": float(s["hit"].mean()), "mean_price": float(s["price"].mean()),
            "mean_fair": float(s["fair"].mean()),
            "hit_minus_fair_pp": float(100.0 * (s["hit"].mean() - s["fair"].mean())),
            "hit_minus_fair_ci95": [None if x is None else x * 100 for x in hf["ci"]],
            "hit_minus_fair_p_two": hf["p_two"],
            "roi_pre_fee": br["roi_pre"], "roi_post_fee": br["roi_post"],
            "roi_post_fee_ci95_gid": br["ci_game"], "p_roi_le0": br["p_le0"],
            "insufficient_n": bool(n < MIN_N_BH),
        }

    prior_rule_records = []
    r1_splits = [("F1", hist_by_season["2024-25"]), ("F2", hist_by_season["2025-26"]),
                 ("OOS_hist", hist_all[hist_all["season"].isin(["2024-25", "2025-26"])]),
                 ("F3_main", f3_mainrows), ("F3_all", f3_allrows)]
    for name, d in r1_splits:
        for which in ALL_RULES:
            rlabel = rule_label(which)
            rec = eval_simple_bets(prior_gap_bets(d, which), 211 + len(prior_rule_records))
            rec.update({"split": name, "rule": f"{rlabel}_inverse"})
            prior_rule_records.append(rec)
            add_ledger(f"strategy_{rlabel}_inverse_{name}", "strategy_rules",
                       f"pregame inverse rule {rlabel} ({which}) {name}", name,
                       rec.get("n", 0), rec.get("n_games"), rec.get("n_dates"),
                       hit_rate=rec.get("hit_rate"), mean_price=rec.get("mean_price"),
                       mean_fair=rec.get("mean_fair"),
                       roi_pre=rec.get("roi_pre_fee"), roi_post=rec.get("roi_post_fee"),
                       p_value=rec.get("p_roi_le0"),
                       insufficient_n=rec.get("insufficient_n", True),
                       note=f"hf_pp={rec.get('hit_minus_fair_pp')} p_hf={rec.get('hit_minus_fair_p_two')}")
    for which in ALL_RULES:
        rlabel = rule_label(which)
        rec = eval_simple_bets(prior_gap_bets(hist_all, which), 471 + len(prior_rule_records))
        rec.update({"split": "hist_all", "rule": f"{rlabel}_inverse", "diagnostic_only": True})
        prior_rule_records.append(rec)
        add_ledger(f"desc_{rlabel}_inverse_hist_all", "near_miss_diagnostic",
                   f"descriptive pregame inverse rule {rlabel} hist_all", "hist_all",
                   rec.get("n", 0), rec.get("n_games"), rec.get("n_dates"),
                   hit_rate=rec.get("hit_rate"), roi_pre=rec.get("roi_pre_fee"),
                   roi_post=rec.get("roi_post_fee"), test_type="diagnostic",
                   note=f"hf_pp={rec.get('hit_minus_fair_pp')}")

    # explicit prior-gap differential tests (pregame predictability of side hit)
    prior_gap_tests = []
    for name, d in [("oos_hist", hist_all[hist_all["season"].isin(["2024-25", "2025-26"])]),
                    ("f3_main", f3_mainrows), ("f3_all", f3_allrows)]:
        # low -> under hit
        low_m = d["prior_nm_low"] == 1
        ctrl = d[~low_m]
        treat = d[low_m]
        if len(treat) >= 5 and len(ctrl) >= 5:
            r = boot_mean_diff_cluster(1.0 - treat["y"].to_numpy(float), treat["gid"].to_numpy(),
                                       1.0 - ctrl["y"].to_numpy(float), ctrl["gid"].to_numpy(),
                                       B=B_BOOT, seed=SEED + 241)
            rec = {"split": name, "rule": "prior_nm_low_under_hit", "n_treat": int(len(treat)),
                   "n_ctrl": int(len(ctrl)), "diff_pp": float(100 * r["diff"]) if r["diff"] is not None else None,
                   "ci95_pp": [None if x is None else x * 100 for x in r["ci"]], "p_two": r["p_two"]}
            prior_gap_tests.append(rec)
            add_ledger(f"prior_gap_test_low_under_{name}", "prior_gap_tests",
                       f"under hit diff prior_nm_low vs rest {name}", name, len(treat),
                       int(treat["gid"].nunique()), None,
                       hit_rate=float((1 - treat["y"]).mean()), p_value=r["p_two"],
                       note=f"ctrl_hit={float((1-ctrl['y']).mean()):.4f} diff_pp={rec['diff_pp']}")
        # high -> over hit
        high_m = d["prior_nm_high"] == 1
        ctrl2 = d[~high_m]
        treat2 = d[high_m]
        if len(treat2) >= 5 and len(ctrl2) >= 5:
            r = boot_mean_diff_cluster(treat2["y"].to_numpy(float), treat2["gid"].to_numpy(),
                                       ctrl2["y"].to_numpy(float), ctrl2["gid"].to_numpy(),
                                       B=B_BOOT, seed=SEED + 251)
            rec = {"split": name, "rule": "prior_nm_high_over_hit", "n_treat": int(len(treat2)),
                   "n_ctrl": int(len(ctrl2)), "diff_pp": float(100 * r["diff"]) if r["diff"] is not None else None,
                   "ci95_pp": [None if x is None else x * 100 for x in r["ci"]], "p_two": r["p_two"]}
            prior_gap_tests.append(rec)
            add_ledger(f"prior_gap_test_high_over_{name}", "prior_gap_tests",
                       f"over hit diff prior_nm_high vs rest {name}", name, len(treat2),
                       int(treat2["gid"].nunique()), None,
                       hit_rate=float(treat2["y"].mean()), p_value=r["p_two"],
                       note=f"ctrl_hit={float(ctrl2['y'].mean()):.4f} diff_pp={rec['diff_pp']}")
        for col, side, rule_id in [
            ("last2_nm_low", "under", "last2_low"), ("last2_nm_high", "over", "last2_high"),
            ("both_nm_low", "under", "both_low"), ("both_nm_high", "over", "both_high"),
            ("far15_low", "under", "far15_low"), ("far15_high", "over", "far15_high"),
        ]:
            treat = d[d[col] == 1]
            ctrl = d[d[col] != 1]
            if len(treat) >= 5 and len(ctrl) >= 5:
                yt = (1.0 - treat["y"].to_numpy(float)) if side == "under" else treat["y"].to_numpy(float)
                yc = (1.0 - ctrl["y"].to_numpy(float)) if side == "under" else ctrl["y"].to_numpy(float)
                r = boot_mean_diff_cluster(yt, treat["gid"].to_numpy(), yc, ctrl["gid"].to_numpy(),
                                           B=B_BOOT, seed=SEED + 261 + len(prior_gap_tests))
                rec = {"split": name, "rule": f"{rule_id}_{side}_hit", "n_treat": int(len(treat)),
                       "n_ctrl": int(len(ctrl)), "diff_pp": float(100 * r["diff"]) if r["diff"] is not None else None,
                       "ci95_pp": [None if x is None else x * 100 for x in r["ci"]], "p_two": r["p_two"]}
                prior_gap_tests.append(rec)
                add_ledger(f"prior_gap_test_{rule_id}_{side}_{name}", "prior_gap_tests",
                           f"{side} hit diff {col} vs rest {name}", name, len(treat),
                           int(treat["gid"].nunique()), None,
                           hit_rate=float(yt.mean()), p_value=r["p_two"],
                           note=f"ctrl_hit={float(yc.mean()):.4f} diff_pp={rec['diff_pp']}")

    # subgroup differential tests: injury status and back-to-back interactions
    subgroup_tests = []
    oos_hist_rows = hist_all[hist_all["season"].isin(["2024-25", "2025-26"])]
    for tname, d0, base_col, side, sub_col in [
        ("injury_nm_low_under_f3_main", f3_mainrows, "prior_nm_low", "under", "injury_flag"),
        ("injury_nm_high_over_f3_main", f3_mainrows, "prior_nm_high", "over", "injury_flag"),
        ("injury_nm_low_under_f3_all", f3_allrows, "prior_nm_low", "under", "injury_flag"),
        ("b2b_nm_low_under_oos_hist", oos_hist_rows, "prior_nm_low", "under", "b2b"),
        ("b2b_nm_high_over_oos_hist", oos_hist_rows, "prior_nm_high", "over", "b2b"),
        ("b2b_nm_low_under_f3_main", f3_mainrows, "prior_nm_low", "under", "b2b"),
    ]:
        base = d0[d0[base_col] == 1]
        treat = base[base[sub_col] == 1]
        ctrl = base[base[sub_col] == 0]
        if len(treat) >= 5 and len(ctrl) >= 5:
            yt = (1.0 - treat["y"].to_numpy(float)) if side == "under" else treat["y"].to_numpy(float)
            yc = (1.0 - ctrl["y"].to_numpy(float)) if side == "under" else ctrl["y"].to_numpy(float)
            r = boot_mean_diff_cluster(yt, treat["gid"].to_numpy(), yc, ctrl["gid"].to_numpy(),
                                       B=B_BOOT, seed=SEED + 281 + len(subgroup_tests))
            rec = {"test": tname, "split": str(d0["source"].iloc[0]), "n_treat": int(len(treat)),
                   "n_ctrl": int(len(ctrl)), "diff_pp": float(100 * r["diff"]) if r["diff"] is not None else None,
                   "ci95_pp": [None if x is None else x * 100 for x in r["ci"]], "p_two": r["p_two"]}
            subgroup_tests.append(rec)
            add_ledger(f"subgroup_{tname}", "prior_gap_subgroups",
                       f"subgroup diff {tname}", str(d0["source"].iloc[0]), len(treat),
                       int(treat["gid"].nunique()), None,
                       hit_rate=float(yt.mean()), p_value=r["p_two"],
                       note=f"ctrl_hit={float(yc.mean()):.4f} diff_pp={rec['diff_pp']}")
        else:
            rec = {"test": tname, "split": str(d0["source"].iloc[0]), "n_treat": int(len(treat)),
                   "n_ctrl": int(len(ctrl)), "diff_pp": None, "ci95_pp": [None, None], "p_two": None,
                   "insufficient_n": True}
            subgroup_tests.append(rec)
            add_ledger(f"subgroup_{tname}", "prior_gap_subgroups",
                       f"subgroup diff {tname}", str(d0["source"].iloc[0]), len(treat),
                       None, None, insufficient_n=True, p_value=None)
    log("prior-gap rules and tests done")

    # ------------------------------------------------------------------ models
    NUM_COLS = ["line", "p_market", "yes_ask", "no_ask", "spread_proxy", "market_width",
                "r5_mean", "r10_mean", "r10_std", "r5_min_mean", "last_stat", "rest_days",
                "games_7d", "starter_rate5", "over_rate5_at_line", "over_rate10_at_line",
                "line_gap5", "line_z10", "prior_minus_line", "prior_nm_low", "prior_nm_high",
                "last2_gap", "last2_nm_low", "last2_nm_high", "both_nm_low", "both_nm_high",
                "far15_low", "far15_high", "min_trend5", "team_pace10", "opp_allowed_m10",
                "opp_allowed_gap_m10"]
    CAT_COLS = ["market", "posg"]
    CAND_FEATURES = ["line_gap5", "line_z10", "prior_minus_line", "prior_nm_low",
                     "prior_nm_high", "rest_days", "over_rate5_at_line", "r10_std",
                     "last2_gap", "last2_nm_low", "last2_nm_high", "both_nm_low",
                     "both_nm_high", "far15_low", "far15_high", "min_trend5",
                     "team_pace10", "opp_allowed_m10", "opp_allowed_gap_m10", "injury_flag"]

    def make_design(tr, test_frames, num_cols, cat_cols):
        med = {}
        levels = {}
        tr_parts = []
        for c in num_cols:
            m = pd.to_numeric(tr[c], errors="coerce").median()
            if pd.isna(m):
                m = 0.0
            med[c] = float(m)
            tr_parts.append(pd.to_numeric(tr[c], errors="coerce").fillna(m).to_numpy(float).reshape(-1, 1))
        for c in cat_cols:
            lv = sorted(set(tr[c].astype(str)))
            levels[c] = lv
            vals = tr[c].astype(str)
            for l in lv:
                tr_parts.append((vals == l).to_numpy(float).reshape(-1, 1))
        Xtr = np.hstack(tr_parts)
        Xte_list = []
        for te in test_frames:
            parts = []
            for c in num_cols:
                parts.append(pd.to_numeric(te[c], errors="coerce").fillna(med[c]).to_numpy(float).reshape(-1, 1))
            for c in cat_cols:
                vals = te[c].astype(str)
                for l in levels[c]:
                    parts.append((vals == l).to_numpy(float).reshape(-1, 1))
            Xte_list.append(np.hstack(parts))
        return Xtr, Xte_list, med, levels

    def fit_nm_baseline(tr, test_frames, alpha=20.0):
        ytr = tr["near_miss_any"].to_numpy(float)
        gmean = float(ytr.mean()) if len(ytr) else 0.5
        mkt = tr.groupby("market")["near_miss_any"].mean().to_dict()
        mkt_s = {k: float((v * tr[tr.market == k].shape[0] + alpha * gmean) /
                          (tr[tr.market == k].shape[0] + alpha)) for k, v in mkt.items()}
        cell = tr.groupby(["market", "line"])["near_miss_any"].agg(["sum", "size"]).reset_index()
        cell_map = {}
        for _, r in cell.iterrows():
            key = (str(r["market"]), round(float(r["line"]), 1))
            mp = mkt_s.get(str(r["market"]), gmean)
            cell_map[key] = float((r["sum"] + alpha * mp) / (r["size"] + alpha))
        out = []
        for te in test_frames:
            arr = np.empty(len(te), dtype=float)
            mks = te["market"].astype(str).to_numpy()
            lns = te["line"].to_numpy(float)
            for i in range(len(te)):
                key = (mks[i], round(float(lns[i]), 1))
                arr[i] = cell_map.get(key, mkt_s.get(mks[i], gmean))
            out.append(arr)
        return out, {"global_mean": gmean, "market_smoothed": mkt_s, "n_cells": len(cell_map)}

    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.calibration import CalibratedClassifierCV

    def fit_models(tr, test_frames, target_col):
        Xtr, Xte_list, med, levels = make_design(tr, test_frames, NUM_COLS, CAT_COLS)
        ytr = tr[target_col].astype(int).to_numpy()
        sc = StandardScaler().fit(Xtr)
        lr = LogisticRegression(max_iter=2000, C=1.0, solver="lbfgs")
        lr.fit(sc.transform(Xtr), ytr)
        p_lr_tr = lr.predict_proba(sc.transform(Xtr))[:, 1]
        p_lr_te = [lr.predict_proba(sc.transform(X))[:, 1] for X in Xte_list]
        hgb = HistGradientBoostingClassifier(max_iter=HGB_ITERS, max_depth=4, learning_rate=0.05,
                                             min_samples_leaf=40, random_state=SEED)
        hgb_cal = CalibratedClassifierCV(hgb, cv=2 if SMOKE else 3, method="sigmoid")
        hgb_cal.fit(Xtr, ytr)
        p_hgb_tr = hgb_cal.predict_proba(Xtr)[:, 1]
        p_hgb_te = [hgb_cal.predict_proba(X)[:, 1] for X in Xte_list]
        return {"glm": p_lr_te, "hgb": p_hgb_te,
                "glm_train": p_lr_tr, "hgb_train": p_hgb_tr,
                "med": med, "levels": levels, "n_train": len(tr)}

    FOLD_DEFS = [
        {"name": "F1", "train_seasons": ["2023-24"], "test": "hist", "test_season": "2024-25"},
        {"name": "F2", "train_seasons": ["2023-24", "2024-25"], "test": "hist", "test_season": "2025-26"},
        {"name": "F3", "train_seasons": ["2023-24", "2024-25", "2025-26"], "test": "f3", "test_frames": ["main", "all"]},
    ]
    model_records = []
    calibration_rows = []
    fold_audit = {}
    fold_test_frames = {}
    for fd in FOLD_DEFS:
        tr = hist_all[hist_all["season"].isin(fd["train_seasons"])].copy()
        if fd["test"] == "hist":
            te = hist_by_season[fd["test_season"]].copy()
            test_frames = [te]
            frame_names = [fd["name"]]
        else:
            test_frames = [f3_mainrows.copy(), f3_allrows.copy()]
            frame_names = ["F3", "F3_all"]
        train_max = tr["date"].max()
        test_min = min(t["date"].min() for t in test_frames)
        train_g = set(tr["gid"].astype(str))
        test_g = set().union(*[set(t["gid"].astype(str)) for t in test_frames])
        fold_audit[fd["name"]] = {
            "train_seasons": fd["train_seasons"], "n_train": int(len(tr)),
            "train_max_date": train_max, "test_min_date": test_min,
            "train_gids": len(train_g), "test_gids": len(test_g),
            "gid_overlap": int(len(train_g & test_g)),
            "chronological_ok": bool(str(train_max) < str(test_min)),
            "test_frames": {nm: int(len(tf)) for nm, tf in zip(frame_names, test_frames)},
        }
        # side hit (over hit = y) models
        m_over = fit_models(tr, test_frames, "y")
        # near-miss-any models
        m_nm = fit_models(tr, test_frames, "near_miss_any")
        p_base_nm_list, base_meta = fit_nm_baseline(tr, test_frames)
        thr_nm_glm = float(np.quantile(m_nm["glm_train"], 0.90))
        thr_nm_hgb = float(np.quantile(m_nm["hgb_train"], 0.90))

        for j, (tf, fname) in enumerate(zip(test_frames, frame_names)):
            tf = tf.copy()
            tf["p_over_glm"] = m_over["glm"][j]
            tf["p_over_hgb"] = m_over["hgb"][j]
            tf["p_nm_glm"] = m_nm["glm"][j]
            tf["p_nm_hgb"] = m_nm["hgb"][j]
            tf["p_base_nm"] = p_base_nm_list[j]
            tf["thr_nm_glm"] = thr_nm_glm
            tf["thr_nm_hgb"] = thr_nm_hgb
            tf["fold"] = fname
            fold_test_frames[fname] = tf
            y = tf["y"].to_numpy(float)
            nm = tf["near_miss_any"].to_numpy(float)
            gid = tf["gid"].to_numpy()
            # baseline calibrations
            cs_fair = calibration_stats(tf["p_market"].to_numpy(float), y)
            cs_ask = calibration_stats(tf["yes_ask"].to_numpy(float), y)
            cs_base_nm = calibration_stats(tf["p_base_nm"].to_numpy(float), nm)
            if cs_fair:
                calibration_rows.append({"fold": fname, "target": "side_hit_over", "prob_source": "market_fair",
                                         "n": cs_fair["n"], "mean_pred": cs_fair["mean_pred"],
                                         "hit_rate": cs_fair["hit_rate"], "brier": cs_fair["brier"],
                                         "log_loss": cs_fair["log_loss"], "ece_10bin": cs_fair["ece_10bin"],
                                         "cal_intercept": cs_fair["cal_intercept"],
                                         "cal_slope": cs_fair["cal_slope"], "auc": cs_fair["auc"], "note": ""})
            if cs_ask:
                calibration_rows.append({"fold": fname, "target": "side_hit_over", "prob_source": "market_ask",
                                         "n": cs_ask["n"], "mean_pred": cs_ask["mean_pred"],
                                         "hit_rate": cs_ask["hit_rate"], "brier": cs_ask["brier"],
                                         "log_loss": cs_ask["log_loss"], "ece_10bin": cs_ask["ece_10bin"],
                                         "cal_intercept": cs_ask["cal_intercept"],
                                         "cal_slope": cs_ask["cal_slope"], "auc": cs_ask["auc"], "note": ""})
            if cs_base_nm:
                calibration_rows.append({"fold": fname, "target": "near_miss_any", "prob_source": "market_line_base",
                                         "n": cs_base_nm["n"], "mean_pred": cs_base_nm["mean_pred"],
                                         "hit_rate": cs_base_nm["hit_rate"], "brier": cs_base_nm["brier"],
                                         "log_loss": cs_base_nm["log_loss"], "ece_10bin": cs_base_nm["ece_10bin"],
                                         "cal_intercept": cs_base_nm["cal_intercept"],
                                         "cal_slope": cs_base_nm["cal_slope"], "auc": cs_base_nm["auc"], "note": ""})

            for target_name, yv, base_p in [
                ("side_hit_over", y, tf["p_market"].to_numpy(float)),
                ("near_miss_any", nm, tf["p_base_nm"].to_numpy(float)),
            ]:
                for mname, pcol in [("glm", f"p_over_glm" if target_name == "side_hit_over" else "p_nm_glm"),
                                    ("hgb", f"p_over_hgb" if target_name == "side_hit_over" else "p_nm_hgb")]:
                    p_pred = tf[pcol].to_numpy(float)
                    cs = calibration_stats(p_pred, yv)
                    brier_base = float(np.mean((base_p - yv) ** 2))
                    dBrier = float(np.mean((p_pred - yv) ** 2) - brier_base)
                    diff = (p_pred - yv) ** 2 - (base_p - yv) ** 2
                    bt = boot_mean_cluster(diff, gid, B=B_BOOT, seed=SEED + 301 + len(model_records))
                    skill = (1.0 - cs["brier"] / brier_base) if brier_base > 0 else None
                    rec = {
                        "fold": fname, "target": target_name, "model": mname, "n": int(len(tf)),
                        "n_games": int(tf["gid"].nunique()), "n_dates": int(tf["date"].nunique()),
                        "mean_pred": cs["mean_pred"], "hit_rate": cs["hit_rate"],
                        "brier": cs["brier"], "brier_base": brier_base,
                        "dbrier": dBrier, "dbrier_ci95_gid": bt["ci"], "dbrier_p_two": bt["p_two"],
                        "brier_skill_vs_base": skill,
                        "log_loss": cs["log_loss"], "ece_10bin": cs["ece_10bin"],
                        "cal_intercept": cs["cal_intercept"], "cal_slope": cs["cal_slope"],
                        "auc": cs["auc"], "bins": cs["bins"],
                    }
                    if target_name == "side_hit_over":
                        b_ask = float(np.mean((tf["yes_ask"].to_numpy(float) - yv) ** 2))
                        rec["brier_market_ask"] = b_ask
                        rec["brier_skill_vs_ask"] = float(1.0 - cs["brier"] / b_ask) if b_ask > 0 else None
                    model_records.append(rec)
                    calibration_rows.append({"fold": fname, "target": target_name, "prob_source": mname,
                                             "n": cs["n"], "mean_pred": cs["mean_pred"],
                                             "hit_rate": cs["hit_rate"], "brier": cs["brier"],
                                             "log_loss": cs["log_loss"], "ece_10bin": cs["ece_10bin"],
                                             "cal_intercept": cs["cal_intercept"],
                                             "cal_slope": cs["cal_slope"], "auc": cs["auc"], "note": ""})
                    add_ledger(f"model_{target_name}_{mname}_{fname}", "model_oos",
                               f"WF model {target_name} {mname} {fname}", fname, len(tf),
                               int(tf["gid"].nunique()), int(tf["date"].nunique()),
                               hit_rate=cs["hit_rate"], brier=cs["brier"], brier_base=brier_base,
                               dbrier=dBrier, p_value=bt["p_two"],
                               insufficient_n=False,
                               note=f"skill_vs_base={skill} ci={bt['ci']} ece={cs['ece_10bin']}")
        log(f"fold {fd['name']} models done; train={len(tr)} test={[len(t) for t in test_frames]}")

    # candidate feature residual tests (side hit beyond market; near-miss beyond market x line baseline)
    cand_records = []
    for fd in FOLD_DEFS:
        tr = hist_all[hist_all["season"].isin(fd["train_seasons"])].copy()
        if fd["test"] == "hist":
            te = hist_by_season[fd["test_season"]].copy()
        else:
            te = f3_mainrows.copy()
        fname = fd["name"]
        # base probabilities for offsets
        p_base_nm_te_list, _ = fit_nm_baseline(tr, [te])
        p_base_nm_tr_list, _ = fit_nm_baseline(tr, [tr])
        base_maps = {
            "side_hit_over": (tr["p_market"].to_numpy(float), te["p_market"].to_numpy(float)),
            "near_miss_any": (p_base_nm_tr_list[0], p_base_nm_te_list[0]),
        }
        targets = {
            "side_hit_over": (tr["y"].to_numpy(float), te["y"].to_numpy(float)),
            "near_miss_any": (tr["near_miss_any"].to_numpy(float), te["near_miss_any"].to_numpy(float)),
        }
        gid_te = te["gid"].to_numpy()
        for target_name in ["side_hit_over", "near_miss_any"]:
            ytr, yte = targets[target_name]
            off_tr = logit(base_maps[target_name][0])
            off_te = logit(base_maps[target_name][1])
            X0_tr = np.ones((len(tr), 1))
            X0_te = np.ones((len(te), 1))
            b0 = fit_logit_offset(X0_tr, ytr, off_tr)
            p0 = sigmoid(off_te + X0_te @ b0)
            brier0 = float(np.mean((p0 - yte) ** 2))
            for feat in CAND_FEATURES:
                mtr = pd.to_numeric(tr[feat], errors="coerce")
                mte = pd.to_numeric(te[feat], errors="coerce")
                med = float(mtr.median()) if mtr.notna().any() else 0.0
                xtr = mtr.fillna(med).to_numpy(float)
                xte = mte.fillna(med).to_numpy(float)
                mu = float(xtr.mean())
                sd = float(xtr.std(ddof=0))
                const_feat = bool(sd < 1e-9 or float(xte.std(ddof=0)) < 1e-12)
                if const_feat:
                    b = np.array([0.0, 0.0])
                    p1 = p0.copy()
                    brier1 = brier0
                    dB = 0.0
                    bt = {"ci": [0.0, 0.0], "p_two": 1.0}
                else:
                    xtr_s = (xtr - mu) / sd
                    xte_s = (xte - mu) / sd
                    Xtr = np.column_stack([np.ones(len(tr)), xtr_s])
                    Xte = np.column_stack([np.ones(len(te)), xte_s])
                    b = fit_logit_offset(Xtr, ytr, off_tr)
                    p1 = sigmoid(off_te + Xte @ b)
                    brier1 = float(np.mean((p1 - yte) ** 2))
                    dB = brier1 - brier0
                    diff = (p1 - yte) ** 2 - (p0 - yte) ** 2
                    bt = boot_mean_cluster(diff, gid_te, B=B_BOOT, seed=SEED + 401 + len(cand_records))
                cov_tr = float(mtr.notna().mean())
                cov_te = float(mte.notna().mean())
                rec = {"fold": fname, "target": target_name, "feature": feat,
                       "n": int(len(te)), "n_games": int(te["gid"].nunique()),
                       "beta_std": float(b[1]), "coverage_train": cov_tr, "coverage_test": cov_te,
                       "brier_base": brier0, "brier_full": brier1, "dbrier": dB,
                       "dbrier_ci95_gid": bt["ci"], "p_two": bt["p_two"],
                       "const_feature": const_feat}
                cand_records.append(rec)
                add_ledger(f"cand_{target_name}_{feat}_{fname}", "feature_candidates",
                           f"candidate feature {feat} on {target_name} {fname}", fname, len(te),
                           int(te["gid"].nunique()), int(te["date"].nunique()),
                           brier=brier1, brier_base=brier0, dbrier=dB, p_value=bt["p_two"],
                           insufficient_n=False,
                           note=f"beta={b[1]:+.4f} cov={cov_te:.3f} ci={bt['ci']} const={const_feat}")
    log("candidate feature tests done")

    # ------------------------------------------------------------------ strategies
    def apply_rule(df, rule, threshold):
        d = df.copy()
        d = d[np.isfinite(d["yes_ask"]) & np.isfinite(d["no_ask"])]
        d = d[(d["yes_ask"] >= 0.01) & (d["yes_ask"] <= 0.99) &
              (d["no_ask"] >= 0.01) & (d["no_ask"] <= 0.99)]
        d = d[np.isfinite(d["spread_proxy"]) & (d["spread_proxy"] <= 0.0501)]
        if rule == "R1_any":
            a = apply_rule(df, "R1_low", threshold)
            b = apply_rule(df, "R1_high", threshold)
            return pd.concat([a, b], ignore_index=True) if len(a) or len(b) else pd.DataFrame(
                columns=["hit", "price", "fair", "gid", "date", "market", "side"])
        if rule in ("R1_low", "R1_high"):
            if rule == "R1_low":
                s = d[d["prior_nm_low"] == 1].copy()
                s["side"] = "under"
                s["hit"] = 1.0 - s["y"]
                s["price"] = s["no_ask"]
                s["fair"] = 1.0 - s["p_market"]
            else:
                s = d[d["prior_nm_high"] == 1].copy()
                s["side"] = "over"
                s["hit"] = s["y"]
                s["price"] = s["yes_ask"]
                s["fair"] = s["p_market"]
            s = s[(s["price"] >= PRICE_LO) & (s["price"] <= PRICE_HI)]
            return s[["hit", "price", "fair", "gid", "date", "market", "side"]].reset_index(drop=True)
        # model rules
        mname = "glm" if "glm" in rule else "hgb"
        p_over = d[f"p_over_{mname}"].to_numpy(float)
        po = d["yes_ask"].to_numpy(float)
        pn = d["no_ask"].to_numpy(float)
        fee_o = fee_share_per_dollar(po)
        fee_n = fee_share_per_dollar(pn)
        edge_o = p_over - po * (1.0 + fee_o)
        edge_n = (1.0 - p_over) - pn * (1.0 + fee_n)
        if rule.startswith("R3"):
            p_nm = d[f"p_nm_{mname}"].to_numpy(float)
            thr = d[f"thr_nm_{mname}"].to_numpy(float)
            keep_nm = p_nm >= thr
        else:
            keep_nm = np.ones(len(d), dtype=bool)
        choose_over = (edge_o >= edge_n) & (edge_o > threshold) & keep_nm
        choose_under = (~choose_over) & (edge_n > threshold) & keep_nm
        cols = ["gid", "date", "market"]
        over = pd.DataFrame({
            "hit": d["y"].to_numpy(float)[choose_over],
            "price": po[choose_over],
            "fair": d["p_market"].to_numpy(float)[choose_over],
            "gid": d["gid"].to_numpy()[choose_over],
            "date": d["date"].to_numpy()[choose_over],
            "market": d["market"].to_numpy()[choose_over],
            "side": "over",
        })
        under = pd.DataFrame({
            "hit": 1.0 - d["y"].to_numpy(float)[choose_under],
            "price": pn[choose_under],
            "fair": 1.0 - d["p_market"].to_numpy(float)[choose_under],
            "gid": d["gid"].to_numpy()[choose_under],
            "date": d["date"].to_numpy()[choose_under],
            "market": d["market"].to_numpy()[choose_under],
            "side": "under",
        })
        s = pd.concat([over, under], ignore_index=True)
        s = s[(s["price"] >= PRICE_LO) & (s["price"] <= PRICE_HI)]
        return s

    strategy_frames = {
        "F1": fold_test_frames["F1"],
        "F2": fold_test_frames["F2"],
        "OOS_hist": pd.concat([fold_test_frames["F1"], fold_test_frames["F2"]], ignore_index=True),
        "F3_main": fold_test_frames["F3"],
        "F3_all": fold_test_frames["F3_all"],
    }
    RULES = [
        ("R2_glm_edge0", "R2_glm", 0.0),
        ("R2_glm_edge03", "R2_glm", 0.03),
        ("R2_hgb_edge0", "R2_hgb", 0.0),
        ("R2_hgb_edge03", "R2_hgb", 0.03),
        ("R3_nmhigh_glm_edge0", "R3_glm", 0.0),
        ("R3_nmhigh_hgb_edge0", "R3_hgb", 0.0),
    ]
    strategy_records = []
    for split_name, sdf in strategy_frames.items():
        for rname, rtype, thr in RULES:
            bets = apply_rule(sdf, rtype, thr if thr is not None else 0.0)
            n = len(bets)
            rec = {"rule": rname, "split": split_name, "n": int(n),
                   "n_games": int(bets["gid"].nunique()) if n else 0,
                   "n_dates": int(bets["date"].nunique()) if n else 0}
            if n > 0:
                hit = bets["hit"].to_numpy(float)
                price = bets["price"].to_numpy(float)
                fair = bets["fair"].to_numpy(float)
                br = bootstrap_roi_cluster(hit, price, bets["gid"].to_numpy(), B=B_BOOT,
                                           seed=SEED + 501 + len(strategy_records))
                hf = boot_mean_cluster(hit - fair, bets["gid"].to_numpy(), B=B_BOOT,
                                       seed=SEED + 523 + len(strategy_records))
                rec.update({
                    "hit_rate": float(hit.mean()), "mean_price": float(price.mean()),
                    "mean_fair": float(fair.mean()),
                    "hit_minus_fair_pp": float(100.0 * (hit.mean() - fair.mean())),
                    "hit_minus_fair_ci95": [None if x is None else x * 100 for x in hf["ci"]],
                    "hit_minus_fair_p_two": hf["p_two"],
                    "roi_pre_fee": br["roi_pre"], "roi_post_fee": br["roi_post"],
                    "roi_post_fee_ci95_gid": br["ci_game"], "p_roi_le0": br["p_le0"],
                    "insufficient_n": bool(n < MIN_N_BH),
                })
            else:
                rec["insufficient_n"] = True
            strategy_records.append(rec)
            add_ledger(f"strategy_{rname}_{split_name}", "strategy_rules",
                       f"strategy {rname} {split_name}", split_name, rec["n"],
                       rec.get("n_games"), rec.get("n_dates"),
                       hit_rate=rec.get("hit_rate"), mean_price=rec.get("mean_price"),
                       mean_fair=rec.get("mean_fair"),
                       roi_pre=rec.get("roi_pre_fee"), roi_post=rec.get("roi_post_fee"),
                       p_value=rec.get("p_roi_le0"),
                       insufficient_n=rec.get("insufficient_n", True),
                       note=f"hf_pp={rec.get('hit_minus_fair_pp')} p_hf={rec.get('hit_minus_fair_p_two')}")
    log("strategies done")

    # ------------------------------------------------------------------ canonical OOS slice
    canonical_parts = []
    for split_name, sdf in [("F1", strategy_frames["F1"]), ("F2", strategy_frames["F2"]),
                            ("F3_main", strategy_frames["F3_main"])]:
        for which in ["low", "high"]:
            col = "prior_nm_low" if which == "low" else "prior_nm_high"
            s = sdf[sdf[col] == 1].copy()
            s = s[np.isfinite(s["spread_proxy"]) & (s["spread_proxy"] <= 0.0501)]
            if which == "low":
                s["side"] = "under"
                s["outcome"] = (1.0 - s["y"]).astype(int)
                s["price"] = s["no_ask"]
                s["p_fair_side"] = 1.0 - s["p_market"]
                s["p_model"] = 1.0 - s["p_over_hgb"]
                s["p_model_glm"] = 1.0 - s["p_over_glm"]
            else:
                s["side"] = "over"
                s["outcome"] = s["y"].astype(int)
                s["price"] = s["yes_ask"]
                s["p_fair_side"] = s["p_market"]
                s["p_model"] = s["p_over_hgb"]
                s["p_model_glm"] = s["p_over_glm"]
            s = s[(s["price"] >= PRICE_LO) & (s["price"] <= PRICE_HI)]
            s["rule"] = f"prior_nm_{which}_inverse"
            s["split"] = split_name
            canonical_parts.append(s[["date", "outcome", "price", "p_model", "p_model_glm",
                                      "p_fair_side", "gid", "market", "side", "rule", "split",
                                      "source", "season"]])
    canon = pd.concat(canonical_parts, ignore_index=True)
    canon_out = pd.DataFrame({
        "date": canon["date"].astype(str),
        "outcome": canon["outcome"].astype(int),
        "p_market": canon["price"].astype(float),
        "p_model": canon["p_model"].astype(float),
        "p_model_glm": canon["p_model_glm"].astype(float),
        "p_fair_side": canon["p_fair_side"].astype(float),
        "gid": canon["gid"].astype(str),
        "market": canon["market"].astype(str),
        "side": canon["side"].astype(str),
        "rule": canon["rule"].astype(str),
        "split": canon["split"].astype(str),
        "source": canon["source"].astype(str),
        "season": canon["season"].astype(str),
    })
    canon_out.to_parquet(OUT / "oos_canonical_prior_nm_inverse_rows.parquet", index=False)

    def canon_metrics(p_model, p_market, y, gid):
        cs = calibration_stats(p_model, y)
        b_model = float(np.mean((p_model - y) ** 2))
        b_mkt = float(np.mean((p_market - y) ** 2))
        pre, cap_pre, post, cap_post = oe_roi(y, p_market)
        br = bootstrap_roi_cluster(y, p_market, gid, B=B_BOOT, seed=SEED + 601)
        return {
            "n": int(len(y)), "hit_rate": float(y.mean()),
            "brier": b_model, "brier_model": b_model, "brier_market": b_mkt,
            "brier_skill_vs_market": float(1.0 - b_model / b_mkt) if b_mkt > 0 else None,
            "log_loss": cs["log_loss"], "ece_10bin": cs["ece_10bin"],
            "cal_intercept": cs["cal_intercept"], "cal_slope": cs["cal_slope"],
            "roi_pre_fee": float(pre.sum() / cap_pre.sum()),
            "roi_post_fee": float(post.sum() / cap_post.sum()),
            "roi_post_fee_ci95_gid": br["ci_game"], "p_roi_le0": br["p_le0"],
            "dates": int(pd.Series(canon["date"]).nunique()),
            "n_games": int(pd.Series(gid).nunique()),
        }

    yc = canon_out["outcome"].to_numpy(float)
    pc = canon_out["p_market"].to_numpy(float)
    gc = canon_out["gid"].to_numpy()
    canon_summary = {
        "n": int(len(canon_out)),
        "description": "OOS F1(2024-25)+F2(2025-26)+F3_main(Dec-2026) rows where prior-game stat landed "
                       "at today's line +/- 0.5, bet the inverse side at real ask; price band 0.10-0.90, spread<=0.05",
        "hgb": canon_metrics(canon_out["p_model"].to_numpy(float), pc, yc, gc),
        "glm": canon_metrics(canon_out["p_model_glm"].to_numpy(float), pc, yc, gc),
        "raw_rule": canon_metrics(canon_out["p_fair_side"].to_numpy(float), pc, yc, gc),
        "brier_fair_side": float(np.mean((canon_out["p_fair_side"].to_numpy(float) - yc) ** 2)),
    }
    log(f"canonical slice n={len(canon_out)} dates={canon_out['date'].nunique()} "
        f"roi_post={canon_summary['glm']['roi_post_fee']:.4f}")

    # extended canonical slice: union of R1/R2/R3/R4 inverse rules, one bet per leg
    ext_parts = []
    for split_name, sdf in [("F1", strategy_frames["F1"]), ("F2", strategy_frames["F2"]),
                            ("F3_main", strategy_frames["F3_main"])]:
        dd = sdf.copy()
        dd = dd[np.isfinite(dd["spread_proxy"]) & (dd["spread_proxy"] <= 0.0501)]
        dd = dd[(dd["yes_ask"] >= 0.01) & (dd["yes_ask"] <= 0.99) &
                (dd["no_ask"] >= 0.01) & (dd["no_ask"] <= 0.99)]
        low_m = (dd["prior_nm_low"] == 1) | (dd["last2_nm_low"] == 1) | \
                (dd["both_nm_low"] == 1) | (dd["far15_low"] == 1)
        high_m = (dd["prior_nm_high"] == 1) | (dd["last2_nm_high"] == 1) | \
                 (dd["both_nm_high"] == 1) | (dd["far15_high"] == 1)
        for side_name, mask in [("under", low_m), ("over", high_m)]:
            ss = dd[mask].copy()
            if side_name == "under":
                ss["outcome"] = (1.0 - ss["y"]).astype(int)
                ss["price"] = ss["no_ask"]
                ss["p_fair_side"] = 1.0 - ss["p_market"]
                ss["p_model"] = 1.0 - ss["p_over_hgb"]
                ss["p_model_glm"] = 1.0 - ss["p_over_glm"]
            else:
                ss["outcome"] = ss["y"].astype(int)
                ss["price"] = ss["yes_ask"]
                ss["p_fair_side"] = ss["p_market"]
                ss["p_model"] = ss["p_over_hgb"]
                ss["p_model_glm"] = ss["p_over_glm"]
            ss = ss[(ss["price"] >= PRICE_LO) & (ss["price"] <= PRICE_HI)]
            ss["side"] = side_name
            ss["split"] = split_name
            ext_parts.append(ss[["date", "outcome", "price", "p_model", "p_model_glm",
                                 "p_fair_side", "gid", "pid", "market", "line", "side",
                                 "split", "source", "season"]])
    ext = pd.concat(ext_parts, ignore_index=True)
    ext = ext.drop_duplicates(["gid", "pid", "market", "line"], keep="first").reset_index(drop=True)
    ext_out = pd.DataFrame({
        "date": ext["date"].astype(str),
        "outcome": ext["outcome"].astype(int),
        "p_market": ext["price"].astype(float),
        "p_model": ext["p_model"].astype(float),
        "p_model_glm": ext["p_model_glm"].astype(float),
        "p_fair_side": ext["p_fair_side"].astype(float),
        "gid": ext["gid"].astype(str),
        "market": ext["market"].astype(str),
        "side": ext["side"].astype(str),
        "split": ext["split"].astype(str),
        "source": ext["source"].astype(str),
        "season": ext["season"].astype(str),
    })
    ext_out.to_parquet(OUT / "oos_canonical_extended_inverse_rows.parquet", index=False)
    yc_e = ext_out["outcome"].to_numpy(float)
    pc_e = ext_out["p_market"].to_numpy(float)
    gc_e = ext_out["gid"].to_numpy()
    ext_summary = {
        "n": int(len(ext_out)),
        "description": "OOS F1(2024-25)+F2(2025-26)+F3_main(Dec-2026) union of prior-game R1, last-2 R2, "
                       "repeat R3, +/-1.5 R4 inverse rules, one bet per leg, real ask; price band 0.10-0.90, spread<=0.05",
        "hgb": canon_metrics(ext_out["p_model"].to_numpy(float), pc_e, yc_e, gc_e),
        "glm": canon_metrics(ext_out["p_model_glm"].to_numpy(float), pc_e, yc_e, gc_e),
        "raw_rule": canon_metrics(ext_out["p_fair_side"].to_numpy(float), pc_e, yc_e, gc_e),
        "brier_fair_side": float(np.mean((ext_out["p_fair_side"].to_numpy(float) - yc_e) ** 2)),
        "dates": int(ext_out["date"].nunique()),
    }
    log(f"extended canonical n={len(ext_out)} dates={ext_out['date'].nunique()} "
        f"roi_post={ext_summary['glm']['roi_post_fee']:.4f}")

    # ------------------------------------------------------------------ ledger finalize
    led = pd.DataFrame(LEDGER)
    led["p_value"] = pd.to_numeric(led["p_value"], errors="coerce")
    is_test = led["test_type"] == "hypothesis_test"
    led["p_for_bh"] = np.where(is_test, led["p_value"], np.nan)
    # insufficient hypothesis test cells get p=1.0 in multiplicity families
    led.loc[is_test & led["p_for_bh"].isna() & led["insufficient_n"], "p_for_bh"] = 1.0
    # global BH/Holm over hypothesis tests
    q_bh_g = np.full(len(led), np.nan)
    q_holm_g = np.full(len(led), np.nan)
    mask_g = led["p_for_bh"].notna().to_numpy()
    if mask_g.any():
        q_bh_g[mask_g] = bh_adjust(led.loc[mask_g, "p_for_bh"].to_numpy(float))
        q_holm_g[mask_g] = holm_adjust(led.loc[mask_g, "p_for_bh"].to_numpy(float))
    led["q_bh_global"] = q_bh_g
    led["q_holm_global"] = q_holm_g
    # family-wise BH
    q_bh_f = np.full(len(led), np.nan)
    q_holm_f = np.full(len(led), np.nan)
    for fam, g in led.groupby("family"):
        mm = g["p_for_bh"].notna().to_numpy()
        if mm.any():
            idx = g.index[mm]
            q_bh_f[idx] = bh_adjust(g.loc[mm, "p_for_bh"].to_numpy(float))
            q_holm_f[idx] = holm_adjust(g.loc[mm, "p_for_bh"].to_numpy(float))
    led["q_bh_family"] = q_bh_f
    led["q_holm_family"] = q_holm_f
    led = led[["variant_id", "family", "description", "split", "n", "n_games", "n_dates",
               "hit_rate", "mean_price", "mean_fair", "roi_pre_fee", "roi_post_fee",
               "brier", "brier_base", "dbrier", "p_value", "p_for_bh",
               "q_bh_global", "q_holm_global", "q_bh_family", "q_holm_family",
               "insufficient_n", "test_type", "note"]]
    for c in ["n", "n_games", "n_dates"]:
        led[c] = pd.to_numeric(led[c], errors="coerce").astype("Int64")
    led.to_csv(OUT / "multiple_testing_ledger.csv", index=False)

    test_led = led[led["test_type"] == "hypothesis_test"]
    families = {}
    for fam, g in led.groupby("family"):
        families[fam] = {"rows": int(len(g)),
                          "hypothesis_tests": int((g["test_type"] == "hypothesis_test").sum())}
    mt = {
        "n_ledger_rows": int(len(led)),
        "n_hypothesis_tests": int(len(test_led)),
        "n_diagnostic_rows": int((led["test_type"] == "diagnostic").sum()),
        "families": families,
        "global_bh_q_le_005": int((pd.to_numeric(test_led["q_bh_global"], errors="coerce") <= 0.05).sum()),
        "global_holm_q_le_005": int((pd.to_numeric(test_led["q_holm_global"], errors="coerce") <= 0.05).sum()),
        "min_global_bh_q": float(pd.to_numeric(test_led["q_bh_global"], errors="coerce").min()) if len(test_led) else None,
        "min_global_holm_q": float(pd.to_numeric(test_led["q_holm_global"], errors="coerce").min()) if len(test_led) else None,
        "family_bh_q_le_005": int((pd.to_numeric(test_led["q_bh_family"], errors="coerce") <= 0.05).sum()),
        "min_family_bh_q": float(pd.to_numeric(test_led["q_bh_family"], errors="coerce").min()) if len(test_led) else None,
        "note": "BH/Holm computed over all hypothesis-test rows with numeric p (insufficient n<30 cells set to p=1.0); "
                "diagnostic rows excluded from multiplicity but listed in ledger",
    }

    cal_df = pd.DataFrame(calibration_rows)
    cal_df.to_csv(OUT / "calibration_summary.csv", index=False)

    # ------------------------------------------------------------------ leakage checks
    leakage = {
        "max_date_used": HOLDOUT_MAX,
        "hist_max_date": hist_all["date"].max(),
        "f3_max_date": f3_all["date"].max(),
        "all_dates_le_holdout": bool(str(hist_all["date"].max()) <= HOLDOUT_MAX and
                                     str(f3_all["date"].max()) <= HOLDOUT_MAX),
        "folds": fold_audit,
        "feature_causal_prior_box": causal_audit,
        "feature_columns": NUM_COLS + CAT_COLS,
        "outcome_columns_excluded_from_features": ["actual", "margin", "near_miss_any",
                                                    "nm_over_loss", "nm_under_loss", "y"],
        "hist_y_consistency": hist_audit["y_consistency"],
        "f3_outcome_mismatch_excluded": f3_audit["excluded_outcome_mismatch"],
        "f3_box_join": {"excluded_unmatched_box": f3_audit["excluded_unmatched_box"],
                        "excluded_date_mismatch": f3_audit["excluded_date_mismatch"],
                        "excluded_dnp": f3_audit["excluded_dnp"]},
        "f3_et_date_mismatch_vs_game_start_ts": f3_audit["et_date_mismatch_vs_game_start_ts"],
        "hist_date_matches_box_date": True,
        "translated_main_fair_rows_used": 0,
        "hist_fair_eq_ask_rate": hist_audit["fair_eq_ask_rate"],
        "nov28_29_excluded": True,
        "sqlite_opened": False,
        "bets_or_apis": False,
        "maker_roi_claim": False,
        "f3_used_in_fitting": False,
        "note": "WF folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; "
                "F3 train 2023-24..2025-26 -> test Dec-2026 Kalshi main lines (zero refit). "
                "Box features use only games with ET date strictly before the leg date.",
    }

    results = {
        "study": "FBQ-FS-20261229-1749-0129_near_m",
        "title": "NBA near-miss line inversion (replication + extension): inverse-side hit, pregame predictability, multi-game and context signals",
        "generated_at_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT, "smoke": SMOKE,
        "definitions": {
            "near_miss": "half-point NBA player-prop line, losing side misses by minimum 0.5 unit: "
                         "over loss actual=line-0.5 (nm_over_loss) or under loss actual=line+0.5 (nm_under_loss)",
            "inverse_side": "opposite side at the same line; on half-point lines inverse_hit = 1 - side_hit (no push)",
            "prior_game_near_miss_inversion": "pregame-observable rule: prior played game stat == today's line - 0.5 "
                                              "(bet under today) or == today's line + 0.5 (bet over today); "
                                              "extended rules: R1 tight spread<=0.03, R2 last-2-game mean gap +/-0.5, "
                                              "R3 both last two games at gap +/-0.5 same side, R4 prior gap +/-1.5, "
                                              "R5 prior near-miss x injury flag (F3 only).",
            "price_sources": "historical real-vig consensus_main ask (fair != ask); F3 real Kalshi yes/no asks; "
                             "exact Kalshi taker fee ceil(7*p*(1-p)*100)/100 applied as sensitivity on historical asks",
        },
        "data_coverage": {"hist": hist_audit, "f3": f3_audit,
                          "prior_box_features": causal_audit},
        "near_miss_diagnostics": {
            "splits": nm_diag,
            "by_market": nm_diag_by_market,
            "by_line_top": nm_by_line,
        },
        "prior_gap_rules": prior_rule_records,
        "prior_gap_tests": prior_gap_tests,
        "subgroup_tests": subgroup_tests,
        "model_records": model_records,
        "candidate_feature_tests": cand_records,
        "strategy_records": strategy_records,
        "canonical_oos_slice": canon_summary,
        "canonical_extended_slice": ext_summary,
        "multiple_testing": mt,
        "leakage_checks": leakage,
        "paths": {
            "ledger": str(OUT / "multiple_testing_ledger.csv"),
            "calibration": str(OUT / "calibration_summary.csv"),
            "canonical_preds": str(OUT / "oos_canonical_prior_nm_inverse_rows.parquet"),
            "canonical_extended_preds": str(OUT / "oos_canonical_extended_inverse_rows.parquet"),
        },
    }
    with open(OUT / "results.json", "w") as fh:
        json.dump(clean(results), fh, indent=2)
    log(f"results written; ledger={len(led)} rows; hypothesis_tests={len(test_led)}; "
        f"ledger_bh_sig={mt['global_bh_q_le_005']}")
    # print compact summary
    print("\n=== NEAR-MISS DIAGNOSTICS ===")
    for k in ["hist_all", "oos_hist", "f3_main", "f3_all"]:
        b = nm_diag[k]
        print(k, "n", b.get("n"), "nm_share", round(b.get("near_miss_any_share", 0), 4),
              "over_loss_nm", round(b.get("over_loss_near_miss_share") or 0, 4),
              "under_loss_nm", round(b.get("under_loss_near_miss_share") or 0, 4))
    print("\n=== MODEL OOS ===")
    for r in model_records:
        if r["fold"] in ("F1", "F2", "F3"):
            print(r["fold"], r["target"], r["model"], "n", r["n"], "brier", round(r["brier"], 5),
                  "base", round(r["brier_base"], 5), "dB", round(r["dbrier"], 6),
                  "p", round(r["dbrier_p_two"], 4) if r["dbrier_p_two"] is not None else None)
    print("\n=== TOP STRATEGIES (sorted by ROI post) ===")
    srt = sorted([r for r in strategy_records if r.get("n", 0) >= MIN_N_BH],
                 key=lambda x: x.get("roi_post_fee", -9), reverse=True)[:10]
    for r in srt:
        print(r["rule"], r["split"], "n", r["n"], "hit", round(r["hit_rate"], 4),
              "price", round(r["mean_price"], 4), "roi_post", round(r["roi_post_fee"], 4),
              "p", round(r["p_roi_le0"], 4))
    print("\n=== CANONICAL ===")
    print(json.dumps(clean(canon_summary), indent=2)[:1200])
    log("done")


if __name__ == "__main__":
    main()
