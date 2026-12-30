#!/usr/bin/env python3
"""FBQ-FS-20261229-1749-0127 compute: NHL empty-net / goalie-pull timing study.

Reads compact panels from AGENT37_INPUT_DIR (default local work/inputs), writes compact
results.json + multiple_testing_ledger.csv to AGENT37_OUTPUT_DIR. No raw prediction dumps.
All inputs dated <= 2026-12-26. Research only; no DBs, no network, no bets.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
WORK = HERE / "fbq_fs_20261229_1749_0127_work"
INP = Path(os.environ.get("AGENT37_INPUT_DIR", str(WORK / "inputs")))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "out")))
OUT.mkdir(parents=True, exist_ok=True)
CUTOFF = "2026-12-26"
SMOKE = os.environ.get("SMOKE", "0") == "1"
B = 50 if SMOKE else 1000
T0 = time.time()
LOG = []


def log(msg):
    line = f"[compute {time.time() - T0:6.1f}s] {msg}"
    print(line, flush=True)
    LOG.append(line)


# --------------------------------------------------------------------------- helpers
def two_sided_p(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def boot_ratio(num, den, cluster, df, B_=None, seed=0):
    B_ = B if B_ is None else B_
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(cluster).astype(str), sort=False)
    C = len(uniq)
    if C < 2 or den.sum() <= 0:
        return {"point": None, "ci": [None, None], "p": None, "n_clusters": int(C)}
    N = np.bincount(codes, weights=den, minlength=C)
    Y = np.bincount(codes, weights=num, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B_, C))
    nb = N[idx].sum(1)
    yb = Y[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(nb > 0, yb / nb, np.nan)
    return {
        "point": float(num.sum() / den.sum()),
        "ci": [float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5))]
        if np.isfinite(r).sum() > 1 else [None, None],
        "p": two_sided_p(r),
        "n_clusters": int(C),
    }


def boot_mean(num, cluster, seed=0):
    """Bootstrap mean of per-row values (equal stake / equal weight)."""
    num = np.asarray(num, float)
    codes, uniq = pd.factorize(pd.Series(cluster).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"point": float(np.mean(num)) if len(num) else None,
                "ci": [None, None], "p": None, "n_clusters": int(C)}
    N = np.bincount(codes, weights=np.ones(len(num)), minlength=C)
    Y = np.bincount(codes, weights=num, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = N[idx].sum(1)
    yb = Y[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(nb > 0, yb / nb, np.nan)
    return {
        "point": float(num.mean()),
        "ci": [float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5))]
        if np.isfinite(r).sum() > 1 else [None, None],
        "p": two_sided_p(r),
        "n_clusters": int(C),
    }


def boot_diff(a, b, cluster, B_=None, seed=0):
    B_ = B if B_ is None else B_
    a, b = np.asarray(a, float), np.asarray(b, float)
    cluster = np.asarray(cluster)
    point = float(a.mean() - b.mean())
    # Independent two-sample cluster bootstrap when cluster covers a+b; paired otherwise.
    if len(cluster) == len(a) + len(b) and not (len(a) == len(b) == len(cluster)):
        cl = pd.Series(cluster).astype(str)
        codes, uniq = pd.factorize(cl, sort=False)
        C = len(uniq)
        if C < 2:
            return {"point": point, "ci": [None, None], "p": None, "n_clusters": int(C)}
        ca, cb = codes[:len(a)], codes[len(a):]
        Sa = np.bincount(ca, weights=a, minlength=C)
        Na = np.bincount(ca, weights=np.ones(len(a)), minlength=C)
        Sb = np.bincount(cb, weights=b, minlength=C)
        Nb = np.bincount(cb, weights=np.ones(len(b)), minlength=C)
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, C, size=(B_, C))
        na = Na[idx].sum(1)
        nb = Nb[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            ra = np.where(na > 0, Sa[idx].sum(1) / na, np.nan)
            rb = np.where(nb > 0, Sb[idx].sum(1) / nb, np.nan)
            r = ra - rb
    else:
        d = a - b
        codes, uniq = pd.factorize(pd.Series(cluster).astype(str), sort=False)
        C = len(uniq)
        if C < 2:
            return {"point": point, "ci": [None, None], "p": None, "n_clusters": int(C)}
        N = np.bincount(codes, weights=np.ones(len(d)), minlength=C)
        S = np.bincount(codes, weights=d, minlength=C)
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, C, size=(B_, C))
        nb = N[idx].sum(1)
        sb = S[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(nb > 0, sb / nb, np.nan)
    return {
        "point": point,
        "ci": [float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5))]
        if np.isfinite(r).sum() > 1 else [None, None],
        "p": two_sided_p(r),
        "n_clusters": int(C),
    }


def fit_logit(X, y, l2=1e-4, maxit=100):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    beta = np.zeros(X.shape[1])
    for _ in range(maxit):
        eta = np.clip(X @ beta, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        g = X.T @ (y - p) - l2 * beta
        W = p * (1.0 - p)
        H = X.T @ (X * W[:, None]) + l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    eta = np.clip(X @ beta, -30, 30)
    p = 1.0 / (1.0 + np.exp(-eta))
    W = p * (1.0 - p)
    H = X.T @ (X * W[:, None]) + l2 * np.eye(X.shape[1])
    try:
        cov = np.linalg.inv(H)
        se = np.sqrt(np.clip(np.diag(cov), 0, None))
    except np.linalg.LinAlgError:
        se = np.full(X.shape[1], np.nan)
    return beta, se


def pred_logit(X, beta):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(X, float) @ beta, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(y, p, bins=10):
    y, p = np.asarray(y, float), np.asarray(p, float)
    b = np.clip((p * bins).astype(int), 0, bins - 1)
    return float(sum((b == k).mean() * abs(y[b == k].mean() - p[b == k].mean())
                     for k in range(bins) if (b == k).any()))


def taker_fee(ask):
    return np.ceil(0.07 * np.asarray(ask, float) * (1 - np.asarray(ask, float)) * 100 - 1e-12) / 100.0


def pearson(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 5:
        return {"n": int(m.sum()), "r": None, "p": None}
    r, p = stats.pearsonr(x[m], y[m])
    return {"n": int(m.sum()), "r": float(r), "p": float(p)}


LEDGER = []


def led(family, variant, metric, split, n, value, p=None, tradable=True, notes=None):
    LEDGER.append({
        "family": family, "variant": variant, "metric": metric, "split": split,
        "n": int(n) if n is not None else None,
        "value": float(value) if value is not None and np.isfinite(value) else None,
        "p": float(p) if p is not None and np.isfinite(p) else None,
        "tradable": bool(tradable), "notes": notes or "",
    })


def hist_roi(df, side, cluster="date_et", seed=0):
    """Return ROI dict for real-vig sportsbook decimal odds. Pushes excluded."""
    d = df[df["push"] == 0].copy() if "push" in df.columns else df.copy()
    n = len(d)
    if n == 0:
        return {"n": 0, "roi": None, "ci": [None, None], "p": None, "hit": None}
    y = d["y_over"].to_numpy(float)
    if side == "over":
        profit = y * (d["over_dec"].to_numpy(float) - 1.0) - (1.0 - y)
        hit = y
    else:
        profit = (1.0 - y) * (d["under_dec"].to_numpy(float) - 1.0) - y
        hit = 1.0 - y
    bg = boot_mean(profit, d[cluster], seed=seed)
    return {
        "n": int(n), "roi": float(profit.mean()), "ci": bg["ci"], "p": bg["p"],
        "hit": float(hit.mean()), "n_clusters": bg["n_clusters"],
        "mean_dec": float(d[f"{side}_dec"].mean()),
    }


def kalshi_roi(df, side, ask_col, hit_col, cluster="date_et", seed=0):
    d = df.copy()
    n = len(d)
    if n == 0:
        return {"n": 0, "roi": None, "ci": [None, None], "p": None, "hit": None}
    ask = d[ask_col].to_numpy(float)
    fee = taker_fee(ask)
    cost = ask + fee
    hit = d[hit_col].to_numpy(float)
    profit = hit - cost
    bg = boot_ratio(profit, cost, d[cluster], d, seed=seed)
    return {
        "n": int(n), "roi": bg["point"], "ci": bg["ci"], "p": bg["p"],
        "hit": float(hit.mean()), "mean_ask": float(ask.mean()),
        "mean_cost": float(cost.mean()), "n_clusters": bg["n_clusters"],
    }


def qcuts(x, q=0.25):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 10:
        return None, None
    return float(np.quantile(x, q)), float(np.quantile(x, 1 - q))


def calibrate_logit_base(df, p_col, y_col, split_col="split"):
    """Return fit/oos metrics for raw p_market and logistic recalibration."""
    out = {}
    for sp in ["fit", "oos", "full"]:
        d = df if sp == "full" else df[df[split_col] == sp]
        d = d[np.isfinite(d[p_col]) & np.isfinite(d[y_col])]
        if len(d) == 0:
            continue
        y = d[y_col].to_numpy(float)
        p = np.clip(d[p_col].to_numpy(float), 1e-6, 1 - 1e-6)
        Xc = np.column_stack([np.ones(len(d)), logit(p)])
        bc, _ = fit_logit(Xc, y, l2=1e-6)
        out[sp] = {
            "n": int(len(d)), "brier": brier(y, p), "logloss": logloss(y, p),
            "ece": ece(y, p), "hit": float(y.mean()), "mean_p": float(p.mean()),
            "bias": float(y.mean() - p.mean()),
            "cal_slope": float(bc[1]), "cal_intercept": float(bc[0]),
        }
    return out


def logit_incremental(df, p_col, y_col, feat_col, split_col="split", cluster_col="date_et",
                      family="", tag="", seed=0):
    """Baseline logit(mkt) vs + standardized feature: fit on fit, evaluate OOS; log variants."""
    d = df.copy()
    need = [p_col, y_col, feat_col, split_col, cluster_col]
    d = d[np.all(np.isfinite(d[need].astype(float).to_numpy()), axis=1)] if False else d
    for c in [p_col, y_col, feat_col]:
        d = d[np.isfinite(pd.to_numeric(d[c], errors="coerce"))]
    if len(d) == 0:
        return None
    y = d[y_col].to_numpy(float)
    p_m = np.clip(d[p_col].to_numpy(float), 1e-6, 1 - 1e-6)
    z = d[feat_col].to_numpy(float)
    sp = d[split_col].astype(str).to_numpy()
    fit, oos = sp == "fit", sp == "oos"
    if fit.sum() < 30 or oos.sum() < 10:
        return {"n_fit": int(fit.sum()), "n_oos": int(oos.sum()), "note": "insufficient split"}
    mu, sd = float(z[fit].mean()), float(z[fit].std())
    if not np.isfinite(sd) or sd <= 0:
        sd = 1.0
    zs = (z - mu) / sd
    Xb = np.column_stack([np.ones(len(d)), logit(p_m)])
    Xi = np.column_stack([np.ones(len(d)), logit(p_m), zs])
    bb, seb = fit_logit(Xb[fit], y[fit])
    bi, sei = fit_logit(Xi[fit], y[fit])
    p_base = pred_logit(Xb, bb)
    p_inc = pred_logit(Xi, bi)
    yf, yof = y[fit], y[oos]
    pbf, pof = p_base[fit], p_base[oos]
    pif, pio = p_inc[fit], p_inc[oos]
    delta_b_fit = brier(yf, pbf) - brier(yf, pif)
    delta_b_oos = brier(yof, pof) - brier(yof, pio)
    delta_l_oos = logloss(yof, pof) - logloss(yof, pio)
    # per-row squared-error improvement on OOS, cluster boot
    imp = (y[oos] - pof) ** 2 - (y[oos] - pio) ** 2
    bd = boot_mean(imp, d.loc[oos, cluster_col], seed=seed)
    # Wald p on feature coefficient from fit
    zstat = float(bi[2] / sei[2]) if sei[2] > 0 else np.nan
    p_wald = float(2 * stats.norm.sf(abs(zstat))) if np.isfinite(zstat) else None
    zstat_b = float(bb[1] / seb[1]) if seb[1] > 0 else np.nan
    res = {
        "feature": feat_col, "n_fit": int(fit.sum()), "n_oos": int(oos.sum()),
        "coef_mkt": float(bi[1]), "coef_feat_std": float(bi[2]), "se_feat": float(sei[2]),
        "z_feat": zstat, "p_wald_fit": p_wald,
        "coef_mkt_z": zstat_b,
        "brier_base_oos": brier(yof, pof), "brier_inc_oos": brier(yof, pio),
        "delta_brier_oos": float(delta_b_oos), "delta_logloss_oos": float(delta_l_oos),
        "delta_brier_fit": float(delta_b_fit),
        "delta_brier_oos_boot": bd,
    }
    led(family, f"{tag}logit_inc_{feat_col}_delta_brier_oos", "delta_brier_oos_improvement",
        "oos", int(oos.sum()), delta_b_oos, bd["p"],
        notes=f"Wald p_fit={p_wald:.4g}; coef_z={bi[2]:.4g}; delta_logloss_oos={delta_l_oos:.5f}")
    led(family, f"{tag}logit_inc_{feat_col}_coef_z", "logit_coef_z_fit", "fit",
        int(fit.sum()), zstat, p_wald,
        notes=f"coef_feat_std={bi[2]:.4g}; delta_brier_oos={delta_b_oos:.5f}")
    return res


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return q
    order = idx[np.argsort(p[idx])]
    m = len(order)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.clip(ranked, 0, 1)
    return q


# --------------------------------------------------------------------------- load inputs
log(f"loading inputs from {INP} (smoke={SMOKE}, B={B})")
ht = pd.read_parquet(INP / "team_totals_hist.parquet")
pp = pd.read_parquet(INP / "player_points_hist.parquet")
f3t = pd.read_parquet(INP / "f3_totals_panel.parquet")
f3p = pd.read_parquet(INP / "f3_pts_panel.parquet")
pg = pd.read_parquet(INP / "player_games.parquet")
tg = pd.read_parquet(INP / "team_games.parquet")
pbp = pd.read_parquet(INP / "pbp_team_games.parquet")
gm = pd.read_parquet(INP / "game_master.parquet")
coverage_audit = json.load(open(INP / "coverage_audit.json"))
log(f"loaded shapes ht={ht.shape} pp={pp.shape} f3t={f3t.shape} f3p={f3p.shape} pg={pg.shape} tg={tg.shape} pbp={pbp.shape} gm={gm.shape}")
# cutoff assertions
for nm, d, col in [("ht", ht, "date_et"), ("pp", pp, "date_et"), ("f3t", f3t, "date_et"),
                   ("f3p", f3p, "date_et"), ("pg", pg, "date_et"), ("gm", gm, "date_et"),
                   ("tg", tg, "date_et"), ("pbp", pbp, "date")]:
    assert d[col].astype(str).max() <= CUTOFF, f"{nm} exceeds cutoff: {d[col].max()}"
for c in ["translated_main_fair", "fs_parlay_legs"]:
    assert not any(c in d.columns for d in [ht, pp, f3t, f3p]), f"banned synthetic field {c} present"

R = {
    "meta": {
        "study": "FBQ-FS-20261229-1749-0127",
        "topic": "NHL empty-net / goalie-pull timing: team totals, player points, near-miss lines & inverse side",
        "cutoff_et": CUTOFF,
        "bootstrap_B": B,
        "taker_fee": "ceil(0.07 * ask * (1-ask) * 100)/100 per contract",
        "real_vig_only": True,
        "synthetic_ask_used": False,
        "maker_claim_allowed": False,
        "fit_split_hist": "fit <= 2025-06-30; oos >= 2025-10-01",
        "fit_split_kalshi": "fit <= 2026-12-12; oos >= 2026-12-13",
        "inputs_dir": str(INP),
    },
    "audits": {},
    "hist_team_totals": {},
    "hist_player_points": {},
    "kalshi_f3_totals": {},
    "kalshi_f3_pts": {},
    "mechanism": {},
    "near_miss_inverse": {},
}

# --------------------------------------------------------------------------- audits
log("audits / leakage checks")
f3t_out_mm = int((f3t["y_yes"] != (f3t["total"] > f3t["line"]).astype(float)).sum()) if "total" in f3t.columns else None
f3t_date_mm = int((f3t["sd"].astype(str) != f3t["date_et"].astype(str)).sum())
f3p_valid = f3p[f3p["actual_pts"].notna() & f3p["valid_ask"].astype(bool)].copy()
f3p_missing_games = sorted(f3p.loc[f3p["actual_pts"].isna(), "gid"].dropna().astype(str).unique().tolist())
val = f3p[f3p["result"].isin(["yes", "no"]) & f3p["actual_pts"].notna()].copy()
grade_agree = float(((val["result"] == "yes").astype(float) == (val["actual_pts"] > val["line"]).astype(float)).mean()) if len(val) else None
leak_tg = tg.merge(pbp[["gid", "team", "first_pull_rem_s", "pulled_p3"]], on=["gid", "team"], how="inner")
leak_tg["same_pull_time"] = np.where(leak_tg["pulled_p3"] == 1, leak_tg["first_pull_rem_s"], 0.0)
leak_corr_same = float(leak_tg[["pull_secs", "same_pull_time"]].corr().iloc[0, 1])
leak_corr_prior = float(leak_tg[["pull_secs", "team_pull_time"]].corr().iloc[0, 1])
first_date = tg["date_et"].min()
coach_n_first = int((tg.loc[tg.date_et == first_date, "coach_n_prior"] == 0).sum())
R["audits"] = {
    "panels": {
        "hist_team_totals": {"n": int(len(ht)), "games": int(ht.gid.nunique()), "dates": int(ht.date_et.nunique()),
                             "date_min": str(ht.date_et.min()), "date_max": str(ht.date_et.max()),
                             "push": int(ht["push"].sum()), "splits": ht["split"].value_counts().to_dict(),
                             "sources": ht["source"].value_counts().to_dict()},
        "hist_player_points": {"n": int(len(pp)), "games": int(pp.gid.nunique()), "dates": int(pp.date_et.nunique()),
                               "date_min": str(pp.date_et.min()), "date_max": str(pp.date_et.max()),
                               "splits": pp["split"].value_counts().to_dict(),
                               "vig_mean": float(pp["vig"].mean()), "lines": pp["line"].value_counts().to_dict()},
        "f3_totals": {"tickers": int(len(f3t)), "games": int(f3t.gid.nunique()), "dates": int(f3t.sd.nunique()),
                      "date_min": str(f3t.sd.min()), "date_max": str(f3t.sd.max()),
                      "outcome_mismatch_vs_box": f3t_out_mm, "date_et_mismatch": f3t_date_mm},
        "f3_pts": {"rows": int(len(f3p)), "valid_rows": int(len(f3p_valid)), "tickers": int(f3p.ticker.nunique()),
                   "games": int(f3p.gid.nunique()), "dates": int(f3p.date_et.nunique()),
                   "date_min": str(f3p.date_et.min()), "date_max": str(f3p.date_et.max()),
                   "actual_missing_rows": int(f3p.actual_pts.isna().sum()),
                   "actual_missing_games": f3p_missing_games,
                   "grade_agree_n": int(len(val)), "grade_agree_rate": grade_agree},
        "pbp": {"games": int(pbp.gid.nunique()), "team_games": int(len(pbp)),
                "date_min": str(pbp.date.min()), "date_max": str(pbp.date.max()),
                "pull_rate": float(pbp.pulled_p3.mean()),
                "mean_first_pull_rem_pulled": float(pbp.loc[pbp.pulled_p3 == 1, "first_pull_rem_s"].mean())},
        "player_games": {"rows": int(len(pg)), "games": int(pg.gid.nunique()), "dates": int(pg.date_et.nunique()),
                         "pbp_matched_games": int(pg.loc[pg.pulled_p3.notna(), "gid"].nunique())},
    },
    "leakage_checks": {
        "all_inputs_date_max_le_cutoff": True,
        "strict_prior_coach_first_date_n_zero": coach_n_first,
        "strict_prior_coach_first_date_rows": int((tg.date_et == first_date).sum()),
        "pull_secs_corr_same_game_pull_time": leak_corr_same,
        "pull_secs_corr_prior_team_pull_time": leak_corr_prior,
        "f3_pts_grade_agree_vs_existing_settled": grade_agree,
        "f3_pts_grade_agree_n": int(len(val)),
        "f3_pts_grade_excluded_games": f3p_missing_games,
        "synthetic_ask_used": False,
        "sqlite_opened": False,
        "live_model_code_edited": False,
        "bet_or_trading_api_called": False,
        "max_feature_outcome_corr_kalshi_totals": float(
            max(abs(f3t[["home_coach_agg", "away_coach_agg", "home_team_pull_time", "away_team_pull_time"]]
                    .corrwith(f3t["y_yes"]).fillna(0).abs()))),
    },
    "coverage_audit_summary": {
        "full_f3_coverage_gate": coverage_audit.get("full_f3_coverage_gate"),
        "quote_time_log_le_2026_12_26": coverage_audit.get("quote_time_log_le_2026_12_26"),
        "quote_time_log_by_sport": [x for x in coverage_audit.get("quote_time_log_by_sport_le_cut", [])
                                    if isinstance(x, dict) and x.get("sport") == "icehockey_nhl"],
        "results_jsonl_totals": coverage_audit.get("results_jsonl_totals") or coverage_audit.get("results_jsonl"),
        "maker_diagnostic": coverage_audit.get("maker_diagnostic"),
    },
}

# --------------------------------------------------------------------------- 1. historical team totals
log("family: historical real-vig team totals")
ht = ht.copy()
ht["coach_agg_sum"] = ht["home_coach_agg"] + ht["away_coach_agg"]
ht["coach_agg_diff"] = ht["home_coach_agg"] - ht["away_coach_agg"]
ht["coach_time_sum"] = ht["home_coach_pull_time"] + ht["away_coach_pull_time"]
ht["team_time_sum"] = ht["home_team_pull_time"] + ht["away_team_pull_time"]
ht["coach_rate_sum"] = ht["home_coach_pull_rate"] + ht["away_coach_pull_rate"]
ht["team_agg_sum"] = ht["home_team_agg"] + ht["away_team_agg"]
ht["coach_resid_time"] = (ht["home_coach_pull_time"] - ht["home_team_pull_time"]) + \
                         (ht["away_coach_pull_time"] - ht["away_team_pull_time"])
ht["coach_resid_rate"] = (ht["home_coach_pull_rate"] - ht["home_team_pull_rate"]) + \
                         (ht["away_coach_pull_rate"] - ht["away_team_pull_rate"])
ht["coach_en_sum"] = (ht["home_coach_en_for"] + ht["home_coach_en_ga"] +
                      ht["away_coach_en_for"] + ht["away_coach_en_ga"])
ht["coach_rate_diff"] = ht["home_coach_pull_rate"] - ht["away_coach_pull_rate"]
ht["coach_time_diff"] = ht["home_coach_pull_time"] - ht["away_coach_pull_time"]
ht["coach_down2_sum"] = ht["home_coach_down2_rate"] + ht["away_coach_down2_rate"]
ht["is_fit"] = ht["split"] == "fit"
ht["is_oos"] = ht["split"] == "oos"
HT_FEATS = ["coach_agg_sum", "coach_agg_diff", "coach_time_sum", "team_time_sum",
            "coach_rate_sum", "team_agg_sum", "coach_resid_time", "coach_resid_rate",
            "coach_en_sum", "coach_rate_diff", "coach_time_diff", "coach_down2_sum"]
ht_res = {"n": int(len(ht)), "baseline": {}, "features": {}, "near_miss": {}}
for sp in ["fit", "oos", "full"]:
    d = ht if sp == "full" else ht[ht["split"] == sp]
    for side in ["over", "under"]:
        r = hist_roi(d, side, cluster="date_et", seed=100 + (0 if side == "over" else 1) + len(sp))
        ht_res["baseline"][f"{side}_{sp}"] = r
        led("hist_team_totals", f"baseline_{side}", "roi", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes=f"hit={r['hit']:.4f}; mean_dec={r['mean_dec']:.4f}")
    cb = calibrate_logit_base(d, "p_over_novig", "y_over")
    ht_res["baseline"][f"calibration_{sp}"] = cb.get(sp)
    if sp in cb:
        led("hist_team_totals", f"baseline_market_calibration_{sp}", "brier", sp, cb[sp]["n"],
            cb[sp]["brier"], None, tradable=False,
            notes=f"logloss={cb[sp]['logloss']:.5f}; ece={cb[sp]['ece']:.5f}; bias={cb[sp]['bias']:.4f}")

# fit-only quartile cutoffs (no lookahead)
for feat in HT_FEATS:
    qlo, qhi = qcuts(ht.loc[ht.split == "fit", feat], 0.25)
    if qlo is None or qhi is None or qhi <= qlo:
        continue
    ht[f"{feat}_hi"] = (ht[feat] >= qhi).astype(int)
    ht[f"{feat}_lo"] = (ht[feat] <= qlo).astype(int)
    f_res = {"qlo": qlo, "qhi": qhi}
    # correlation with outcome / market residual (cluster by date: use simple pearson + note)
    ct = pearson(ht[feat], ht["y_over"])
    ca = pearson(ht[feat], ht["actual_total"])
    f_res["corr_y_over"] = ct
    f_res["corr_actual_total"] = ca
    led("hist_team_totals", f"corr_{feat}_y_over", "pearson_r", "full", ct["n"], ct["r"], ct["p"],
        tradable=False, notes="pregame prior feature vs over outcome")
    led("hist_team_totals", f"corr_{feat}_actual_total", "pearson_r", "full", ca["n"], ca["r"], ca["p"],
        tradable=False, notes="pregame prior feature vs realized total")
    # logistic incremental full split
    inc = logit_incremental(ht, "p_over_novig", "y_over", feat, split_col="split",
                            cluster_col="date_et", family="hist_team_totals", tag="team_totals_",
                            seed=200 + len(LEDGER))
    f_res["logit_inc"] = inc
    # ROI rules
    rules = {
        "over_high": ht[f"{feat}_hi"] == 1,
        "under_low": ht[f"{feat}_lo"] == 1,
        "over_low": ht[f"{feat}_lo"] == 1,
        "under_high": ht[f"{feat}_hi"] == 1,
    }
    f_res["rules"] = {}
    for rname, mask in rules.items():
        side = rname.split("_")[0]
        eval_splits = ["fit", "oos"]
        for sp in eval_splits:
            d = ht[mask & (ht["split"] == sp)]
            r = hist_roi(d, side, cluster="date_et", seed=300 + len(LEDGER))
            f_res["rules"][f"{rname}_{sp}"] = r
            led("hist_team_totals", f"{feat}_{rname}_{sp}", "roi", sp, r["n"], r["roi"], r["p"],
                tradable=True, notes=f"cutoffs fit q25={qlo:.4g},q75={qhi:.4g}; hit={r['hit']:.4f}")
    # spread hi vs lo (over outcome) full/oos
    for sp in ["fit", "oos"]:
        d = ht[ht["split"] == sp]
        hi, lo = d[d[f"{feat}_hi"] == 1], d[d[f"{feat}_lo"] == 1]
        if len(hi) >= 10 and len(lo) >= 10:
            bd = boot_diff(hi["y_over"].to_numpy(float), lo["y_over"].to_numpy(float),
                           pd.concat([hi["date_et"], lo["date_et"]], ignore_index=True).values[:0].tolist()
                           if False else np.concatenate([hi["date_et"].values, lo["date_et"].values]),
                           seed=350 + len(LEDGER))
            f_res[f"over_hi_minus_lo_{sp}"] = {"hi_n": len(hi), "lo_n": len(lo),
                                               "hi_hit": float(hi["y_over"].mean()),
                                               "lo_hit": float(lo["y_over"].mean()), "diff": bd}
            led("hist_team_totals", f"{feat}_over_hit_high_minus_low_{sp}", "hit_diff", sp,
                len(hi) + len(lo), bd["point"], bd["p"], tradable=False,
                notes=f"hi={hi['y_over'].mean():.4f}, lo={lo['y_over'].mean():.4f}")
    ht_res["features"][feat] = f_res

# near-miss / inverse historical team totals
d = ht[ht["push"] == 0].copy()
d["just_over"] = (d["actual_total"] - d["line"]) == 0.5
d["just_under"] = (d["line"] - d["actual_total"]) == 0.5
nm = {
    "n_nonpush": int(len(d)),
    "just_over_n": int(d.just_over.sum()), "just_under_n": int(d.just_under.sum()),
    "just_over_share": float(d.just_over.mean()), "just_under_share": float(d.just_under.mean()),
    "just_over_over_dec_mean": float(d.loc[d.just_over, "over_dec"].mean()) if d.just_over.any() else None,
    "just_under_over_dec_mean": float(d.loc[d.just_under, "over_dec"].mean()) if d.just_under.any() else None,
    "just_over_under_dec_mean": float(d.loc[d.just_over, "under_dec"].mean()) if d.just_over.any() else None,
    "just_under_under_dec_mean": float(d.loc[d.just_under, "under_dec"].mean()) if d.just_under.any() else None,
}
# outcome-defined just-over/jus-under are lookahead descriptive: mean over/under ROI on those games (not tradable)
for tag, mask, side in [("outcome_just_over", d.just_over, "over"), ("outcome_just_over_inverse", d.just_over, "under"),
                        ("outcome_just_under", d.just_under, "under"), ("outcome_just_under_inverse", d.just_under, "over")]:
    sub = d[mask]
    if len(sub) > 0:
        r = hist_roi(sub, side, cluster="date_et", seed=400 + len(LEDGER))
        nm[tag] = r
        led("hist_team_totals_near_miss", tag, "roi", "full", r["n"], r["roi"], None,
            tradable=False, notes="selected on realized total; descriptive only")
# pregame near-coinflip lines (|p_novig - 0.5| <= 0.02) and inverse
for tag, mask in [("near_coinflip", (ht.p_over_novig - 0.5).abs() <= 0.02),
                  ("near_coinflip_inverse", (ht.p_over_novig - 0.5).abs() <= 0.02)]:
    side = "over" if tag == "near_coinflip" else "under"
    for sp in ["fit", "oos"]:
        sub = ht[mask & (ht["split"] == sp)]
        r = hist_roi(sub, side, cluster="date_et", seed=420 + len(LEDGER))
        nm[f"{tag}_{side}_{sp}"] = r
        led("hist_team_totals_near_miss", f"{tag}_{side}_{sp}", "roi", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes="pregame-defined near-coinflip line")
# prior-game near-miss inverse: build previous game per team from ht panel
log("ht prior-game near-miss inverse")
hm = ht[["gid", "date_et", "home_team", "away_team", "line", "actual_total", "over_dec", "under_dec"]].copy()
long_rows = []
for side in ["home_team", "away_team"]:
    x = hm[["gid", "date_et", side, "line", "actual_total"]].rename(columns={side: "team"})
    long_rows.append(x)
lt = pd.concat(long_rows, ignore_index=True).sort_values(["team", "date_et", "gid"])
lt["prev_gid"] = lt.groupby("team")["gid"].shift(1)
lt["prev_line"] = lt.groupby("team")["line"].shift(1)
lt["prev_actual"] = lt.groupby("team")["actual_total"].shift(1)
lt["prev_date"] = lt.groupby("team")["date_et"].shift(1)
lt["prev_just_miss"] = ((lt["prev_actual"] - lt["prev_line"]).abs() == 0.5).astype(float)
lt["prev_just_miss"] = np.where(lt["prev_actual"].notna(), lt["prev_just_miss"], np.nan)
pm = lt.groupby("gid", as_index=False).agg(prev_just_miss_home=("prev_just_miss", "first"))
# need home/away separately: derive home team row vs away row
home_pm = lt[lt["team"].isin(ht["home_team"])].copy()  # not distinguishing; build via merge instead
ht_pm = ht[["gid", "home_team", "away_team", "split"]].copy()
# join home team's prev flag and away team's prev flag
x = lt[["gid", "team", "prev_just_miss", "prev_actual", "prev_line"]].rename(
    columns={"team": "home_team", "prev_just_miss": "home_prev_jm", "prev_actual": "home_prev_actual", "prev_line": "home_prev_line"})
ht_pm = ht_pm.merge(x, on=["gid", "home_team"], how="left")
x2 = lt[["gid", "team", "prev_just_miss", "prev_actual", "prev_line"]].rename(
    columns={"team": "away_team", "prev_just_miss": "away_prev_jm", "prev_actual": "away_prev_actual", "prev_line": "away_prev_line"})
ht_pm = ht_pm.merge(x2, on=["gid", "away_team"], how="left")
ht_pm["any_prev_jm"] = ((ht_pm["home_prev_jm"] == 1) | (ht_pm["away_prev_jm"] == 1)).astype(int)
ht_pm = ht_pm.merge(ht[["gid", "split"]].drop(columns=["split"]), on="gid", how="left") if False else ht_pm
ht["any_prev_jm"] = ht_pm["any_prev_jm"].values
ht["any_prev_jm"] = np.where(ht_pm["home_prev_actual"].notna() | ht_pm["away_prev_actual"].notna(), ht["any_prev_jm"], np.nan)
for sp in ["fit", "oos"]:
    for side, tag in [("over", "nearmiss_inverse_over"), ("under", "nearmiss_inverse_under")]:
        sub = ht[(ht["any_prev_jm"] == 1) & (ht["split"] == sp)]
        r = hist_roi(sub, side, cluster="date_et", seed=440 + len(LEDGER))
        nm[f"prior_game_{tag}_{sp}"] = r
        led("hist_team_totals_near_miss", f"prior_game_{tag}_{sp}", "roi", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes="at least one team's previous game landed 0.5 from its line")
ht_res["near_miss"] = nm
R["hist_team_totals"] = ht_res

# --------------------------------------------------------------------------- 2. historical player points
log("family: historical real-vig player points")
pp = pp.copy()
pp["coach_agg_sum"] = pp["own_coach_agg"] + pp["opp_coach_agg"]
pp["coach_agg_diff"] = pp["own_coach_agg"] - pp["opp_coach_agg"]
pp["coach_time_sum"] = pp["own_coach_pull_time"] + pp["opp_coach_pull_time"]
pp["team_time_sum"] = pp["own_team_pull_time"] + pp["opp_team_pull_time"]
pp["coach_rate_sum"] = pp["own_coach_pull_rate"] + pp["opp_coach_pull_rate"]
pp["coach_rate_diff"] = pp["own_coach_pull_rate"] - pp["opp_coach_pull_rate"]
pp["own_coach_en_sum"] = pp["own_coach_en_for"] + pp["own_coach_en_ga"]
pp["opp_coach_en_sum"] = pp["opp_coach_en_for"] + pp["opp_coach_en_ga"]
PP_FEATS = ["own_coach_agg", "opp_coach_agg", "coach_agg_sum", "coach_agg_diff",
            "own_coach_pull_time", "own_team_pull_time", "pull_secs", "coach_time_sum",
            "coach_rate_sum", "coach_rate_diff", "own_coach_en_sum", "opp_coach_en_sum"]
pp_res = {"n": int(len(pp)), "baseline": {}, "features": {}, "near_miss": {}}
for sp in ["fit", "oos", "full"]:
    d = pp if sp == "full" else pp[pp["split"] == sp]
    for side in ["over", "under"]:
        r = hist_roi(d, side, cluster="date_et", seed=500 + len(sp) + (0 if side == "over" else 1))
        pp_res["baseline"][f"{side}_{sp}"] = r
        led("hist_player_points", f"baseline_{side}", "roi", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes=f"hit={r['hit']:.4f}; mean_dec={r['mean_dec']:.4f}")
    cb = calibrate_logit_base(d, "p_over_novig", "y_over")
    pp_res["baseline"][f"calibration_{sp}"] = cb.get(sp)
    if sp in cb:
        led("hist_player_points", f"baseline_market_calibration_{sp}", "brier", sp, cb[sp]["n"],
            cb[sp]["brier"], None, tradable=False,
            notes=f"logloss={cb[sp]['logloss']:.5f}; ece={cb[sp]['ece']:.5f}; bias={cb[sp]['bias']:.4f}")
# line 0.5 baseline
for sp in ["fit", "oos"]:
    for side in ["over", "under"]:
        d = pp[(pp["line"] == 0.5) & (pp["split"] == sp)]
        r = hist_roi(d, side, cluster="date_et", seed=520 + len(LEDGER))
        pp_res["baseline"][f"line05_{side}_{sp}"] = r
        led("hist_player_points", f"line05_baseline_{side}_{sp}", "roi", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes=f"hit={r['hit']:.4f}; mean_dec={r['mean_dec']:.4f}")
for feat in PP_FEATS:
    qlo, qhi = qcuts(pp.loc[pp.split == "fit", feat], 0.25)
    if qlo is None or qhi is None or qhi <= qlo:
        log(f"skip pp feature {feat} (missing/constant)")
        continue
    pp[f"{feat}_hi"] = (pp[feat] >= qhi).astype(int)
    pp[f"{feat}_lo"] = (pp[feat] <= qlo).astype(int)
    f_res = {"qlo": qlo, "qhi": qhi}
    ct = pearson(pp[feat], pp["y_over"])
    ca = pearson(pp[feat], pp["actual"])
    f_res["corr_y_over"] = ct
    f_res["corr_actual_points"] = ca
    led("hist_player_points", f"corr_{feat}_y_over", "pearson_r", "full", ct["n"], ct["r"], ct["p"],
        tradable=False, notes="pregame feature vs over outcome")
    led("hist_player_points", f"corr_{feat}_actual_points", "pearson_r", "full", ca["n"], ca["r"], ca["p"],
        tradable=False, notes="pregame feature vs realized points")
    inc = logit_incremental(pp, "p_over_novig", "y_over", feat, split_col="split",
                            cluster_col="date_et", family="hist_player_points",
                            tag="player_points_", seed=560 + len(LEDGER))
    f_res["logit_inc"] = inc
    rules = {"over_high": pp[f"{feat}_hi"] == 1, "under_low": pp[f"{feat}_lo"] == 1,
             "over_low": pp[f"{feat}_lo"] == 1, "under_high": pp[f"{feat}_hi"] == 1}
    f_res["rules"] = {}
    for rname, mask in rules.items():
        side = rname.split("_")[0]
        for sp in ["fit", "oos"]:
            d = pp[mask & (pp["split"] == sp)]
            r = hist_roi(d, side, cluster="date_et", seed=580 + len(LEDGER))
            f_res["rules"][f"{rname}_{sp}"] = r
            led("hist_player_points", f"{feat}_{rname}_{sp}", "roi", sp, r["n"], r["roi"], r["p"],
                tradable=True, notes=f"cutoffs fit q25={qlo:.4g},q75={qhi:.4g}; hit={r['hit']:.4f}")
    for sp in ["fit", "oos"]:
        d = pp[pp["split"] == sp]
        hi, lo = d[d[f"{feat}_hi"] == 1], d[d[f"{feat}_lo"] == 1]
        if len(hi) >= 15 and len(lo) >= 15:
            cl = np.concatenate([hi["date_et"].values, lo["date_et"].values])
            bd = boot_diff(hi["y_over"].to_numpy(float), lo["y_over"].to_numpy(float), cl, seed=600 + len(LEDGER))
            f_res[f"over_hi_minus_lo_{sp}"] = {"hi_n": len(hi), "lo_n": len(lo),
                                               "hi_hit": float(hi["y_over"].mean()),
                                               "lo_hit": float(lo["y_over"].mean()), "diff": bd}
            led("hist_player_points", f"{feat}_over_hit_high_minus_low_{sp}", "hit_diff", sp,
                len(hi) + len(lo), bd["point"], bd["p"], tradable=False,
                notes=f"hi={hi['y_over'].mean():.4f}, lo={lo['y_over'].mean():.4f}")
    pp_res["features"][feat] = f_res

# combined incremental model with player usage controls
log("pp combined logit model")
try:
    d = pp.copy()
    for c in ["p_over_novig", "y_over", "own_coach_agg", "opp_coach_agg", "own_coach_pull_time", "point_rate60_prior", "toi_prior"]:
        d = d[np.isfinite(pd.to_numeric(d[c], errors="coerce"))]
    y = d["y_over"].to_numpy(float)
    pm = np.clip(d["p_over_novig"].to_numpy(float), 1e-6, 1 - 1e-6)
    sp = d["split"].astype(str).to_numpy()
    fit, oos = sp == "fit", sp == "oos"
    fcols = ["own_coach_agg", "opp_coach_agg", "own_coach_pull_time", "point_rate60_prior", "toi_prior"]
    Z = d[fcols].to_numpy(float)
    mu, sd = Z[fit].mean(0), Z[fit].std(0)
    sd = np.where(sd > 0, sd, 1.0)
    Zs = (Z - mu) / sd
    Xb = np.column_stack([np.ones(len(d)), logit(pm)])
    Xi = np.column_stack([np.ones(len(d)), logit(pm), Zs])
    bb, _ = fit_logit(Xb[fit], y[fit])
    bi, sei = fit_logit(Xi[fit], y[fit])
    pb, pi = pred_logit(Xb, bb), pred_logit(Xi, bi)
    yof = y[oos]
    imp = (yof - pb[oos]) ** 2 - (yof - pi[oos]) ** 2
    bd = boot_mean(imp, d.loc[oos, "date_et"], seed=650)
    # joint LR / Wald for coach block
    zs_coach = bi[2:4] / sei[2:4]
    wald_stat = float(zs_coach @ zs_coach)
    p_joint = float(stats.chi2.sf(wald_stat, 2))
    pp_res["combined_logit"] = {
        "features": fcols, "n_fit": int(fit.sum()), "n_oos": int(oos.sum()),
        "coefs": [float(x) for x in bi], "se": [float(x) for x in sei],
        "wald_coach_2df": wald_stat, "p_wald_coach_2df": p_joint,
        "delta_brier_oos": float(brier(yof, pb[oos]) - brier(yof, pi[oos])),
        "delta_brier_oos_boot": bd,
    }
    led("hist_player_points", "combined_coach_block_wald_2df", "wald_chi2", "fit", int(fit.sum()),
        wald_stat, p_joint, tradable=False,
        notes=f"delta_brier_oos={float(brier(yof, pb[oos]) - brier(yof, pi[oos])):.5f}")
except Exception as e:
    pp_res["combined_logit"] = {"error": str(e)}
    log(f"combined logit error: {e}")

# pp near-line pregame-defined and near-miss descriptive
log("pp near-line / near-miss / inverse")
# main line near 50% per gid,pid
pp["dist50"] = (pp["p_over_novig"] - 0.5).abs()
main_line = (pp.sort_values(["gid", "pid", "dist50", "line"])
             .drop_duplicates(["gid", "pid"], keep="first")[["gid", "pid", "line"]]
             .rename(columns={"line": "thr"}))
main_line["offset"] = 0
parts = [main_line]
for off in [-1, 1]:
    x = main_line.copy()
    x["thr"] = x["thr"] + off
    x["offset"] = off
    parts.append(x)
near_all = pd.concat(parts, ignore_index=True)
nl = pp.merge(near_all, left_on=["gid", "pid", "line"], right_on=["gid", "pid", "thr"], how="inner")
for off in [-1, 0, 1]:
    for side in ["over", "under"]:
        tag = f"near_line_offset_{off}_{side}"
        d = nl[nl["offset"] == off]
        r = hist_roi(d, side, cluster="date_et", seed=700 + off + (0 if side == "over" else 1))
        pp_res["near_miss"][tag] = r
        led("hist_player_points_near_line", f"offset_{off}_{side}", "roi", "full", r["n"], r["roi"], r["p"],
            tradable=True, notes="pregame main line closest to 50% implied; adjacent thresholds +/-1")
# outcome-defined just-miss/jus-hit descriptive
pp["floor_line"] = np.floor(pp["line"]).astype(int)
pp["outcome_just_miss_yes"] = (pp["actual"] == pp["floor_line"])
pp["outcome_just_hit_yes"] = (pp["actual"] == pp["floor_line"] + 1)
nm_pp = {}
for tag, mask, side in [("outcome_just_miss_yes", pp.outcome_just_miss_yes, "over"),
                        ("outcome_just_miss_yes_inverse", pp.outcome_just_miss_yes, "under"),
                        ("outcome_just_hit_yes", pp.outcome_just_hit_yes, "over"),
                        ("outcome_just_hit_yes_inverse", pp.outcome_just_hit_yes, "under")]:
    sub = pp[mask]
    r = hist_roi(sub, side, cluster="date_et", seed=730 + len(LEDGER))
    nm_pp[tag] = r
    led("hist_player_points_near_miss", tag, "roi", "full", r["n"], r["roi"], None,
        tradable=False, notes="selected on realized points; descriptive only")
nm_pp.update({
    "just_miss_n": int(pp.outcome_just_miss_yes.sum()), "just_hit_n": int(pp.outcome_just_hit_yes.sum()),
    "just_miss_implied_mean": float(pp.loc[pp.outcome_just_miss_yes, "p_over_novig"].mean()),
    "just_hit_implied_mean": float(pp.loc[pp.outcome_just_hit_yes, "p_over_novig"].mean()),
    "just_miss_mean_actual": float(pp.loc[pp.outcome_just_miss_yes, "actual"].mean()),
    "just_hit_mean_actual": float(pp.loc[pp.outcome_just_hit_yes, "actual"].mean()),
})
# prior-game near-miss inverse: build prev main line/actual per (pid) from pp main-line rows
pl = pp.sort_values(["pid", "date_et", "gid"]).copy()
pl["prev_gid"] = pl.groupby("pid")["gid"].shift(1)
pl["prev_actual"] = pl.groupby("pid")["actual"].shift(1)
pl["prev_main_line"] = pl.groupby("pid")["line"].shift(1)  # first row is main line per pid/game? need only main row
# instead construct per (pid,gid) main-line row, then shift
main_rows = (pp.sort_values(["gid", "pid", "dist50", "line"])
             .drop_duplicates(["gid", "pid"], keep="first")[["gid", "pid", "date_et", "line", "actual", "split"]].copy())
main_rows = main_rows.sort_values(["pid", "date_et", "gid"])
main_rows["prev_gid"] = main_rows.groupby("pid")["gid"].shift(1)
main_rows["prev_actual"] = main_rows.groupby("pid")["actual"].shift(1)
main_rows["prev_main_line"] = main_rows.groupby("pid")["line"].shift(1)
main_rows["prev_just_miss"] = ((main_rows["prev_actual"] - (main_rows["prev_main_line"] - 0.5)).abs() < 1e-9)
main_rows["prev_just_hit"] = ((main_rows["prev_actual"] - (main_rows["prev_main_line"] + 0.5)).abs() < 1e-9)
main_rows["prev_just_miss"] = np.where(main_rows["prev_actual"].notna(), main_rows["prev_just_miss"], False)
main_rows["prev_just_hit"] = np.where(main_rows["prev_actual"].notna(), main_rows["prev_just_hit"], False)
# merge prev flag back to all pp rows by (pid,gid)
flag = main_rows[["pid", "gid", "prev_just_miss", "prev_just_hit"]].drop_duplicates(["pid", "gid"])
pp = pp.merge(flag, on=["pid", "gid"], how="left")
for tag, col, side in [("prior_just_miss_over", "prev_just_miss", "over"),
                       ("prior_just_miss_under", "prev_just_miss", "under"),
                       ("prior_just_hit_over", "prev_just_hit", "over"),
                       ("prior_just_hit_under", "prev_just_hit", "under")]:
    for sp in ["fit", "oos"]:
        sub = pp[(pp[col] == True) & (pp["split"] == sp)]
        r = hist_roi(sub, side, cluster="date_et", seed=760 + len(LEDGER))
        nm_pp[f"{tag}_{sp}"] = r
        led("hist_player_points_near_miss", f"{tag}_{sp}", "roi", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes="pregame rule: player's previous game main line hit/missed by 0.5")
pp_res["near_miss"].update(nm_pp)
R["hist_player_points"] = pp_res

# --------------------------------------------------------------------------- 3. Kalshi F3 totals
log("family: Kalshi F3 KXNHLTOTAL real-ask")
f3 = f3t.copy()
f3["date_et"] = f3["sd"].astype(str)
f3["split"] = np.where(f3["date_et"] <= "2026-12-12", "fit", np.where(f3["date_et"] >= "2026-12-13", "oos", "other"))
f3["coach_agg_sum"] = f3["home_coach_agg"] + f3["away_coach_agg"]
f3["coach_agg_diff"] = f3["home_coach_agg"] - f3["away_coach_agg"]
f3["coach_time_sum"] = f3["home_coach_pull_time"] + f3["away_coach_pull_time"]
f3["team_time_sum"] = f3["home_team_pull_time"] + f3["away_team_pull_time"]
f3["coach_rate_sum"] = f3["home_coach_pull_rate"] + f3["away_coach_pull_rate"]
f3["team_agg_sum"] = f3["home_team_agg"] + f3["away_team_agg"]
f3["coach_rate_diff"] = f3["home_coach_pull_rate"] - f3["away_coach_pull_rate"]
f3["coach_en_sum"] = (f3["home_coach_en_for"] + f3["home_coach_en_ga"] +
                      f3["away_coach_en_for"] + f3["away_coach_en_ga"])
f3["team_pull_rate_sum"] = f3["home_team_pull_rate"] + f3["away_team_pull_rate"]
f3["coach_down2_sum"] = f3["home_coach_down2_rate"] + f3["away_coach_down2_rate"]
F3T_FEATS = ["home_coach_agg", "away_coach_agg", "coach_agg_sum", "coach_agg_diff",
             "coach_time_sum", "team_time_sum", "coach_rate_sum",
             "coach_rate_diff", "coach_en_sum", "team_pull_rate_sum", "coach_down2_sum"]
f3["y_yes_f"] = f3["y_yes"].astype(float)
f3["y_no_f"] = 1.0 - f3["y_yes_f"]
f3["hit_yes"] = f3["y_yes_f"]
f3["hit_no"] = f3["y_no_f"]
f3["p_mid"] = np.clip(f3["mid_yes"].astype(float), 1e-4, 1 - 1e-4)
f3_res = {"n": int(len(f3)), "baseline": {}, "features": {}, "near_miss": {}}
# valid yes / no sides
f3_yes = f3[f3["valid_yes"].astype(bool)].copy()
f3_no = f3[f3["valid_no"].astype(bool)].copy()
for sp in ["fit", "oos", "full"]:
    for side, d in [("yes", f3_yes), ("no", f3_no)]:
        dd = d if sp == "full" else d[d["split"] == sp]
        r = kalshi_roi(dd, side, "yes_ask" if side == "yes" else "no_ask",
                       "hit_yes" if side == "yes" else "hit_no", cluster="date_et",
                       seed=800 + (0 if side == "yes" else 1) + len(sp))
        f3_res["baseline"][f"{side}_{sp}"] = r
        led("kalshi_f3_totals", f"baseline_{side}_taker", "roi_taker_fee", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes=f"hit={r['hit']:.4f}; mean_ask={r['mean_ask']:.4f}; mean_cost={r['mean_cost']:.4f}")
    # calibration
    d = f3 if sp == "full" else f3[f3["split"] == sp]
    cb = calibrate_logit_base(d, "p_mid", "y_yes_f")
    f3_res["baseline"][f"calibration_{sp}"] = cb.get(sp)
    if sp in cb:
        led("kalshi_f3_totals", f"baseline_mid_calibration_{sp}", "brier", sp, cb[sp]["n"],
            cb[sp]["brier"], None, tradable=False,
            notes=f"logloss={cb[sp]['logloss']:.5f}; ece={cb[sp]['ece']:.5f}; bias={cb[sp]['bias']:.4f}")
for feat in F3T_FEATS:
    qlo, qhi = qcuts(f3.loc[f3.split == "fit", feat], 0.25)
    if qlo is None or qhi is None or qhi <= qlo:
        log(f"skip f3t feature {feat}")
        continue
    f3[f"{feat}_hi"] = (f3[feat] >= qhi).astype(int)
    f3[f"{feat}_lo"] = (f3[feat] <= qlo).astype(int)
    f_res = {"qlo": qlo, "qhi": qhi}
    ct = pearson(f3[feat], f3["y_yes_f"])
    ca = pearson(f3[feat], f3["actual_total"])
    f_res["corr_y_yes"] = ct
    f_res["corr_actual_total"] = ca
    led("kalshi_f3_totals", f"corr_{feat}_y_yes", "pearson_r", "full", ct["n"], ct["r"], ct["p"],
        tradable=False, notes="pregame prior feature vs yes outcome")
    led("kalshi_f3_totals", f"corr_{feat}_actual_total", "pearson_r", "full", ca["n"], ca["r"], ca["p"],
        tradable=False, notes="pregame prior feature vs box total")
    inc = logit_incremental(f3, "p_mid", "y_yes_f", feat, split_col="split",
                            cluster_col="date_et", family="kalshi_f3_totals",
                            tag="f3_totals_", seed=840 + len(LEDGER))
    f_res["logit_inc"] = inc
    # rules: YES high/low, NO low/high (inverse side)
    rules = {
        "yes_high": ("yes", f3[f"{feat}_hi"] == 1, f3_yes.index),
        "no_low": ("no", f3[f"{feat}_lo"] == 1, f3_no.index),
        "yes_low": ("yes", f3[f"{feat}_lo"] == 1, f3_yes.index),
        "no_high": ("no", f3[f"{feat}_hi"] == 1, f3_no.index),
    }
    f_res["rules"] = {}
    for rname, (side, mask, _) in rules.items():
        for sp in ["fit", "oos"]:
            base = f3_yes if side == "yes" else f3_no
            d = base[mask.loc[base.index] & (base["split"] == sp)]
            r = kalshi_roi(d, side, "yes_ask" if side == "yes" else "no_ask",
                           "hit_yes" if side == "yes" else "hit_no", cluster="date_et",
                           seed=860 + len(LEDGER))
            f_res["rules"][f"{rname}_{sp}"] = r
            led("kalshi_f3_totals", f"{feat}_{rname}_{sp}", "roi_taker_fee", sp, r["n"], r["roi"], r["p"],
                tradable=True, notes=f"cutoffs fit q25={qlo:.4g},q75={qhi:.4g}; hit={r['hit']:.4f}")
    for sp in ["fit", "oos"]:
        d = f3[f3["split"] == sp]
        hi, lo = d[d[f"{feat}_hi"] == 1], d[d[f"{feat}_lo"] == 1]
        if len(hi) >= 15 and len(lo) >= 15:
            cl = np.concatenate([hi["date_et"].values, lo["date_et"].values])
            bd = boot_diff(hi["y_yes_f"].to_numpy(float), lo["y_yes_f"].to_numpy(float), cl, seed=880 + len(LEDGER))
            f_res[f"yes_hi_minus_lo_{sp}"] = {"hi_n": len(hi), "lo_n": len(lo),
                                              "hi_hit": float(hi["y_yes_f"].mean()),
                                              "lo_hit": float(lo["y_yes_f"].mean()), "diff": bd}
            led("kalshi_f3_totals", f"{feat}_yes_hit_high_minus_low_{sp}", "hit_diff", sp,
                len(hi) + len(lo), bd["point"], bd["p"], tradable=False,
                notes=f"hi={hi['y_yes_f'].mean():.4f}, lo={lo['y_yes_f'].mean():.4f}")
    f3_res["features"][feat] = f_res

# F3 totals near-line and outcome near-miss
log("f3 totals near-line / near-miss / inverse")
f3["dist50"] = (f3["ya"].astype(float) - 0.5).abs()
near_line = (f3.sort_values(["gid", "dist50", "line"])
             .drop_duplicates(["gid"], keep="first")[["gid", "line", "ya"]].rename(columns={"line": "thr"}))
near_line["offset"] = 0
parts = [near_line]
for off in [-1, 1]:
    x = near_line.copy()
    x["thr"] = x["thr"] + off
    x["offset"] = off
    parts.append(x)
nl = pd.concat(parts, ignore_index=True)
nl_f3 = f3.merge(nl, left_on=["gid", "line"], right_on=["gid", "thr"], how="inner")
for off in [-1, 0, 1]:
    for side in ["yes", "no"]:
        d = nl_f3[nl_f3["offset"] == off].copy()
        r = kalshi_roi(d, side, "yes_ask" if side == "yes" else "no_ask",
                       "hit_yes" if side == "yes" else "hit_no", cluster="date_et",
                       seed=920 + off + (0 if side == "yes" else 1))
        f3_res["near_miss"][f"near_line_offset_{off}_{side}"] = r
        led("kalshi_f3_totals_near_line", f"offset_{off}_{side}", "roi_taker_fee", "full", r["n"],
            r["roi"], r["p"], tradable=True,
            notes="pregame threshold whose YES ask closest to 0.50; adjacent thresholds +/-1")
# outcome-defined near miss using box total / actual_total
f3["nm_diff"] = (f3["actual_total"] - f3["line"])
f3["outcome_just_over"] = f3["nm_diff"] == 0.5
f3["outcome_just_under"] = f3["nm_diff"] == -0.5
nm_f3 = {}
for tag, mask, side in [("outcome_just_over_yes", f3.outcome_just_over, "yes"),
                        ("outcome_just_over_no_inverse", f3.outcome_just_over, "no"),
                        ("outcome_just_under_no", f3.outcome_just_under, "no"),
                        ("outcome_just_under_yes_inverse", f3.outcome_just_under, "yes")]:
    sub = f3[mask].copy()
    r = kalshi_roi(sub, side, "yes_ask" if side == "yes" else "no_ask",
                   "hit_yes" if side == "yes" else "hit_no", cluster="date_et", seed=940 + len(LEDGER))
    nm_f3[tag] = r
    led("kalshi_f3_totals_near_miss", tag, "roi_taker_fee", "full", r["n"], r["roi"], None,
        tradable=False, notes="selected on realized total; descriptive only")
nm_f3.update({
    "just_over_n": int(f3.outcome_just_over.sum()), "just_under_n": int(f3.outcome_just_under.sum()),
    "just_over_share": float(f3.outcome_just_over.mean()), "just_under_share": float(f3.outcome_just_under.mean()),
    "just_over_yes_ask_mean": float(f3.loc[f3.outcome_just_over, "ya"].mean()) if f3.outcome_just_over.any() else None,
    "just_under_no_ask_mean": float(f3.loc[f3.outcome_just_under, "na"].mean()) if f3.outcome_just_under.any() else None,
})
f3_res["near_miss"].update(nm_f3)
R["kalshi_f3_totals"] = f3_res

# --------------------------------------------------------------------------- 4. Kalshi F3 pts
log("family: Kalshi F3 KXNHLPTS real-ask")
p = f3p[f3p["actual_pts"].notna() & f3p["valid_ask"].astype(bool)].copy()
p["date_et"] = p["date_et"].astype(str)
p["split"] = np.where(p["date_et"] <= "2026-12-12", "fit", np.where(p["date_et"] >= "2026-12-13", "oos", "other"))
p["y_yes"] = (p["actual_pts"] > p["line"]).astype(float)
p["hit"] = np.where(p["side"] == "yes", p["y_yes"], 1.0 - p["y_yes"])
p["ask"] = p["ask"].astype(float)
p["bid"] = p["bid"].astype(float)
p["coach_agg_sum"] = p["own_coach_agg"] + p["opp_coach_agg"]
p["coach_agg_diff"] = p["own_coach_agg"] - p["opp_coach_agg"]
p["coach_time_sum"] = p["own_coach_pull_time"] + p["opp_coach_pull_time"]
p["team_time_sum"] = p["own_team_pull_time"] + p["opp_team_pull_time"]
p["own_minus_opp_pullrate"] = p["own_team_pull_rate"] - p["opp_team_pull_rate"]
p["coach_rate_diff"] = p["own_coach_pull_rate"] - p["opp_coach_pull_rate"]
p["coach_time_diff"] = p["own_coach_pull_time"] - p["opp_coach_pull_time"]
p["coach_down2_sum"] = p["own_coach_down2_rate"] + p["opp_coach_down2_rate"]
F3P_FEATS = ["own_coach_agg", "opp_coach_agg", "coach_agg_sum", "coach_agg_diff",
             "own_coach_pull_time", "own_team_pull_time", "own_coach_pull_rate",
             "own_team_pull_rate", "opp_team_pull_time", "team_time_sum",
             "opp_coach_pull_rate", "coach_rate_diff", "coach_down2_sum", "coach_time_diff"]
p_res = {"n": int(len(p)), "tickers": int(p.ticker.nunique()), "baseline": {}, "main_line_05": {},
         "features": {}, "near_miss": {}}
for sp in ["fit", "oos", "full"]:
    d = p if sp == "full" else p[p["split"] == sp]
    for side in ["yes", "no"]:
        dd = d[d["side"] == side]
        r = kalshi_roi(dd, side, "ask", "hit", cluster="date_et", seed=1000 + len(sp) + (0 if side == "yes" else 1))
        p_res["baseline"][f"{side}_{sp}"] = r
        led("kalshi_f3_pts", f"baseline_{side}_taker", "roi_taker_fee", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes=f"hit={r['hit']:.4f}; mean_ask={r['mean_ask']:.4f}; mean_cost={r['mean_cost']:.4f}")
# line 0.5 baseline
for sp in ["fit", "oos"]:
    for side in ["yes", "no"]:
        dd = p[(p["line"] == 0.5) & (p["side"] == side) & (p["split"] == sp)]
        r = kalshi_roi(dd, side, "ask", "hit", cluster="date_et", seed=1020 + len(LEDGER))
        p_res["main_line_05"][f"{side}_{sp}"] = r
        led("kalshi_f3_pts", f"line05_baseline_{side}_{sp}", "roi_taker_fee", sp, r["n"], r["roi"], r["p"],
            tradable=True, notes=f"hit={r['hit']:.4f}; mean_ask={r['mean_ask']:.4f}")
# calibration ticker-level YES mid_p
tix = p.drop_duplicates("ticker").copy()
for sp in ["fit", "oos", "full"]:
    d = tix if sp == "full" else tix[tix["split"] == sp]
    cb = calibrate_logit_base(d, "mid_p", "y_yes")
    p_res["baseline"][f"calibration_mid_{sp}"] = cb.get(sp)
    if sp in cb:
        led("kalshi_f3_pts", f"baseline_mid_calibration_{sp}", "brier", sp, cb[sp]["n"],
            cb[sp]["brier"], None, tradable=False,
            notes=f"logloss={cb[sp]['logloss']:.5f}; ece={cb[sp]['ece']:.5f}; bias={cb[sp]['bias']:.4f}")
# main line 0.5 calibration
for sp in ["fit", "oos"]:
    d = tix[(tix["line"] == 0.5) & (tix["split"] == sp)]
    if len(d):
        cb = calibrate_logit_base(d, "mid_p", "y_yes")
        p_res["main_line_05"][f"calibration_{sp}"] = cb.get(sp)
# features: focus main line 0.5 yes-side rules + all-line inverse rules; also correlations all-line
for feat in F3P_FEATS:
    qlo, qhi = qcuts(p.loc[p.split == "fit", feat], 0.25)
    if qlo is None or qhi is None or qhi <= qlo:
        log(f"skip f3p feature {feat}")
        continue
    p[f"{feat}_hi"] = (p[feat] >= qhi).astype(int)
    p[f"{feat}_lo"] = (p[feat] <= qlo).astype(int)
    tix[f"{feat}_hi"] = (tix[feat] >= qhi).astype(int)
    tix[f"{feat}_lo"] = (tix[feat] <= qlo).astype(int)
    f_res = {"qlo": qlo, "qhi": qhi}
    # correlation with hit_yes (ticker-level YES) and actual points
    ct = pearson(tix[feat], tix["y_yes"])
    ca = pearson(tix[feat], tix["actual_pts"])
    f_res["corr_y_yes"] = ct
    f_res["corr_actual_pts"] = ca
    led("kalshi_f3_pts", f"corr_{feat}_y_yes", "pearson_r", "full", ct["n"], ct["r"], ct["p"],
        tradable=False, notes="pregame feature vs ticker-level YES outcome")
    led("kalshi_f3_pts", f"corr_{feat}_actual_pts", "pearson_r", "full", ca["n"], ca["r"], ca["p"],
        tradable=False, notes="pregame feature vs realized points")
    # logistic incremental on ticker-level all lines
    inc = logit_incremental(tix, "mid_p", "y_yes", feat, split_col="split",
                            cluster_col="date_et", family="kalshi_f3_pts",
                            tag="f3_pts_", seed=1060 + len(LEDGER))
    f_res["logit_inc"] = inc
    # rules: main line 0.5 YES high/low (tradable taker) + NO low/high inverse; all lines
    rules = {
        "line05_yes_high": (p["line"] == 0.5, p["side"] == "yes", p[f"{feat}_hi"] == 1),
        "line05_yes_low": (p["line"] == 0.5, p["side"] == "yes", p[f"{feat}_lo"] == 1),
        "line05_no_low": (p["line"] == 0.5, p["side"] == "no", p[f"{feat}_lo"] == 1),
        "line05_no_high": (p["line"] == 0.5, p["side"] == "no", p[f"{feat}_hi"] == 1),
        "all_no_low": (pd.Series(True, index=p.index), p["side"] == "no", p[f"{feat}_lo"] == 1),
    }
    f_res["rules"] = {}
    for rname, (lmask, smask, fmask) in rules.items():
        side = "yes" if "yes" in rname else "no"
        for sp in ["fit", "oos"]:
            d = p[lmask & smask & fmask & (p["split"] == sp)]
            r = kalshi_roi(d, side, "ask", "hit", cluster="date_et", seed=1080 + len(LEDGER))
            f_res["rules"][f"{rname}_{sp}"] = r
            led("kalshi_f3_pts", f"{feat}_{rname}_{sp}", "roi_taker_fee", sp, r["n"], r["roi"], r["p"],
                tradable=True, notes=f"cutoffs fit q25={qlo:.4g},q75={qhi:.4g}; hit={r['hit']:.4f}")
    # hit diff high vs low YES ticker-level (line 0.5 and all)
    for scope, dd in [("all", tix), ("line05", tix[tix["line"] == 0.5])]:
        for sp in ["fit", "oos"]:
            ds = dd[dd["split"] == sp]
            hi, lo = ds[ds[f"{feat}_hi"] == 1], ds[ds[f"{feat}_lo"] == 1]
            if len(hi) >= 15 and len(lo) >= 15:
                cl = np.concatenate([hi["date_et"].values, lo["date_et"].values])
                bd = boot_diff(hi["y_yes"].to_numpy(float), lo["y_yes"].to_numpy(float), cl, seed=1100 + len(LEDGER))
                f_res[f"yes_{scope}_hi_minus_lo_{sp}"] = {
                    "hi_n": len(hi), "lo_n": len(lo), "hi_hit": float(hi["y_yes"].mean()),
                    "lo_hit": float(lo["y_yes"].mean()), "diff": bd}
                led("kalshi_f3_pts", f"{feat}_yes_{scope}_hit_high_minus_low_{sp}", "hit_diff", sp,
                    len(hi) + len(lo), bd["point"], bd["p"], tradable=False,
                    notes=f"hi={hi['y_yes'].mean():.4f}, lo={lo['y_yes'].mean():.4f}")
    p_res["features"][feat] = f_res

# F3 pts near-line and near-miss/inverse
log("f3 pts near-line / near-miss / inverse")
p["dist50"] = (p["mid_p"].astype(float) - 0.5).abs()
main_pts = (p.sort_values(["gid", "player", "dist50", "line"])
            .drop_duplicates(["gid", "player"], keep="first")[["gid", "player", "line", "mid_p"]]
            .rename(columns={"line": "thr"}))
main_pts["offset"] = 0
parts = [main_pts]
for off in [-1, 1]:
    x = main_pts.copy()
    x["thr"] = x["thr"] + off
    x["offset"] = off
    parts.append(x)
near_pts = pd.concat(parts, ignore_index=True)
nlp = p.merge(near_pts, left_on=["gid", "player", "line"], right_on=["gid", "player", "thr"], how="inner")
for off in [-1, 0, 1]:
    for side in ["yes", "no"]:
        d = nlp[(nlp["offset"] == off) & (nlp["side"] == side)]
        r = kalshi_roi(d, side, "ask", "hit", cluster="date_et",
                       seed=1140 + off + (0 if side == "yes" else 1))
        p_res["near_miss"][f"near_line_offset_{off}_{side}"] = r
        led("kalshi_f3_pts_near_line", f"offset_{off}_{side}", "roi_taker_fee", "full", r["n"],
            r["roi"], r["p"], tradable=True,
            notes="pregame line whose YES mid_p closest to 0.50; adjacent thresholds +/-1")
# outcome-defined just miss/hit descriptive
p["floor_line"] = np.floor(p["line"]).astype(int)
p["outcome_just_miss_yes"] = (p["actual_pts"] == p["floor_line"])
p["outcome_just_hit_yes"] = (p["actual_pts"] == p["floor_line"] + 1)
nm_p = {}
for tag, mask, side in [("outcome_just_miss_yes", p.outcome_just_miss_yes, "yes"),
                        ("outcome_just_miss_no_inverse", p.outcome_just_miss_yes, "no"),
                        ("outcome_just_hit_yes", p.outcome_just_hit_yes, "yes"),
                        ("outcome_just_hit_no_inverse", p.outcome_just_hit_yes, "no")]:
    sub = p[mask & (p["side"] == side)]
    r = kalshi_roi(sub, side, "ask", "hit", cluster="date_et", seed=1160 + len(LEDGER))
    nm_p[tag] = r
    led("kalshi_f3_pts_near_miss", tag, "roi_taker_fee", "full", r["n"], r["roi"], None,
        tradable=False, notes="selected on realized points; descriptive only")
nm_p.update({
    "just_miss_n_tickers": int(p.drop_duplicates("ticker").outcome_just_miss_yes.sum()),
    "just_hit_n_tickers": int(p.drop_duplicates("ticker").outcome_just_hit_yes.sum()),
})
# prior-game near-miss inverse on Kalshi F3 window (main line per ticker/player-game)
main_tix = (p.drop_duplicates("ticker").sort_values(["gid", "player", "dist50"])
            .drop_duplicates(["gid", "player"], keep="first")[["gid", "player", "date_et", "line", "actual_pts"]].copy())
main_tix = main_tix.sort_values(["player", "date_et", "gid"])
main_tix["prev_gid"] = main_tix.groupby("player")["gid"].shift(1)
main_tix["prev_actual"] = main_tix.groupby("player")["actual_pts"].shift(1)
main_tix["prev_line"] = main_tix.groupby("player")["line"].shift(1)
main_tix["prev_just_miss"] = ((main_tix["prev_actual"] - (main_tix["prev_line"] - 0.5)).abs() < 1e-9)
main_tix["prev_just_miss"] = np.where(main_tix["prev_actual"].notna(), main_tix["prev_just_miss"], False)
flag = main_tix[["gid", "player", "prev_just_miss"]].drop_duplicates(["gid", "player"])
p = p.merge(flag, on=["gid", "player"], how="left")
for side in ["yes", "no"]:
    for sp in ["fit", "oos"]:
        d = p[(p["prev_just_miss"] == True) & (p["side"] == side) & (p["split"] == sp)]
        r = kalshi_roi(d, side, "ask", "hit", cluster="date_et", seed=1180 + len(LEDGER))
        nm_p[f"prior_just_miss_{side}_{sp}"] = r
        led("kalshi_f3_pts_near_miss", f"prior_just_miss_{side}_{sp}", "roi_taker_fee", sp, r["n"],
            r["roi"], r["p"], tradable=True,
            notes="player's previous game main line just missed by 0.5; inverse-side test")
p_res["near_miss"].update(nm_p)
R["kalshi_f3_pts"] = p_res

# --------------------------------------------------------------------------- 5. mechanism (PBP actual pull timing)
log("family: mechanism PBP actual pull timing")
mech = tg.merge(pbp[["gid", "team", "pulled_p3", "first_pull_rem_s", "pull_down2", "en_for", "en_against"]],
                on=["gid", "team"], how="inner")
mech["actual_total_team"] = mech["actual_gf"] + mech["actual_ga"]
mech["pull_time_pos"] = np.where(mech["pulled_p3"] == 1, mech["first_pull_rem_s"], 0.0)
mech["pulled_early_120"] = ((mech["pulled_p3"] == 1) & (mech["first_pull_rem_s"] >= 120)).astype(float)
mech_res = {"team_games": int(len(mech)), "correlations": {}, "player_level": {}}
# same-game descriptive: actual pull variables vs outcomes (not tradable, lookahead same-game)
for xcol, ycol in [("pulled_p3", "actual_total_team"), ("pulled_p3", "en_for"), ("pulled_p3", "en_against"),
                   ("first_pull_rem_s", "en_for"), ("first_pull_rem_s", "en_against"),
                   ("pulled_p3", "actual_gf"), ("pulled_p3", "actual_ga")]:
    d = mech[mech[xcol].notna() & mech[ycol].notna()]
    if xcol == "first_pull_rem_s":
        d = d[d["pulled_p3"] == 1]
    r = pearson(d[xcol], d[ycol])
    mech_res["correlations"][f"{xcol}_vs_{ycol}_samegame"] = r
    led("mechanism_pbp", f"{xcol}_vs_{ycol}_samegame", "pearson_r", "full", r["n"], r["r"], r["p"],
        tradable=False, notes="same-game realized pull timing vs outcome; descriptive/lookahead")
# pregame coach/team priors predict actual pull timing and EN goals (pregame mechanism)
for xcol, ycol in [("coach_pull_rate", "pulled_p3"), ("coach_pull_time", "first_pull_rem_s"),
                   ("coach_agg", "pulled_p3"), ("coach_agg", "en_for"), ("coach_agg", "en_against"),
                   ("team_pull_rate", "pulled_p3"), ("team_pull_time", "first_pull_rem_s"),
                   ("team_pull_time", "actual_total_team"), ("coach_pull_time", "actual_total_team"),
                   ("team_pull_rate", "actual_total_team")]:
    d = mech[mech[xcol].notna() & mech[ycol].notna()]
    if ycol == "first_pull_rem_s":
        d = d[d["pulled_p3"] == 1]
    r = pearson(d[xcol], d[ycol])
    mech_res["correlations"][f"{xcol}_vs_{ycol}_pregame"] = r
    led("mechanism_pbp", f"{xcol}_vs_{ycol}_pregame", "pearson_r", "full", r["n"], r["r"], r["p"],
        tradable=False, notes="strictly prior coach/team prior vs realized pull/EN outcome")
# player-level: actual game pulled_p3 / pull time vs player points; pregame priors vs points
pgs = pg.dropna(subset=["pulled_p3"]).copy()
pgs["pull_time_pos"] = np.where(pgs["pulled_p3"] == 1, pgs["first_pull_rem_s"], 0.0)
for xcol, ycol in [("pulled_p3", "y_points"), ("first_pull_rem_s", "y_points"), ("en_for", "y_points"),
                   ("en_against", "y_points")]:
    d = pgs[pgs[xcol].notna() & pgs[ycol].notna()]
    if xcol == "first_pull_rem_s":
        d = d[d["pulled_p3"] == 1]
    r = pearson(d[xcol], d[ycol])
    mech_res["player_level"][f"{xcol}_vs_{ycol}_samegame"] = r
    led("mechanism_pbp", f"player_{xcol}_vs_{ycol}_samegame", "pearson_r", "full", r["n"], r["r"], r["p"],
        tradable=False, notes="same-game realized pull/EN state vs player points; descriptive/lookahead")
# pregame coach priors vs player points (from pg? pg has point_rate prior only; merge team_games priors by gid/team)
pgm = pg.merge(tg[["gid", "team", "coach_pull_rate", "coach_pull_time", "coach_agg",
                    "team_pull_rate", "team_pull_time"]], on=["gid", "team"], how="left")
for xcol in ["coach_pull_rate", "coach_pull_time", "coach_agg", "team_pull_rate", "team_pull_time"]:
    r = pearson(pgm[xcol], pgm["y_points"])
    mech_res["player_level"][f"{xcol}_vs_y_points_pregame"] = r
    led("mechanism_pbp", f"player_{xcol}_vs_y_points_pregame", "pearson_r", "full", r["n"], r["r"], r["p"],
        tradable=False, notes="strictly prior coach/team prior vs player points")
R["mechanism"] = mech_res

# --------------------------------------------------------------------------- near-miss trigger shares
log("near-miss trigger shares (prespecified coach-pull features)")
R["near_miss_trigger"] = {}

def _nm_trigger_block(name, df, feat, nm_mask, family, cluster="date_et"):
    if f"{feat}_hi" not in df.columns or f"{feat}_lo" not in df.columns:
        return
    df = df.copy()
    df["_nm"] = nm_mask.astype(float)
    out = {}
    for sp in ["fit", "oos"]:
        d = df[df["split"] == sp]
        hi = d[d[f"{feat}_hi"] == 1]
        lo = d[d[f"{feat}_lo"] == 1]
        if len(hi) < 10 or len(lo) < 10:
            continue
        cl = np.concatenate([hi[cluster].values, lo[cluster].values])
        bd = boot_diff(hi["_nm"].to_numpy(float), lo["_nm"].to_numpy(float), cl, seed=1300 + len(LEDGER))
        rec = {"hi_n": int(len(hi)), "lo_n": int(len(lo)),
               "hi_share": float(hi["_nm"].mean()), "lo_share": float(lo["_nm"].mean()),
               "diff": bd}
        out[f"{feat}_{sp}"] = rec
        led(family, f"nearmiss_trigger_{feat}_{sp}", "near_miss_share_diff", sp,
            len(hi) + len(lo), bd["point"], bd["p"], tradable=False,
            notes=f"hi_share={hi['_nm'].mean():.4f}; lo_share={lo['_nm'].mean():.4f}; outcome-defined near-miss |actual-line|==0.5")
    R["near_miss_trigger"][name] = out

for feat in ["coach_agg_sum", "team_time_sum", "coach_resid_time"]:
    _nm_trigger_block(f"hist_team_totals_{feat}", ht, feat,
                      (ht["actual_total"] - ht["line"]).abs() == 0.5, "hist_team_totals_near_miss")
for feat in ["own_coach_agg", "own_coach_pull_time", "coach_agg_sum"]:
    _nm_trigger_block(f"hist_player_points_{feat}", pp, feat,
                      (pp["actual"] - pp["line"]).abs() == 0.5, "hist_player_points_near_miss")
for feat in ["home_coach_agg", "away_coach_agg", "coach_agg_sum"]:
    _nm_trigger_block(f"kalshi_f3_totals_{feat}", f3, feat,
                      (f3["actual_total"] - f3["line"]).abs() == 0.5, "kalshi_f3_totals_near_miss")
for feat in ["own_coach_agg", "own_coach_pull_time", "coach_agg_sum"]:
    _nm_trigger_block(f"kalshi_f3_pts_{feat}", p, feat,
                      (p["actual_pts"] - p["line"]).abs() == 0.5, "kalshi_f3_pts_near_miss")

# --------------------------------------------------------------------------- multiple testing ledger
log("multiple testing ledger / BH-FDR")
led_df = pd.DataFrame(LEDGER)
led_df["q_bh"] = bh_adjust(led_df["p"].to_numpy(float))
led_df["bh_reject_05"] = led_df["q_bh"] < 0.05
q_fam = np.full(len(led_df), np.nan)
for fam, idx in led_df[led_df["p"].notna()].groupby("family").groups.items():
    q_fam[led_df.index.get_indexer(idx)] = bh_adjust(led_df.loc[idx, "p"].to_numpy(float))
led_df["q_bh_family"] = q_fam
led_df["bh_reject_family_05"] = led_df["q_bh_family"] < 0.05
# also BH within tradable subset
trad_mask = led_df["tradable"] & led_df["p"].notna()
q_trad = np.full(len(led_df), np.nan)
if trad_mask.any():
    q_trad[trad_mask.to_numpy()] = bh_adjust(led_df.loc[trad_mask, "p"].to_numpy(float))
led_df["q_bh_tradable_subset"] = q_trad
led_df["bh_reject_tradable_05"] = led_df["q_bh_tradable_subset"] < 0.05
led_df.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
n_tests = int(led_df["p"].notna().sum())
n_rej = int(led_df["bh_reject_05"].sum())
trad = led_df[led_df["tradable"] & led_df["p"].notna()]
n_trad_tests = int(len(trad))
n_trad_rej = int(trad["bh_reject_tradable_05"].sum())
sig_pos_oos = trad[(trad["split"] == "oos") & trad["bh_reject_tradable_05"] & (trad["value"] > 0)]
sig_neg_oos = trad[(trad["split"] == "oos") & trad["bh_reject_tradable_05"] & (trad["value"] < 0)]
rej_summary = (led_df[led_df["bh_reject_05"]]
               .sort_values("q_bh")[["family", "variant", "metric", "split", "n", "value", "p", "q_bh", "tradable"]]
               .head(40).to_dict("records"))
# verdict rule: tradable OOS edge must be positive, BH q<0.05 in tradable subset, and not implausibly small n
edge_candidates = trad[(trad["split"] == "oos") & trad["bh_reject_tradable_05"] & (trad["value"] > 0) &
                       (trad["metric"].isin(["roi", "roi_taker_fee"])) & (trad["n"] >= 50)]
verdict = "NO EDGE" if len(edge_candidates) == 0 else "CANDIDATE (requires forward test)"
R["multiple_testing"] = {
    "ledger_rows": int(len(led_df)),
    "n_pvalue_tests": n_tests,
    "bh_rejects_global_q05": n_rej,
    "tradable_rows": int(led_df["tradable"].sum()),
    "tradable_pvalue_tests": n_trad_tests,
    "bh_rejects_tradable_subset_q05": n_trad_rej,
    "tradable_significant_positive_oos": int(len(sig_pos_oos)),
    "tradable_significant_negative_oos": int(len(sig_neg_oos)),
    "top_bh_rejects": rej_summary,
    "verdict": verdict,
    "edge_candidates_n": int(len(edge_candidates)),
}
R["verdict"] = verdict
R["ledger_file"] = "multiple_testing_ledger.csv"
R["log_tail"] = LOG[-30:]
json.dump(R, open(OUT / "results.json", "w"), indent=2, default=str)
log(f"DONE rows_ledger={len(led_df)} tests={n_tests} bh_rej={n_rej} trad_rej={n_trad_rej} verdict={verdict}")
print(json.dumps({"ledger_rows": int(len(led_df)), "p_tests": n_tests, "bh_rejects": n_rej,
                  "tradable_p_tests": n_trad_tests, "tradable_bh_rejects": n_trad_rej,
                  "verdict": verdict}, indent=2))
