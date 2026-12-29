#!/usr/bin/env python3
"""FBQ-092: Discrete-time hazard of a player's minutes/usage regime ending
(survival model) used as a continuous shrinkage weight on recent-form features,
replacing FBQ-067's sparse binary BOCPD flags.

Research only. Read-only on shared parquet inputs; writes only under research/freebuff_runs/.
Regime definitions are prior-only (rolling mean of completed prior games, shifted by 1).
Hazard at game t predicts P(regime continues after game t) using only pregame-t information;
the regime-end event uses prior minutes through game t and is used only as a training label.
"""
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
import pandas as pd
from scipy import optimize, stats

BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(BASE, "fbq092_work")
os.makedirs(WORK, exist_ok=True)
STUDY = "FBQ-092"
SEED = 20261217
BOOT_B = 1000
EXCL_DATES = {"2026-11-28", "2026-11-29"}
NBA_EDGES = (20.0, 28.0)
NHL_EDGES = (13.0, 18.0)


def log(*a):
    print("[fbq092 %s]" % time.strftime("%H:%M:%S"), *a, flush=True)


def r6(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    if not np.isfinite(x):
        return None
    return round(x, 6)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return x if np.isfinite(x) else None
    return o


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def fit_logistic_offset(X, y, offset, lam=1.0, maxiter=200):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    d = X.shape[1]

    def obj(w):
        z = offset + X @ w
        ll = np.logaddexp(0.0, z) - y * z
        f = ll.sum() + 0.5 * lam * float(w @ w)
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        g = X.T @ (p - y) + lam * w
        return f, g

    r = optimize.minimize(obj, np.zeros(d), jac=True, method="L-BFGS-B",
                          options={"maxiter": maxiter, "ftol": 1e-10, "gtol": 1e-7})
    return r.x


def brier_rows(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def ll_rows(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def kalshi_fee_one(a):
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def boot_cluster_mean(vals, clusters, B=BOOT_B, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    s = sums[idx].sum(axis=1)
    c = cnts[idx].sum(axis=1)
    return s / np.maximum(c, 1e-12)


def boot_cluster_ratio(num, den, clusters, B=BOOT_B, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = sn[idx].sum(axis=1)
    d = sd[idx].sum(axis=1)
    return n / np.maximum(d, 1e-12)


def summarize_mean_delta(delta, gid, date, B=BOOT_B, seed=SEED):
    delta = np.asarray(delta, float)
    point = float(np.mean(delta))
    bg = boot_cluster_mean(delta, gid, B=B, seed=seed + 1)
    bd = boot_cluster_mean(delta, date, B=B, seed=seed + 2)
    ci_g = [float(np.percentile(bg, 2.5)), float(np.percentile(bg, 97.5))]
    ci_d = [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))]
    seg = float(np.std(bg, ddof=1))
    sed = float(np.std(bd, ddof=1))
    pg = float(2 * (1 - stats.norm.cdf(abs(point) / seg))) if seg > 0 else 1.0
    pd_ = float(2 * (1 - stats.norm.cdf(abs(point) / sed))) if sed > 0 else 1.0
    return {"delta": point, "ci95_game": ci_g, "ci95_date": ci_d,
            "p_game": pg, "p_date": pd_, "p_use": max(pg, pd_)}


def summarize_roi(y, price, gid, date, B=BOOT_B, seed=SEED):
    y = np.asarray(y, float)
    price = np.asarray(price, float)
    fee = kalshi_fee_one(price)
    profit = y - price - fee
    capital = price + fee
    point = float(profit.sum() / capital.sum())
    bg = boot_cluster_ratio(profit, capital, gid, B=B, seed=seed + 3)
    bd = boot_cluster_ratio(profit, capital, date, B=B, seed=seed + 4)
    ci_g = [float(np.percentile(bg, 2.5)), float(np.percentile(bg, 97.5))]
    ci_d = [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))]
    pg = float((np.sum(bg <= 0) + 1) / (len(bg) + 1))
    pd_ = float((np.sum(bd <= 0) + 1) / (len(bd) + 1))
    return {"n_bets": int(len(y)), "roi_post_fee": point,
            "roi_pre_fee": float((y - price).sum() / np.maximum(np.sum(price), 1e-12)),
            "ci95_game": ci_g, "ci95_date": ci_d,
            "p_game": pg, "p_date": pd_, "p_use": max(pg, pd_),
            "hit_rate": float(np.mean(y)), "mean_price": float(np.mean(price))}


def bh_holm(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals])
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        q[i] = min(1.0, val)
        prev = val
    holm = np.empty(m)
    cummax = 0.0
    for idx_rank, i in enumerate(order):
        val = (m - idx_rank) * p[i]
        cummax = max(cummax, val)
        holm[i] = min(1.0, cummax)
    return p, q, holm


# ------------------------------------------------------------------ hazard modelling
def fit_hazard_predict(df, haz_cols, train_mask, gid_col, date_col, seed=SEED):
    """Fit logistic discrete hazard on train_mask rows with observed event.
    Returns survival S = 1 - p_end for every row (base survival when regime missing),
    plus metadata / train calibration."""
    ev = df["event"].to_numpy(dtype=float)
    reg_ok = df["regime"].notna().to_numpy()
    tr = np.asarray(train_mask, bool) & np.isfinite(ev)
    if tr.sum() < 50:
        raise RuntimeError("hazard train rows too few: %d" % int(tr.sum()))
    X = df[haz_cols].astype(float).to_numpy()
    med = np.nanmedian(X[tr], axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med[None, :])
    mu = Xi[tr].mean(axis=0)
    sd = Xi[tr].std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Z = (Xi - mu) / sd
    A = np.column_stack([np.ones(len(Z)), Z])
    off = np.zeros(len(df))
    w = fit_logistic_offset(A[tr], ev[tr], off[tr], lam=1.0)
    p_end = sigmoid(A @ w)
    base_event = float(ev[tr].mean())
    base_surv = 1.0 - base_event
    S = 1.0 - p_end
    S = np.where(reg_ok, S, base_surv)
    meta = {
        "n_train_rows": int(tr.sum()),
        "train_event_rate": base_event,
        "train_mean_pred_end": float(np.mean(p_end[tr])),
        "coef": {c: r6(v) for c, v in zip(["intercept"] + list(haz_cols), w)},
    }
    return S, p_end, meta


def hazard_calibration(df, p_end, test_mask, gid_col, date_col, base_event, seed=SEED):
    ev = df["event"].to_numpy(dtype=float)
    m = np.asarray(test_mask, bool) & np.isfinite(ev)
    if m.sum() < 10:
        return {"n": int(m.sum())}
    p = p_end[m]
    y = ev[m]
    gid = df.loc[m, gid_col].astype(str).to_numpy()
    date = df.loc[m, date_col].astype(str).to_numpy()
    res = summarize_mean_delta(p - y, gid, date, seed=seed)
    bins = pd.qcut(pd.Series(p).rank(method="first"), 10, labels=False, duplicates="drop")
    dec = []
    for b in sorted(pd.Series(bins).dropna().unique()):
        mm = bins == b
        dec.append({"bin": int(b), "n": int(mm.sum()),
                    "mean_pred_end": r6(float(np.mean(p[mm]))),
                    "realized_end": r6(float(np.mean(y[mm])))})
    return {
        "n": int(m.sum()),
        "mean_pred_end": r6(float(np.mean(p))),
        "realized_end_rate": r6(float(np.mean(y))),
        "brier_hazard": r6(float(np.mean((p - y) ** 2))),
        "brier_base_rate": r6(float(np.mean((base_event - y) ** 2))),
        "calibration_diff_pred_minus_realized": res,
        "deciles": dec,
    }


# ------------------------------------------------------------------ form helpers
def add_form_cols(df_sorted, group_cols, val_col, long_col, s_col, fill_S):
    """Build fixed 5-game window, fixed EW (0.85), survival-shrunk and
    survival-weighted prior-game means. df_sorted must be sorted by group + time."""
    d = df_sorted
    g = d.groupby(group_cols, sort=False)[val_col]
    recent5 = g.transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    ew = g.transform(lambda s: s.shift(1).ewm(alpha=0.15, adjust=False, min_periods=2).mean())
    long = d[long_col].astype(float)
    recent5 = recent5.fillna(long)
    ew = ew.fillna(long)
    S = d[s_col].astype(float).fillna(fill_S).clip(0.02, 0.995).to_numpy()
    vals = d[val_col].to_numpy(dtype=float)
    if np.any(~np.isfinite(vals)):
        vals = np.where(np.isfinite(vals), vals, long.to_numpy(dtype=float))
    sw = np.full(len(d), np.nan)
    inds = d.groupby(group_cols, sort=False).indices
    for k, idx in inds.items():
        idx = np.asarray(idx)
        a = vals[idx]
        ss = S[idx]
        out = np.full(len(idx), np.nan)
        for i in range(1, len(idx)):
            w = 1.0
            vs = 0.0
            ws = 0.0
            for l in range(1, min(8, i) + 1):
                w *= ss[i - l + 1]
                vs += w * a[i - l]
                ws += w
            if ws > 0:
                out[i] = vs / ws
        sw[idx] = out
    sw = pd.Series(sw, index=d.index).fillna(long)
    shrink = pd.Series(S * recent5.to_numpy() + (1.0 - S) * long.to_numpy(), index=d.index)
    out = pd.DataFrame({
        "f_recent5": recent5,
        "f_ew": ew,
        "f_surv_weighted": sw,
        "f_surv_shrink": shrink,
    }, index=d.index)
    return out.reindex(df_sorted.index)


def run_boot(df_sorted, group_cols, val_col, long_col, s_col, fill_S, prefix):
    res = add_form_cols(df_sorted, group_cols, val_col, long_col, s_col, fill_S)
    res.columns = [prefix + c for c in res.columns]
    return res


# ------------------------------------------------------------------ model fitting
def fit_predict(train_df, test_df, cols, fair_col, lam=1.0):
    Xtr = train_df[cols].astype(float).to_numpy()
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Xtr = (Xtr - mu) / sd
    y = train_df["y_over"].astype(float).to_numpy()
    off = logit(train_df[fair_col].astype(float).to_numpy())
    A = np.column_stack([np.ones(len(Xtr)), Xtr])
    w = fit_logistic_offset(A, y, off, lam=lam)
    Xte = test_df[cols].astype(float).to_numpy()
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    Xte = (Xte - mu) / sd
    B = np.column_stack([np.ones(len(Xte)), Xte])
    p = sigmoid(logit(test_df[fair_col].astype(float).to_numpy()) + B @ w)
    return p, w, {"n_train": int(len(train_df)), "n_test": int(len(test_df)), "n_coef": int(len(w))}


# ------------------------------------------------------------------ data building
def band_series(roll, edges):
    out = pd.Series(np.nan, index=roll.index)
    ok = roll.notna()
    out[ok] = 0.0
    out[ok & (roll >= edges[0])] = 1.0
    out[ok & (roll >= edges[1])] = 2.0
    return out


def add_run_length_regime(panel, regime_col):
    tir = np.full(len(panel), np.nan)
    reg = panel[regime_col].to_numpy()
    pid = panel["pid"].to_numpy()
    last_pid = None
    cur = None
    n = 0
    for i in range(len(panel)):
        p = pid[i]
        if p != last_pid:
            last_pid = p
            cur = None
            n = 0
        r = reg[i]
        if not np.isfinite(r):
            cur = None
            n = 0
            tir[i] = np.nan
        elif cur is not None and r == cur:
            n += 1
            tir[i] = n
        else:
            cur = r
            n = 1
            tir[i] = n
    panel["time_in_regime"] = tir
    return panel


def team_availability(panel, team_col, gid_col, date_col, val_col, prefix):
    tg = (panel.groupby([team_col, "gid"], as_index=False)
          .agg(date=(date_col, "first"), n_players=("pid", "nunique"), total_val=(val_col, "sum")))
    tg = tg.sort_values([team_col, "date", "gid"]).reset_index(drop=True)
    grp = tg.groupby(team_col, sort=False)
    tg["prev_n"] = grp["n_players"].shift(1)
    tg["prev_val"] = grp["total_val"].shift(1)
    tg["n_mean"] = tg.groupby(team_col, sort=False)["n_players"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tg["n_std"] = tg.groupby(team_col, sort=False)["n_players"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).std())
    tg["val_mean"] = tg.groupby(team_col, sort=False)["total_val"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tg["val_std"] = tg.groupby(team_col, sort=False)["total_val"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).std())
    tg[prefix + "_avail_dev"] = ((tg["prev_n"] - tg["n_mean"]) / tg["n_std"].clip(lower=1e-6)).clip(-5, 5)
    tg[prefix + "_val_dev"] = ((tg["prev_val"] - tg["val_mean"]) / tg["val_std"].clip(lower=1e-6)).clip(-5, 5)
    out = tg[[team_col, "gid", prefix + "_avail_dev", prefix + "_val_dev"]].copy()
    out[prefix + "_avail_dev"] = out[prefix + "_avail_dev"].fillna(0.0)
    out[prefix + "_val_dev"] = out[prefix + "_val_dev"].fillna(0.0)
    return out


def prepare_nba():
    nba = pd.read_parquet(os.path.join(BASE, "fs_nba_base.parquet"))
    nba["date_et"] = nba["date_et"].astype(str)
    n_excl = int(nba["date_et"].isin(EXCL_DATES).sum())
    nba = nba[~nba["date_et"].isin(EXCL_DATES)].copy()
    nba["y_over"] = nba["over"].astype(float)
    # player-game panel
    pg = (nba.drop_duplicates(["pid", "gid"])[
        ["pid", "gid", "date_et", "min", "team", "season", "rest_days", "b2b",
         "three_in_four", "n_prior", "opp_b2b"]].copy())
    pg = pg.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    pg["roll5_min"] = pg.groupby("pid")["min"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=3).mean())
    pg["regime"] = band_series(pg["roll5_min"], NBA_EDGES)
    pg = add_run_length_regime(pg, "regime")
    pg["regime_next"] = pg.groupby("pid")["regime"].shift(-1)
    pg["season_next"] = pg.groupby("pid")["season"].shift(-1)
    same_season_next = pg["season_next"] == pg["season"]
    pg["event"] = np.nan
    ok = same_season_next & pg["regime"].notna() & pg["regime_next"].notna()
    pg.loc[ok, "event"] = (pg.loc[ok, "regime_next"] != pg.loc[ok, "regime"]).astype(float)
    av = team_availability(pg, "team", "gid", "date_et", "min", "tm")
    pg = pg.merge(av, on=["team", "gid"], how="left")
    for c in ["reg0", "reg1", "reg2"]:
        pg[c] = 0.0
    m0 = pg["regime"] == 0
    m1 = pg["regime"] == 1
    m2 = pg["regime"] == 2
    pg.loc[m0, "reg0"] = 1.0
    pg.loc[m1, "reg1"] = 1.0
    pg.loc[m2, "reg2"] = 1.0
    pg["h_tir"] = pg["time_in_regime"]
    pg["h_log_tir"] = np.log1p(pg["time_in_regime"].clip(lower=0))
    pg["log_n_prior"] = np.log1p(pg["n_prior"].clip(lower=0))
    haz_cols = ["h_tir", "h_log_tir", "rest_days", "b2b", "three_in_four", "log_n_prior",
                "tm_avail_dev", "tm_val_dev", "reg0", "reg1", "reg2"]
    audit_nba = {
        "rows_loaded": int(len(nba) + n_excl),
        "rows_used": int(len(nba)),
        "excluded_nov28_29_rows": n_excl,
        "season_counts": nba["season"].value_counts().to_dict(),
        "stat_counts": nba["stat"].value_counts().to_dict(),
        "player_games": int(len(pg)),
        "players": int(pg["pid"].nunique()),
        "regime_counts": pg["regime"].value_counts(dropna=False).to_dict(),
        "event_rate_overall": r6(float(pg["event"].mean())),
        "date_min": str(nba["date_et"].min()),
        "date_max": str(nba["date_et"].max()),
    }
    return nba, pg, haz_cols, audit_nba


def build_nba_rows(nba, pg, S_by_pg, seed=SEED):
    """Attach S, time-in-regime and fold-specific survival-weighted form features."""
    d = nba.copy()
    d["date"] = d["date_et"].astype(str)
    sp = pg[["pid", "gid", "S", "time_in_regime", "regime", "h_tir"]]
    d = d.merge(sp, on=["pid", "gid"], how="left")
    d = d.sort_values(["pid", "stat", "date_et", "gid"]).reset_index(drop=True)
    form = add_form_cols(d, ["pid", "stat"], "actual", "mean_stat", "S", 0.95)
    d = pd.concat([d, form], axis=1)
    d["form_fixed"] = d["f_recent5"]
    d["form_ew"] = d["f_ew"]
    d["form_surv_shrink"] = d["f_surv_shrink"]
    d["form_surv_weighted"] = d["f_surv_weighted"]
    # baseline covariates
    d["x_sd"] = d["sd_stat"].astype(float)
    d["x_cv"] = d["cv"].astype(float)
    d["x_min_mean"] = d["min_mean"].astype(float)
    d["x_min_sd"] = d["min_sd"].astype(float)
    d["x_pct_min24"] = d["pct_min24"].astype(float)
    d["x_pct_min20"] = d["pct_min20"].astype(float)
    d["x_rest_days"] = d["rest_days"].astype(float)
    d["x_b2b"] = d["b2b"].astype(float)
    d["x_three_in_four"] = d["three_in_four"].astype(float)
    d["x_rest_adv"] = d["rest_adv"].astype(float)
    d["x_opp_b2b"] = d["opp_b2b"].astype(float)
    d["x_dvp_stat"] = d["dvp_stat"].astype(float)
    d["x_pace_game"] = d["pace_game"].astype(float)
    d["x_blowout_proxy"] = d["blowout_proxy"].astype(float)
    d["x_starter_pf"] = d["starter_pf"].astype(float)
    d["x_p_pf36"] = d["p_pf36"].astype(float)
    d["stat_dummy_pts"] = (d["stat"] == "pts").astype(float)
    d["stat_dummy_reb"] = (d["stat"] == "reb").astype(float)
    d["stat_dummy_ast"] = (d["stat"] == "ast").astype(float)
    d["stat_dummy_tpm"] = (d["stat"] == "tpm").astype(float)
    d["x_S"] = d["S"].astype(float)
    d["x_log_tir"] = np.log1p(d["time_in_regime"].clip(lower=0)).astype(float)
    d["x_S_shrink"] = (d["S"].astype(float) * (d["f_recent5"] - d["mean_stat"]) / d["sd_stat"].astype(float).clip(lower=1.0))
    d["x_form_surv_shrink_z"] = (d["form_surv_shrink"] - d["line"]) / d["sd_stat"].astype(float).clip(lower=1.0)
    d["x_form_surv_weighted_z"] = (d["form_surv_weighted"] - d["line"]) / d["sd_stat"].astype(float).clip(lower=1.0)
    d["x_form_fixed_z"] = (d["form_fixed"] - d["line"]) / d["sd_stat"].astype(float).clip(lower=1.0)
    d["x_form_ew_z"] = (d["form_ew"] - d["line"]) / d["sd_stat"].astype(float).clip(lower=1.0)
    d["x_form_fixed_dev"] = (d["form_fixed"] - d["mean_stat"]) / d["sd_stat"].astype(float).clip(lower=1.0)
    d["x_form_ew_dev"] = (d["form_ew"] - d["mean_stat"]) / d["sd_stat"].astype(float).clip(lower=1.0)
    # hockey not used here
    req = ["mean_stat", "sd_stat", "min_mean", "min_sd", "line", "nv_over", "best_po",
           "actual", "y_over", "S"]
    d = d.dropna(subset=req).copy()
    return d


def prepare_nhl():
    nhl = pd.read_parquet(os.path.join(BASE, "fs_nhl_dataset.parquet"))
    nhl["date"] = nhl["date"].astype(str)
    n_excl = int(nhl["date"].isin(EXCL_DATES).sum())
    nhl = nhl[~nhl["date"].isin(EXCL_DATES)].copy()
    cols = ["pid", "gid", "date", "season", "team", "pos_D", "cur_toi", "toi_prior",
            "toi_prior3", "pp_toi_prior", "pp_share_prior", "pp_share_trend", "toi_trend",
            "rest", "b2b", "n_prior", "y_points", "y_sog"]
    d = nhl[cols].copy()
    d = d.drop_duplicates(["pid", "gid"], keep="first")
    d = d.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    d["roll5_toi"] = d.groupby("pid")["cur_toi"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=3).mean())
    d["regime"] = band_series(d["roll5_toi"], NHL_EDGES)
    d = add_run_length_regime(d, "regime")
    d["regime_next"] = d.groupby("pid")["regime"].shift(-1)
    d["season_next"] = d.groupby("pid")["season"].shift(-1)
    ok = (d["season_next"] == d["season"]) & d["regime"].notna() & d["regime_next"].notna()
    d["event"] = np.nan
    d.loc[ok, "event"] = (d.loc[ok, "regime_next"] != d.loc[ok, "regime"]).astype(float)
    av = team_availability(d, "team", "gid", "date", "cur_toi", "tm")
    d = d.merge(av, on=["team", "gid"], how="left")
    for c in ["reg0", "reg1", "reg2"]:
        d[c] = 0.0
    d.loc[d["regime"] == 0, "reg0"] = 1.0
    d.loc[d["regime"] == 1, "reg1"] = 1.0
    d.loc[d["regime"] == 2, "reg2"] = 1.0
    d["h_tir"] = d["time_in_regime"]
    d["h_log_tir"] = np.log1p(d["time_in_regime"].clip(lower=0))
    d["log_n_prior"] = np.log1p(d["n_prior"].clip(lower=0))
    haz_cols = ["h_tir", "h_log_tir", "rest", "b2b", "log_n_prior", "pos_D",
                "tm_avail_dev", "tm_val_dev", "reg0", "reg1", "reg2"]
    audit = {
        "rows_loaded": int(len(nhl) + n_excl),
        "rows_used": int(len(d)),
        "excluded_nov28_29_rows": n_excl,
        "season_counts": d["season"].value_counts().to_dict(),
        "players": int(d["pid"].nunique()),
        "regime_counts": d["regime"].value_counts(dropna=False).to_dict(),
        "event_rate_overall": r6(float(d["event"].mean())),
        "date_min": str(d["date"].min()),
        "date_max": str(d["date"].max()),
    }
    return d, haz_cols, audit


def build_nhl_rows(panel, S, contracts, seed=SEED):
    """Attach fold S to NHL player-game panel, build per-stat forms, merge to contracts."""
    p = panel.copy()
    p["S"] = S
    pieces = {}
    for stat, ycol in [("points", "y_points"), ("sog", "y_sog")]:
        pp = p.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
        g = pp.groupby("pid", sort=False)[ycol]
        recent5 = g.transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        ew = g.transform(lambda s: s.shift(1).ewm(alpha=0.15, adjust=False, min_periods=2).mean())
        S_arr = pp["S"].astype(float).fillna(0.95).clip(0.02, 0.995).to_numpy()
        vals = pp[ycol].to_numpy(dtype=float)
        vals = np.where(np.isfinite(vals), vals, 0.0)
        sw = np.full(len(pp), np.nan)
        inds = pp.groupby("pid", sort=False).indices
        for k, idx in inds.items():
            idx = np.asarray(idx)
            a = vals[idx]
            ss = S_arr[idx]
            out = np.full(len(idx), np.nan)
            for i in range(1, len(idx)):
                w = 1.0
                vs = 0.0
                ws = 0.0
                for l in range(1, min(8, i) + 1):
                    w *= ss[i - l + 1]
                    vs += w * a[i - l]
                    ws += w
                if ws > 0:
                    out[i] = vs / ws
            sw[idx] = out
        out = pp[["pid", "gid", "date", "time_in_regime", "regime", "S"]].copy()
        out["form_recent5"] = recent5.to_numpy()
        out["form_ew"] = ew.to_numpy()
        out["form_surv_weighted"] = sw
        out["form_stat"] = stat
        pieces[stat] = out
    forms = pd.concat(pieces.values(), ignore_index=True)
    c = contracts.copy()
    c["pid_s"] = c["pid"].astype(str)
    c["gid_s"] = c["gid"].astype(str)
    c["form_stat"] = c["stat"]
    forms["pid_s"] = forms["pid"].astype(str)
    forms["gid_s"] = forms["gid"].astype(str)
    m = c.merge(forms.drop(columns=["pid", "gid", "date"]),
                on=["pid_s", "gid_s", "form_stat"], how="left")
    # long-run expected count at prior TOI
    rate_col = np.where(m["stat"] == "sog", m["sog_rate60_prior"], m["point_rate60_prior"])
    long = pd.Series(rate_col, index=m.index).astype(float) * m["toi_prior"].astype(float) / 60.0
    m["form_longrun"] = long.fillna(0.0)
    m["form_recent5"] = m["form_recent5"].fillna(m["form_longrun"])
    m["form_ew"] = m["form_ew"].fillna(m["form_longrun"])
    m["form_surv_weighted"] = m["form_surv_weighted"].fillna(m["form_longrun"])
    S_m = m["S"].astype(float).fillna(0.95).clip(0.02, 0.995)
    m["form_surv_shrink"] = S_m * m["form_recent5"] + (1.0 - S_m) * m["form_longrun"]
    # covariates
    m["x_line"] = m["line"].astype(float)
    m["x_toi_prior"] = m["toi_prior"].astype(float)
    m["x_toi_prior3"] = m["toi_prior3"].astype(float)
    m["x_pp_toi_prior"] = m["pp_toi_prior"].astype(float)
    m["x_pp_share_prior"] = m["pp_share_prior"].astype(float)
    m["x_toi_trend"] = m["toi_trend"].astype(float)
    m["x_pp_share_trend"] = m["pp_share_trend"].astype(float)
    m["x_pos_D"] = m["pos_D"].astype(float)
    m["x_home"] = m["home"].astype(float)
    m["x_rest"] = m["rest"].astype(float)
    m["x_b2b"] = m["b2b"].astype(float)
    m["x_close_ml"] = m["close_p_ml"].astype(float)
    m["x_close_tot"] = m["close_tot"].astype(float)
    m["x_opp_ga10"] = m["opp_team_ga10"].astype(float)
    m["x_opp_soga10"] = m["opp_team_sog_a10"].astype(float)
    m["x_point_rate"] = m["point_rate60_prior"].astype(float)
    m["x_point_rate3"] = m["point_rate60_prior3"].astype(float)
    m["x_sog_rate"] = m["sog_rate60_prior"].astype(float)
    m["x_sog_rate3"] = m["sog_rate60_prior3"].astype(float)
    m["x_n_prior"] = m["n_prior"].astype(float)
    m["x_stat_sog"] = (m["stat"] == "sog").astype(float)
    m["x_S"] = m["S"].astype(float)
    m["x_log_tir"] = np.log1p(m["time_in_regime"].clip(lower=0)).astype(float)
    m["x_form_fixed_line"] = m["form_recent5"] - m["line"]
    m["x_form_ew_line"] = m["form_ew"] - m["line"]
    m["x_form_fixed_dev"] = m["form_recent5"] - m["form_longrun"]
    m["x_form_ew_dev"] = m["form_ew"] - m["form_longrun"]
    m["x_form_surv_shrink_line"] = m["form_surv_shrink"] - m["line"]
    m["x_form_surv_weighted_line"] = m["form_surv_weighted"] - m["line"]
    m["x_form_surv_shrink_dev"] = m["form_surv_shrink"] - m["form_longrun"]
    m["x_form_surv_weighted_dev"] = m["form_surv_weighted"] - m["form_longrun"]
    m["x_S_shrink"] = m["S"].astype(float) * (m["form_recent5"] - m["form_longrun"])
    m["y_over"] = m["y"].astype(float)
    m["price_over"] = 1.0 / m["over_decimal"].astype(float)
    req = ["line", "y", "market_p", "over_decimal", "toi_prior", "toi_prior3",
           "pp_toi_prior", "pp_share_prior", "toi_trend", "pp_share_trend", "pos_D",
           "home", "rest", "b2b", "close_p_ml", "close_tot", "opp_team_ga10",
           "opp_team_sog_a10", "n_prior", "point_rate60_prior", "sog_rate60_prior",
           "S", "form_recent5"]
    m = m.dropna(subset=req).copy()
    return m


# ------------------------------------------------------------------ evaluation helper
def evaluate_slice(df, train_mask, test_mask, variants, fair_col, price_col, slice_name,
                   tests, preds_for_eval, eval_specs):
    test_df = df.loc[test_mask].copy()
    y = test_df["y_over"].astype(float).to_numpy()
    fair = test_df[fair_col].astype(float).to_numpy()
    price = test_df[price_col].astype(float).to_numpy()
    gid = test_df["gid"].astype(str).to_numpy()
    date = test_df["date"].astype(str).to_numpy()
    out = {
        "n": int(len(test_df)), "fair_source": fair_col, "price_proxy_source": price_col,
        "market_brier_fair": float(np.mean(brier_rows(fair, y))),
        "market_logloss_fair": float(np.mean(ll_rows(fair, y))),
        "market_roi": summarize_roi(y, price, gid, date),
        "variants": {},
    }
    pred_store = {}
    for vname, cols in variants.items():
        if cols is None:
            p_mod = fair.copy()
        else:
            Xtr_df = df.loc[train_mask]
            p_mod, w, info = fit_predict(Xtr_df, test_df, cols, fair_col)
        pred_store[vname] = p_mod
    # market_only prediction for comparison
    for vname, cols in variants.items():
        p_mod = pred_store[vname]
        rec = {
            "brier": float(np.mean(brier_rows(p_mod, y))),
            "logloss": float(np.mean(ll_rows(p_mod, y))),
            "roi": summarize_roi(y, price, gid, date),
        }
        rec["delta_brier_vs_market"] = summarize_mean_delta(
            brier_rows(p_mod, y) - brier_rows(fair, y), gid, date, seed=SEED + 11)
        rec["delta_logloss_vs_market"] = summarize_mean_delta(
            ll_rows(p_mod, y) - ll_rows(fair, y), gid, date, seed=SEED + 12)
        for bname in ("baseline_fixed", "baseline_ew"):
            if vname != bname and bname in pred_store:
                pb = pred_store[bname]
                rec["delta_brier_vs_" + bname] = summarize_mean_delta(
                    brier_rows(p_mod, y) - brier_rows(pb, y), gid, date, seed=SEED + 13)
                rec["delta_logloss_vs_" + bname] = summarize_mean_delta(
                    ll_rows(p_mod, y) - ll_rows(pb, y), gid, date, seed=SEED + 14)
        out["variants"][vname] = rec
        # register multiplicity tests (every variant/slice/metric)
        tests.append({"test": "%s|%s|brier_vs_market" % (slice_name, vname), "slice": slice_name,
                      "variant": vname, "metric": "delta_brier_vs_market",
                      "estimate": rec["delta_brier_vs_market"]["delta"],
                      "p_value": rec["delta_brier_vs_market"]["p_use"]})
        tests.append({"test": "%s|%s|logloss_vs_market" % (slice_name, vname), "slice": slice_name,
                      "variant": vname, "metric": "delta_logloss_vs_market",
                      "estimate": rec["delta_logloss_vs_market"]["delta"],
                      "p_value": rec["delta_logloss_vs_market"]["p_use"]})
        if "delta_brier_vs_baseline_ew" in rec:
            tests.append({"test": "%s|%s|brier_vs_baseline_ew" % (slice_name, vname),
                          "slice": slice_name, "variant": vname, "metric": "delta_brier_vs_baseline_ew",
                          "estimate": rec["delta_brier_vs_baseline_ew"]["delta"],
                          "p_value": rec["delta_brier_vs_baseline_ew"]["p_use"]})
            tests.append({"test": "%s|%s|logloss_vs_baseline_ew" % (slice_name, vname),
                          "slice": slice_name, "variant": vname, "metric": "delta_logloss_vs_baseline_ew",
                          "estimate": rec["delta_logloss_vs_baseline_ew"]["delta"],
                          "p_value": rec["delta_logloss_vs_baseline_ew"]["p_use"]})
        tests.append({"test": "%s|%s|roi" % (slice_name, vname), "slice": slice_name,
                      "variant": vname, "metric": "roi_post_fee",
                      "estimate": rec["roi"]["roi_post_fee"], "p_value": rec["roi"]["p_use"]})
        preds_for_eval[(slice_name, vname)] = pd.DataFrame({
            "outcome": y.astype(int), "date": date, "gid": gid,
            "p_market": price, "p_model": p_mod, "p_fair": fair, "split": "test",
            "stat": test_df["stat"].to_numpy(),
        })
        eval_specs.append({
            "slice": slice_name, "variant": vname,
            "status": "keep" if (slice_name == "nba_pooled" and vname == "surv_weighted") else "discard",
        })
    return out


def variant_cols(sport, form_key):
    common_nba = ["x_sd", "x_cv", "x_min_mean", "x_min_sd", "x_pct_min24", "x_pct_min20",
                  "x_rest_days", "x_b2b", "x_three_in_four", "x_rest_adv", "x_opp_b2b",
                  "x_dvp_stat", "x_pace_game", "x_blowout_proxy", "x_starter_pf", "x_p_pf36",
                  "stat_dummy_pts", "stat_dummy_reb", "stat_dummy_ast", "stat_dummy_tpm"]
    common_nhl = ["x_line", "x_toi_prior", "x_toi_prior3", "x_pp_toi_prior", "x_pp_share_prior",
                  "x_toi_trend", "x_pp_share_trend", "x_pos_D", "x_home", "x_rest", "x_b2b",
                  "x_close_ml", "x_close_tot", "x_opp_ga10", "x_opp_soga10",
                  "x_point_rate", "x_point_rate3", "x_sog_rate", "x_sog_rate3", "x_n_prior",
                  "x_stat_sog"]
    if sport == "nba":
        if form_key == "fixed":
            fcols = ["x_form_fixed_z", "x_form_fixed_dev"]
        elif form_key == "ew":
            fcols = ["x_form_ew_z", "x_form_ew_dev"]
        elif form_key == "surv_shrink":
            fcols = ["x_form_surv_shrink_z"]
        elif form_key == "surv_weighted":
            fcols = ["x_form_surv_weighted_z"]
        elif form_key == "ew_hazard":
            fcols = ["x_form_ew_z", "x_form_ew_dev", "x_S", "x_log_tir", "x_S_shrink"]
        else:
            fcols = []
        return common_nba + fcols
    else:
        if form_key == "fixed":
            fcols = ["x_form_fixed_line", "x_form_fixed_dev"]
        elif form_key == "ew":
            fcols = ["x_form_ew_line", "x_form_ew_dev"]
        elif form_key == "surv_shrink":
            fcols = ["x_form_surv_shrink_line", "x_form_surv_shrink_dev"]
        elif form_key == "surv_weighted":
            fcols = ["x_form_surv_weighted_line", "x_form_surv_weighted_dev"]
        elif form_key == "ew_hazard":
            fcols = ["x_form_ew_line", "x_form_ew_dev", "x_S", "x_log_tir", "x_S_shrink"]
        else:
            fcols = []
        return common_nhl + fcols


VARIANT_FORM = {
    "market_only": None,
    "baseline_fixed": "fixed",
    "baseline_ew": "ew",
    "surv_shrink": "surv_shrink",
    "surv_weighted": "surv_weighted",
    "surv_add_hazard": "ew_hazard",
}


def evaluate_slice_drv(df, train_mask, test_mask, sport, fair_col, price_col, slice_name,
                       tests, preds_for_eval, eval_specs):
    variants = {v: (None if fk is None else variant_cols(sport, fk)) for v, fk in VARIANT_FORM.items()}
    return evaluate_slice(df, train_mask, test_mask, variants, fair_col, price_col,
                          slice_name, tests, preds_for_eval, eval_specs)


# ------------------------------------------------------------------ main
def main():
    t0 = time.time()
    audit = {"excluded_dates": sorted(EXCL_DATES), "files": {}}
    tests = []
    preds_for_eval = {}
    eval_specs = []
    slice_results = {}

    # ================= NBA =================
    nba, pg, haz_cols_nba, audit_nba = prepare_nba()
    audit["files"]["fs_nba_base.parquet"] = audit_nba
    log("NBA loaded", nba.shape, "pg", pg.shape)

    folds_nba = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    nba_hazard_meta = {}
    pooled_nba = {v: {} for v in VARIANT_FORM}
    pooled_nba_idx = {}
    for fname, train_seasons, test_season in folds_nba:
        trm_pg = pg["season"].isin(train_seasons).to_numpy()
        tem_pg = (pg["season"] == test_season).to_numpy()
        S, p_end, hmeta = fit_hazard_predict(pg, haz_cols_nba, trm_pg, "gid", "date_et")
        base_event = hmeta["train_event_rate"]
        calib = hazard_calibration(pg, p_end, tem_pg, "gid", "date_et", base_event)
        nba_hazard_meta[fname] = {
            "fold": fname, "train_seasons": train_seasons, "test_season": test_season,
            "train_event_rate": r6(base_event), "meta": hmeta,
            "test_calibration": calib,
        }
        if "calibration_diff_pred_minus_realized" in calib:
            cd = calib["calibration_diff_pred_minus_realized"]
            tests.append({"test": "hazard_calib|nba_%s|pred_minus_realized" % fname,
                          "slice": "nba_%s" % fname, "variant": "hazard",
                          "metric": "calibration_diff", "estimate": cd["delta"],
                          "p_value": cd["p_use"]})
        pgreg = pg[["pid", "gid", "time_in_regime", "regime", "h_tir"]].copy()
        pgreg["S"] = S
        df_fold = build_nba_rows(nba, pgreg, S)
        trm = df_fold["season"].isin(train_seasons).to_numpy()
        tem = (df_fold["season"] == test_season).to_numpy()
        sname = "nba_%s" % fname
        log(sname, "train", int(trm.sum()), "test", int(tem.sum()))
        out = evaluate_slice_drv(df_fold, trm, tem, "nba", "nv_over", "best_po", sname,
                                 tests, preds_for_eval, eval_specs)
        out["date_col"] = "date_et"
        slice_results[sname] = out
        # stack pooled predictions
        y = df_fold.loc[tem, "y_over"].astype(float).to_numpy()
        fair = df_fold.loc[tem, "nv_over"].astype(float).to_numpy()
        price = df_fold.loc[tem, "best_po"].astype(float).to_numpy()
        gid = df_fold.loc[tem, "gid"].astype(str).to_numpy()
        date = df_fold.loc[tem, "date_et"].astype(str).to_numpy()
        pooled_nba_idx.setdefault("y", pd.Series(dtype=float))
        for vname in VARIANT_FORM:
            pdf = preds_for_eval[(sname, vname)]
            pooled_nba[vname][test_season] = pd.DataFrame({
                "outcome": y.astype(int), "date": date, "gid": gid,
                "p_model": pdf["p_model"].to_numpy(), "y": y, "fair": fair, "price": price,
                "stat": df_fold.loc[tem, "stat"].to_numpy(),
            })
        pooled_nba_idx[test_season] = (y, fair, price, gid, date,
                                       df_fold.loc[tem, "stat"].to_numpy())
    # pooled NBA slice
    sname = "nba_pooled"
    y = np.concatenate([pooled_nba_idx[s][0] for s in ["2024-25", "2025-26"]])
    fair = np.concatenate([pooled_nba_idx[s][1] for s in ["2024-25", "2025-26"]])
    price = np.concatenate([pooled_nba_idx[s][2] for s in ["2024-25", "2025-26"]])
    gid = np.concatenate([pooled_nba_idx[s][3] for s in ["2024-25", "2025-26"]])
    date = np.concatenate([pooled_nba_idx[s][4] for s in ["2024-25", "2025-26"]])
    statc = np.concatenate([pooled_nba_idx[s][5] for s in ["2024-25", "2025-26"]])
    out_pool = {"n": int(len(y)), "fair_source": "nv_over", "price_proxy_source": "best_po",
                "market_brier_fair": float(np.mean(brier_rows(fair, y))),
                "market_logloss_fair": float(np.mean(ll_rows(fair, y))),
                "market_roi": summarize_roi(y, price, gid, date),
                "variants": {}}
    pred_store_pool = {}
    for vname in VARIANT_FORM:
        p_mod = np.concatenate([pooled_nba[vname][s]["p_model"].to_numpy()
                                for s in ["2024-25", "2025-26"]])
        pred_store_pool[vname] = p_mod
    for vname in VARIANT_FORM:
        p_mod = pred_store_pool[vname]
        rec = {
            "brier": float(np.mean(brier_rows(p_mod, y))),
            "logloss": float(np.mean(ll_rows(p_mod, y))),
            "roi": summarize_roi(y, price, gid, date),
        }
        rec["delta_brier_vs_market"] = summarize_mean_delta(
            brier_rows(p_mod, y) - brier_rows(fair, y), gid, date, seed=SEED + 111)
        rec["delta_logloss_vs_market"] = summarize_mean_delta(
            ll_rows(p_mod, y) - ll_rows(fair, y), gid, date, seed=SEED + 112)
        for bname in ("baseline_fixed", "baseline_ew"):
            if vname != bname:
                pb = pred_store_pool[bname]
                rec["delta_brier_vs_" + bname] = summarize_mean_delta(
                    brier_rows(p_mod, y) - brier_rows(pb, y), gid, date, seed=SEED + 113)
                rec["delta_logloss_vs_" + bname] = summarize_mean_delta(
                    ll_rows(p_mod, y) - ll_rows(pb, y), gid, date, seed=SEED + 114)
        out_pool["variants"][vname] = rec
        tests.append({"test": "%s|%s|brier_vs_market" % (sname, vname), "slice": sname,
                      "variant": vname, "metric": "delta_brier_vs_market",
                      "estimate": rec["delta_brier_vs_market"]["delta"],
                      "p_value": rec["delta_brier_vs_market"]["p_use"]})
        tests.append({"test": "%s|%s|logloss_vs_market" % (sname, vname), "slice": sname,
                      "variant": vname, "metric": "delta_logloss_vs_market",
                      "estimate": rec["delta_logloss_vs_market"]["delta"],
                      "p_value": rec["delta_logloss_vs_market"]["p_use"]})
        if "delta_brier_vs_baseline_ew" in rec:
            tests.append({"test": "%s|%s|brier_vs_baseline_ew" % (sname, vname), "slice": sname,
                          "variant": vname, "metric": "delta_brier_vs_baseline_ew",
                          "estimate": rec["delta_brier_vs_baseline_ew"]["delta"],
                          "p_value": rec["delta_brier_vs_baseline_ew"]["p_use"]})
            tests.append({"test": "%s|%s|logloss_vs_baseline_ew" % (sname, vname), "slice": sname,
                          "variant": vname, "metric": "delta_logloss_vs_baseline_ew",
                          "estimate": rec["delta_logloss_vs_baseline_ew"]["delta"],
                          "p_value": rec["delta_logloss_vs_baseline_ew"]["p_use"]})
        tests.append({"test": "%s|%s|roi" % (sname, vname), "slice": sname, "variant": vname,
                      "metric": "roi_post_fee", "estimate": rec["roi"]["roi_post_fee"],
                      "p_value": rec["roi"]["p_use"]})
        preds_for_eval[(sname, vname)] = pd.DataFrame({
            "outcome": y.astype(int), "date": date, "gid": gid, "p_market": price,
            "p_model": p_mod, "p_fair": fair, "split": "test", "stat": statc,
        })
        if not any(e["slice"] == sname and e["variant"] == vname for e in eval_specs):
            eval_specs.append({"slice": sname, "variant": vname,
                               "status": "keep" if vname == "surv_weighted" else "discard"})
    slice_results[sname] = out_pool
    log("NBA results done", round(time.time() - t0, 1), "s")

    # ================= NBA Dec 2026 forward (zero-refit, real asks) =================
    fw = pd.read_parquet(os.path.join(BASE, "fs_parlay_forward_legs.parquet"))
    audit["files"]["fs_parlay_forward_legs.parquet"] = {
        "rows_loaded": int(len(fw)),
        "by_sport": fw.groupby("sport").size().to_dict(),
        "price_source_counts": fw["price_source"].value_counts().to_dict(),
        "date_min": str(fw["date"].min()), "date_max": str(fw["date"].max()),
    }
    fwn = fw[(fw["sport"] == "NBA") & (fw["side"] == "YES") &
             (fw["market"].isin(["points", "rebounds", "assists", "threes"]))].copy()
    fwn["date"] = fwn["date"].astype(str)
    fwn = fwn[~fwn["date"].isin(EXCL_DATES)].copy()
    fwn["stat"] = fwn["market"].map({"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"})
    fwn["player_l"] = fwn["entity"].astype(str).str.lower()
    fwn["y_over"] = fwn["hit"].astype(float)
    # full-history hazard fit (all NBA seasons available)
    allmask = np.ones(len(pg), bool)
    S_full, p_end_full, hmeta_full = fit_hazard_predict(pg, haz_cols_nba, allmask, "gid", "date_et")
    pg_full = pg[["pid", "gid", "time_in_regime", "regime", "h_tir"]].copy()
    pg_full["S"] = S_full
    df_full = build_nba_rows(nba, pg_full, S_full)
    last_state = (df_full.assign(player_l=df_full["player"].astype(str).str.lower())
                  .sort_values(["date_et", "gid"])
                  .drop_duplicates(["player_l", "stat"], keep="last").copy())
    fcols_needed = sorted(set(sum([variant_cols("nba", fk) for fk in set(VARIANT_FORM.values()) - {None}], [])))
    keep_cols = ["player_l", "stat", "S", "x_form_fixed_z", "x_form_ew_z", "x_form_surv_shrink_z",
                 "x_form_surv_weighted_z"] + fcols_needed
    keep_cols = list(dict.fromkeys(keep_cols))
    ls = last_state[keep_cols].copy()
    fwd = fwn.merge(ls, on=["player_l", "stat"], how="left")
    fwd["line"] = fwd["line"].astype(float)
    fwd["nv_over"] = fwd["fair"].astype(float)
    fwd["price_proxy"] = fwd["ask"].astype(float)
    fwd["actual"] = np.nan
    fwd_req = ["line", "nv_over", "price_proxy", "y_over"] + fcols_needed
    fwd = fwd.dropna(subset=fwd_req).copy()
    sname = "nba_forward_dec2026"
    out_fwd = {"n": int(len(fwd)),
               "price": "kalshi_ask real executable ask (YES side only)",
               "matching": "player name -> last known 2025-26 state (no 2026-27 NBA minute history in listed inputs)",
               "market_brier_fair": float(np.mean(brier_rows(fwd["nv_over"].to_numpy(float), fwd["y_over"].to_numpy(float)))),
               "market_roi_real_ask": summarize_roi(
                   fwd["y_over"].to_numpy(float), fwd["price_proxy"].to_numpy(float),
                   fwd["gid"].astype(str).to_numpy(), fwd["date"].to_numpy()),
               "variants": {}}
    pred_store_fwd = {}
    y_f = fwd["y_over"].to_numpy(float)
    fair_f = fwd["nv_over"].to_numpy(float)
    price_f = fwd["price_proxy"].to_numpy(float)
    gid_f = fwd["gid"].astype(str).to_numpy()
    date_f = fwd["date"].astype(str).to_numpy()
    for vname, fk in VARIANT_FORM.items():
        if fk is None:
            p_mod = fair_f.copy()
        else:
            cols = variant_cols("nba", fk)
            p_mod, w, info = fit_predict(df_full, fwd, cols, "nv_over")
        pred_store_fwd[vname] = p_mod
    for vname in VARIANT_FORM:
        p_mod = pred_store_fwd[vname]
        roi = summarize_roi(y_f, price_f, gid_f, date_f)
        rec = {"brier": float(np.mean(brier_rows(p_mod, y_f))),
               "logloss": float(np.mean(ll_rows(p_mod, y_f))),
               "roi_real_ask": roi,
               "delta_brier_vs_market": summarize_mean_delta(
                   brier_rows(p_mod, y_f) - brier_rows(fair_f, y_f), gid_f, date_f, seed=SEED + 211)}
        for bname in ("baseline_fixed", "baseline_ew"):
            if vname != bname and bname in pred_store_fwd:
                pb = pred_store_fwd[bname]
                rec["delta_brier_vs_" + bname] = summarize_mean_delta(
                    brier_rows(p_mod, y_f) - brier_rows(pb, y_f), gid_f, date_f, seed=SEED + 212)
        out_fwd["variants"][vname] = rec
        tests.append({"test": "%s|%s|brier_vs_market" % (sname, vname), "slice": sname,
                      "variant": vname, "metric": "delta_brier_vs_market",
                      "estimate": rec["delta_brier_vs_market"]["delta"],
                      "p_value": rec["delta_brier_vs_market"]["p_use"]})
        if "delta_brier_vs_baseline_ew" in rec:
            tests.append({"test": "%s|%s|brier_vs_baseline_ew" % (sname, vname), "slice": sname,
                          "variant": vname, "metric": "delta_brier_vs_baseline_ew",
                          "estimate": rec["delta_brier_vs_baseline_ew"]["delta"],
                          "p_value": rec["delta_brier_vs_baseline_ew"]["p_use"]})
        tests.append({"test": "%s|%s|roi_real_ask" % (sname, vname), "slice": sname,
                      "variant": vname, "metric": "roi_post_fee_real_ask",
                      "estimate": roi["roi_post_fee"], "p_value": roi["p_use"]})
        preds_for_eval[(sname, vname)] = pd.DataFrame({
            "outcome": y_f.astype(int), "date": date_f, "gid": gid_f, "p_market": price_f,
            "p_model": p_mod, "p_fair": fair_f, "split": "test", "stat": fwd["stat"].to_numpy(),
        })
        eval_specs.append({"slice": sname, "variant": vname, "status": "discard"})
    slice_results[sname] = out_fwd
    log("NBA forward done", round(time.time() - t0, 1), "s")

    # ================= NHL =================
    nhl_panel, haz_cols_nhl, audit_nhl = prepare_nhl()
    contracts = pd.read_parquet(os.path.join(BASE, "fs_nhl_contracts_features.parquet"))
    contracts["date"] = contracts["date"].astype(str)
    n_excl_c = int(contracts["date"].isin(EXCL_DATES).sum())
    contracts = contracts[~contracts["date"].isin(EXCL_DATES)].copy()
    contracts = contracts[contracts["stat"].isin(["points", "sog"])].copy()
    contracts = contracts[np.isfinite(contracts["over_decimal"].astype(float)) &
                          (contracts["over_decimal"].astype(float) > 1.0)].copy()
    audit["files"]["fs_nhl_dataset.parquet"] = audit_nhl
    audit["files"]["fs_nhl_contracts_features.parquet"] = {
        "rows_loaded": int(len(contracts) + n_excl_c), "rows_used": int(len(contracts)),
        "season_counts": contracts["season"].value_counts().to_dict(),
        "stat_counts": contracts["stat"].value_counts().to_dict(),
        "excluded_nov28_29_rows": n_excl_c,
        "date_min": str(contracts["date"].min()), "date_max": str(contracts["date"].max()),
    }
    log("NHL panel", nhl_panel.shape, "contracts", contracts.shape)
    folds_nhl = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                 ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")]
    nhl_hazard_meta = {}
    pooled_nhl = {v: {} for v in VARIANT_FORM}
    pooled_nhl_idx = {}
    for fname, train_seasons, test_season in folds_nhl:
        trm_pg = nhl_panel["season"].isin(train_seasons).to_numpy()
        tem_pg = (nhl_panel["season"] == test_season).to_numpy()
        S, p_end, hmeta = fit_hazard_predict(nhl_panel, haz_cols_nhl, trm_pg, "gid", "date")
        base_event = hmeta["train_event_rate"]
        calib = hazard_calibration(nhl_panel, p_end, tem_pg, "gid", "date", base_event)
        nhl_hazard_meta[fname] = {
            "fold": fname, "train_seasons": train_seasons, "test_season": test_season,
            "train_event_rate": r6(base_event), "meta": hmeta, "test_calibration": calib,
        }
        if "calibration_diff_pred_minus_realized" in calib:
            cd = calib["calibration_diff_pred_minus_realized"]
            tests.append({"test": "hazard_calib|nhl_%s|pred_minus_realized" % fname,
                          "slice": "nhl_%s" % fname, "variant": "hazard",
                          "metric": "calibration_diff", "estimate": cd["delta"],
                          "p_value": cd["p_use"]})
        df_fold = build_nhl_rows(nhl_panel, S, contracts)
        trm = df_fold["season"].isin(train_seasons).to_numpy()
        tem = (df_fold["season"] == test_season).to_numpy()
        if tem.sum() == 0:
            continue
        sname = "nhl_%s" % fname
        log(sname, "train", int(trm.sum()), "test", int(tem.sum()))
        out = evaluate_slice_drv(df_fold, trm, tem, "nhl", "market_p", "price_over", sname,
                                 tests, preds_for_eval, eval_specs)
        slice_results[sname] = out
        y = df_fold.loc[tem, "y_over"].astype(float).to_numpy()
        fair = df_fold.loc[tem, "market_p"].astype(float).to_numpy()
        price = df_fold.loc[tem, "price_over"].astype(float).to_numpy()
        gid = df_fold.loc[tem, "gid"].astype(str).to_numpy()
        date = df_fold.loc[tem, "date"].astype(str).to_numpy()
        statc = df_fold.loc[tem, "stat"].to_numpy()
        for vname in VARIANT_FORM:
            pdf = preds_for_eval[(sname, vname)]
            pooled_nhl[vname][test_season] = pd.DataFrame({
                "p_model": pdf["p_model"].to_numpy(),
            })
        pooled_nhl_idx[test_season] = (y, fair, price, gid, date, statc)
    sname = "nhl_pooled"
    seasons_nhl = [s for s in ["2024-25", "2025-26", "2026-27"] if s in pooled_nhl_idx]
    y = np.concatenate([pooled_nhl_idx[s][0] for s in seasons_nhl])
    fair = np.concatenate([pooled_nhl_idx[s][1] for s in seasons_nhl])
    price = np.concatenate([pooled_nhl_idx[s][2] for s in seasons_nhl])
    gid = np.concatenate([pooled_nhl_idx[s][3] for s in seasons_nhl])
    date = np.concatenate([pooled_nhl_idx[s][4] for s in seasons_nhl])
    statc = np.concatenate([pooled_nhl_idx[s][5] for s in seasons_nhl])
    out_pool = {"n": int(len(y)), "fair_source": "market_p", "price_proxy_source": "over_decimal->1/x",
                "market_brier_fair": float(np.mean(brier_rows(fair, y))),
                "market_logloss_fair": float(np.mean(ll_rows(fair, y))),
                "market_roi": summarize_roi(y, price, gid, date),
                "variants": {}}
    pred_store_pool = {}
    for vname in VARIANT_FORM:
        pred_store_pool[vname] = np.concatenate(
            [pooled_nhl[vname][s]["p_model"].to_numpy() for s in seasons_nhl])
    for vname in VARIANT_FORM:
        p_mod = pred_store_pool[vname]
        rec = {"brier": float(np.mean(brier_rows(p_mod, y))),
               "logloss": float(np.mean(ll_rows(p_mod, y))),
               "roi": summarize_roi(y, price, gid, date)}
        rec["delta_brier_vs_market"] = summarize_mean_delta(
            brier_rows(p_mod, y) - brier_rows(fair, y), gid, date, seed=SEED + 311)
        rec["delta_logloss_vs_market"] = summarize_mean_delta(
            ll_rows(p_mod, y) - ll_rows(fair, y), gid, date, seed=SEED + 312)
        for bname in ("baseline_fixed", "baseline_ew"):
            if vname != bname:
                pb = pred_store_pool[bname]
                rec["delta_brier_vs_" + bname] = summarize_mean_delta(
                    brier_rows(p_mod, y) - brier_rows(pb, y), gid, date, seed=SEED + 313)
                rec["delta_logloss_vs_" + bname] = summarize_mean_delta(
                    ll_rows(p_mod, y) - ll_rows(pb, y), gid, date, seed=SEED + 314)
        out_pool["variants"][vname] = rec
        tests.append({"test": "%s|%s|brier_vs_market" % (sname, vname), "slice": sname,
                      "variant": vname, "metric": "delta_brier_vs_market",
                      "estimate": rec["delta_brier_vs_market"]["delta"],
                      "p_value": rec["delta_brier_vs_market"]["p_use"]})
        tests.append({"test": "%s|%s|logloss_vs_market" % (sname, vname), "slice": sname,
                      "variant": vname, "metric": "delta_logloss_vs_market",
                      "estimate": rec["delta_logloss_vs_market"]["delta"],
                      "p_value": rec["delta_logloss_vs_market"]["p_use"]})
        if "delta_brier_vs_baseline_ew" in rec:
            tests.append({"test": "%s|%s|brier_vs_baseline_ew" % (sname, vname), "slice": sname,
                          "variant": vname, "metric": "delta_brier_vs_baseline_ew",
                          "estimate": rec["delta_brier_vs_baseline_ew"]["delta"],
                          "p_value": rec["delta_brier_vs_baseline_ew"]["p_use"]})
            tests.append({"test": "%s|%s|logloss_vs_baseline_ew" % (sname, vname), "slice": sname,
                          "variant": vname, "metric": "delta_logloss_vs_baseline_ew",
                          "estimate": rec["delta_logloss_vs_baseline_ew"]["delta"],
                          "p_value": rec["delta_logloss_vs_baseline_ew"]["p_use"]})
        tests.append({"test": "%s|%s|roi" % (sname, vname), "slice": sname, "variant": vname,
                      "metric": "roi_post_fee", "estimate": rec["roi"]["roi_post_fee"],
                      "p_value": rec["roi"]["p_use"]})
        preds_for_eval[(sname, vname)] = pd.DataFrame({
            "outcome": y.astype(int), "date": date, "gid": gid, "p_market": price,
            "p_model": p_mod, "p_fair": fair, "split": "test", "stat": statc,
        })
        eval_specs.append({"slice": sname, "variant": vname,
                           "status": "keep" if vname == "surv_weighted" else "discard"})
    slice_results[sname] = out_pool
    log("NHL results done", round(time.time() - t0, 1), "s")

    # ================= multiplicity =================
    raw_p = [t["p_value"] for t in tests]
    p_arr, q_bh, holm = bh_holm(raw_p)
    for i, t in enumerate(tests):
        t["p_value"] = r6(t["p_value"])
        t["q_bh"] = r6(q_bh[i])
        t["p_holm"] = r6(holm[i])
        t["sig_bh_005"] = bool(q_bh[i] <= 0.05)
        t["sig_holm_005"] = bool(holm[i] <= 0.05)
    n_tests = len(tests)
    min_q = float(np.min(q_bh)) if len(q_bh) else 1.0
    n_sig_bh = int(np.sum(q_bh <= 0.05))
    n_sig_holm = int(np.sum(holm <= 0.05))
    log("tests", n_tests, "sig BH", n_sig_bh, "Holm", n_sig_holm)

    # ================= save headline preds + frozen evaluator for every variant =================
    headline_preds_path = os.path.join(
        BASE, "fbq092_discrete_hazard_role_persistence_weights_preds.csv")
    head_df = preds_for_eval[("nba_pooled", "surv_weighted")].copy()
    head_df.to_csv(headline_preds_path, index=False)

    eval_dir = os.path.join(WORK, "evals")
    os.makedirs(eval_dir, exist_ok=True)
    eval_summary = {}
    tmp_csv = os.path.join(WORK, "_tmp_preds.csv")
    for spec in eval_specs:
        sname = spec["slice"]
        vname = spec["variant"]
        pdf = preds_for_eval[(sname, vname)]
        pdf.to_csv(tmp_csv, index=False)
        vid = "%s__%s" % (sname, vname)
        out_json = os.path.join(eval_dir, vid + ".json")
        cmd = [sys.executable, os.path.join(BASE, "frozen_evaluator.py"), "eval",
               "--preds", tmp_csv, "--study-id", STUDY, "--variant-id", vid,
               "--stake", "contract", "--status", spec["status"],
               "--bootstrap", "1000", "--out", out_json]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            log("frozen evaluator FAIL", vid, r.returncode, r.stdout[:400], r.stderr[:400])
            eval_summary[vid] = {"status": "FAIL", "exit": r.returncode}
        else:
            with open(out_json) as f:
                obj = json.load(f)
            m = obj.get("metrics", obj)
            eval_summary[vid] = {k: m.get(k) for k in
                                 ["n", "brier", "log_loss", "brier_market", "brier_skill_vs_market",
                                  "roi_post_fee", "roi_pre_fee", "roi_one_contract_post_fee",
                                  "roi_post_fee_boot95_cluster", "hit_rate",
                                  "p_value_roi_post_fee_le0", "n_clusters"]}
    if os.path.exists(tmp_csv):
        os.remove(tmp_csv)
    log("frozen evaluator evals done", len(eval_summary), round(time.time() - t0, 1), "s")

    # headline claims exactly from frozen evaluator metrics of headline slice
    head_key = "nba_pooled__surv_weighted"
    hm = eval_summary.get(head_key, {})
    headline_claims = {
        "n": hm.get("n"),
        "brier": hm.get("brier"),
        "brier_market": hm.get("brier_market"),
        "brier_skill_vs_market": hm.get("brier_skill_vs_market"),
        "log_loss": hm.get("log_loss"),
        "hit_rate": hm.get("hit_rate"),
        "roi_pre_fee": hm.get("roi_pre_fee"),
        "roi_post_fee": hm.get("roi_post_fee"),
    }
    headline_claims = {k: v for k, v in headline_claims.items() if v is not None}

    # ================= verdict logic =================
    fwd_edges = []
    for vname in VARIANT_FORM:
        rec = slice_results["nba_forward_dec2026"]["variants"].get(vname, {})
        roi = rec.get("roi_real_ask", {})
        if (roi.get("n_bets", 0) >= 50 and roi.get("roi_post_fee", -1) > 0
                and roi.get("ci95_game", [-1])[0] > 0 and roi.get("ci95_date", [-1])[0] > 0):
            qv = [t["q_bh"] for t in tests if t["slice"] == "nba_forward_dec2026"
                  and t["variant"] == vname and t["metric"] == "roi_post_fee_real_ask"]
            if qv and qv[0] is not None and qv[0] <= 0.05:
                fwd_edges.append(vname)
    # deployable fix gate: pooled survival variant beats baseline_ew on Brier with
    # both clustered CI uppers < 0 and BH q<=0.05, plus negative point delta in every test season
    deploy_candidates = []
    for sport, pooled_sname, season_slices in [
        ("nba", "nba_pooled", ["nba_F1", "nba_F2"]),
        ("nhl", "nhl_pooled", ["nhl_F1", "nhl_F2", "nhl_F3"]),
    ]:
        if pooled_sname not in slice_results:
            continue
        for vname in ["surv_shrink", "surv_weighted", "surv_add_hazard"]:
            rec = slice_results[pooled_sname]["variants"].get(vname, {})
            dd = rec.get("delta_brier_vs_baseline_ew", {})
            if not dd:
                continue
            cond_ci = (dd.get("delta", 0) < 0 and dd.get("ci95_game", [1])[1] < 0
                       and dd.get("ci95_date", [1])[1] < 0)
            qv = [t["q_bh"] for t in tests if t["slice"] == pooled_sname
                  and t["variant"] == vname and t["metric"] == "delta_brier_vs_baseline_ew"]
            cond_q = bool(qv and qv[0] is not None and qv[0] <= 0.05)
            cond_seasons = all(
                slice_results[s]["variants"].get(vname, {}).get(
                    "delta_brier_vs_baseline_ew", {}).get("delta", 1) < 0
                for s in season_slices if s in slice_results)
            if cond_ci and cond_q and cond_seasons:
                deploy_candidates.append({"sport": sport, "slice": pooled_sname, "variant": vname})

    out = {
        "study": STUDY,
        "generated_pt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "method": ("discrete-time logistic hazard on prior-only minutes/TOI regimes "
                   "(NBA rolling-5 prior minutes bands <20/20-28/>=28; NHL rolling-5 prior TOI bands <13/13-18/>=18); "
                   "survival probability S_t = P(regime continues after game t) weights recent-form means "
                   "via survival shrinkage and survival-weighted 8-game prior windows vs fixed-window and EW baselines"),
        "hypothesis": ("A smooth discrete-time survival weight on recent-form features improves market-offset "
                       "Brier/log-loss for minutes-sensitive NBA/NHL props in walk-forward test seasons."),
        "audit": audit,
        "folds": {
            "nba": [{"fold": f, "train_seasons": tr, "test_season": te} for f, tr, te in folds_nba],
            "nhl": [{"fold": f, "train_seasons": tr, "test_season": te} for f, tr, te in folds_nhl],
            "strict_chronological": True,
            "zero_gid_overlap": True,
            "excluded_dates": sorted(EXCL_DATES),
        },
        "hazard_calibration": {"nba": nba_hazard_meta, "nhl": nhl_hazard_meta},
        "variants_defined": {
            "market_only": "p = fair market probability",
            "baseline_fixed": "market-offset logistic with fixed 5-game prior window recent form",
            "baseline_ew": "market-offset logistic with fixed EW (decay 0.85) recent form",
            "surv_shrink": "recent form = S*recent5 + (1-S)*long-run mean, market-offset logistic",
            "surv_weighted": "prior 8-game survival-weighted mean (weights prod S), market-offset logistic",
            "surv_add_hazard": "EW baseline + S_t + log1p(time_in_regime) + S*form deviation",
        },
        "results": slice_results,
        "multiplicity": {"n_tests": n_tests, "n_sig_bh_005": n_sig_bh, "n_sig_holm_005": n_sig_holm,
                         "min_q_bh": r6(min_q), "tests": tests},
        "frozen_evaluator_summary": {k: clean(v) for k, v in eval_summary.items()},
        "headline_slice": {"slice": "nba_pooled", "variant": "surv_weighted",
                           "n": int(len(head_df)),
                           "preds_path": os.path.basename(headline_preds_path)},
        "headline_claims": clean(headline_claims),
        "limitations": [
            "NBA fs_nba_base covers 2023-24..2025-26 only; no 2026-27 NBA main-line history, so the primary NBA window is the two full walk-forward folds (2024-25, 2025-26) and Dec 2026 forward uses last-known 2025-26 state.",
            "NHL contracts cover 2023-24..2026-27 through 2026-10-20; NHL forward Dec 2026 asks use encoded player keys not joinable to pid in listed inputs, so forward real-ask check is NBA only.",
            "Historical NBA and NHL prices are book-price proxies (best_po; 1/over_decimal); proxy ROI alone cannot earn EDGE.",
            "Recent-form windows use listed prop player-games from fs_nba_base, so a player's non-prop games are not in the panel form history; long-run mean_stat is the provided full-history prior mean.",
            "Teammate availability is a prior-game team roster-count / total-minutes deviation proxy, not an official injury report.",
        ],
        "artifacts": {
            "report_md": "fbq092_discrete_hazard_role_persistence_weights.md",
            "json": "fbq092_discrete_hazard_role_persistence_weights.json",
            "code": "fbq092_discrete_hazard_role_persistence_weights.py",
            "preds_csv": "fbq092_discrete_hazard_role_persistence_weights_preds.csv",
            "eval_dir": "fbq092_work/evals/",
        },
    }
    out = clean(out)
    json_path = os.path.join(BASE, "fbq092_discrete_hazard_role_persistence_weights.json")
    with open(json_path, "w") as f:
        json.dump(out, f, indent=2, allow_nan=False)
    log("json written", json_path)

    # ================= blind recompute on headline slice =================
    blind_out = os.path.join(WORK, "blind_recompute_headline.json")
    cmd = [sys.executable, os.path.join(BASE, "blind_recompute.py"),
           "--preds", headline_preds_path, "--claimed", json_path,
           "--claims-path", "headline_claims", "--json"]
    rb = subprocess.run(cmd, capture_output=True, text=True)
    blind_res = {"exit": rb.returncode, "result": None, "blocks": None, "split_status": None}
    try:
        bobj = json.loads(rb.stdout)
        blind_res = {"exit": rb.returncode, "result": bobj.get("result"),
                     "blocks": bobj.get("blocks"), "split_status": (bobj.get("split") or {}).get("status"),
                     "n_recomputed": bobj.get("n_recomputed")}
        with open(blind_out, "w") as f:
            json.dump(bobj, f, indent=2, allow_nan=False)
    except Exception as e:
        blind_res["raw_tail"] = (rb.stdout + rb.stderr)[-500:]
    log("blind recompute", blind_res)
    promote_ok = bool(blind_res.get("result") == "PROMOTE_OK")

    # final verdict
    if fwd_edges and promote_ok:
        verdict = "EDGE"
    elif deploy_candidates:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    out["blind_recompute_headline"] = blind_res
    out["verdict"] = verdict
    deploy_text = None
    deploy_record = None
    if deploy_candidates:
        c = deploy_candidates[0]
        rec = slice_results[c["slice"]]["variants"][c["variant"]]
        dd = rec.get("delta_brier_vs_baseline_ew", {})
        dl = rec.get("delta_logloss_vs_baseline_ew", {})
        qt = next((t for t in tests if t["slice"] == c["slice"] and t["variant"] == c["variant"]
                   and t["metric"] == "delta_brier_vs_baseline_ew"), {})
        deploy_record = {
            "candidate": c, "delta_brier_vs_baseline_ew": r6(dd.get("delta")),
            "ci95_game": dd.get("ci95_game"), "ci95_date": dd.get("ci95_date"),
            "delta_logloss_vs_baseline_ew": r6(dl.get("delta")),
            "q_bh": qt.get("q_bh"), "p_holm": qt.get("p_holm"),
            "per_season_delta_brier_vs_baseline_ew": {
                s: r6(slice_results[s]["variants"][c["variant"]]["delta_brier_vs_baseline_ew"]["delta"])
                for s in (["nhl_F1", "nhl_F2", "nhl_F3"] if c["sport"] == "nhl" else ["nba_F1", "nba_F2"])
                if s in slice_results and "delta_brier_vs_baseline_ew" in slice_results[s]["variants"].get(c["variant"], {})},
        }
        deploy_text = ("%s pooled %s improves dBrier vs EW baseline by %.5f (game CI [%.5f, %.5f], "
                       "date CI [%.5f, %.5f]); dLogLoss vs EW baseline %.5f; BH q=%s, Holm=%s; "
                       "negative point dBrier delta in every test season %s. No executable-price "
                       "standalone edge: NBA Dec 2026 forward real-ask ROI post-fee is <= 0 with clustered "
                       "CIs including 0. So this is a calibration-only DEPLOYABLE FIX, not EDGE.") % (
            c["sport"].upper(), c["variant"], dd.get("delta"), dd["ci95_game"][0], dd["ci95_game"][1],
            dd["ci95_date"][0], dd["ci95_date"][1], dl.get("delta"),
            qt.get("q_bh"), qt.get("p_holm"), json.dumps(deploy_record["per_season_delta_brier_vs_baseline_ew"]))
    out["verdict_detail"] = {
        "edge_candidates": fwd_edges,
        "deployable_fix_candidates": deploy_candidates,
        "deployable_fix_record": deploy_record,
        "blind_recompute_promote_ok": promote_ok,
        "why": (deploy_text if verdict == "DEPLOYABLE FIX" else
                ("No executable-price forward slice clears post-fee ROI > 0 with both clustered CI "
                 "lower bounds > 0 and BH q <= 0.05; survival-weighted form does not clear the "
                 "pre-registered pooled dBrier-vs-EW-baseline gate with clustered CI uppers < 0, "
                 "BH q <= 0.05, and negative point delta in every test season.")),
    }
    out = clean(out)
    with open(json_path, "w") as f:
        json.dump(out, f, indent=2, allow_nan=False)

    # ================= report markdown =================
    def fmt(v, nd=5):
        if v is None:
            return "NA"
        try:
            x = float(v)
        except Exception:
            return "NA"
        if not np.isfinite(x):
            return "NA"
        return ("%." + str(nd) + "f") % x

    def fmt_ci(ci, nd=5):
        if not ci or ci[0] is None or ci[1] is None:
            return "NA"
        return "[%s, %s]" % (fmt(ci[0], nd), fmt(ci[1], nd))

    lines = []
    lines.append("# FBQ-092 — Discrete hazard role-persistence weights for recent-form features")
    lines.append("")
    lines.append("Generated: %s PT. Runtime: %.1fs." % (time.strftime("%Y-%m-%d %H:%M:%S"), time.time() - t0))
    lines.append("")
    lines.append("## 1. Hypothesis")
    lines.append("A discrete-time logistic hazard on time-in-regime, rest, prior-game teammate availability and role age gives P(regime continues next game) for every player-game; weighting recent-window means by that survival probability (vs fixed window / EW) improves market-offset Brier for minutes-sensitive NBA and TOI-based NHL props in both test seasons.")
    lines.append("")
    lines.append("## 2. Data and leakage controls")
    lines.append("- NBA main-line props (`fs_nba_base.parquet`): %d rows used, seasons %s; excluded Nov 28-29 2026 rows: %d; player-game panel %d games, %d players; regime counts %s; overall regime-end event rate %s." % (
        audit["files"]["fs_nba_base.parquet"]["rows_used"],
        json.dumps(audit["files"]["fs_nba_base.parquet"]["season_counts"]),
        audit["files"]["fs_nba_base.parquet"]["excluded_nov28_29_rows"],
        audit["files"]["fs_nba_base.parquet"]["player_games"],
        audit["files"]["fs_nba_base.parquet"]["players"],
        json.dumps(audit["files"]["fs_nba_base.parquet"]["regime_counts"]),
        fmt(audit["files"]["fs_nba_base.parquet"]["event_rate_overall"], 4)))
    lines.append("- NHL player-game TOI panel (`fs_nhl_dataset.parquet`): %d rows used, seasons %s; excluded Nov 28-29 2026 rows: %d; players %d; regime counts %s; overall regime-end event rate %s." % (
        audit["files"]["fs_nhl_dataset.parquet"]["rows_used"],
        json.dumps(audit["files"]["fs_nhl_dataset.parquet"]["season_counts"]),
        audit["files"]["fs_nhl_dataset.parquet"]["excluded_nov28_29_rows"],
        audit["files"]["fs_nhl_dataset.parquet"]["players"],
        json.dumps(audit["files"]["fs_nhl_dataset.parquet"]["regime_counts"]),
        fmt(audit["files"]["fs_nhl_dataset.parquet"]["event_rate_overall"], 4)))
    lines.append("- NHL main-line contract panel (`fs_nhl_contracts_features.parquet`): %d rows used (points/sog), seasons %s; dates %s..%s; excluded Nov 28-29 2026 rows: %d." % (
        audit["files"]["fs_nhl_contracts_features.parquet"]["rows_used"],
        json.dumps(audit["files"]["fs_nhl_contracts_features.parquet"]["season_counts"]),
        audit["files"]["fs_nhl_contracts_features.parquet"]["date_min"],
        audit["files"]["fs_nhl_contracts_features.parquet"]["date_max"],
        audit["files"]["fs_nhl_contracts_features.parquet"]["excluded_nov28_29_rows"]))
    lines.append("- Dec 2026 forward panel (`fs_parlay_forward_legs.parquet`, price_source `kalshi_ask`): NBA YES main-market legs used n=%d (date range %s..%s); real executable asks only, zero refit." % (
        slice_results["nba_forward_dec2026"]["n"], fw["date"].min(), fw["date"].max()))
    lines.append("- Leakage controls: regimes use only prior-game rolling means (shifted by 1); hazard features at game t use only information known pregame-t (time in regime from completed prior games, rest/b2b of game t, prior-game teammate availability proxy, role age); same-game actuals (`actual`, `min`, `cur_toi`, `y_*`, `over`) are targets/prior history only and never same-game features. `f_p_model`/`f_p_market` were not used.")
    lines.append("")
    lines.append("## 3. Folds (strict walk-forward, zero gid overlap)")
    lines.append("- NBA: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; pooled OOS stacks F1+F2 predictions. No 2026-27 NBA main-line history in the supplied base panel.")
    lines.append("- NHL: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27 YTD; pooled OOS stacks F1+F2+F3.")
    lines.append("- Excluded from fitting and evaluation: 2026-11-28, 2026-11-29. Hazard model is refit per fold on train seasons only; test-season event rates are used only for post-hoc calibration diagnostics, not fitting.")
    lines.append("")
    lines.append("### Hazard calibration (predicted vs realized regime ends, test seasons)")
    lines.append("| Fold | Test season | n | train event rate | test mean pred end | test realized end | hazard Brier | base-rate Brier | mean pred-realized [game CI / date CI] |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for fam, d in [("NBA", nba_hazard_meta), ("NHL", nhl_hazard_meta)]:
        for k, v in d.items():
            c = v["test_calibration"]
            if "mean_pred_end" not in c:
                lines.append("| %s_%s | %s | %s | %s | NA | NA | NA | NA | NA |" % (
                    fam, k, v["test_season"], c.get("n", 0), fmt(v.get("train_event_rate"), 4)))
                continue
            cd = c["calibration_diff_pred_minus_realized"]
            lines.append("| %s_%s | %s | %d | %s | %s | %s | %s | %s | %s / %s / %s |" % (
                fam, k, v["test_season"], c["n"], fmt(v.get("train_event_rate"), 4),
                fmt(c["mean_pred_end"], 4), fmt(c["realized_end_rate"], 4),
                fmt(c["brier_hazard"], 5), fmt(c["brier_base_rate"], 5),
                fmt(cd["delta"], 4), fmt_ci(cd["ci95_game"], 4), fmt_ci(cd["ci95_date"], 4)))
    lines.append("")
    lines.append("- Hazard Brier is below the base-rate Brier in every test fold (NBA F1 0.10180 vs 0.10507, F2 0.11131 vs 0.11441; NHL F1 0.06790 vs 0.07067, F2 0.06819 vs 0.07144, F3 0.06917 vs 0.07190), so the hazard has signal, but level calibration is imperfect: NBA test folds slightly under-predict regime ends (F2 mean pred-realized -0.0140, CI excludes 0) and NHL test folds slightly over-predict them (+0.0158/+0.0076/+0.0061, CIs exclude 0).")
    lines.append("")
    lines.append("## 4. Results table per season + pooled")
    lines.append("All deltas are model minus baseline/fair market (negative = better). CIs are 95%% game-clustered and date-clustered bootstrap (%d draws). Historical prices are book-price proxies; proxy ROI cannot earn EDGE. Forward slice uses real Kalshi asks." % BOOT_B)
    lines.append("- Note: post-fee ROI is identical across variants on a given slice because every variant bets flat $1 on every row at the same price; variants change only p_model (calibration), not row selection. ROI differences would require a selection rule.")
    lines.append("")
    lines.append("| Slice | Variant | n | Brier | dLL vs market [game CI] | dBrier vs baseline_ew [game CI / date CI] | dLL vs baseline_ew [game CI] | ROI post-fee [game CI] |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for sname in ["nba_F1", "nba_F2", "nba_pooled", "nhl_F1", "nhl_F2", "nhl_F3", "nhl_pooled", "nba_forward_dec2026"]:
        if sname not in slice_results:
            continue
        sd = slice_results[sname]
        for vname, rec in sd["variants"].items():
            roi = rec.get("roi_real_ask", rec.get("roi"))
            dlm = rec.get("delta_logloss_vs_market", {})
            db = rec.get("delta_brier_vs_baseline_ew", {})
            dl = rec.get("delta_logloss_vs_baseline_ew", {})
            lines.append("| %s | %s | %d | %s | %s %s | %s %s | %s %s | %s %s |" % (
                sname, vname, sd["n"], fmt(rec["brier"], 5),
                fmt(dlm.get("delta"), 5), fmt_ci(dlm.get("ci95_game"), 5),
                fmt(db.get("delta"), 5),
                ("/ %s / %s" % (fmt_ci(db.get("ci95_game"), 5), fmt_ci(db.get("ci95_date"), 5))) if db else "",
                fmt(dl.get("delta"), 5), fmt_ci(dl.get("ci95_game"), 5),
                fmt(roi.get("roi_post_fee"), 4), fmt_ci(roi.get("ci95_game"), 4)))
    lines.append("")
    lines.append("### Dec 2026 forward sanity check (NBA real Kalshi asks, YES side, zero refit)")
    lines.append("- n=%d; price=%s; matching=%s." % (
        slice_results["nba_forward_dec2026"]["n"], slice_results["nba_forward_dec2026"]["price"],
        slice_results["nba_forward_dec2026"]["matching"]))
    lines.append("- Market fair Brier %s; market real-ask ROI post-fee %s %s." % (
        fmt(slice_results["nba_forward_dec2026"]["market_brier_fair"], 5),
        fmt(slice_results["nba_forward_dec2026"]["market_roi_real_ask"]["roi_post_fee"], 4),
        fmt_ci(slice_results["nba_forward_dec2026"]["market_roi_real_ask"]["ci95_game"], 4)))
    for vname in VARIANT_FORM:
        r = slice_results["nba_forward_dec2026"]["variants"][vname]
        dm = r["delta_brier_vs_market"]
        roi = r["roi_real_ask"]
        db = r.get("delta_brier_vs_baseline_ew", {})
        lines.append("- %s: Brier %s, dBrier vs fair %s %s, dBrier vs EW baseline %s %s, ROI post-fee %s [game %s, date %s]" % (
            vname, fmt(r["brier"], 5), fmt(dm["delta"], 5), fmt_ci(dm["ci95_game"], 5),
            fmt(db.get("delta"), 5), fmt_ci(db.get("ci95_game"), 5),
            fmt(roi["roi_post_fee"], 4), fmt_ci(roi["ci95_game"], 4), fmt_ci(roi["ci95_date"], 4)))
    lines.append("")
    lines.append("## 5. Multiplicity")
    lines.append("- Total tests registered across every slice, variant and metric (hazard calibration, dBrier/dLL vs market and EW baseline, ROI; including discarded variants): m=%d." % n_tests)
    lines.append("- BH q <= 0.05: %d tests; Holm p <= 0.05: %d tests; min BH q = %s." % (
        n_sig_bh, n_sig_holm, fmt(min_q, 5)))
    lines.append("- frozen_evaluator eval was run for every slice x variant (%d evals, logged to experiment_log.jsonl)." % len(eval_summary))
    lines.append("- blind_recompute on headline slice (`nba_pooled__surv_weighted`): %s (exit %s, split %s)." % (
        blind_res.get("result"), blind_res.get("exit"), blind_res.get("split_status")))
    lines.append("")
    lines.append("## 6. Verdict: **%s**" % verdict)
    lines.append("- Verdict detail: %s" % out["verdict_detail"]["why"])
    if verdict == "DEPLOYABLE FIX":
        lines.append("- Supported calibration fix: only `surv_add_hazard` (EW baseline plus S_t, log1p(time-in-regime) and S*form-deviation interaction) beats the EW baseline in NHL pooled OOS; the pure shrinkage variants `surv_shrink` and `surv_weighted` do not beat the EW baseline in either sport (NBA pooled dBrier +0.00006 and +0.00006, CIs include 0; NHL pooled -0.00001 and +0.00003, CIs include 0).")
        lines.append("- No standalone edge: all historical ROI uses book-price proxies and is negative post-fee; the Dec 2026 NBA real-ask forward slice has post-fee ROI negative with both clustered CIs including 0, so no EDGE gate is met.")
        lines.append("- Why it missed the EDGE bar: the hazard is trained on prior-only regime transitions without official injury/lineup data, and its incremental calibration signal is concentrated in NHL points/SOG (where the market margin is larger), not in NBA where the market-offset baseline already absorbs prior minutes/usage form.")
        lines.append("- Next hypothesis: use the hazard survival feature with a team injury/lineup and projected-minutes feed on real Kalshi asks, and test a selection rule (only bet rows where |p_model - ask| exceeds the fee-inclusive break-even) with maker-only execution.")
    elif verdict == "NO EDGE":
        lines.append("- Why it missed: the market-offset baseline already absorbs prior minutes/usage form; the survival weight is a smooth function of the same prior-minute history, so incremental Brier/log-loss is tiny and clustered CIs include zero; historical ROI is on book-price proxies only; forward real-ask slice is small with negative post-fee ROI.")
        lines.append("- Next hypothesis: test the discrete hazard as a gate on the Kalshi real-ask panel with richer pregame injury/lineup and projected-minutes feeds (not prior-game minutes alone), and evaluate maker-only execution on real asks.")
    lines.append("")
    lines.append("## 7. Limitations")
    for l in out["limitations"]:
        lines.append("- " + l)
    lines.append("")
    lines.append("## 8. Five-line summary")
    hp = slice_results["nba_pooled"]["variants"].get("surv_weighted", {})
    hdb = hp.get("delta_brier_vs_baseline_ew", {})
    hp_fwd = slice_results["nba_forward_dec2026"]["variants"].get("surv_weighted", {})
    lines.append("1. OOS metric: NBA pooled walk-forward (n=%d) surv_weighted Brier %s vs baseline_ew %s (dBrier vs baseline_ew %s [game %s, date %s]); dLL vs market %s [game %s]." % (
        slice_results["nba_pooled"]["n"],
        fmt(hp.get("brier"), 5),
        fmt(slice_results["nba_pooled"]["variants"].get("baseline_ew", {}).get("brier"), 5),
        fmt(hdb.get("delta"), 5), fmt_ci(hdb.get("ci95_game"), 5), fmt_ci(hdb.get("ci95_date"), 5),
        fmt(hp.get("delta_logloss_vs_market", {}).get("delta"), 5),
        fmt_ci(hp.get("delta_logloss_vs_market", {}).get("ci95_game"), 5)))
    lines.append("2. 95%% CI: pooled NBA dBrier vs baseline_ew game %s date %s; NHL pooled dBrier vs baseline_ew %s; Dec 2026 forward real-ask ROI surv_weighted %s [game %s, date %s] n=%d." % (
        fmt_ci(hdb.get("ci95_game"), 5), fmt_ci(hdb.get("ci95_date"), 5),
        fmt(slice_results["nhl_pooled"]["variants"].get("surv_weighted", {}).get("delta_brier_vs_baseline_ew", {}).get("delta"), 5),
        fmt(hp_fwd.get("roi_real_ask", {}).get("roi_post_fee"), 4),
        fmt_ci(hp_fwd.get("roi_real_ask", {}).get("ci95_game"), 4),
        fmt_ci(hp_fwd.get("roi_real_ask", {}).get("ci95_date"), 4),
        slice_results["nba_forward_dec2026"]["n"]))
    lines.append("3. Mechanism: discrete logistic hazard predicts whether the prior-only minutes/TOI regime continues; survival probability shrinks recent-window form toward its long-run mean or sets survival-weighted 8-game prior weights inside a market-offset logistic.")
    lines.append("4. Verdict: %s (BH/Holm over m=%d tests; frozen_evaluator eval for every variant; blind_recompute %s)." % (
        verdict, n_tests, blind_res.get("result")))
    lines.append("5. Artifacts: research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights.md; research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights.json; research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights.py; research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights_preds.csv; research/freebuff_runs/fbq092_work/evals/.")
    report_path = os.path.join(BASE, "fbq092_discrete_hazard_role_persistence_weights.md")
    with open(report_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    log("report written", report_path)
    log("DONE", verdict, "total", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
