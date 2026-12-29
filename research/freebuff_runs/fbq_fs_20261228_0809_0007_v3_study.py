#!/usr/bin/env python3
"""FBQ-FS-20261228-0809-0007 v3 — NHL goalie-pull timing: pregame coach priors,
real-vig sportsbook team totals, real-vig player points, full multi-date Dec-2026
Kalshi F3 KXNHLTOTAL panel, near-miss lines and inverse sides.

Research only. Derived files only. No DBs, no network, no live code, no bets.
All data <= 2026-12-26. All outputs inside research/freebuff_runs/.
"""
from __future__ import annotations

import importlib.util
import json
import os
import pickle
import warnings

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
RUNS = ROOT + "/research/freebuff_runs"
SRC = RUNS + "/fbq_ac1228_4_work/inputs"
PBPOUT = RUNS + "/fbq_ac1228_4_work/outputs/stage1_success/000/output"
WORK = RUNS + "/fbq_fs_20261228_0809_0007_v3_work"
os.makedirs(WORK, exist_ok=True)

MAX_DATE = "2026-12-26"
FIT_END = "2025-06-30"
OOS_START = "2025-10-01"

# reusable FBQ-400 maker simulator (copied into the Agent37 input bundle)
_spec = importlib.util.spec_from_file_location(
    "maker_fill_simulator", SRC + "/maker_fill_simulator.py"
)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

LEDGER = []
BH = []


def led(family, split, metric, n, estimate=None, p=None, note=""):
    row = {
        "family": family,
        "split": split,
        "metric": metric,
        "n": int(n) if n is not None and np.isfinite(n) else None,
        "estimate": float(estimate) if estimate is not None and np.isfinite(estimate) else None,
        "p": float(p) if p is not None and np.isfinite(p) else None,
        "note": note,
    }
    LEDGER.append(row)
    if p is not None and np.isfinite(p):
        BH.append(row)


def jval(x):
    if x is None:
        return None
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, dict):
        return {str(k): jval(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [jval(v) for v in x]
    if isinstance(x, (pd.Timestamp,)):
        return str(x)
    return x


def corr_test(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 30:
        return {"n": int(m.sum()), "r": None, "p": None}
    r, p = stats.pearsonr(x[m], y[m])
    return {"n": int(m.sum()), "r": float(r), "p": float(p)}


def split_of(dates):
    d = pd.to_datetime(dates).dt.strftime("%Y-%m-%d")
    return np.where(d <= FIT_END, "fit", np.where(d >= OOS_START, "oos", "gap"))


def codes_of(df, col):
    codes, uniq = pd.factorize(df[col].astype(str), sort=False)
    return codes, len(uniq)


def two_sided_p(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def boot_sums(num, den, cluster_col, df, B=1000, seed=0):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, C = codes_of(df, cluster_col)
    if C < 2:
        return {"point": None, "ci": [None, None], "p": None, "n_clusters": int(C)}
    N = np.bincount(codes, weights=den, minlength=C)
    Y = np.bincount(codes, weights=num, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = N[idx].sum(1)
    yb = Y[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(nb > 0, yb / nb, np.nan)
    point = float(num.sum() / den.sum()) if den.sum() > 0 else None
    ci = (
        [float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5))]
        if np.isfinite(r).sum() > 1
        else [None, None]
    )
    return {"point": point, "ci": ci, "p": two_sided_p(r), "n_clusters": int(C)}


def boot_ratio_diff(numA, denA, numB, denB, cluster_col, df, B=1000, seed=0):
    numA = np.asarray(numA, float)
    denA = np.asarray(denA, float)
    numB = np.asarray(numB, float)
    denB = np.asarray(denB, float)
    codes, C = codes_of(df, cluster_col)
    if C < 2:
        return {"point": None, "ci": [None, None], "p": None, "n_clusters": int(C)}
    def sums(num, den):
        return (
            np.bincount(codes, weights=den, minlength=C),
            np.bincount(codes, weights=num, minlength=C),
        )
    NA, YA = sums(numA, denA)
    NB, YB = sums(numB, denB)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    na_b, ya_b = NA[idx].sum(1), YA[idx].sum(1)
    nb_b, yb_b = NB[idx].sum(1), YB[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        diff = np.where(na_b > 0, ya_b / na_b, np.nan) - np.where(nb_b > 0, yb_b / nb_b, np.nan)
    point = (
        float(numA.sum() / denA.sum() - numB.sum() / denB.sum())
        if denA.sum() > 0 and denB.sum() > 0
        else None
    )
    ci = (
        [float(np.nanpercentile(diff, 2.5)), float(np.nanpercentile(diff, 97.5))]
        if np.isfinite(diff).sum() > 1
        else [None, None]
    )
    return {"point": point, "ci": ci, "p": two_sided_p(diff), "n_clusters": int(C)}


def boot_mean_diff(a, b, cluster_col, df, B=1000, seed=0):
    d = np.asarray(a, float) - np.asarray(b, float)
    m = np.isfinite(d)
    codes, C = codes_of(df[m], cluster_col)
    if C < 2:
        return {"point": None, "ci": [None, None], "p": None}
    S = np.bincount(codes, weights=d[m], minlength=C)
    N = np.bincount(codes, weights=np.ones(m.sum()), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = N[idx].sum(1)
    sb = S[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = sb / nb
    point = float(d[m].mean())
    ci = [float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5))]
    return {"point": point, "ci": ci, "p": two_sided_p(r)}


def ols_cluster(y, X, cluster):
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    cluster = np.asarray(cluster)
    m = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y, X, cluster = y[m], X[m], cluster[m]
    n, k = X.shape
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    XtX_inv = np.linalg.pinv(X.T @ X)
    codes, uniq = pd.factorize(pd.Series(cluster).astype(str), sort=False)
    C = len(uniq)
    meat = np.zeros((k, k))
    for g in range(C):
        mm = codes == g
        s = X[mm].T @ resid[mm]
        meat += np.outer(s, s)
    scale = (C / (C - 1)) * ((n - 1) / max(n - k, 1)) if C > 1 else 1.0
    V = XtX_inv @ meat @ XtX_inv * scale
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = beta / np.where(se > 0, se, np.nan)
    p = 2 * stats.t.sf(np.abs(t), df=max(C - 1, 1))
    pred = X @ beta
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum() if len(y) else np.nan
    return {
        "beta": beta.tolist(),
        "se": se.tolist(),
        "t": t.tolist(),
        "p": p.tolist(),
        "r2": float(r2),
        "n": int(n),
        "n_clusters": int(C),
    }


def fit_logit(X, y, l2=1e-6, maxit=60):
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
    return beta


def pred_logit(X, beta):
    return 1.0 / (1.0 + np.exp(-np.clip(X @ beta, -30, 30)))


def logloss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    return float(np.mean((y - p) ** 2))


def ece10(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    bins = np.clip((p * 10).astype(int), 0, 9)
    tot = 0.0
    for b in range(10):
        m = bins == b
        if m.sum() > 0:
            tot += (m.mean()) * abs(y[m].mean() - p[m].mean())
    return float(tot)


def logistic_block(y, p_mkt, zcols, split, cluster_col, seed=0):
    """Fit baseline [1, logit(p_mkt)] and augmented [+ z] on fit, eval OOS."""
    y = np.asarray(y, float)
    p_mkt = np.asarray(p_mkt, float)
    zcols = np.asarray(zcols, float)
    split = np.asarray(split)
    ok = np.isfinite(y) & np.isfinite(p_mkt) & np.all(np.isfinite(zcols), axis=1)
    y, p_mkt, zcols, split = y[ok], p_mkt[ok], zcols[ok], split[ok]
    lp = np.log(np.clip(p_mkt, 1e-6, 1 - 1e-6) / (1 - np.clip(p_mkt, 1e-6, 1 - 1e-6)))
    fit = split == "fit"
    oos = split == "oos"
    Z = np.column_stack([zcols])
    X0 = np.column_stack([np.ones(len(y)), lp])
    X1 = np.column_stack([np.ones(len(y)), lp, Z])
    b0 = fit_logit(X0[fit], y[fit])
    b1 = fit_logit(X1[fit], y[fit])
    p0 = pred_logit(X0, b0)
    p1 = pred_logit(X1, b1)
    out = {
        "n_fit": int(fit.sum()),
        "n_oos": int(oos.sum()),
        "base_betas": b0.tolist(),
        "aug_betas": b1.tolist(),
        "fit_market": {
            "brier": brier(y[fit], p_mkt[fit]),
            "logloss": logloss(y[fit], p_mkt[fit]),
            "ece10": ece10(y[fit], p_mkt[fit]),
        },
        "oos_market": {
            "brier": brier(y[oos], p_mkt[oos]),
            "logloss": logloss(y[oos], p_mkt[oos]),
            "ece10": ece10(y[oos], p_mkt[oos]),
        },
        "oos_base_logit": {
            "brier": brier(y[oos], p0[oos]),
            "logloss": logloss(y[oos], p0[oos]),
            "ece10": ece10(y[oos], p0[oos]),
        },
        "oos_aug_logit": {
            "brier": brier(y[oos], p1[oos]),
            "logloss": logloss(y[oos], p1[oos]),
            "ece10": ece10(y[oos], p1[oos]),
        },
    }
    # delta brier (aug - base), clustered on OOS
    sub = pd.DataFrame({"cluster": np.asarray(cluster_col)[ok], "split": split})[oos]
    a = (p1[oos] - y[oos]) ** 2
    b = (p0[oos] - y[oos]) ** 2
    out["oos_delta_brier_aug_minus_base"] = boot_mean_diff(
        a, b, "cluster", sub.reset_index(drop=True), B=1000, seed=seed
    )
    out["coach_coef_z"] = float(b1[2]) if len(b1) > 2 else None
    return out


# ---------------------------------------------------------------------------
# Load + audit inputs
# ---------------------------------------------------------------------------
pbp = pd.read_parquet(PBPOUT + "/pbp_team_games.parquet")
priors_raw = pd.read_parquet(PBPOUT + "/coach_priors.parquet")
ga = pickle.load(open(SRC + "/games_analysis.pkl", "rb"))
quotes = pd.read_pickle(ROOT + "/data/engine/quotes_nhl.pkl")
proj = pd.read_pickle(ROOT + "/data/projection_cache/nhl_points_scored.pkl")
snap = pd.read_parquet(SRC + "/f3_nhl_snapshots.parquet")
box = pd.read_csv(SRC + "/nhl_box_finals.csv")
daex = pd.read_json(SRC + "/f3_daex_nhl_85_95.jsonl", lines=True)

for df, name in [
    (pbp, "pbp"),
    (ga, "ga"),
    (quotes, "quotes"),
    (proj, "proj"),
    (snap, "snap"),
    (box, "box"),
]:
    dc = "date" if "date" in df.columns else "slate_date"
    assert pd.to_datetime(df[dc]).max() <= pd.Timestamp(MAX_DATE), f"{name} exceeds cutoff"
assert daex["date"].max() <= pd.Timestamp(MAX_DATE)

priors = priors_raw.drop_duplicates(["gid", "team"]).copy()
priors["date_s"] = pd.to_datetime(priors["date"]).dt.strftime("%Y-%m-%d")
priors["coach_pull_rate_delta"] = priors["coach_rate"] - priors["coach_league_rate"]
priors["coach_pull_time_delta"] = priors["coach_pull_time"] - priors["coach_league_time"]
priors["coach_agg_index"] = (
    priors["coach_pull_rate_delta"] - priors["coach_pull_time_delta"] / 300.0
)
priors["team_pull_rate_delta"] = priors["team_rate"] - priors["team_league_rate"]
priors["team_pull_time_delta"] = priors["team_pull_time"] - priors["team_league_time"]
priors["team_agg_index"] = (
    priors["team_pull_rate_delta"] - priors["team_pull_time_delta"] / 300.0
)

pbp["date_s"] = pd.to_datetime(pbp["date"]).dt.strftime("%Y-%m-%d")
pbp["split"] = split_of(pbp["date"])
ga["date_s"] = pd.to_datetime(ga["date"]).dt.strftime("%Y-%m-%d")
ga["split"] = split_of(ga["date"])
quotes["date_s"] = pd.to_datetime(quotes["date"]).dt.strftime("%Y-%m-%d")
proj["date_s"] = pd.to_datetime(proj["date"]).dt.strftime("%Y-%m-%d")

audit = {
    "max_date_cutoff": MAX_DATE,
    "fit_end": FIT_END,
    "oos_start": OOS_START,
    "pbp_rows": int(len(pbp)),
    "pbp_games": int(pbp["gid"].nunique()),
    "pbp_date_range": [str(pbp["date_s"].min()), str(pbp["date_s"].max())],
    "priors_raw_rows": int(len(priors_raw)),
    "priors_dedup_rows": int(len(priors)),
    "priors_dup_factor": float(len(priors_raw) / max(len(priors), 1)),
    "ga_games": int(len(ga)),
    "ga_date_range": [str(ga["date_s"].min()), str(ga["date_s"].max())],
    "quotes_pp_rows": int((quotes["market"] == "player_points").sum()),
    "quotes_date_range": [str(quotes["date"].min()), str(quotes["date"].max())],
    "snap_rows": int(len(snap)),
    "snap_dates": int(snap["slate_date"].nunique()),
    "snap_date_range": [
        str(snap["slate_date"].min()),
        str(snap["slate_date"].max()),
    ],
    "box_games": int(len(box)),
    "box_date_range": [str(box["slate_date"].min()), str(box["slate_date"].max())],
    "daex_rows": int(len(daex)),
    "daex_dates": int(daex["date"].nunique()),
}

# ET conversion checks
snap_et = (
    pd.to_datetime(snap["game_start_utc"], utc=True)
    .dt.tz_convert("America/New_York")
    .dt.date.astype(str)
)
audit["snap_slate_date_equals_ET_game_date_frac"] = float((snap_et == snap["slate_date"].astype(str)).mean())
box_et = pd.to_datetime(box["start_utc"], utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
audit["box_gameDate_et_equals_ET_frac"] = float((box_et == box["gameDate_et"].astype(str)).mean())
audit["snap_pregame_true_frac"] = float(snap["pregame"].astype(bool).mean())
audit["snap_min_minutes_to_tip"] = float(snap["minutes_to_tip"].min())

# ---------------------------------------------------------------------------
# A. Team totals with real-vig sportsbook close lines (games_analysis)
# ---------------------------------------------------------------------------
key_agg = priors.set_index(["gid", "team"])["coach_agg_index"]
ga["home_agg"] = [key_agg.get((g, t), np.nan) for g, t in zip(ga["gid"], ga["team_h"])]
ga["away_agg"] = [key_agg.get((g, t), np.nan) for g, t in zip(ga["gid"], ga["team_a"])]
tt = ga.dropna(
    subset=["close_tot", "total", "close_d_over", "close_d_under", "home_agg", "away_agg"]
).copy()
tt["sum_agg"] = tt["home_agg"] + tt["away_agg"]
tt["diff_agg"] = tt["home_agg"] - tt["away_agg"]
tt["line"] = tt["close_tot"]
tt["p_mkt"] = (1 / tt["close_d_over"]) / (
    (1 / tt["close_d_over"]) + (1 / tt["close_d_under"])
)
tt["over_win"] = np.where(tt["total"] > tt["line"], 1.0, np.where(tt["total"] < tt["line"], 0.0, np.nan))
tt["profit_over"] = np.where(
    tt["total"] > tt["line"],
    tt["close_d_over"] - 1,
    np.where(tt["total"] < tt["line"], -1.0, 0.0),
)
tt["profit_under"] = np.where(
    tt["total"] < tt["line"],
    tt["close_d_under"] - 1,
    np.where(tt["total"] > tt["line"], -1.0, 0.0),
)
tt["diff_line"] = tt["total"] - tt["line"]
tt["push"] = tt["diff_line"] == 0
tt["just_over"] = (tt["diff_line"] > 0) & (tt["diff_line"] <= 0.5 + 1e-9)
tt["just_under"] = (tt["diff_line"] < 0) & (tt["diff_line"] >= -0.5 - 1e-9)
tt["cost_over"] = tt["close_d_over"].abs() * 0 + 1.0
tt["cost_under"] = 1.0

team_results = {"n": int(len(tt)), "splits": tt["split"].value_counts().to_dict()}
for sp in ["fit", "oos"]:
    s = tt[tt["split"] == sp]
    team_results[f"split_{sp}"] = {
        "n": int(len(s)),
        "corr_sumagg_total": corr_test(s["sum_agg"], s["total"]),
        "corr_sumagg_overwin": corr_test(s["sum_agg"], s["over_win"]),
        "corr_diffagg_margin": corr_test(s["diff_agg"], s["margin"]),
        "over_roi_mean_odds": float(s["profit_over"].mean()),
        "under_roi_mean_odds": float(s["profit_under"].mean()),
        "over_hit_nopush": float(s.loc[s["over_win"].notna(), "over_win"].mean()),
        "push_share": float(s["push"].mean()),
        "just_over_share": float(s["just_over"].mean()),
        "just_under_share": float(s["just_under"].mean()),
        "market_calibration": {
            "brier": brier(s.loc[s["over_win"].notna(), "over_win"], s.loc[s["over_win"].notna(), "p_mkt"]),
            "logloss": logloss(s.loc[s["over_win"].notna(), "over_win"], s.loc[s["over_win"].notna(), "p_mkt"]),
            "ece10": ece10(s.loc[s["over_win"].notna(), "over_win"], s.loc[s["over_win"].notna(), "p_mkt"]),
        },
    }
    for nm, val in [
        ("corr_sumagg_total", team_results[f"split_{sp}"]["corr_sumagg_total"]),
        ("corr_sumagg_overwin", team_results[f"split_{sp}"]["corr_sumagg_overwin"]),
        ("corr_diffagg_margin", team_results[f"split_{sp}"]["corr_diffagg_margin"]),
    ]:
        led("team_totals_sportsbook", sp, f"corr_{nm}", val["n"], val["r"], val["p"])

# OLS team total ~ home_agg + away_agg, clustered by date
for sp in ["fit", "oos"]:
    s = tt[tt["split"] == sp]
    X = np.column_stack([np.ones(len(s)), s["home_agg"].values, s["away_agg"].values])
    o = ols_cluster(s["total"].values, X, s["date_s"].values)
    team_results[f"ols_total_{sp}"] = o
    led("team_totals_sportsbook", sp, "ols_total_coef_home_agg", o["n"], o["beta"][1], o["p"][1])
    led("team_totals_sportsbook", sp, "ols_total_coef_away_agg", o["n"], o["beta"][2], o["p"][2])
    Xm = np.column_stack([np.ones(len(s)), s["diff_agg"].values])
    om = ols_cluster(s["margin"].values, Xm, s["date_s"].values)
    team_results[f"ols_margin_{sp}"] = om
    led("team_totals_sportsbook", sp, "ols_margin_coef_diff_agg", om["n"], om["beta"][1], om["p"][1])

# Quartiles of sum_agg from fit
qedges = np.quantile(tt.loc[tt["split"] == "fit", "sum_agg"], [0.25, 0.5, 0.75])
tt["agg_q"] = np.searchsorted(qedges, tt["sum_agg"].values, side="right") + 1
qtab = {}
for sp in ["fit", "oos"]:
    s = tt[tt["split"] == sp]
    rows = []
    for q in [1, 2, 3, 4]:
        x = s[s["agg_q"] == q]
        rows.append(
            {
                "q": q,
                "n": int(len(x)),
                "mean_sumagg": float(x["sum_agg"].mean()),
                "mean_total": float(x["total"].mean()),
                "mean_p_mkt": float(x["p_mkt"].mean()),
                "over_hit_nopush": float(x.loc[x["over_win"].notna(), "over_win"].mean()),
                "over_roi": float(x["profit_over"].mean()),
                "under_roi": float(x["profit_under"].mean()),
                "just_over_share": float(x["just_over"].mean()),
                "just_under_share": float(x["just_under"].mean()),
                "push_share": float(x["push"].mean()),
            }
        )
    qtab[sp] = rows
    # Q4 - Q1 OOS/fit difference
    hi = s[s["agg_q"] == 4]
    lo = s[s["agg_q"] == 1]
    comb = pd.concat([hi, lo])
    ih = (comb["agg_q"] == 4).astype(float).values
    il = (comb["agg_q"] == 1).astype(float).values
    hit_over = comb["over_win"].fillna(0).values * ih
    hit_under = comb["over_win"].fillna(0).values * il  # placeholder, not used
    # hit-rate diff (over) on non-push
    nz = comb[comb["over_win"].notna()].copy()
    ih2 = (nz["agg_q"] == 4).astype(float).values
    il2 = (nz["agg_q"] == 1).astype(float).values
    res_hit = boot_ratio_diff(
        nz["over_win"].values * ih2,
        ih2,
        nz["over_win"].values * il2,
        il2,
        "date_s",
        nz,
        seed=701,
    )
    res_roi_o = boot_ratio_diff(
        (comb["profit_over"].values + 1.0) * ih,
        ih,
        (comb["profit_over"].values + 1.0) * il,
        il,
        "date_s",
        comb,
        seed=702,
    )
    # profit_over is return on 1 unit stake: ratio of mean profit is diff of means,
    # boot_ratio_diff ratios denominators are counts -> mean diff, but we want ROI diff.
    # compute ROI diff directly with profit arrays as numerator and count as denom:
    res_roi_diff_o = boot_ratio_diff(
        comb["profit_over"].values * ih,
        ih,
        comb["profit_over"].values * il,
        il,
        "date_s",
        comb,
        seed=703,
    )
    res_roi_diff_u = boot_ratio_diff(
        comb["profit_under"].values * ih,
        ih,
        comb["profit_under"].values * il,
        il,
        "date_s",
        comb,
        seed=704,
    )
    qtab[f"q4_minus_q1_{sp}"] = {
        "over_hit_diff": res_hit,
        "over_roi_diff": res_roi_diff_o,
        "under_roi_diff": res_roi_diff_u,
    }
    led("team_totals_sportsbook", sp, "q4_minus_q1_over_roi", len(comb), res_roi_diff_o["point"], res_roi_diff_o["p"])
    led("team_totals_sportsbook", sp, "q4_minus_q1_under_roi", len(comb), res_roi_diff_u["point"], res_roi_diff_u["p"])
team_results["agg_quartiles"] = qtab

# Logistic incremental model for over (market vs market + sum_agg)
tt["logit_pmkt"] = np.log(np.clip(tt["p_mkt"], 1e-6, 1 - 1e-6) / (1 - np.clip(tt["p_mkt"], 1e-6, 1 - 1e-6)))
z_mean = tt.loc[tt["split"] == "fit", "sum_agg"].mean()
z_std = tt.loc[tt["split"] == "fit", "sum_agg"].std()
tt["z_sumagg"] = (tt["sum_agg"] - z_mean) / (z_std if z_std > 0 else 1.0)
valid = tt[tt["over_win"].notna()].copy()
log_tt = logistic_block(
    valid["over_win"].values,
    valid["p_mkt"].values,
    valid["z_sumagg"].values[:, None],
    valid["split"].values,
    valid["date_s"].values,
    seed=711,
)
team_results["logistic_over"] = log_tt
led("team_totals_sportsbook", "fit", "logistic_coach_z_coef", log_tt["n_fit"], log_tt["coach_coef_z"], None)
led("team_totals_sportsbook", "oos", "oos_brier_market", log_tt["n_oos"], log_tt["oos_market"]["brier"], None)
led("team_totals_sportsbook", "oos", "oos_brier_aug_logit", log_tt["n_oos"], log_tt["oos_aug_logit"]["brier"], None)
led(
    "team_totals_sportsbook",
    "oos",
    "oos_delta_brier_aug_minus_base",
    log_tt["n_oos"],
    log_tt["oos_delta_brier_aug_minus_base"]["point"],
    log_tt["oos_delta_brier_aug_minus_base"]["p"],
)
# coach-model betting rule OOS: bet over if p_aug > p_mkt + 0.02 else under if p_aug < p_mkt - 0.02
oosv = valid[valid["split"] == "oos"].copy()
X0 = np.column_stack([np.ones(len(valid)), valid["logit_pmkt"].values])
X1 = np.column_stack([np.ones(len(valid)), valid["logit_pmkt"].values, valid["z_sumagg"].values])
b0 = fit_logit(X0[valid["split"].values == "fit"], valid["over_win"].values[valid["split"].values == "fit"])
b1 = fit_logit(X1[valid["split"].values == "fit"], valid["over_win"].values[valid["split"].values == "fit"])
oosv["p_aug"] = pred_logit(np.column_stack([np.ones(len(oosv)), oosv["logit_pmkt"].values, oosv["z_sumagg"].values]), b1)
oosv["signal"] = np.where(oosv["p_aug"] > oosv["p_mkt"] + 0.02, 1, np.where(oosv["p_aug"] < oosv["p_mkt"] - 0.02, -1, 0))
bets = oosv[oosv["signal"] != 0].copy()
bets["profit"] = np.where(bets["signal"] == 1, bets["profit_over"], bets["profit_under"])
team_results["logistic_bet_rule_oos"] = {
    "n_bets": int(len(bets)),
    "n_signal_over": int((bets["signal"] == 1).sum()),
    "n_signal_under": int((bets["signal"] == -1).sum()),
    "roi": float(bets["profit"].mean()) if len(bets) else None,
    "hit": float(
        np.nanmean(np.where(bets["signal"] == 1, bets["over_win"], 1 - bets["over_win"]))
    )
    if len(bets)
    else None,
}
if len(bets):
    bb = boot_sums(bets["profit"].values, np.ones(len(bets)), "date_s", bets, seed=712)
    team_results["logistic_bet_rule_oos"]["roi_boot"] = bb
    led("team_totals_sportsbook", "oos", "coach_signal_bet_roi", len(bets), float(bets["profit"].mean()), bb["p"])

# ---------------------------------------------------------------------------
# B. Actual in-game pull timing on team/game totals (post-tip descriptive ONLY)
# ---------------------------------------------------------------------------
clean = pbp[(pbp["pulled_p3"] == 1) & (pbp["first_pull_margin"] >= 1)
            & (pbp["first_pull_rem_s"] > 0) & (pbp["first_pull_rem_s"] <= 600)].copy()
clean["post_pull_net"] = (clean["gf"] - clean["ga"]) + clean["first_pull_margin"]
timing = {}
for sp in ["fit", "oos"]:
    s = clean[clean["split"] == sp]
    c1 = corr_test(s["first_pull_rem_s"], s["post_pull_net"])
    c2 = corr_test(s["first_pull_rem_s"], s["gf"])
    timing[sp] = {
        "n_clean_pull": int(len(s)),
        "corr_rem_post_pull_net": c1,
        "corr_rem_gf": c2,
        "mean_post_pull_net": float(s["post_pull_net"].mean()),
        "mean_en_against": float(s["en_against"].mean()),
    }
    led("actual_timing_posttip", sp, "corr_rem_post_pull_net", c1["n"], c1["r"], c1["p"], "post-tip descriptive")
    led("actual_timing_posttip", sp, "corr_rem_gf", c2["n"], c2["r"], c2["p"], "post-tip descriptive")

# game-level totals vs earliest clean pull
gp = pbp.groupby("gid").agg(
    date_s=("date_s", "first"),
    split=("split", "first"),
    game_total=("gf", "sum"),
    home_final=("home_final", "first"),
    away_final=("away_final", "first"),
    en_total=("en_for", "sum"),
).reset_index()
cp = clean.groupby("gid").agg(earliest_pull_rem=("first_pull_rem_s", "min")).reset_index()
gp = gp.merge(cp, on="gid", how="inner")
timing["game_level"] = {}
for sp in ["fit", "oos"]:
    s = gp[gp["split"] == sp]
    c = corr_test(s["earliest_pull_rem"], s["game_total"])
    timing["game_level"][sp] = {"n": int(len(s)), "corr_rem_game_total": c}
    led("actual_timing_posttip_game", sp, "corr_rem_game_total", c["n"], c["r"], c["p"], "post-tip descriptive")

# ---------------------------------------------------------------------------
# C. Player points with real-vig sportsbook odds (pregame coach agg)
# ---------------------------------------------------------------------------
pp = quotes[quotes["market"] == "player_points"].copy()
grp = (
    pp.groupby(["gid", "pid", "line", "date_s"])
    .agg(
        actual=("actual", "max"),
        y=("y", "max"),
        p_over_nv=("p_over_nv", "mean"),
        over_dec_mean=("over_dec", "mean"),
        under_dec_mean=("under_dec", "mean"),
        over_dec_best=("over_dec", "max"),
        under_dec_best=("under_dec", "max"),
        n_books=("book", "nunique"),
    )
    .reset_index()
)
pk = proj[["gid", "pid", "date_s", "team"]].drop_duplicates(["gid", "pid", "date_s"])
cons = grp.merge(pk, on=["gid", "pid", "date_s"], how="left")
tmap = pbp[["gid", "team", "opp"]].drop_duplicates(["gid", "team"])
cons = cons.merge(tmap, on=["gid", "team"], how="left")
pr_small = priors[["gid", "team", "coach_agg_index"]]
own = pr_small.rename(columns={"team": "_t", "coach_agg_index": "own_agg"})
cons = cons.merge(own, left_on=["gid", "team"], right_on=["gid", "_t"], how="left").drop(columns=["_t"])
oppm = pr_small.rename(columns={"team": "opp", "coach_agg_index": "opp_agg"})
cons = cons.merge(oppm, on=["gid", "opp"], how="left")
cons["split"] = split_of(cons["date_s"])
cons = cons[cons["split"].isin(["fit", "oos"]) & cons["actual"].notna()].copy()
cons["over_won"] = (cons["actual"] > cons["line"]).astype(int)
cons["profit_over_mean"] = np.where(cons["over_won"] == 1, cons["over_dec_mean"] - 1, -1.0)
cons["profit_under_mean"] = np.where(cons["over_won"] == 0, cons["under_dec_mean"] - 1, -1.0)
cons["profit_over_best"] = np.where(cons["over_won"] == 1, cons["over_dec_best"] - 1, -1.0)
cons["profit_under_best"] = np.where(cons["over_won"] == 0, cons["under_dec_best"] - 1, -1.0)
cons["dist_line"] = cons["actual"] - cons["line"]
cons["just_miss_over"] = (cons["dist_line"] < 0) & (cons["dist_line"] >= -0.5 - 1e-9)
cons["just_hit_over"] = (cons["dist_line"] > 0) & (cons["dist_line"] <= 0.5 + 1e-9)

player = {
    "n_consensus": int(len(cons)),
    "n_unique_games": int(cons["gid"].nunique()),
    "coverage_team": float(cons["team"].notna().mean()),
    "coverage_own_agg": float(cons["own_agg"].notna().mean()),
    "coverage_opp_agg": float(cons["opp_agg"].notna().mean()),
    "lines": cons["line"].value_counts().to_dict(),
    "splits": cons["split"].value_counts().to_dict(),
}

def roi_block(df, col_profit, col_hit):
    if len(df) == 0:
        return {"n": 0}
    profit = df[col_profit].values
    return {
        "n": int(len(df)),
        "roi": float(profit.mean()),
        "hit": float(df[col_hit].mean()),
        "mean_dec": float(
            (df["over_dec_mean"] if "over" in col_profit else df["under_dec_mean"]).mean()
        ),
    }

player["baseline_by_line"] = {}
for sp in ["fit", "oos"]:
    for ln in [0.5, 1.5]:
        s = cons[(cons["split"] == sp) & (cons["line"] == ln)]
        blk = {
            "over_mean": roi_block(s, "profit_over_mean", "over_won"),
            "under_mean": roi_block(s, "profit_under_mean", "over_won"),
            "over_best": roi_block(s, "profit_over_best", "over_won"),
            "under_best": roi_block(s, "profit_under_best", "over_won"),
            "just_miss_over_share": float(s["just_miss_over"].mean()) if len(s) else None,
            "just_hit_over_share": float(s["just_hit_over"].mean()) if len(s) else None,
        }
        player["baseline_by_line"][f"{sp}_line{ln}"] = blk
        for k in ["over_mean", "under_mean"]:
            led(
                "player_points_baseline",
                sp,
                f"line{ln}_{k}_roi",
                blk[k]["n"],
                blk[k].get("roi"),
                None,
                "real-vig mean book odds",
            )

# Quartiles of own_agg from fit
qedges_p = np.quantile(cons.loc[cons["split"] == "fit", "own_agg"].dropna(), [0.25, 0.5, 0.75])
cons["own_q"] = np.searchsorted(qedges_p, cons["own_agg"].fillna(-1e9).values, side="right") + 1
cons.loc[cons["own_agg"].isna(), "own_q"] = np.nan
ptab = {}
for sp in ["fit", "oos"]:
    s = cons[cons["split"] == sp]
    rows = []
    for q in [1, 2, 3, 4]:
        x = s[s["own_q"] == q]
        rows.append(
            {
                "q": q,
                "n": int(len(x)),
                "mean_own_agg": float(x["own_agg"].mean()),
                "mean_line": float(x["line"].mean()),
                "mean_p_nv": float(x["p_over_nv"].mean()),
                "mean_actual": float(x["actual"].mean()),
                "over_hit": float(x["over_won"].mean()),
                "over_roi_mean": float(x["profit_over_mean"].mean()),
                "under_roi_mean": float(x["profit_under_mean"].mean()),
            }
        )
    ptab[sp] = rows
    hi = s[s["own_q"] == 4]
    lo = s[s["own_q"] == 1]
    comb = pd.concat([hi, lo])
    ih = (comb["own_q"] == 4).astype(float).values
    il = (comb["own_q"] == 1).astype(float).values
    res_hit = boot_ratio_diff(
        comb["over_won"].values * ih, ih, comb["over_won"].values * il, il, "gid", comb, seed=801
    )
    res_roi = boot_ratio_diff(
        comb["profit_over_mean"].values * ih, ih, comb["profit_over_mean"].values * il, il, "gid", comb, seed=802
    )
    ptab[f"q4_minus_q1_{sp}"] = {
        "over_hit_diff": res_hit,
        "over_roi_mean_diff": res_roi,
    }
    led("player_points_own_agg", sp, "q4_minus_q1_over_hit", len(comb), res_hit["point"], res_hit["p"])
    led("player_points_own_agg", sp, "q4_minus_q1_over_roi", len(comb), res_roi["point"], res_roi["p"])
player["own_agg_quartiles"] = ptab

player["correlations"] = {}
for sp in ["fit", "oos"]:
    s = cons[cons["split"] == sp]
    for nm, col in [("own_agg", "own_agg"), ("opp_agg", "opp_agg")]:
        c1 = corr_test(s[col], s["actual"])
        c2 = corr_test(s[col], s["over_won"])
        player["correlations"][f"{sp}_{nm}_actual"] = c1
        player["correlations"][f"{sp}_{nm}_over"] = c2
        led("player_points_corr", sp, f"corr_{nm}_actual", c1["n"], c1["r"], c1["p"])
        led("player_points_corr", sp, f"corr_{nm}_over", c2["n"], c2["r"], c2["p"])

# logistic incremental for player over
z1m = cons.loc[cons["split"] == "fit", "own_agg"].mean()
z1s = cons.loc[cons["split"] == "fit", "own_agg"].std()
z2m = cons.loc[cons["split"] == "fit", "opp_agg"].mean()
z2s = cons.loc[cons["split"] == "fit", "opp_agg"].std()
cons["z_own"] = (cons["own_agg"] - z1m) / (z1s if z1s > 0 else 1.0)
cons["z_opp"] = (cons["opp_agg"] - z2m) / (z2s if z2s > 0 else 1.0)
cvalid = cons.dropna(subset=["p_over_nv", "z_own", "z_opp"]).copy()
log_pp = logistic_block(
    cvalid["over_won"].values,
    cvalid["p_over_nv"].values,
    cvalid[["z_own", "z_opp"]].values,
    cvalid["split"].values,
    cvalid["gid"].values,
    seed=811,
)
player["logistic_over"] = log_pp
led("player_points_logistic", "fit", "coach_z_coef_own", log_pp["n_fit"], log_pp["aug_betas"][2], None)
led("player_points_logistic", "fit", "coach_z_coef_opp", log_pp["n_fit"], log_pp["aug_betas"][3], None)
led("player_points_logistic", "oos", "oos_brier_market", log_pp["n_oos"], log_pp["oos_market"]["brier"], None)
led("player_points_logistic", "oos", "oos_delta_brier_aug_minus_base", log_pp["n_oos"], log_pp["oos_delta_brier_aug_minus_base"]["point"], log_pp["oos_delta_brier_aug_minus_base"]["p"])

# near-miss & inverse side OOS subset detail for L0.5
nm = {}
for sp in ["fit", "oos"]:
    s = cons[(cons["split"] == sp) & (cons["line"] == 0.5)]
    nm[sp] = {
        "n": int(len(s)),
        "just_miss_over_share": float(s["just_miss_over"].mean()),
        "just_hit_over_share": float(s["just_hit_over"].mean()),
        "q4_over_hit": float(s.loc[s["own_q"] == 4, "over_won"].mean()) if len(s[s["own_q"] == 4]) else None,
        "q1_over_hit": float(s.loc[s["own_q"] == 1, "over_won"].mean()) if len(s[s["own_q"] == 1]) else None,
    }
player["near_miss_L0.5"] = nm

# ---------------------------------------------------------------------------
# D. Kalshi F3 KXNHLTOTAL panel (20 Dec-2026 dates, real bid/ask, box finals)
# ---------------------------------------------------------------------------
t = snap[snap["series"] == "KXNHLTOTAL"].copy()
ext = t["ticker"].str.extract(r"KXNHLTOTAL-(\d{2}[A-Z]{3}\d{2})([A-Z]+)-(\d+)$")
t["gdate"] = ext[0]
t["teams"] = ext[1]
t["thr"] = ext[2].astype(int)
t["slate_date"] = t["slate_date"].astype(str)
kmap = {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"}
box["away_k"] = box["away"].replace(kmap)
box["home_k"] = box["home"].replace(kmap)
box["game_code"] = box["away_k"] + box["home_k"]
box["slate_date"] = box["slate_date"].astype(str)
gk = box.set_index(["slate_date", "game_code"])
assert gk.index.is_unique
keys = pd.Series(list(zip(t["slate_date"], t["teams"])))
t["total"] = keys.map(gk["total"]).values
t["gid"] = keys.map(gk["gid"]).values
t["away"] = keys.map(gk["away"]).values
t["home"] = keys.map(gk["home"]).values
assert t["total"].notna().all()
t["hit_yes"] = (t["total"] >= t["thr"]).astype(int)
t["hit"] = np.where(t["side"] == "yes", t["hit_yes"], 1 - t["hit_yes"]).astype(int)
t["spread"] = t["ask"] - t["bid"]
t["ts"] = pd.to_datetime(t["snapshot_id"].str.replace("Z", "+00:00", regex=False), utc=True)
valid_q = t[(t["bid"] > 0) & (t["ask"] < 1) & (t["ask"] > t["bid"]) & (t["spread"] <= 0.0501)].copy()

f3 = {
    "rows_total": int(len(t)),
    "rows_valid_spread": int(len(valid_q)),
    "dates": int(t["slate_date"].nunique()),
    "games": int(t["gid"].nunique()),
    "threshold_markets": int(t["ticker"].nunique()),
    "side_legs": int(t.groupby(["ticker", "side"]).ngroups),
    "threshold_range": [int(t["thr"].min()), int(t["thr"].max())],
    "date_range": [str(t["slate_date"].min()), str(t["slate_date"].max())],
    "mean_spread_valid": float(valid_q["spread"].mean()),
}

def pick_closing(df):
    return (
        df.sort_values(["ticker", "side", "minutes_to_tip", "ts"])
        .drop_duplicates(["ticker", "side"], keep="first")
        .copy()
    )


def pick_bin(df, lo, hi, target):
    x = df[(df["minutes_to_tip"] > lo) & (df["minutes_to_tip"] <= hi)].copy()
    x["dist"] = (x["minutes_to_tip"] - target).abs()
    return (
        x.sort_values(["ticker", "side", "dist", "ts"])
        .drop_duplicates(["ticker", "side"], keep="first")
        .copy()
    )


def taker_feval(df, lo=None, hi=None):
    if lo is not None:
        df = df[(df["ask"] >= lo) & (df["ask"] < hi)]
    if len(df) == 0:
        return {"n": 0}
    ask = df["ask"].to_numpy(float)
    fee = np.ceil(0.07 * ask * (1 - ask) * 100 - 1e-12) / 100.0
    cost = ask + fee
    hit = df["hit"].to_numpy(float)
    profit = hit - cost
    point_roi = float(profit.sum() / cost.sum())
    roi_g = boot_sums(profit, cost, "gid", df, seed=901)
    roi_d = boot_sums(profit, cost, "slate_date", df, seed=902)
    return {
        "n": int(len(df)),
        "mean_ask": float(ask.mean()),
        "hit": float(hit.mean()),
        "realized_minus_ask": float((hit - ask).mean()),
        "roi_taker_fee": point_roi,
        "roi_ci_gid": roi_g["ci"],
        "roi_p_gid": roi_g["p"],
        "roi_ci_date": roi_d["ci"],
        "roi_p_date": roi_d["p"],
        "n_games": int(df["gid"].nunique()),
        "n_dates": int(df["slate_date"].nunique()),
    }


f3["horizons"] = {}
closing = pick_closing(valid_q)
h60 = pick_bin(valid_q, 45, 75, 60)
h30 = pick_bin(valid_q, 22.5, 45, 30)
h15 = pick_bin(valid_q, 0, 22.5, 15)
for nm_h, hz in [("closing", closing), ("60m", h60), ("30m", h30), ("15m", h15)]:
    f3["horizons"][nm_h] = {
        "n_legs": int(len(hz)),
        "mean_minutes_to_tip": float(hz["minutes_to_tip"].mean()),
        "all": taker_feval(hz),
        "band_85_95": taker_feval(hz, 0.85, 0.95),
        "band_80_95": taker_feval(hz, 0.80, 0.95),
        "band_65_80": taker_feval(hz, 0.65, 0.80),
        "band_35_65": taker_feval(hz, 0.35, 0.65),
    }
    led("kalshi_totals_taker", nm_h, "all_legs_roi_taker", f3["horizons"][nm_h]["all"].get("n", 0), f3["horizons"][nm_h]["all"].get("roi_taker_fee"), f3["horizons"][nm_h]["all"].get("roi_p_date"), "real Kalshi ask, exact taker fee")
    for b in ["band_85_95", "band_80_95"]:
        blk = f3["horizons"][nm_h][b]
        led("kalshi_totals_taker", nm_h, f"{b}_roi_taker", blk.get("n", 0), blk.get("roi_taker_fee"), blk.get("roi_p_date"))

# calibration of closing Kalshi asks
y_c = closing["hit"].to_numpy(float)
a_c = closing["ask"].to_numpy(float)
f3["calibration_closing"] = {
    "brier_ask": brier(y_c, a_c),
    "logloss_ask": logloss(y_c, a_c),
    "ece10_ask": ece10(y_c, a_c),
}
# overround from paired yes/no closing at same ticker
piv = closing.pivot_table(index=["ticker", "gid", "slate_date", "thr"], columns="side", values="ask", aggfunc="mean").dropna()
piv["overround"] = piv["yes"] + piv["no"] - 1.0
f3["overround_closing"] = {
    "n_markets": int(len(piv)),
    "mean": float(piv["overround"].mean()),
    "median": float(piv["overround"].median()),
}

# near-line (market median threshold) and adjacent near-miss thresholds + inverse side
cy = closing[closing["side"] == "yes"].copy()
cy["d50"] = (cy["ask"] - 0.5).abs()
near_line = cy.sort_values(["gid", "d50", "ts"]).drop_duplicates("gid")[["gid", "thr"]].copy()
near_line["offset"] = 0
adj = []
for off in [-1, 1]:
    x = near_line.copy()
    x["thr"] = x["thr"] + off
    x["offset"] = off
    adj.append(x)
near_all = pd.concat([near_line] + adj, ignore_index=True)
cl2 = closing.merge(near_all, on=["gid", "thr"], how="inner")
f3["near_line"] = {}
for off in [0, -1, 1]:
    s = cl2[cl2["offset"] == off]
    f3["near_line"][f"offset_{off}"] = {
        "n_legs": int(len(s)),
        "yes": taker_feval(s[s["side"] == "yes"]),
        "no": taker_feval(s[s["side"] == "no"]),
    }
    for sd in ["yes", "no"]:
        blk = f3["near_line"][f"offset_{off}"][sd]
        led("kalshi_totals_nearline", f"offset_{off}_{sd}", "roi_taker", blk.get("n", 0), blk.get("roi_taker_fee"), blk.get("roi_p_date"))

# outcome-defined near-miss (descriptive; selection on realized total, NOT tradable)
cm = closing.copy()
cm["is_just_miss_yes"] = (cm["side"] == "yes") & (cm["total"] == cm["thr"] - 1)
cm["is_just_hit_yes"] = (cm["side"] == "yes") & (cm["total"] == cm["thr"])
cm["is_just_miss_no"] = (cm["side"] == "no") & (cm["total"] == cm["thr"])
cm["is_just_hit_no"] = (cm["side"] == "no") & (cm["total"] == cm["thr"] - 1)
f3["near_miss_outcome_selected_descriptive"] = {
    "yes_just_miss_n": int(cm["is_just_miss_yes"].sum()),
    "yes_just_miss_mean_ask": float(cm.loc[cm["is_just_miss_yes"], "ask"].mean()) if cm["is_just_miss_yes"].any() else None,
    "yes_just_miss_hit_mean": float(cm.loc[cm["is_just_miss_yes"], "hit"].mean()) if cm["is_just_miss_yes"].any() else None,
    "no_just_miss_n": int(cm["is_just_miss_no"].sum()),
    "no_just_miss_mean_ask": float(cm.loc[cm["is_just_miss_no"], "ask"].mean()) if cm["is_just_miss_no"].any() else None,
    "no_just_miss_hit_mean": float(cm.loc[cm["is_just_miss_no"], "hit"].mean()) if cm["is_just_miss_no"].any() else None,
    "note": "Selected on realized total -> descriptive only, not a tradable signal.",
}

# coach agg on F3 games
ct = json.load(open(SRC + "/coach_timeline.json"))["entries"]


def coach_for(team, date):
    for e in ct:
        if e["team"] == team and e["start"] <= date <= e["end"]:
            return e["coach"]
    return None


p_sorted = priors.sort_values("date_s")
coach_latest = p_sorted.groupby("coach_group").tail(1).set_index("coach_group")["coach_agg_index"]
team_latest = p_sorted.groupby("team").tail(1).set_index("team")["coach_agg_index"]
exact = priors.set_index(["gid", "team"])["coach_agg_index"]
bg = box.copy()
home_aggs, away_aggs, home_c, away_c = [], [], [], []
for _, r in bg.iterrows():
    for team, lst, clst in [(r["home"], home_aggs, home_c), (r["away"], away_aggs, away_c)]:
        v = exact.get((r["gid"], team), np.nan)
        if not np.isfinite(v):
            c = coach_for(team, r["slate_date"])
            clst.append(c)
            v = coach_latest.get(c, np.nan)
            if not np.isfinite(v):
                v = team_latest.get(team, np.nan)
        else:
            clst.append(coach_for(team, r["slate_date"]))
        lst.append(v)
bg["home_agg"] = home_aggs
bg["away_agg"] = away_aggs
bg["sum_agg"] = bg["home_agg"] + bg["away_agg"]
f3_gids = set(t["gid"].astype(str).unique())
bg = bg[bg["gid"].astype(str).isin(f3_gids)].copy()
bg["split"] = "oos"
f3["coach_agg_games_matched"] = int(bg["gid"].nunique())
f3["coach_agg_coverage_games"] = float(bg["sum_agg"].notna().mean())
f3["coach_agg_corr_total"] = corr_test(bg["sum_agg"], bg["total"])
f3["coach_agg_corr_margin"] = corr_test(bg["home_agg"] - bg["away_agg"], bg["margin_home"])
# latest-available snapshot timing distribution
f3["latest_snapshot_minutes_to_tip"] = closing["minutes_to_tip"].describe(
    percentiles=[0.1, 0.25, 0.5, 0.75, 0.9]
).to_dict()
led("kalshi_totals_coach", "oos", "corr_sumagg_total", f3["coach_agg_corr_total"]["n"], f3["coach_agg_corr_total"]["r"], f3["coach_agg_corr_total"]["p"])
led("kalshi_totals_coach", "oos", "corr_diffagg_margin", f3["coach_agg_corr_margin"]["n"], f3["coach_agg_corr_margin"]["r"], f3["coach_agg_corr_margin"]["p"])
# attach to closing legs and test near-line ROI by agg quartile (using fit-independent quartiles from
# sportsbook fit distribution to stay strictly causal on thresholds)
qedges_all = np.quantile(tt.loc[tt["split"] == "fit", "sum_agg"], [0.25, 0.5, 0.75])
bg["agg_q"] = np.searchsorted(qedges_all, bg["sum_agg"].values, side="right") + 1
cl3 = closing.merge(bg[["gid", "sum_agg", "agg_q"]], on="gid", how="left")
cl3["agg_q"] = cl3["agg_q"].fillna(-1).astype(int)
f3["coach_agg_quartile_closing"] = {}
for sp in ["fit", "oos"]:
    pass
for q in [1, 2, 3, 4]:
    s = cl3[cl3["agg_q"] == q]
    f3["coach_agg_quartile_closing"][f"q{q}"] = {
        "n_legs": int(len(s)),
        "all": taker_feval(s),
        "band_85_95": taker_feval(s, 0.85, 0.95),
    }
    led("kalshi_totals_coach", f"q{q}", "all_legs_roi_taker", len(s), f3["coach_agg_quartile_closing"][f"q{q}"]["all"].get("roi_taker_fee"), f3["coach_agg_quartile_closing"][f"q{q}"]["all"].get("roi_p_date"))
# Q4-Q1 difference closing legs (all legs) clustered by date
hi = cl3[cl3["agg_q"] == 4]
lo = cl3[cl3["agg_q"] == 1]
comb = pd.concat([hi, lo])
ask = comb["ask"].values
fee = np.ceil(0.07 * ask * (1 - ask) * 100 - 1e-12) / 100.0
cost = ask + fee
profit = comb["hit"].values - cost
ih = (comb["agg_q"] == 4).astype(float).values
il = (comb["agg_q"] == 1).astype(float).values
res_f3_q = boot_ratio_diff(profit * ih, cost * ih, profit * il, cost * il, "slate_date", comb, seed=921)
f3["coach_q4_minus_q1_roi_taker"] = res_f3_q
led("kalshi_totals_coach", "oos", "q4_minus_q1_roi_taker", len(comb), res_f3_q["point"], res_f3_q["p"])

# ---------------------------------------------------------------------------
# E. Maker diagnostic via FBQ-400 simulator
# ---------------------------------------------------------------------------
maker = {"note": "Research diagnostic only. Mandatory shadow_sim.parquet has NHL KXNHLPTS (player points) only; KXNHLTOTAL panel below is the same re-usable FBQ-400 simulator logic on real multi-date F3 quotes. No maker EDGE claim."}
# mandatory shadow_sim check
sh = mod.standardize_shadow_cache(SRC + "/shadow_sim.parquet")
nhl_sh = sh[sh["sport"].astype(str).str.upper() == "NHL"].copy()
maker["shadow_sim_nhl"] = {
    "n_rows": int(len(nhl_sh)),
    "n_games": int(nhl_sh["gid"].nunique()),
    "n_dates": int(nhl_sh["slate_date"].nunique()),
    "series": sorted(nhl_sh["series"].astype(str).unique().tolist()),
    "bid": mod.cell_stats(nhl_sh, "L_bid", "fill_bid", B=1000, seed=12284),
    "bid1c": mod.cell_stats(nhl_sh, "L_1c", "fill_1c", B=1000, seed=12284),
}
# F3 totals panel build
qmk = valid_q.copy()
qmk["series"] = "KXNHLTOTAL"
qmk["sport"] = "NHL"
qmk["model_p"] = np.nan
qmk = qmk[["ticker", "side", "ts", "minutes_to_tip", "bid", "ask", "spread", "hit",
           "gid", "slate_date", "series", "sport", "model_p", "thr", "total"]].copy()
qmk["gid"] = qmk["gid"].astype(str)
qmk["slate_date"] = qmk["slate_date"].astype(str)
qq = mod.add_future_min_ask(qmk)
orders = mod.add_resting_orders(qq)
maker["f3_totals_panel"] = {
    "n_quotes": int(len(qmk)),
    "n_entry_orders": int(len(orders)),
    "n_ticker_sides": int(qmk.groupby(["ticker", "side"]).ngroups),
    "n_games": int(qmk["gid"].nunique()),
    "n_dates": int(qmk["slate_date"].nunique()),
    "cells": {},
}
for name, lim, fil in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
    maker["f3_totals_panel"]["cells"][name] = mod.cell_stats(orders, lim, fil, B=1000, seed=931)
# high-price 85-95 subset
o_hi = orders[(orders["ask"] >= 0.85) & (orders["ask"] < 0.95)].copy()
maker["f3_totals_panel"]["cells_85_95"] = {
    "n_entry_orders": int(len(o_hi)),
    "bid": mod.cell_stats(o_hi, "L_bid", "fill_bid", B=1000, seed=932) if len(o_hi) else None,
    "bid1c": mod.cell_stats(o_hi, "L_1c", "fill_1c", B=1000, seed=932) if len(o_hi) else None,
}
for nm, blk in maker["f3_totals_panel"]["cells"].items():
    if blk:
        led("maker_diagnostic", "oos", f"f3_totals_{nm}_fill_roi_maker", blk["point"]["n_fill"], blk["point"]["roi_fill_ceil"], (blk.get("ci_date") or {}).get("roi_fill_ceil_two"))
        led("maker_diagnostic", "oos", f"f3_totals_{nm}_adverse_pp", blk["point"]["n_fill"], blk["point"].get("adverse_vs_all"), None)

# ---------------------------------------------------------------------------
# F. f3_daex 85-95 Kalshi totals panel (Oct 21 - Dec 26, 51 dates)
# ---------------------------------------------------------------------------
dx = daex.copy()
dx["ask"] = dx["ask"].astype(float)
dx["hit"] = dx["outcome_hit"].astype(float)
dx["slate_date"] = dx["date"].astype(str)
dx["gid"] = dx["game"].astype(str)
dx["spread"] = dx["ask"] - dx["bid"].astype(float)
dxt = dx.copy()
ask = dxt["ask"].to_numpy(float)
fee = np.ceil(0.07 * ask * (1 - ask) * 100 - 1e-12) / 100.0
cost = ask + fee
profit = dxt["hit"].to_numpy(float) - cost
dxt["_cost"] = cost
dxt["_profit"] = profit
dxres = {"n_rows": int(len(dxt)), "n_dates": int(dxt["slate_date"].nunique()), "n_games": int(dxt["gid"].nunique()),
         "roi_all": float(profit.sum() / cost.sum()),
         "hit": float(dxt["hit"].mean()), "mean_ask": float(ask.mean())}
for side in ["yes", "no"]:
    s = dxt[dxt["side"] == side]
    b = boot_sums(s["_profit"].values, s["_cost"].values, "slate_date", s, seed=941)
    dxres[f"side_{side}"] = {"n": int(len(s)), "mean_ask": float(s["ask"].mean()), "hit": float(s["hit"].mean()),
                             "roi": float(s["_profit"].sum() / s["_cost"].sum()), "ci": b["ci"], "p": b["p"]}
b_all = boot_sums(dxt["_profit"].values, dxt["_cost"].values, "slate_date", dxt, seed=942)
dxres["roi_all_ci"] = b_all["ci"]
dxres["roi_all_p"] = b_all["p"]
dec = dxt[dxt["slate_date"] >= "2026-12-01"]
dxres["dec2026"] = {"n": int(len(dec)), "n_dates": int(dec["slate_date"].nunique()),
                    "roi": float(dec["_profit"].sum() / dec["_cost"].sum()) if len(dec) else None,
                    "hit": float(dec["hit"].mean()) if len(dec) else None}
led("f3_daex_totals_85_95", "all", "roi_taker_fee", len(dxt), dxres["roi_all"], dxres["roi_all_p"])
led("f3_daex_totals_85_95", "dec2026", "roi_taker_fee", len(dec), dxres["dec2026"]["roi"], None)

# ---------------------------------------------------------------------------
# Multiple testing + save
# ---------------------------------------------------------------------------
led_df = pd.DataFrame(LEDGER)
led_df.to_csv(WORK + "/multiple_testing_ledger_v3.csv", index=False)
bh_df = pd.DataFrame(BH)
if len(bh_df):
    bh_df["bh_adj_p"] = mod.bh_adjust(bh_df["p"].values)
    bh_df["bh_reject_05"] = bh_df["bh_adj_p"] < 0.05
bh_df.to_csv(WORK + "/corr_bh_tests_v3.csv", index=False)

# counts of prior ledgers for combined family
prior_counts = {}
for fn, key in [("fbq_fs_20261228_0809_0007_work/multiple_testing_ledger.csv", "v1"),
                ("fbq_fs_20261228_0809_0007_v2_work/multiple_testing_ledger_v2.csv", "v2")]:
    try:
        prior_counts[key] = int(len(pd.read_csv(RUNS + "/" + fn)))
    except Exception:
        prior_counts[key] = None

results = {
    "meta": {
        "study": "FBQ-FS-20261228-0809-0007 v3",
        "max_date": MAX_DATE,
        "fit_end": FIT_END,
        "oos_start": OOS_START,
        "v3_variants": int(len(led_df)),
        "v3_p_tests": int(len(bh_df)),
        "v3_bh_rejects_05": int(bh_df["bh_reject_05"].sum()) if len(bh_df) else 0,
        "prior_variant_counts": prior_counts,
        "combined_variants": (len(led_df) + sum(v for v in prior_counts.values() if v)),
    },
    "audit": audit,
    "team_totals_sportsbook": team_results,
    "actual_timing_posttip": timing,
    "player_points_sportsbook": player,
    "kalshi_f3_totals": f3,
    "maker_diagnostic": maker,
    "f3_daex_totals_85_95": dxres,
}
with open(WORK + "/results_v3.json", "w") as fh:
    json.dump(jval(results), fh, indent=2)

print("DONE v3")
print("v3 variants:", len(led_df), "p-tests:", len(bh_df), "BH rejects:", int(bh_df["bh_reject_05"].sum()) if len(bh_df) else 0)
print("team totals fit/oos corr(sumagg,total):",
      team_results["split_fit"]["corr_sumagg_total"]["r"],
      team_results["split_oos"]["corr_sumagg_total"]["r"])
print("player fit/oos corr(ownagg,over):",
      player["correlations"]["fit_own_agg_over"]["r"],
      player["correlations"]["oos_own_agg_over"]["r"])
print("F3 totals closing taker roi:",
      f3["horizons"]["closing"]["all"].get("roi_taker_fee"),
      "n", f3["horizons"]["closing"]["all"].get("n"),
      "band85-95", f3["horizons"]["closing"]["band_85_95"].get("roi_taker_fee"))
print("maker shadow nhl bid/bid1c adverse:",
      maker["shadow_sim_nhl"]["bid"]["point"].get("adverse_vs_all"),
      maker["shadow_sim_nhl"]["bid1c"]["point"].get("adverse_vs_all"))
print("maker f3 totals bid/bid1c adverse:",
      maker["f3_totals_panel"]["cells"]["bid"]["point"].get("adverse_vs_all"),
      maker["f3_totals_panel"]["cells"]["bid1c"]["point"].get("adverse_vs_all"))
print("daex 85-95 totals roi:", dxres["roi_all"], "n", dxres["n_rows"])
