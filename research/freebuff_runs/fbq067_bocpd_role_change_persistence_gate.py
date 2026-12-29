#!/usr/bin/env python3
"""FBQ-067: Bayesian online change-point detection (BOCPD) on player minutes/usage
to gate persistence features to the post-change regime.

Research only. Read-only on shared parquet inputs; writes only under research/freebuff_runs/.
BOCPD is strictly online (Adams-MacKay normal-gamma), no look-ahead smoothing.
"""
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
import pandas as pd
from scipy import optimize, special, stats

BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(BASE, "fbq067_work")
os.makedirs(WORK, exist_ok=True)
STUDY = "FBQ-067"
SEED = 20261217
BOOT_B = 1000
EXCL_DATES = {"2026-11-28", "2026-11-29"}
HAZARDS = [0.002, 0.005, 0.01, 0.02, 0.04]
CHANGE_THRESH = 0.5


def log(*a):
    print("[fbq067 %s]" % time.strftime("%H:%M:%S"), *a, flush=True)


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


# ------------------------------------------------------------------ BOCPD
def _ng_params(L, sumy, sumsq, mu0, kappa0, alpha0, beta0):
    """Posterior normal-gamma params for a segment of length L (vectorized)."""
    L = np.asarray(L, dtype=float)
    sumy = np.asarray(sumy, dtype=float)
    sumsq = np.asarray(sumsq, dtype=float)
    Ls = np.where(L > 0, L, 1.0)
    kn = kappa0 + L
    mun = (kappa0 * mu0 + sumy) / kn
    an = alpha0 + L / 2.0
    if np.ndim(L) == 0 and float(L) == 0.0:
        return mu0, kappa0, alpha0, beta0
    mean = sumy / Ls
    ss = np.maximum(sumsq - sumy * sumy / Ls, 0.0)
    bn = beta0 + 0.5 * ss + 0.5 * kappa0 * L / (kappa0 + L) * (mean - mu0) ** 2
    return mun, kn, an, bn


def _t_logpdf(y, mu, kappa, alpha, beta):
    df = 2.0 * alpha
    scale = np.sqrt(np.maximum(beta * (kappa + 1.0) / (alpha * kappa), 1e-12))
    z = (y - mu) / scale
    lp = (special.gammaln((df + 1.0) / 2.0) - special.gammaln(df / 2.0)
          - 0.5 * np.log(df * math.pi) - np.log(scale)
          - 0.5 * (df + 1.0) * np.log1p(z * z / df))
    return lp


def _precompute_ng(maxlen, mu0, kappa0, alpha0, beta0):
    L = np.arange(1, maxlen + 1, dtype=float)
    df = 2.0 * alpha0 + L
    kn = kappa0 + L
    an = alpha0 + 0.5 * L
    const = (special.gammaln((df + 1.0) / 2.0) - special.gammaln(df / 2.0)
             - 0.5 * np.log(df * math.pi))
    lp0 = float(_t_logpdf(0.0, mu0, kappa0, alpha0, beta0))  # placeholder, replaced per y
    return {"L": L, "df": df, "kn": kn, "an": an, "const": const,
            "mu0": mu0, "kappa0": kappa0, "alpha0": alpha0, "beta0": beta0}


def _prior_logpdf_scalar(y, mu0, kappa0, alpha0, beta0):
    df = 2.0 * alpha0
    scale = math.sqrt(beta0 * (kappa0 + 1.0) / (alpha0 * kappa0))
    z = (y - mu0) / scale
    return float(special.gammaln((df + 1.0) / 2.0) - special.gammaln(df / 2.0)
                 - 0.5 * math.log(df * math.pi) - math.log(scale)
                 - 0.5 * (df + 1.0) * math.log1p(z * z / df))


def bocpd_player(y, hazard, mu0=24.0, kappa0=0.1, alpha0=1.0, beta0=25.0, cache=None):
    """Run online normal-gamma BOCPD on one player's game series (strictly online)."""
    y = np.asarray(y, dtype=float)
    n = len(y)
    seg_mu = np.full(n, np.nan)
    seg_len = np.zeros(n)
    pchange_prev = np.zeros(n)
    k_after = np.zeros(n, dtype=int)
    logscore = np.full(n, np.nan)
    ch_flag = np.zeros(n, dtype=int)
    if n == 0:
        return dict(seg_mu=seg_mu, seg_len=seg_len, pchange_prev=pchange_prev,
                    k_after=k_after, logscore=logscore, change_flag=ch_flag)
    if cache is None or len(cache["L"]) < n:
        cache = _precompute_ng(max(n, 64), mu0, kappa0, alpha0, beta0)
    cs = np.concatenate(([0.0], np.cumsum(y)))
    cs2 = np.concatenate(([0.0], np.cumsum(y * y)))
    L_all = cache["L"]
    df_all = cache["df"]
    kn_all = cache["kn"]
    an_all = cache["an"]
    const_all = cache["const"]
    log_h = math.log(hazard)
    log_1mh = math.log1p(-hazard)
    lp0 = _prior_logpdf_scalar(y[0], mu0, kappa0, alpha0, beta0)
    logscore[0] = lp0
    w = np.array([1.0])
    seg_mu[0] = mu0
    seg_len[0] = 0.0
    pchange_prev[0] = 0.0
    ch_flag[0] = 0
    last_change = -1
    for t in range(1, n):
        # suffix segments ending at t-1: lengths 1..t
        Ls = L_all[:t]
        idx = t - Ls.astype(int)
        sumy = cs[t] - cs[idx]
        sumsq = cs2[t] - cs2[idx]
        kns = kn_all[:t]
        ans = an_all[:t]
        df = df_all[:t]
        mus = (kappa0 * mu0 + sumy) / kns
        mean = sumy / Ls
        ss = sumsq - sumy * mean
        np.maximum(ss, 0.0, out=ss)
        bns = beta0 + 0.5 * ss + 0.5 * kappa0 * Ls / kns * (mean - mu0) ** 2
        # pregame features for game t from posterior over previous segment
        seg_mu[t] = float(w @ mus)
        seg_len[t] = float(w @ Ls)
        pchange_prev[t] = float(w[0])
        if last_change >= 0:
            kk = t - last_change
            k_after[t] = int(kk) if kk <= 10 else 0
        # predictive log densities for the t+1 components (change + no-change)
        scale = np.sqrt(np.maximum(bns * (kns + 1.0) / (ans * kns), 1e-12))
        z = (y[t] - mus) / scale
        lp_seg = const_all[:t] - np.log(scale) - 0.5 * (df + 1.0) * np.log1p(z * z / df)
        lp_prior = _prior_logpdf_scalar(y[t], mu0, kappa0, alpha0, beta0)
        lw = np.empty(t + 1)
        lw[0] = log_h + lp_prior
        lw[1:] = log_1mh + np.log(np.maximum(w, 1e-300)) + lp_seg
        m = float(lw.max()) if t > 0 else float(lw[0])
        e = np.exp(lw - m)
        s = float(e.sum())
        lse = m + math.log(s)
        logscore[t] = lse
        w = e / s
        flag_t = w[0] > CHANGE_THRESH
        ch_flag[t] = 1 if flag_t else 0
        if flag_t:
            last_change = t
    return dict(seg_mu=seg_mu, seg_len=seg_len, pchange_prev=pchange_prev,
                k_after=k_after, logscore=logscore, change_flag=ch_flag)


def run_bocpd_panel(games, pid_col, gid_col, date_col, obs_col, hazards=HAZARDS):
    """Run BOCPD per player for each hazard. games: one row per player-game, sorted internally.
    Returns dict hazard -> DataFrame indexed by (pid, gid) with features.
    """
    games = games[[pid_col, gid_col, date_col, obs_col]].copy()
    games = games.sort_values([pid_col, date_col, gid_col])
    out = {h: [] for h in hazards}
    maxlen = int(games.groupby(pid_col).size().max()) if len(games) else 0
    cache = _precompute_ng(max(maxlen, 64), 24.0, 0.1, 1.0, 25.0)
    for pid, grp in games.groupby(pid_col, sort=False):
        y = grp[obs_col].to_numpy(dtype=float)
        if np.any(~np.isfinite(y)):
            med = np.nanmedian(y) if np.isfinite(y).any() else 24.0
            y = np.where(np.isfinite(y), y, med)
        pids = grp[pid_col].to_numpy()
        gids = grp[gid_col].to_numpy()
        for h in hazards:
            res = bocpd_player(y, h, cache=cache)
            out[h].append(pd.DataFrame({
                "pid": pids, "gid": gids,
                "seg_mu": res["seg_mu"], "seg_len": res["seg_len"],
                "pchange_prev": res["pchange_prev"], "k_after": res["k_after"],
                "logscore": res["logscore"], "change_flag": res["change_flag"],
            }))
    res = {}
    for h in hazards:
        if len(out[h]) == 0:
            res[h] = pd.DataFrame(columns=[pid_col, gid_col, "seg_mu", "seg_len", "pchange_prev",
                                           "k_after", "logscore", "change_flag"])
        else:
            res[h] = pd.concat(out[h], ignore_index=True)
    return res


# ------------------------------------------------------------------ logistic with offset
def fit_logistic_offset(X, y, offset, lam=1.0, maxiter=200):
    """Fit logit p = offset + Xw with L2 penalty on w (intercept column included if in X)."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    d = X.shape[1]

    def obj(w):
        z = offset + X @ w
        # stable logloss
        ll = np.logaddexp(0.0, z) - y * z
        f = ll.sum() + 0.5 * lam * float(w @ w)
        g = X.T @ (1.0 / (1.0 + np.exp(-np.clip(z, -30, 30))) - y) + lam * w
        return f, g

    w0 = np.zeros(d)
    r = optimize.minimize(obj, w0, jac=True, method="L-BFGS-B",
                          options={"maxiter": maxiter, "ftol": 1e-10, "gtol": 1e-7})
    return r.x


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def brier_rows(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def ll_rows(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def kalshi_fee_one(a):
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def roi_components(y, price):
    y = np.asarray(y, float)
    price = np.asarray(price, float)
    fee = kalshi_fee_one(price)
    profit = y - price - fee
    capital = price + fee
    return profit, capital


# ------------------------------------------------------------------ bootstrap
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


def summarize_mean_delta(delta, gid, date, B=BOOT_B):
    point = float(np.mean(delta))
    bg = boot_cluster_mean(delta, gid, B=B, seed=SEED + 1)
    bd = boot_cluster_mean(delta, date, B=B, seed=SEED + 2)
    ci_g = [float(np.percentile(bg, 2.5)), float(np.percentile(bg, 97.5))]
    ci_d = [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))]
    seg = float(np.std(bg, ddof=1))
    sed = float(np.std(bd, ddof=1))
    pg = float(2 * (1 - stats.norm.cdf(abs(point) / seg))) if seg > 0 else 1.0
    pd_ = float(2 * (1 - stats.norm.cdf(abs(point) / sed))) if sed > 0 else 1.0
    p_use = max(pg, pd_)
    return {"delta": point, "ci95_game": ci_g, "ci95_date": ci_d,
            "p_game": pg, "p_date": pd_, "p_use": p_use}


def summarize_roi(y, price, gid, date, B=BOOT_B):
    profit, capital = roi_components(y, price)
    point = float(profit.sum() / capital.sum())
    bg = boot_cluster_ratio(profit, capital, gid, B=B, seed=SEED + 3)
    bd = boot_cluster_ratio(profit, capital, date, B=B, seed=SEED + 4)
    ci_g = [float(np.percentile(bg, 2.5)), float(np.percentile(bg, 97.5))]
    ci_d = [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))]
    pg = float((np.sum(bg <= 0) + 1) / (len(bg) + 1))
    pd_ = float((np.sum(bd <= 0) + 1) / (len(bd) + 1))
    return {"n_bets": int(len(y)), "roi_post_fee": point,
            "roi_pre_fee": float((y - price).sum() / np.sum(price)),
            "ci95_game": ci_g, "ci95_date": ci_d,
            "p_game": pg, "p_date": pd_, "p_use": max(pg, pd_),
            "hit_rate": float(np.mean(y)), "mean_price": float(np.mean(price))}


# ------------------------------------------------------------------ multiplicity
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
    # Holm adjusted p: max over sorted <= k of (m-j+1)*p_(j), capped 1
    holm = np.empty(m)
    cummax = 0.0
    for idx_rank, i in enumerate(order):
        val = (m - idx_rank) * p[i]
        cummax = max(cummax, val)
        holm[i] = min(1.0, cummax)
    return p, q, holm


# ------------------------------------------------------------------ main
def main():
    t0 = time.time()
    audit = {"excluded_dates": sorted(EXCL_DATES), "files": {}}

    # ---------------- NBA main-line
    nba = pd.read_parquet(os.path.join(BASE, "fs_nba_base.parquet"))
    nba["date_et"] = nba["date_et"].astype(str)
    n_excl_nba = int(nba["date_et"].isin(EXCL_DATES).sum())
    nba = nba[~nba["date_et"].isin(EXCL_DATES)].copy()
    audit["files"]["fs_nba_base.parquet"] = {
        "rows_loaded": int(len(nba) + n_excl_nba), "rows_used": int(len(nba)),
        "season_counts": nba["season"].value_counts().to_dict(),
        "stat_counts": nba["stat"].value_counts().to_dict(),
        "excluded_nov28_29_rows": n_excl_nba,
        "date_min": str(nba["date_et"].min()), "date_max": str(nba["date_et"].max()),
    }
    log("NBA loaded", nba.shape)

    # player-game minutes panel (one row per pid,gid)
    pg = (nba[["pid", "gid", "date_et", "min"]]
          .sort_values(["pid", "date_et", "gid"])
          .drop_duplicates(["pid", "gid"], keep="first")
          .reset_index(drop=True))
    log("NBA player-games", len(pg), "players", pg["pid"].nunique())
    folds_nba = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    # tune hazard on a 15% player subsample using train-season one-step-ahead log score
    season_by_gid = nba.drop_duplicates("gid").set_index("gid")["season"].to_dict()
    rng_tune = np.random.default_rng(SEED)
    upids = pg["pid"].unique()
    sample_pids = set(rng_tune.choice(upids, size=max(20, int(0.15 * len(upids))), replace=False))
    pg_tune = pg[pg["pid"].isin(sample_pids)].copy()
    boc_tune = run_bocpd_panel(pg_tune, "pid", "gid", "date_et", "min", HAZARDS)
    pg_tune_season = pg_tune["gid"].map(season_by_gid)
    hazard_tuning = {}
    chosen_h = {}
    for fname, train_seasons, test_season in folds_nba:
        mask = pg_tune_season.isin(train_seasons).to_numpy()
        scores = {str(h): float(np.nanmean(boc_tune[h]["logscore"].to_numpy()[mask & np.isfinite(boc_tune[h]["logscore"].to_numpy())]))
                  for h in HAZARDS}
        best = max(scores, key=lambda k: scores[k])
        chosen_h[fname] = float(best)
        hazard_tuning[fname] = {"train_seasons": train_seasons, "test_season": test_season,
                                "mean_train_logscore": {k: r6(v) for k, v in scores.items()},
                                "chosen_hazard": float(best),
                                "chosen_mean_run_length": r6(1.0 / float(best)),
                                "tuning_player_sample": int(len(sample_pids))}
    chosen_h["pooled"] = chosen_h["F2"]
    boc = run_bocpd_panel(pg, "pid", "gid", "date_et", "min", sorted(set(chosen_h.values())))
    log("NBA BOCPD done", round(time.time() - t0, 1), "s")
    log("NBA hazard tuning", hazard_tuning)

    # attach per-fold selected BOCPD features: for fold test season use hazard chosen on its train
    def attach_features(df, feature_df, suffix):
        cols = ["seg_mu", "seg_len", "pchange_prev", "k_after", "change_flag", "logscore"]
        f = feature_df[["pid", "gid"] + cols].rename(columns={c: c + suffix for c in cols})
        return df.merge(f, on=["pid", "gid"], how="left")

    # For each row, assign features based on season: 2023-24/2024-25 use F1 hazard; 2025-26 uses F2 hazard.
    nba_feats = nba.copy()
    for sn, h in [("2023-24", chosen_h["F1"]), ("2024-25", chosen_h["F1"]), ("2025-26", chosen_h["F2"])]:
        m = nba_feats["season"] == sn
        if not m.any():
            continue
        fd = boc[h][["pid", "gid", "seg_mu", "seg_len", "pchange_prev", "k_after", "change_flag", "logscore"]].copy()
        fd = fd.rename(columns={c: "b_" + c for c in ["seg_mu", "seg_len", "pchange_prev", "k_after", "change_flag", "logscore"]})
        tmp = nba_feats.loc[m, ["pid", "gid"]].merge(fd, on=["pid", "gid"], how="left")
        for c in ["b_seg_mu", "b_seg_len", "b_pchange_prev", "b_k_after", "b_change_flag", "b_logscore"]:
            nba_feats.loc[m, c] = tmp[c].to_numpy()
    # rows without a prior BOCPD feature (e.g., 2023-24 season) fill with min_mean rolling stats
    audit["nba_players_games_flagged_change"] = {str(h): int(boc[h]["change_flag"].sum()) for h in boc}

    # ---------------- NHL main-line contracts
    nhlc = pd.read_parquet(os.path.join(BASE, "fs_nhl_contracts_features.parquet"))
    nhlc["date"] = nhlc["date"].astype(str)
    n_excl_nhlc = int(nhlc["date"].isin(EXCL_DATES).sum())
    nhlc = nhlc[~nhlc["date"].isin(EXCL_DATES)].copy()
    nhlc = nhlc[np.isfinite(nhlc["over_decimal"]) & (nhlc["over_decimal"] > 1.0)].copy()
    nhlc["price_over"] = 1.0 / nhlc["over_decimal"].astype(float)
    audit["files"]["fs_nhl_contracts_features.parquet"] = {
        "rows_loaded": int(len(nhlc) + n_excl_nhlc), "rows_used": int(len(nhlc)),
        "season_counts": nhlc["season"].value_counts().to_dict(),
        "stat_counts": nhlc["stat"].value_counts().to_dict(),
        "excluded_nov28_29_rows": n_excl_nhlc,
        "date_min": str(nhlc["date"].min()), "date_max": str(nhlc["date"].max()),
    }
    # full player-game history for BOCPD from fs_nhl_dataset (toi_prior / pp_toi_prior)
    nhl = pd.read_parquet(os.path.join(BASE, "fs_nhl_dataset.parquet"))
    nhl["date"] = nhl["date"].astype(str)
    n_excl_nhl = int(nhl["date"].isin(EXCL_DATES).sum())
    nhl = nhl[~nhl["date"].isin(EXCL_DATES)].copy()
    nhl = nhl.drop_duplicates(["pid", "gid"], keep="first")
    nhlc["pid"] = nhlc["pid"].astype(str)
    nhl["pid"] = nhl["pid"].astype(str)
    pids_need = set(nhlc["pid"].unique())
    nhl_sub = nhl[nhl["pid"].isin(pids_need)].copy()
    nhl_sub = nhl_sub.sort_values(["pid", "date", "gid"])
    audit["files"]["fs_nhl_dataset.parquet"] = {
        "rows_loaded": int(len(nhl) + n_excl_nhl), "rows_used_for_bocpd": int(len(nhl_sub)),
        "season_counts": nhl["season"].value_counts().to_dict(),
        "excluded_nov28_29_rows": n_excl_nhl,
        "bocpd_pids": int(nhl_sub["pid"].nunique()),
        "date_min": str(nhl["date"].min()), "date_max": str(nhl["date"].max()),
    }
    log("NHL BOCPD panel", len(nhl_sub), "games", nhl_sub["pid"].nunique(), "players")
    folds_nhl = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                 ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")]
    game_season = nhl_sub.set_index(["pid", "gid"])["season"].to_dict()
    rng_t = np.random.default_rng(SEED + 5)
    pids_u = nhl_sub["pid"].unique()
    sample_pids_n = set(rng_t.choice(pids_u, size=max(20, int(0.15 * len(pids_u))), replace=False)) if len(pids_u) else set()
    nhl_tune = nhl_sub[nhl_sub["pid"].isin(sample_pids_n)].copy()
    gid_season_nhl = nhl_sub.drop_duplicates("gid").set_index("gid")["season"].to_dict()
    nhl_tune["season"] = nhl_tune["gid"].map(gid_season_nhl)
    boc_toi_tune = run_bocpd_panel(nhl_tune, "pid", "gid", "date", "toi_prior", HAZARDS) if len(nhl_tune) else {h: pd.DataFrame() for h in HAZARDS}
    boc_pp_tune = run_bocpd_panel(nhl_tune, "pid", "gid", "date", "pp_toi_prior", HAZARDS) if len(nhl_tune) else {h: pd.DataFrame() for h in HAZARDS}
    nhl_haz = {}
    chosen_nhl = {}
    for fname, train_seasons, test_season in folds_nhl:
        scores, scores_pp = {}, {}
        for h in HAZARDS:
            dt = boc_toi_tune[h]
            if len(dt):
                msk = dt["gid"].map(gid_season_nhl).isin(train_seasons).to_numpy() & np.isfinite(dt["logscore"].to_numpy())
                scores[str(h)] = float(np.mean(dt["logscore"].to_numpy()[msk])) if msk.any() else -1e9
            else:
                scores[str(h)] = -1e9
            dp = boc_pp_tune[h]
            if len(dp):
                msk2 = dp["gid"].map(gid_season_nhl).isin(train_seasons).to_numpy() & np.isfinite(dp["logscore"].to_numpy())
                scores_pp[str(h)] = float(np.mean(dp["logscore"].to_numpy()[msk2])) if msk2.any() else -1e9
            else:
                scores_pp[str(h)] = -1e9
        best_toi = max(scores, key=lambda k: scores[k])
        best_pp = max(scores_pp, key=lambda k: scores_pp[k])
        chosen_nhl[fname] = (float(best_toi), float(best_pp))
        nhl_haz[fname] = {"train_seasons": train_seasons, "test_season": test_season,
                          "mean_train_logscore_toi": {k: r6(v) for k, v in scores.items()},
                          "chosen_hazard_toi": float(best_toi),
                          "mean_train_logscore_pp": {k: r6(v) for k, v in scores_pp.items()},
                          "chosen_hazard_pp": float(best_pp),
                          "tuning_player_sample": int(len(sample_pids_n))}
    toi_hs = sorted(set(v[0] for v in chosen_nhl.values()))
    pp_hs = sorted(set(v[1] for v in chosen_nhl.values()))
    boc_toi = run_bocpd_panel(nhl_sub, "pid", "gid", "date", "toi_prior", toi_hs)
    boc_pp = run_bocpd_panel(nhl_sub, "pid", "gid", "date", "pp_toi_prior", pp_hs)
    log("NHL BOCPD done", round(time.time() - t0, 1), "s")
    for src in (boc_toi, boc_pp):
        for h in src:
            src[h]["season"] = [game_season.get((p, g), None) for p, g in zip(src[h]["pid"], src[h]["gid"])]
    log("NHL hazard tuning", nhl_haz)

    nhl_feats_by_fold = {}
    for fname, train_seasons, test_season in folds_nhl:
        ht, hp = chosen_nhl[fname]
        d1 = boc_toi[ht][["pid", "gid", "seg_mu", "seg_len", "pchange_prev", "k_after", "change_flag"]].rename(
            columns={c: "toi_" + c for c in ["seg_mu", "seg_len", "pchange_prev", "k_after", "change_flag"]})
        d2 = boc_pp[hp][["pid", "gid", "seg_mu", "seg_len", "pchange_prev", "k_after", "change_flag"]].rename(
            columns={c: "pp_" + c for c in ["seg_mu", "seg_len", "pchange_prev", "k_after", "change_flag"]})
        base = nhlc.copy()
        tmp = base[["pid", "gid"]].merge(d1, on=["pid", "gid"], how="left").merge(d2, on=["pid", "gid"], how="left")
        for c in tmp.columns:
            if c not in ("pid", "gid"):
                base[c] = tmp[c].to_numpy()
        nhl_feats_by_fold[fname] = base
    audit["nhl_players_games_flagged_change"] = {
        "toi": {str(h): int(boc_toi[h]["change_flag"].sum()) for h in boc_toi},
        "pp": {str(h): int(boc_pp[h]["change_flag"].sum()) for h in boc_pp},
    }

    # ---------------- feature definitions
    def build_nba_features(df):
        d = df.copy()
        eps = 1e-6
        d["x_z_mean"] = d["z_mean"].astype(float)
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
        # BOCPD segment features
        seg_mu = d["b_seg_mu"].astype(float)
        seg_len = d["b_seg_len"].astype(float)
        pch = d["b_pchange_prev"].fillna(0).astype(float)
        kaf = d["b_k_after"].fillna(0).astype(float)
        min_mean = d["min_mean"].astype(float)
        min_sd = d["min_sd"].astype(float).clip(lower=1.0)
        ratio = (seg_mu / min_mean.clip(lower=1.0)).clip(0.3, 3.0)
        d["x_seg_shift"] = ((seg_mu - min_mean) / min_sd).fillna(0.0)
        d["x_seg_ratio"] = (ratio - 1.0).fillna(0.0)
        d["x_seg_len"] = np.log1p(seg_len.clip(lower=0).fillna(0.0))
        d["x_pchange"] = pch
        d["x_k_after"] = kaf
        d["x_seg_stat_adj"] = ((d["mean_stat"].astype(float) * ratio - d["mean_stat"].astype(float)) / d["sd_stat"].astype(float).clip(lower=1.0)).fillna(0.0)
        d["x_seg_mean_reset"] = (d["mean_stat"].astype(float) * ratio).fillna(d["mean_stat"].astype(float))
        d["x_seg_min_reset"] = seg_mu.fillna(min_mean)
        d["x_seg_z_mean"] = ((d["x_seg_mean_reset"] - d["line"].astype(float)) / d["sd_stat"].astype(float).clip(lower=1.0)).fillna(0.0)
        d["x_post5"] = ((kaf >= 1) & (kaf <= 5)).astype(float)
        d["stat_dummy_pts"] = (d["stat"] == "pts").astype(float)
        d["stat_dummy_reb"] = (d["stat"] == "reb").astype(float)
        d["stat_dummy_ast"] = (d["stat"] == "ast").astype(float)
        d["stat_dummy_tpm"] = (d["stat"] == "tpm").astype(float)
        return d

    def build_nhl_features(df):
        d = df.copy()
        d["x_line"] = d["line"].astype(float)
        d["x_toi_prior"] = d["toi_prior"].astype(float)
        d["x_toi_prior3"] = d["toi_prior3"].astype(float)
        d["x_pp_toi_prior"] = d["pp_toi_prior"].astype(float)
        d["x_pp_share_prior"] = d["pp_share_prior"].astype(float)
        d["x_toi_trend"] = d["toi_trend"].astype(float)
        d["x_pp_share_trend"] = d["pp_share_trend"].astype(float)
        d["x_pos_D"] = d["pos_D"].astype(float)
        d["x_home"] = d["home"].astype(float)
        d["x_rest"] = d["rest"].astype(float)
        d["x_b2b"] = d["b2b"].astype(float)
        d["x_close_ml"] = d["close_p_ml"].astype(float)
        d["x_close_tot"] = d["close_tot"].astype(float)
        d["x_opp_ga10"] = d["opp_team_ga10"].astype(float)
        d["x_opp_soga10"] = d["opp_team_sog_a10"].astype(float)
        d["x_point_rate"] = d["point_rate60_prior"].astype(float)
        d["x_point_rate3"] = d["point_rate60_prior3"].astype(float)
        d["x_sog_rate"] = d["sog_rate60_prior"].astype(float)
        d["x_sog_rate3"] = d["sog_rate60_prior3"].astype(float)
        d["x_n_prior"] = d["n_prior"].astype(float)
        # segment features
        seg_toi = d["toi_seg_mu"].astype(float)
        seg_pp = d["pp_seg_mu"].astype(float)
        toi_prior = d["toi_prior"].astype(float)
        ratio = (seg_toi / toi_prior.clip(lower=1.0)).clip(0.3, 3.0)
        d["x_toi_shift"] = ((seg_toi - toi_prior) / d["toi_prior3"].astype(float).clip(lower=1.0)).fillna(0.0)
        d["x_toi_ratio"] = (ratio - 1.0).fillna(0.0)
        d["x_seg_len_toi"] = np.log1p(d["toi_seg_len"].clip(lower=0).fillna(0.0))
        d["x_pchange_toi"] = d["toi_pchange_prev"].fillna(0.0).astype(float)
        d["x_k_after_toi"] = d["toi_k_after"].fillna(0.0).astype(float)
        d["x_pp_shift"] = ((seg_pp - d["pp_toi_prior"].astype(float)) / d["pp_toi_prior3"].astype(float).clip(lower=1.0)).fillna(0.0)
        d["x_seg_rate_point"] = (d["point_rate60_prior"].astype(float) * ratio).fillna(d["point_rate60_prior"].astype(float))
        d["x_seg_rate_sog"] = (d["sog_rate60_prior"].astype(float) * ratio).fillna(d["sog_rate60_prior"].astype(float))
        d["x_post5_toi"] = ((d["x_k_after_toi"] >= 1) & (d["x_k_after_toi"] <= 5)).astype(float)
        return d

    nba_f = build_nba_features(nba_feats)
    log("features built")

    # ---------------- variants
    BASE_NBA = ["x_z_mean", "x_sd", "x_cv", "x_min_mean", "x_min_sd", "x_pct_min24", "x_pct_min20",
                "x_rest_days", "x_b2b", "x_three_in_four", "x_rest_adv", "x_opp_b2b",
                "x_dvp_stat", "x_pace_game", "x_blowout_proxy", "x_starter_pf", "x_p_pf36",
                "stat_dummy_pts", "stat_dummy_reb", "stat_dummy_ast", "stat_dummy_tpm"]
    SEG_NBA = ["x_seg_shift", "x_seg_ratio", "x_seg_len", "x_pchange", "x_k_after",
               "x_seg_stat_adj", "x_seg_z_mean"]
    RESET_NBA = ["x_seg_mean_reset", "x_seg_min_reset", "x_seg_shift", "x_seg_ratio",
                 "x_seg_len", "x_pchange", "x_seg_z_mean", "x_seg_stat_adj"]
    GATE_NBA = SEG_NBA + ["x_post5"]

    BASE_NHL = ["x_line", "x_toi_prior", "x_toi_prior3", "x_pp_toi_prior", "x_pp_share_prior",
                "x_toi_trend", "x_pp_share_trend", "x_pos_D", "x_home", "x_rest", "x_b2b",
                "x_close_ml", "x_close_tot", "x_opp_ga10", "x_opp_soga10",
                "x_point_rate", "x_point_rate3", "x_sog_rate", "x_sog_rate3", "x_n_prior"]
    SEG_NHL = ["x_toi_shift", "x_toi_ratio", "x_seg_len_toi", "x_pchange_toi", "x_k_after_toi",
               "x_pp_shift", "x_seg_rate_point", "x_seg_rate_sog"]
    RESET_NHL = ["x_seg_rate_point", "x_seg_rate_sog", "x_toi_shift", "x_toi_ratio",
                 "x_seg_len_toi", "x_pchange_toi", "x_k_after_toi", "x_pp_shift"]

    variants_nba = {
        "market_only": None,   # p_model = fair market
        "baseline_rolling": BASE_NBA,
        "seg_full": BASE_NBA + SEG_NBA,
        "seg_reset": BASE_NBA + RESET_NBA,
        "seg_post_gate": BASE_NBA + GATE_NBA,
    }
    variants_nhl = {
        "market_only": None,
        "baseline_rolling": BASE_NHL,
        "seg_full": BASE_NHL + SEG_NHL,
        "seg_reset": BASE_NHL + RESET_NHL,
    }

    def prep_fit_cols(df, cols, train_mask):
        X = df[cols].astype(float).to_numpy()
        # median impute + missing indicators only for columns with missing
        med = np.nanmedian(X[train_mask], axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        miss = ~np.isfinite(X)
        X = np.where(miss, med[None, :], X)
        mu = X[train_mask].mean(axis=0)
        sd = X[train_mask].std(axis=0)
        sd = np.where(sd > 1e-8, sd, 1.0)
        return (X - mu) / sd

    def fit_predict_variant(df, train_mask, test_mask, cols, fair_col, lam=1.0):
        y = df["y_over"].astype(float).to_numpy()
        off = logit(df[fair_col].astype(float).to_numpy())
        if cols is None:
            p = sigmoid(off)
            return p[test_mask], p[test_mask], np.zeros(0)
        X = prep_fit_cols(df, cols, train_mask)
        Xtr = np.column_stack([np.ones(train_mask.sum()), X[train_mask]])
        Xte = np.column_stack([np.ones(test_mask.sum()), X[test_mask]])
        w = fit_logistic_offset(Xtr, y[train_mask], off[train_mask], lam=lam)
        p = sigmoid(off[test_mask] + Xte @ w)
        return p, p, w

    # ---------------- evaluate slices
    tests = []
    slice_results = {}
    preds_for_eval = {}  # (slice_name, variant) -> DataFrame canonical

    def eval_slice_nba(sname, df, train_mask, test_mask, fair_col="nv_over", price_col="best_po"):
        test_df = df.loc[test_mask].copy()
        y = test_df["y_over"].astype(float).to_numpy()
        fair = test_df[fair_col].astype(float).to_numpy()
        price_proxy = test_df[price_col].astype(float).to_numpy()
        out = {"n": int(len(test_df)), "fair_source": fair_col, "price_proxy_source": price_col,
               "market_brier_fair": float(np.mean(brier_rows(fair, y))),
               "market_logloss_fair": float(np.mean(ll_rows(fair, y))),
               "market_roi_proxy": summarize_roi(y, price_proxy, test_df["gid"].to_numpy(), test_df["date_et"].to_numpy()),
               "variants": {}}
        pred_store = {}
        for vname, cols in variants_nba.items():
            p_mod, _, w = fit_predict_variant(df, train_mask, test_mask, cols, fair_col)
            pred_store[vname] = p_mod
            b = float(np.mean(brier_rows(p_mod, y)))
            ll = float(np.mean(ll_rows(p_mod, y)))
            roi = summarize_roi(y, price_proxy, test_df["gid"].to_numpy(), test_df["date_et"].to_numpy())
            rec = {"brier": b, "logloss": ll, "n_coef": int(len(w)),
                   "roi_proxy": roi}
            rec["delta_brier_vs_market"] = summarize_mean_delta(
                brier_rows(p_mod, y) - brier_rows(fair, y), test_df["gid"].to_numpy(), test_df["date_et"].to_numpy())
            rec["delta_logloss_vs_market"] = summarize_mean_delta(
                ll_rows(p_mod, y) - ll_rows(fair, y), test_df["gid"].to_numpy(), test_df["date_et"].to_numpy())
            if vname != "baseline_rolling":
                pb = pred_store.get("baseline_rolling")
                if pb is not None:
                    rec["delta_brier_vs_baseline"] = summarize_mean_delta(
                        brier_rows(p_mod, y) - brier_rows(pb, y), test_df["gid"].to_numpy(), test_df["date_et"].to_numpy())
                    rec["delta_logloss_vs_baseline"] = summarize_mean_delta(
                        ll_rows(p_mod, y) - ll_rows(pb, y), test_df["gid"].to_numpy(), test_df["date_et"].to_numpy())
            out["variants"][vname] = rec
            # register tests
            for met, rec_k in [("brier", "delta_brier_vs_market"), ("logloss", "delta_logloss_vs_market")]:
                tests.append({"test": f"{sname}|{vname}|{met}_vs_market",
                              "slice": sname, "variant": vname, "metric": f"delta_{met}_vs_market",
                              "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
            if vname != "baseline_rolling" and "delta_brier_vs_baseline" in rec:
                for met, rec_k in [("brier", "delta_brier_vs_baseline"), ("logloss", "delta_logloss_vs_baseline")]:
                    tests.append({"test": f"{sname}|{vname}|{met}_vs_baseline",
                                  "slice": sname, "variant": vname, "metric": f"delta_{met}_vs_baseline",
                                  "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
            tests.append({"test": f"{sname}|{vname}|roi_proxy",
                          "slice": sname, "variant": vname, "metric": "roi_proxy",
                          "estimate": roi["roi_post_fee"], "p_value": roi["p_use"]})
            preds_for_eval[(sname, vname)] = pd.DataFrame({
                "outcome": y.astype(int), "date": test_df["date_et"].to_numpy(),
                "gid": test_df["gid"].to_numpy(),
                "p_market": price_proxy, "p_model": p_mod,
                "p_fair": fair, "split": "test", "stat": test_df["stat"].to_numpy(),
            })
        return out, pred_store, test_df

    def eval_slice_nhl(sname, df, train_mask, test_mask, fair_col="market_p", price_col="price_over"):
        test_df = df.loc[test_mask].copy()
        y = test_df["y_over"].astype(float).to_numpy()
        fair = test_df[fair_col].astype(float).to_numpy()
        price_proxy = test_df[price_col].astype(float).to_numpy()
        out = {"n": int(len(test_df)), "fair_source": fair_col, "price_proxy_source": price_col,
               "market_brier_fair": float(np.mean(brier_rows(fair, y))),
               "market_logloss_fair": float(np.mean(ll_rows(fair, y))),
               "market_roi_proxy": summarize_roi(y, price_proxy, test_df["gid"].to_numpy(), test_df["date"].to_numpy()),
               "variants": {}}
        pred_store = {}
        for vname, cols in variants_nhl.items():
            p_mod, _, w = fit_predict_variant(df, train_mask, test_mask, cols, fair_col)
            pred_store[vname] = p_mod
            b = float(np.mean(brier_rows(p_mod, y)))
            ll = float(np.mean(ll_rows(p_mod, y)))
            roi = summarize_roi(y, price_proxy, test_df["gid"].to_numpy(), test_df["date"].to_numpy())
            rec = {"brier": b, "logloss": ll, "n_coef": int(len(w)), "roi_proxy": roi}
            rec["delta_brier_vs_market"] = summarize_mean_delta(
                brier_rows(p_mod, y) - brier_rows(fair, y), test_df["gid"].to_numpy(), test_df["date"].to_numpy())
            rec["delta_logloss_vs_market"] = summarize_mean_delta(
                ll_rows(p_mod, y) - ll_rows(fair, y), test_df["gid"].to_numpy(), test_df["date"].to_numpy())
            if vname != "baseline_rolling":
                pb = pred_store.get("baseline_rolling")
                if pb is not None:
                    rec["delta_brier_vs_baseline"] = summarize_mean_delta(
                        brier_rows(p_mod, y) - brier_rows(pb, y), test_df["gid"].to_numpy(), test_df["date"].to_numpy())
                    rec["delta_logloss_vs_baseline"] = summarize_mean_delta(
                        ll_rows(p_mod, y) - ll_rows(pb, y), test_df["gid"].to_numpy(), test_df["date"].to_numpy())
            out["variants"][vname] = rec
            for met, rec_k in [("brier", "delta_brier_vs_market"), ("logloss", "delta_logloss_vs_market")]:
                tests.append({"test": f"{sname}|{vname}|{met}_vs_market",
                              "slice": sname, "variant": vname, "metric": f"delta_{met}_vs_market",
                              "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
            if vname != "baseline_rolling" and "delta_brier_vs_baseline" in rec:
                for met, rec_k in [("brier", "delta_brier_vs_baseline"), ("logloss", "delta_logloss_vs_baseline")]:
                    tests.append({"test": f"{sname}|{vname}|{met}_vs_baseline",
                                  "slice": sname, "variant": vname, "metric": f"delta_{met}_vs_baseline",
                                  "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
            tests.append({"test": f"{sname}|{vname}|roi_proxy",
                          "slice": sname, "variant": vname, "metric": "roi_proxy",
                          "estimate": roi["roi_post_fee"], "p_value": roi["p_use"]})
            preds_for_eval[(sname, vname)] = pd.DataFrame({
                "outcome": y.astype(int), "date": test_df["date"].to_numpy(),
                "gid": test_df["gid"].to_numpy(),
                "p_market": price_proxy, "p_model": p_mod,
                "p_fair": fair, "split": "test", "stat": test_df["stat"].to_numpy(),
            })
        return out, pred_store, test_df

    # NBA: y_over, sample restricted to rows with required features
    nba_f["y_over"] = nba_f["over"].astype(float)
    nba_f["line"] = nba_f["line"].astype(float)
    # require basic pregame features
    req_nba = ["mean_stat", "min_mean", "min_sd", "sd_stat", "line", "nv_over", "best_po", "z_mean"]
    nba_f = nba_f.dropna(subset=req_nba).copy()
    log("NBA rows with complete features", len(nba_f))
    # fold masks aligned to nba_f index
    for fname, train_seasons, test_season in folds_nba:
        trm = nba_f["season"].isin(train_seasons).to_numpy()
        tem = (nba_f["season"] == test_season).to_numpy()
        sname = f"nba_{fname}"
        log(sname, "train", int(trm.sum()), "test", int(tem.sum()))
        out, _, _ = eval_slice_nba(sname, nba_f, trm, tem)
        slice_results[sname] = out
    # pooled OOS = both test seasons using per-fold hazard features already attached
    trm = np.zeros(len(nba_f), dtype=bool)
    tem = nba_f["season"].isin(["2024-25", "2025-26"]).to_numpy()
    # For pooled fit: train on all pre-2024-25? Pooled prediction uses F1 model for 2024-25 and F2 model for 2025-26.
    # Evaluate pooled by stacking per-fold OOS predictions so no test season is in its own training.
    pooled_preds_nba = {}
    y_all = nba_f.loc[tem, "y_over"].to_numpy()
    fair_all = nba_f.loc[tem, "nv_over"].astype(float).to_numpy()
    price_all = nba_f.loc[tem, "best_po"].astype(float).to_numpy()
    gid_all = nba_f.loc[tem, "gid"].to_numpy()
    date_all = nba_f.loc[tem, "date_et"].to_numpy()
    per_fold_p = {}
    for fname, train_seasons, test_season in folds_nba:
        trm_f = nba_f["season"].isin(train_seasons).to_numpy()
        tem_f = (nba_f["season"] == test_season).to_numpy()
        for vname, cols in variants_nba.items():
            p_f, _, _ = fit_predict_variant(nba_f, trm_f, tem_f, cols, "nv_over")
            per_fold_p.setdefault(vname, {})[test_season] = pd.Series(p_f, index=nba_f.index[tem_f])
    out_pool = {"n": int(tem.sum()), "fair_source": "nv_over", "price_proxy_source": "best_po",
                "market_brier_fair": float(np.mean(brier_rows(fair_all, y_all))),
                "market_logloss_fair": float(np.mean(ll_rows(fair_all, y_all))),
                "market_roi_proxy": summarize_roi(y_all, price_all, gid_all, date_all),
                "variants": {}}
    stack_store = {}
    for vname in variants_nba:
        p_mod = pd.concat([per_fold_p[vname]["2024-25"], per_fold_p[vname]["2025-26"]]).reindex(nba_f.index[tem]).to_numpy()
        stack_store[vname] = p_mod
        b = float(np.mean(brier_rows(p_mod, y_all)))
        ll = float(np.mean(ll_rows(p_mod, y_all)))
        roi = summarize_roi(y_all, price_all, gid_all, date_all)
        rec = {"brier": b, "logloss": ll, "roi_proxy": roi}
        rec["delta_brier_vs_market"] = summarize_mean_delta(
            brier_rows(p_mod, y_all) - brier_rows(fair_all, y_all), gid_all, date_all)
        rec["delta_logloss_vs_market"] = summarize_mean_delta(
            ll_rows(p_mod, y_all) - ll_rows(fair_all, y_all), gid_all, date_all)
        if vname != "baseline_rolling":
            pb = stack_store.get("baseline_rolling")
            if pb is not None:
                rec["delta_brier_vs_baseline"] = summarize_mean_delta(
                    brier_rows(p_mod, y_all) - brier_rows(pb, y_all), gid_all, date_all)
                rec["delta_logloss_vs_baseline"] = summarize_mean_delta(
                    ll_rows(p_mod, y_all) - ll_rows(pb, y_all), gid_all, date_all)
        out_pool["variants"][vname] = rec
        for met, rec_k in [("brier", "delta_brier_vs_market"), ("logloss", "delta_logloss_vs_market")]:
            tests.append({"test": f"nba_pooled|{vname}|{met}_vs_market", "slice": "nba_pooled",
                          "variant": vname, "metric": f"delta_{met}_vs_market",
                          "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
        if vname != "baseline_rolling" and "delta_brier_vs_baseline" in rec:
            for met, rec_k in [("brier", "delta_brier_vs_baseline"), ("logloss", "delta_logloss_vs_baseline")]:
                tests.append({"test": f"nba_pooled|{vname}|{met}_vs_baseline", "slice": "nba_pooled",
                              "variant": vname, "metric": f"delta_{met}_vs_baseline",
                              "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
        tests.append({"test": f"nba_pooled|{vname}|roi_proxy", "slice": "nba_pooled",
                      "variant": vname, "metric": "roi_proxy",
                      "estimate": roi["roi_post_fee"], "p_value": roi["p_use"]})
        preds_for_eval[("nba_pooled", vname)] = pd.DataFrame({
            "outcome": y_all.astype(int), "date": date_all, "gid": gid_all,
            "p_market": price_all, "p_model": p_mod, "p_fair": fair_all,
            "split": "test", "stat": nba_f.loc[tem, "stat"].to_numpy(),
        })
    slice_results["nba_pooled"] = out_pool
    log("NBA results done", round(time.time() - t0, 1), "s")

    # ---------------- NHL: over side (y column is over indicator)
    req_nhl = ["line", "y", "market_p", "price_over", "toi_prior", "toi_prior3", "pp_toi_prior",
               "pp_share_prior", "close_p_ml", "close_tot", "n_prior", "point_rate60_prior",
               "sog_rate60_prior", "toi_seg_mu", "pp_seg_mu"]
    nhlc_by_fold = {}
    for fname, _, _ in folds_nhl:
        d = build_nhl_features(nhl_feats_by_fold[fname])
        d["y_over"] = d["y"].astype(float)
        d = d.dropna(subset=req_nhl).copy()
        nhlc_by_fold[fname] = d
    nhlc_f = nhlc_by_fold[folds_nhl[-1][0]]
    log("NHL rows with complete features", len(nhlc_f))
    for fname, train_seasons, test_season in folds_nhl:
        df_fold = nhlc_by_fold[fname]
        trm = df_fold["season"].isin(train_seasons).to_numpy()
        tem = (df_fold["season"] == test_season).to_numpy()
        if tem.sum() == 0:
            continue
        sname = f"nhl_{fname}"
        log(sname, "train", int(trm.sum()), "test", int(tem.sum()))
        out, _, _ = eval_slice_nhl(sname, df_fold, trm, tem)
        slice_results[sname] = out
    tem_nhl = nhlc_f["season"].isin(["2024-25", "2025-26", "2026-27"]).to_numpy()
    y_all = nhlc_f.loc[tem_nhl, "y_over"].to_numpy()
    fair_all = nhlc_f.loc[tem_nhl, "market_p"].astype(float).to_numpy()
    price_all = nhlc_f.loc[tem_nhl, "price_over"].astype(float).to_numpy()
    gid_all = nhlc_f.loc[tem_nhl, "gid"].to_numpy()
    date_all = nhlc_f.loc[tem_nhl, "date"].to_numpy()
    per_fold_p = {}
    for fname, train_seasons, test_season in folds_nhl:
        df_fold = nhlc_by_fold[fname]
        trm_f = df_fold["season"].isin(train_seasons).to_numpy()
        tem_f = (df_fold["season"] == test_season).to_numpy()
        if tem_f.sum() == 0:
            continue
        for vname, cols in variants_nhl.items():
            p_f, _, _ = fit_predict_variant(df_fold, trm_f, tem_f, cols, "market_p")
            per_fold_p.setdefault(vname, {})[test_season] = pd.Series(p_f, index=df_fold.index[tem_f])
    out_pool = {"n": int(tem_nhl.sum()), "fair_source": "market_p", "price_proxy_source": "price_over",
                "market_brier_fair": float(np.mean(brier_rows(fair_all, y_all))),
                "market_logloss_fair": float(np.mean(ll_rows(fair_all, y_all))),
                "market_roi_proxy": summarize_roi(y_all, price_all, gid_all, date_all),
                "variants": {}}
    stack_store = {}
    for vname in variants_nhl:
        p_mod = pd.concat([per_fold_p[vname][s] for s in ["2024-25", "2025-26", "2026-27"] if s in per_fold_p[vname]]).reindex(nhlc_f.index[tem_nhl]).to_numpy()
        stack_store[vname] = p_mod
        b = float(np.mean(brier_rows(p_mod, y_all)))
        ll = float(np.mean(ll_rows(p_mod, y_all)))
        roi = summarize_roi(y_all, price_all, gid_all, date_all)
        rec = {"brier": b, "logloss": ll, "roi_proxy": roi}
        rec["delta_brier_vs_market"] = summarize_mean_delta(
            brier_rows(p_mod, y_all) - brier_rows(fair_all, y_all), gid_all, date_all)
        rec["delta_logloss_vs_market"] = summarize_mean_delta(
            ll_rows(p_mod, y_all) - ll_rows(fair_all, y_all), gid_all, date_all)
        if vname != "baseline_rolling":
            pb = stack_store.get("baseline_rolling")
            if pb is not None:
                rec["delta_brier_vs_baseline"] = summarize_mean_delta(
                    brier_rows(p_mod, y_all) - brier_rows(pb, y_all), gid_all, date_all)
                rec["delta_logloss_vs_baseline"] = summarize_mean_delta(
                    ll_rows(p_mod, y_all) - ll_rows(pb, y_all), gid_all, date_all)
        out_pool["variants"][vname] = rec
        for met, rec_k in [("brier", "delta_brier_vs_market"), ("logloss", "delta_logloss_vs_market")]:
            tests.append({"test": f"nhl_pooled|{vname}|{met}_vs_market", "slice": "nhl_pooled",
                          "variant": vname, "metric": f"delta_{met}_vs_market",
                          "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
        if vname != "baseline_rolling" and "delta_brier_vs_baseline" in rec:
            for met, rec_k in [("brier", "delta_brier_vs_baseline"), ("logloss", "delta_logloss_vs_baseline")]:
                tests.append({"test": f"nhl_pooled|{vname}|{met}_vs_baseline", "slice": "nhl_pooled",
                              "variant": vname, "metric": f"delta_{met}_vs_baseline",
                              "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
        tests.append({"test": f"nhl_pooled|{vname}|roi_proxy", "slice": "nhl_pooled",
                      "variant": vname, "metric": "roi_proxy",
                      "estimate": roi["roi_post_fee"], "p_value": roi["p_use"]})
        preds_for_eval[("nhl_pooled", vname)] = pd.DataFrame({
            "outcome": y_all.astype(int), "date": date_all, "gid": gid_all,
            "p_market": price_all, "p_model": p_mod, "p_fair": fair_all,
            "split": "test", "stat": nhlc_f.loc[tem_nhl, "stat"].to_numpy(),
        })
    slice_results["nhl_pooled"] = out_pool
    log("NHL results done", round(time.time() - t0, 1), "s")

    # ---------------- event study (NBA, all OOS test seasons; strictly online features)
    # residual = outcome - probability; market residual vs fair; model residual baseline vs seg_full
    ev_df = nba_f.loc[nba_f["season"].isin(["2024-25", "2025-26"])].copy()
    # get baseline and seg_full pooled predictions aligned
    ev_preds = {}
    for vname in ["baseline_rolling", "seg_full"]:
        # refit per fold to align to nba_f index
        parts = []
        for fname, train_seasons, test_season in folds_nba:
            trm_f = nba_f["season"].isin(train_seasons).to_numpy()
            tem_f = (nba_f["season"] == test_season).to_numpy()
            p_f, _, _ = fit_predict_variant(nba_f, trm_f, tem_f, variants_nba[vname], "nv_over")
            parts.append(pd.Series(p_f, index=nba_f.index[tem_f]))
        ev_preds[vname] = pd.concat(parts).reindex(ev_df.index).to_numpy()
    ev_df["p_base"] = ev_preds["baseline_rolling"]
    ev_df["p_seg"] = ev_preds["seg_full"]
    ev_df["y"] = ev_df["y_over"].astype(float)
    ev_df["res_market"] = ev_df["y"] - ev_df["nv_over"].astype(float)
    ev_df["res_base"] = ev_df["y"] - ev_df["p_base"]
    ev_df["res_seg"] = ev_df["y"] - ev_df["p_seg"]
    ev_df["k"] = ev_df["b_k_after"].fillna(0).astype(int)
    event = {"k_table": {}, "flagged_change_games": int((ev_df["b_change_flag"] == 1).sum()),
             "n_rows_post_change_k1_10": int(((ev_df["k"] >= 1) & (ev_df["k"] <= 10)).sum())}
    for k in range(1, 11):
        sub = ev_df[ev_df["k"] == k]
        if len(sub) < 10:
            event["k_table"][str(k)] = {"n": int(len(sub))}
            continue
        mm = summarize_mean_delta(sub["res_market"].to_numpy(), sub["gid"].to_numpy(), sub["date_et"].to_numpy())
        mb = summarize_mean_delta((sub["res_base"] ** 2 - sub["res_seg"] ** 2).to_numpy(),
                                  sub["gid"].to_numpy(), sub["date_et"].to_numpy())
        # absolute residual comparison (lower better for seg)
        absd = summarize_mean_delta(np.abs(sub["res_base"]).to_numpy() - np.abs(sub["res_seg"]).to_numpy(),
                                    sub["gid"].to_numpy(), sub["date_et"].to_numpy())
        event["k_table"][str(k)] = {"n": int(len(sub)),
                                    "mean_market_residual": mm,
                                    "mean_sq_err_base_minus_seg": mb,
                                    "mean_abs_err_base_minus_seg": absd,
                                    "mean_res_base": float(sub["res_base"].mean()),
                                    "mean_res_seg": float(sub["res_seg"].mean())}
        tests.append({"test": f"event|k{k}|market_residual", "slice": "nba_event",
                      "variant": "market_only", "metric": "mean_market_residual",
                      "estimate": mm["delta"], "p_value": mm["p_use"]})
        tests.append({"test": f"event|k{k}|abs_err_base_minus_seg", "slice": "nba_event",
                      "variant": "seg_full", "metric": "mean_abs_err_base_minus_seg",
                      "estimate": absd["delta"], "p_value": absd["p_use"]})
    # lag-1 residual autocorrelation within first 5 games after flagged change, per player
    def autocorr_pairs(df, col):
        df = df[(df["k"] >= 1) & (df["k"] <= 5)].sort_values(["pid", "date_et", "gid"])
        xs, ys, gids, dates = [], [], [], []
        for pid, grp in df.groupby("pid"):
            vals = grp[col].to_numpy()
            if len(vals) < 2:
                continue
            for i in range(1, len(vals)):
                # only pairs in same post-change window? approximate consecutive within window
                xs.append(vals[i - 1]); ys.append(vals[i])
                gids.append(grp["gid"].to_numpy()[i]); dates.append(grp["date_et"].to_numpy()[i])
        if len(xs) < 5:
            return {"n_pairs": int(len(xs)), "autocorr": None}
        xs = np.asarray(xs); ys = np.asarray(ys)
        ac = float(np.corrcoef(xs, ys)[0, 1])
        # cluster bootstrap on pair products/standardized
        prod = (xs - xs.mean()) * (ys - ys.mean())
        boot = boot_cluster_mean(prod / (xs.std() * ys.std() + 1e-12), gids, B=BOOT_B, seed=SEED + 9)
        ci = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
        return {"n_pairs": int(len(xs)), "autocorr": ac, "ci95_game": ci}
    ac_base = autocorr_pairs(ev_df, "res_base")
    ac_seg = autocorr_pairs(ev_df, "res_seg")
    # paired difference via bootstrap on per-pair squared/standardized? report difference of point autocorr and bootstrap of difference
    event["autocorr_first5"] = {"baseline_rolling": ac_base, "seg_full": ac_seg,
                                "diff_seg_minus_base": (ac_seg["autocorr"] - ac_base["autocorr"])
                                if (ac_seg["autocorr"] is not None and ac_base["autocorr"] is not None) else None}
    # bootstrap p for autocorr difference: resample players among pairs
    df5 = ev_df[(ev_df["k"] >= 1) & (ev_df["k"] <= 5)].sort_values(["pid", "date_et", "gid"])
    pair_rows = []
    for pid, grp in df5.groupby("pid"):
        vb = grp["res_base"].to_numpy(); vs = grp["res_seg"].to_numpy()
        if len(vb) < 2:
            continue
        for i in range(1, len(vb)):
            pair_rows.append((pid, vb[i - 1] * vb[i], vs[i - 1] * vs[i]))
    if len(pair_rows) >= 10:
        pr = pd.DataFrame(pair_rows, columns=["pid", "pb", "ps"])
        codes, uniq = pd.factorize(pr["pid"])
        C = len(uniq)
        sb = np.bincount(codes, weights=pr["pb"].to_numpy(), minlength=C)
        ss = np.bincount(codes, weights=pr["ps"].to_numpy(), minlength=C)
        rng = np.random.default_rng(SEED + 11)
        idx = rng.integers(0, C, size=(BOOT_B, C))
        diff_b = np.empty(BOOT_B)
        for bi in range(BOOT_B):
            ii = idx[bi]
            # normalize by overall variance of residuals? use raw product diff; sign comparable
            diff_b[bi] = ss[ii].sum() - sb[ii].sum()
        lo, hi = np.percentile(diff_b, [2.5, 97.5])
        p_ac = float((np.sum(diff_b >= 0) + 1) / (BOOT_B + 1)) if np.mean(diff_b) < 0 else float((np.sum(diff_b <= 0) + 1) / (BOOT_B + 1))
        event["autocorr_first5"]["product_diff_seg_minus_base"] = {
            "mean_prod_diff": float(np.mean(pr["ps"] - pr["pb"])),
            "ci95_player": [float(lo), float(hi)], "p_two_sided": min(1.0, 2 * p_ac),
            "n_pairs": int(len(pr))}
        tests.append({"test": "event|autocorr_first5|product_diff", "slice": "nba_event",
                      "variant": "seg_full", "metric": "autocorr_product_diff_seg_minus_base",
                      "estimate": float(np.mean(pr["ps"] - pr["pb"])),
                      "p_value": min(1.0, 2 * p_ac)})
    log("event study done", round(time.time() - t0, 1), "s")

    # ---------------- Dec 2026 real-ask forward sanity check (NBA main markets, YES side)
    fw = pd.read_parquet(os.path.join(BASE, "fs_parlay_forward_legs.parquet"))
    audit["files"]["fs_parlay_forward_legs.parquet"] = {
        "rows_loaded": int(len(fw)),
        "by_sport_season": fw.groupby(["sport", "season"]).size().to_dict(),
        "date_min": str(fw["date"].min()), "date_max": str(fw["date"].max()),
    }
    fwn = fw[(fw["sport"] == "NBA") & (fw["side"] == "YES") &
             (fw["market"].isin(["points", "rebounds", "assists", "threes"]))].copy()
    fwn["date"] = fwn["date"].astype(str)
    fwn = fwn[~fwn["date"].isin(EXCL_DATES)].copy()
    fwn["stat"] = fwn["market"].map({"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"})
    fwn["y_over"] = fwn["hit"].astype(float)
    # map player name -> last historical row state (2025-26 end)
    nba_f["pid"] = nba_f["pid"].astype(int)
    name_map = (nba_f.dropna(subset=["player"])
                .assign(k=lambda d: d["player"].str.lower())
                .sort_values(["date_et", "gid"])
                .drop_duplicates("k", keep="last")
                .set_index("k"))
    fwn["k"] = fwn["entity"].str.lower()
    matched = fwn[fwn["k"].isin(name_map.index)].copy()
    # attach last historical feature row per player name (no 2026-27 minute history available)
    last_state = name_map.loc[matched["k"].unique()].reset_index()
    state_cols = ["k", "pid", "mean_stat", "sd_stat", "cv", "min_mean", "min_sd", "z_mean",
                  "pct_min24", "pct_min20", "rest_days", "b2b", "three_in_four", "rest_adv",
                  "opp_b2b", "dvp_stat", "pace_game", "blowout_proxy", "starter_pf", "p_pf36"] \
        if "dvp_stat" in last_state.columns else None
    # need per-stat last state: build last row per (k, stat)
    last_by_stat = (nba_f.dropna(subset=["player"])
                    .assign(k=lambda d: d["player"].str.lower())
                    .sort_values(["date_et", "gid"])
                    .drop_duplicates(["k", "stat"], keep="last"))
    keep_cols = ["k", "stat", "b_seg_mu", "b_seg_len", "b_pchange_prev", "b_k_after",
                 "mean_stat", "sd_stat", "cv", "min_mean", "min_sd", "z_mean",
                 "pct_min24", "pct_min20", "rest_days", "b2b", "three_in_four", "rest_adv",
                 "opp_b2b", "dvp_stat", "pace_game", "blowout_proxy", "starter_pf", "p_pf36"]
    last_by_stat = last_by_stat[keep_cols].copy()
    fwd = matched.merge(last_by_stat, on=["k", "stat"], how="left", suffixes=("", "_h"))
    # align columns used by feature builder: rename historical stat feature cols already same names
    fwd["line"] = fwd["line"].astype(float)
    fwd["nv_over"] = fwd["fair"].astype(float)
    fwd["price_over"] = fwd["ask"].astype(float)
    fwd["over"] = fwd["y_over"]
    # fill stat-specific historical mean_stat etc: last_by_stat merged; ensure no suffix conflict
    fwd["x_z_mean"] = fwd["z_mean"]
    fwd["x_sd"] = fwd["sd_stat"]
    fwd["x_cv"] = fwd["cv"]
    fwd["x_min_mean"] = fwd["min_mean"]
    fwd["x_min_sd"] = fwd["min_sd"]
    fwd["x_pct_min24"] = fwd["pct_min24"]
    fwd["x_pct_min20"] = fwd["pct_min20"]
    fwd["x_rest_days"] = fwd["rest_days"]
    fwd["x_b2b"] = fwd["b2b"]
    fwd["x_three_in_four"] = fwd["three_in_four"]
    fwd["x_rest_adv"] = fwd["rest_adv"]
    fwd["x_opp_b2b"] = fwd["opp_b2b"]
    fwd["x_dvp_stat"] = fwd["dvp_stat"]
    fwd["x_pace_game"] = fwd["pace_game"]
    fwd["x_blowout_proxy"] = fwd["blowout_proxy"]
    fwd["x_starter_pf"] = fwd["starter_pf"]
    fwd["x_p_pf36"] = fwd["p_pf36"]
    fwd["stat_dummy_pts"] = (fwd["stat"] == "pts").astype(float)
    fwd["stat_dummy_reb"] = (fwd["stat"] == "reb").astype(float)
    fwd["stat_dummy_ast"] = (fwd["stat"] == "ast").astype(float)
    fwd["stat_dummy_tpm"] = (fwd["stat"] == "tpm").astype(float)
    # segment features from last known state
    seg_mu = fwd["b_seg_mu"].astype(float)
    seg_len = fwd["b_seg_len"].astype(float)
    pch = fwd["b_pchange_prev"].fillna(0).astype(float)
    kaf = fwd["b_k_after"].fillna(0).astype(float)
    min_mean = fwd["min_mean"].astype(float)
    min_sd = fwd["min_sd"].astype(float).clip(lower=1.0)
    ratio = (seg_mu / min_mean.clip(lower=1.0)).clip(0.3, 3.0)
    fwd["x_seg_shift"] = ((seg_mu - min_mean) / min_sd).fillna(0.0)
    fwd["x_seg_ratio"] = (ratio - 1.0).fillna(0.0)
    fwd["x_seg_len"] = np.log1p(seg_len.clip(lower=0).fillna(0.0))
    fwd["x_pchange"] = pch
    fwd["x_k_after"] = kaf
    fwd["x_seg_stat_adj"] = ((fwd["mean_stat"].astype(float) * ratio - fwd["mean_stat"].astype(float)) / fwd["sd_stat"].astype(float).clip(lower=1.0)).fillna(0.0)
    fwd["x_seg_mean_reset"] = (fwd["mean_stat"].astype(float) * ratio).fillna(fwd["mean_stat"].astype(float))
    fwd["x_seg_min_reset"] = seg_mu.fillna(min_mean)
    fwd["x_seg_z_mean"] = ((fwd["x_seg_mean_reset"] - fwd["line"].astype(float)) / fwd["sd_stat"].astype(float).clip(lower=1.0)).fillna(0.0)
    fwd["x_post5"] = ((kaf >= 1) & (kaf <= 5)).astype(float)
    fwd = fwd.dropna(subset=["mean_stat", "sd_stat", "min_mean", "min_sd", "dvp_stat",
                             "line", "fair", "ask", "b_seg_mu"])
    fwd_out = {"n": int(len(fwd)), "price": "kalshi_ask (real executable ask, YES side only)",
               "matching": "player name -> last 2025-26 state (no 2026-27 NBA minute history in shared inputs)",
               "market_brier_fair": float(np.mean(brier_rows(fwd["fair"].to_numpy(), fwd["hit"].to_numpy()))),
               "market_roi_real_ask": summarize_roi(fwd["hit"].to_numpy(), fwd["ask"].to_numpy(),
                                                    fwd["gid"].astype(str).to_numpy(), fwd["date"].to_numpy()),
               "variants": {}}
    full_trm = np.ones(len(nba_f), dtype=bool)
    for vname, cols in variants_nba.items():
        if cols is None:
            p_mod = sigmoid(logit(fwd["fair"].to_numpy()))
        else:
            Xtr = prep_fit_cols(nba_f, cols, full_trm)
            Xtr = np.column_stack([np.ones(len(nba_f)), Xtr])
            ytr = nba_f["y_over"].astype(float).to_numpy()
            off_tr = logit(nba_f["nv_over"].astype(float).to_numpy())
            w = fit_logistic_offset(Xtr, ytr, off_tr, lam=1.0)
            # transform fwd using train mean/sd: recompute with same prep
            Xall = nba_f[cols].astype(float).to_numpy()
            med = np.nanmedian(Xall, axis=0); med = np.where(np.isfinite(med), med, 0)
            Xall = np.where(~np.isfinite(Xall), med[None, :], Xall)
            mu = Xall.mean(axis=0); sd = Xall.std(axis=0); sd = np.where(sd > 1e-8, sd, 1.0)
            Xf = fwd[cols].astype(float).to_numpy()
            Xf = np.where(~np.isfinite(Xf), med[None, :], Xf)
            Xf = (Xf - mu) / sd
            Xte = np.column_stack([np.ones(len(fwd)), Xf])
            p_mod = sigmoid(logit(fwd["fair"].astype(float).to_numpy()) + Xte @ w)
        fwd["p_" + vname] = p_mod
        y = fwd["hit"].to_numpy().astype(float)
        fair = fwd["fair"].to_numpy().astype(float)
        ask = fwd["ask"].to_numpy().astype(float)
        roi = summarize_roi(y, ask, fwd["gid"].astype(str).to_numpy(), fwd["date"].to_numpy())
        rec = {"brier": float(np.mean(brier_rows(p_mod, y))),
               "logloss": float(np.mean(ll_rows(p_mod, y))),
               "roi_real_ask": roi,
               "delta_brier_vs_market": summarize_mean_delta(
                   brier_rows(p_mod, y) - brier_rows(fair, y),
                   fwd["gid"].astype(str).to_numpy(), fwd["date"].to_numpy())}
        if vname != "baseline_rolling":
            pb = fwd.get("p_baseline_rolling")
            if pb is not None:
                rec["delta_brier_vs_baseline"] = summarize_mean_delta(
                    brier_rows(p_mod, y) - brier_rows(pb.to_numpy(), y),
                    fwd["gid"].astype(str).to_numpy(), fwd["date"].to_numpy())
        fwd_out["variants"][vname] = rec
        for met, rec_k in [("brier", "delta_brier_vs_market")]:
            tests.append({"test": f"nba_forward_dec2026|{vname}|{met}_vs_market", "slice": "nba_forward_dec2026",
                          "variant": vname, "metric": f"delta_{met}_vs_market",
                          "estimate": rec[rec_k]["delta"], "p_value": rec[rec_k]["p_use"]})
        if vname != "baseline_rolling" and "delta_brier_vs_baseline" in rec:
            tests.append({"test": f"nba_forward_dec2026|{vname}|brier_vs_baseline",
                          "slice": "nba_forward_dec2026", "variant": vname,
                          "metric": "delta_brier_vs_baseline",
                          "estimate": rec["delta_brier_vs_baseline"]["delta"],
                          "p_value": rec["delta_brier_vs_baseline"]["p_use"]})
        tests.append({"test": f"nba_forward_dec2026|{vname}|roi_real_ask",
                      "slice": "nba_forward_dec2026", "variant": vname, "metric": "roi_real_ask",
                      "estimate": roi["roi_post_fee"], "p_value": roi["p_use"]})
        preds_for_eval[("nba_forward_dec2026", vname)] = pd.DataFrame({
            "outcome": y.astype(int), "date": fwd["date"].to_numpy(),
            "gid": fwd["gid"].astype(str).to_numpy(),
            "p_market": ask, "p_model": p_mod, "p_fair": fair,
            "split": "forward", "stat": fwd["stat"].to_numpy(),
        })
    slice_results["nba_forward_dec2026"] = fwd_out
    log("forward sanity done", round(time.time() - t0, 1), "s")

    # ---------------- multiplicity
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

    # headline slice: NBA pooled OOS seg_full canonical preds saved to required path
    headline_preds_path = os.path.join(BASE, "fbq067_bocpd_role_change_persistence_gate_preds.csv")
    head_df = preds_for_eval[("nba_pooled", "seg_full")].copy()
    head_df.to_csv(headline_preds_path, index=False)

    # ---------------- run frozen_evaluator eval for every variant/slice, save compact outputs
    eval_dir = os.path.join(WORK, "evals")
    os.makedirs(eval_dir, exist_ok=True)
    eval_summary = {}
    tmp_csv = os.path.join(WORK, "_tmp_preds.csv")
    for (sname, vname), pdf in preds_for_eval.items():
        pdf.to_csv(tmp_csv, index=False)
        vid = f"{sname}__{vname}"
        out_json = os.path.join(eval_dir, vid + ".json")
        cmd = [sys.executable, os.path.join(BASE, "frozen_evaluator.py"), "eval",
               "--preds", tmp_csv, "--study-id", STUDY, "--variant-id", vid,
               "--stake", "contract", "--status", "keep" if (sname == "nba_pooled" and vname == "seg_full") else "discard",
               "--bootstrap", "1000", "--out", out_json]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            log("frozen evaluator FAIL", vid, r.returncode, r.stdout[:300], r.stderr[:300])
            eval_summary[vid] = {"status": "FAIL", "exit": r.returncode}
        else:
            with open(out_json) as f:
                obj = json.load(f)
            m = obj["metrics"]
            eval_summary[vid] = {k: m.get(k) for k in
                                 ["n", "brier", "log_loss", "brier_market", "brier_skill_vs_market",
                                  "roi_post_fee", "roi_pre_fee", "roi_one_contract_post_fee",
                                  "roi_post_fee_boot95_row", "roi_post_fee_boot95_cluster",
                                  "hit_rate", "n_clusters"]}
    if os.path.exists(tmp_csv):
        os.remove(tmp_csv)
    log("frozen evaluator evals done", len(eval_summary), round(time.time() - t0, 1), "s")

    # ---------------- verdict logic
    # EDGE only if executable-price (forward real ask) ROI >0 with both clustered CIs >0, n>=50, BH q<=0.05;
    # historical proxy ROI alone can never earn EDGE.
    head_rec = slice_results["nba_pooled"]["variants"].get("seg_full", {})
    head_ddelta = head_rec.get("delta_brier_vs_baseline", {})
    head_dmarket = head_rec.get("delta_brier_vs_market", {})
    # deployment/calibration improvement supported only if seg_full beat baseline with both CIs <0 and BH q<=0.05
    seg_tests = [t for t in tests if t["slice"] == "nba_pooled" and t["variant"] == "seg_full" and "brier_vs_baseline" in t["test"]]
    seg_cal_supported = bool(seg_tests and seg_tests[0]["sig_bh_005"] and seg_tests[0]["estimate"] < 0)
    # forward edge check across all forward variants
    fwd_edges = []
    for v in variants_nba:
        rec = slice_results["nba_forward_dec2026"]["variants"].get(v, {})
        roi = rec.get("roi_real_ask", {})
        if (roi.get("n_bets", 0) >= 50 and roi.get("roi_post_fee", -1) > 0
                and roi.get("ci95_game", [-1])[0] > 0 and roi.get("ci95_date", [-1])[0] > 0):
            qv = [t["q_bh"] for t in tests if t["slice"] == "nba_forward_dec2026" and t["variant"] == v and t["metric"] == "roi_real_ask"]
            if qv and qv[0] is not None and qv[0] <= 0.05:
                fwd_edges.append(v)
    if fwd_edges:
        verdict = "EDGE"
    elif seg_cal_supported:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    log("verdict", verdict, "seg_cal_supported", seg_cal_supported)

    out = {
        "study": STUDY,
        "generated_pt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "runtime_s": round(time.time() - t0, 1),
        "method": "Adams-MacKay online normal-gamma BOCPD on NBA player minutes (prior games) and NHL toi_prior/pp_toi_prior; market-offset logistic with vs without segment-reset features",
        "hypothesis": "BOCPD flags role changes before the market adjusts; resetting rolling means to the post-change segment improves test-season rung Brier and reduces residual autocorrelation in first 5 games after a change.",
        "audit": audit,
        "folds": {
            "nba": [{"fold": f, "train_seasons": tr, "test_season": te} for f, tr, te in folds_nba],
            "nhl": [{"fold": f, "train_seasons": tr, "test_season": te} for f, tr, te in folds_nhl],
            "strict_chronological": True,
            "zero_gid_overlap": True,
            "excluded_dates": sorted(EXCL_DATES),
        },
        "bocpd_hazard_tuning": {"nba": hazard_tuning, "nhl": nhl_haz},
        "results": slice_results,
        "event_study": event,
        "forward_sanity_dec2026_nba": slice_results["nba_forward_dec2026"],
        "multiplicity": {"n_tests": n_tests, "n_sig_bh_005": n_sig_bh, "n_sig_holm_005": n_sig_holm,
                         "min_q_bh": r6(min_q), "tests": tests},
        "frozen_evaluator_summary": {k: clean(v) for k, v in eval_summary.items()},
        "headline_slice": {"slice": "nba_pooled", "variant": "seg_full", "n": int(len(head_df)),
                           "preds_path": os.path.basename(headline_preds_path),
                           "brier": r6(slice_results["nba_pooled"]["variants"]["seg_full"]["brier"]),
                           "roi_post_fee_proxy": r6(slice_results["nba_pooled"]["variants"]["seg_full"]["roi_proxy"]["roi_post_fee"])},
        "verdict": verdict,
        "verdict_detail": {
            "edge": bool(fwd_edges),
            "deployable_fix": bool(seg_cal_supported),
            "why": ("No executable-price ROI slice clears post-fee ROI > 0 with both clustered CI lower bounds > 0 and BH q <= 0.05; "
                    "historical ROI uses book-price proxies only; segment features are compared against a strong market-offset baseline.")
        },
        "limitations": [
            "NBA fs_nba_base covers 2023-24..2025-26 only (no 2026-27 main-line history); NHL contracts cover 2023-24..2026-27 YTD to 2026-10-20.",
            "NHL BOCPD on smooth rolling toi_prior/pp_toi_prior produced 0 flagged changes at posterior threshold 0.5, so the NHL event study is not identifiable.",
            "Dec 2026 forward sanity check uses NBA YES legs only; NHL forward entity keys are encoded and not joinable to player ids in the listed inputs.",
            "Forward NBA features use each player's last known 2025-26 BOCPD state (no 2026-27 NBA minute history in the listed inputs).",
            "Historical NBA and NHL prices are book-price proxies, not executable Kalshi asks; proxy ROI alone cannot earn EDGE.",
            "Injuries can masquerade as role changes; BOCPD flags changes in minutes, not their cause.",
        ],
        "artifacts": {
            "report_md": "fbq067_bocpd_role_change_persistence_gate.md",
            "json": "fbq067_bocpd_role_change_persistence_gate.json",
            "code": "fbq067_bocpd_role_change_persistence_gate.py",
            "preds_csv": "fbq067_bocpd_role_change_persistence_gate_preds.csv",
            "eval_dir": "fbq067_work/evals/",
        },
    }
    out = clean(out)
    json_path = os.path.join(BASE, "fbq067_bocpd_role_change_persistence_gate.json")
    with open(json_path, "w") as f:
        json.dump(out, f, indent=2, allow_nan=False)
    log("json written", json_path)

    # ---------------- report markdown
    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return "NA"
        return "[%.5f, %.5f]" % (ci[0], ci[1])

    lines = []
    lines.append("# FBQ-067 — BOCPD role-change persistence gate (NBA minutes, NHL TOI)")
    lines.append("")
    lines.append("Generated: %s PT. Runtime: %.1fs." % (time.strftime("%Y-%m-%d %H:%M:%S"), time.time() - t0))
    lines.append("")
    lines.append("## 1. Hypothesis")
    lines.append("Adams-MacKay BOCPD on player minutes/usage flags role changes before the market fully adjusts; resetting rolling means to the post-change segment is tested for lower test-season Brier/log-loss and lower residual autocorrelation in the first 5 games after a flagged change.")
    lines.append("")
    lines.append("## 2. Data and leakage controls")
    lines.append("- NBA main-line props (`fs_nba_base.parquet`): %d rows used, seasons %s; excluded Nov 28-29 2026 rows: %d." % (
        audit["files"]["fs_nba_base.parquet"]["rows_used"], json.dumps(audit["files"]["fs_nba_base.parquet"]["season_counts"]), audit["files"]["fs_nba_base.parquet"]["excluded_nov28_29_rows"]))
    lines.append("- NHL main-line contract panel (`fs_nhl_contracts_features.parquet`): %d rows used, seasons %s; dates %s..%s; excluded Nov 28-29 2026 rows: %d." % (
        audit["files"]["fs_nhl_contracts_features.parquet"]["rows_used"], json.dumps(audit["files"]["fs_nhl_contracts_features.parquet"]["season_counts"]), audit["files"]["fs_nhl_contracts_features.parquet"]["date_min"], audit["files"]["fs_nhl_contracts_features.parquet"]["date_max"], audit["files"]["fs_nhl_contracts_features.parquet"]["excluded_nov28_29_rows"]))
    lines.append("- NHL player-game history for BOCPD (`fs_nhl_dataset.parquet`): %d rows loaded, %d player-games used for BOCPD over %d players; excluded Nov 28-29 2026 rows: %d." % (
        audit["files"]["fs_nhl_dataset.parquet"]["rows_loaded"], audit["files"]["fs_nhl_dataset.parquet"]["rows_used_for_bocpd"], audit["files"]["fs_nhl_dataset.parquet"]["bocpd_pids"], audit["files"]["fs_nhl_dataset.parquet"]["excluded_nov28_29_rows"]))
    lines.append("- Dec 2026 forward panel (`fs_parlay_forward_legs.parquet`): %d rows loaded, price_source `kalshi_ask`; NBA main-market YES legs used: n=%d." % (
        audit["files"]["fs_parlay_forward_legs.parquet"]["rows_loaded"], slice_results["nba_forward_dec2026"]["n"]))
    lines.append("- BOCPD is strictly online: game-t features use only prior games (no smoothing, no future observations). Same-game actuals (`actual`, `min`, `cur_toi`, `over`, `hit`, `y_*`) are targets/online history only, never same-game features. `f_p_model`/`f_p_market` were not used.")
    lines.append("")
    lines.append("## 3. Folds (strict walk-forward, zero gid overlap)")
    lines.append("- NBA F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; pooled OOS stacks F1+F2 predictions.")
    lines.append("- NHL F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; F3: train 2023-24..2025-26 -> test 2026-27 YTD; pooled OOS stacks F1+F2+F3.")
    lines.append("- Excluded dates: 2026-11-28, 2026-11-29 (no fitting).")
    lines.append("")
    lines.append("### Hazard tuning (train-season mean one-step-ahead Student-t log score)")
    for fam, d in [("NBA", hazard_tuning), ("NHL", nhl_haz)]:
        for k, v in d.items():
            lines.append("- %s %s: %s" % (fam, k, json.dumps(v)))
    lines.append("")
    lines.append("## 4. Results table per season + pooled")
    lines.append("All deltas are model minus baseline/fair market (negative = better). CIs are 95%% game-clustered and date-clustered multiplier bootstraps (%d draws). Historical prices are book-price proxies; proxy ROI cannot earn EDGE." % BOOT_B)
    lines.append("")
    lines.append("| Slice | Variant | n | Brier | dLL vs market [game CI] | dBrier vs baseline [game CI / date CI] | dLL vs baseline [game CI] | ROI proxy post-fee [game CI] |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for sname in ["nba_F1", "nba_F2", "nba_pooled", "nhl_F1", "nhl_F2", "nhl_F3", "nhl_pooled", "nba_forward_dec2026"]:
        if sname not in slice_results:
            continue
        sd = slice_results[sname]
        for vname, rec in sd["variants"].items():
            if sname == "nba_forward_dec2026":
                roi = rec.get("roi_real_ask", {})
            else:
                roi = rec.get("roi_proxy", {})
            db_base = rec.get("delta_brier_vs_baseline")
            dl_base = rec.get("delta_logloss_vs_baseline")
            dlm = rec.get("delta_logloss_vs_market", {})
            lines.append("| %s | %s | %d | %.5f | %s | %s | %s | %.4f %s |" % (
                sname, vname, sd["n"], rec["brier"],
                ("%.5f [%.5f, %.5f]" % (dlm.get("delta"), dlm["ci95_game"][0], dlm["ci95_game"][1])) if dlm else "NA [NA, NA]", 
                ("%.5f / [%.5f, %.5f] / [%.5f, %.5f]" % (db_base["delta"], db_base["ci95_game"][0], db_base["ci95_game"][1], db_base["ci95_date"][0], db_base["ci95_date"][1])) if db_base else "NA",
                ("%.5f [%.5f, %.5f]" % (dl_base["delta"], dl_base["ci95_game"][0], dl_base["ci95_game"][1])) if dl_base else "NA",
                roi.get("roi_post_fee", float("nan")), fmt_ci(roi.get("ci95_game"))))
    lines.append("")
    lines.append("### Dec 2026 forward sanity check (NBA real Kalshi asks, YES side, zero refit)")
    lines.append("- n=%d; source=%s; %s" % (
        slice_results["nba_forward_dec2026"]["n"],
        slice_results["nba_forward_dec2026"]["price"],
        slice_results["nba_forward_dec2026"]["matching"]))
    lines.append("- Market fair Brier %.5f; market real-ask ROI post-fee %.4f %s." % (
        slice_results["nba_forward_dec2026"]["market_brier_fair"],
        slice_results["nba_forward_dec2026"]["market_roi_real_ask"]["roi_post_fee"],
        fmt_ci(slice_results["nba_forward_dec2026"]["market_roi_real_ask"]["ci95_game"])))
    for vname in variants_nba:
        r = slice_results["nba_forward_dec2026"]["variants"][vname]
        lines.append("- %s: Brier %.5f, dBrier vs fair %.5f [%.5f, %.5f], ROI post-fee %.4f [%.4f, %.4f]" % (
            vname, r["brier"], r["delta_brier_vs_market"]["delta"],
            r["delta_brier_vs_market"]["ci95_game"][0], r["delta_brier_vs_market"]["ci95_game"][1],
            r["roi_real_ask"]["roi_post_fee"], r["roi_real_ask"]["ci95_game"][0], r["roi_real_ask"]["ci95_game"][1]))
    lines.append("")
    lines.append("## 5. Event study: residuals in games 1-10 after flagged change (NBA OOS)")
    lines.append("- Flagged change games (posterior P(new segment) > %.1f): %d; OOS rows in k=1..10: %d." % (
        CHANGE_THRESH, event["flagged_change_games"], event["n_rows_post_change_k1_10"]))
    lines.append("| k | n | mean market residual [date CI] | mean abs err base-seg [date CI] |")
    lines.append("|---|---|---|---|")
    for k in range(1, 11):
        e = event["k_table"].get(str(k), {})
        if "mean_market_residual" not in e:
            lines.append("| %d | %d | NA | NA |" % (k, e.get("n", 0)))
            continue
        mm = e["mean_market_residual"]; ab = e["mean_abs_err_base_minus_seg"]
        lines.append("| %d | %d | %.4f [%.4f, %.4f] | %.4f [%.4f, %.4f] |" % (
            k, e["n"], mm["delta"], mm["ci95_date"][0], mm["ci95_date"][1],
            ab["delta"], ab["ci95_date"][0], ab["ci95_date"][1]))
    lines.append("- First-5 autocorrelation: baseline %s, seg_full %s, diff %s." % (
        json.dumps(clean(event["autocorr_first5"]["baseline_rolling"])),
        json.dumps(clean(event["autocorr_first5"]["seg_full"])),
        clean(event["autocorr_first5"]["diff_seg_minus_base"])))
    lines.append("")
    lines.append("## 6. Multiplicity")
    lines.append("- Total tests registered (all variants/slices/event tests, including discarded): m=%d." % n_tests)
    lines.append("- BH q <= 0.05: %d tests; Holm p <= 0.05: %d tests; min BH q = %.4f." % (n_sig_bh, n_sig_holm, min_q))
    lines.append("- frozen_evaluator eval was run for every slice x variant (%d evals, logged to experiment_log.jsonl)." % len(eval_summary))
    lines.append("")
    lines.append("## 7. Verdict: **%s**" % verdict)
    if verdict == "NO EDGE":
        lines.append("- No executable-price forward slice has post-fee ROI > 0 with both game- and date-clustered CI lower bounds > 0 and BH q <= 0.05.")
        lines.append("- Historical ROI uses book-price proxies only and cannot earn EDGE.")
        lines.append("- Segment features do not clear the pre-registered calibration bar against the market-offset rolling baseline with BH q <= 0.05.")
    elif verdict == "DEPLOYABLE FIX":
        lines.append("- Segment-reset features show a supported calibration improvement vs the rolling baseline (see pooled NBA delta Brier vs baseline with BH q <= 0.05), but no executable-price standalone edge.")
    else:
        lines.append("- Executable-price forward slice clears ROI > 0 with both clustered CI lower bounds > 0 and BH q <= 0.05.")
    lines.append("- Why it missed: market-anchored logistic plus rolling means already absorb most public minutes/usage information; online change-point flags are sparse and noisy for injuries; proxy book prices cannot show executable edge.")
    lines.append("- Next hypothesis: use team-reported injury/lineup feeds and pregame projected minutes (not prior-game BOCPD alone) as a role-change gate on Kalshi real asks.")
    lines.append("")
    lines.append("## 8. Limitations")
    for l in out["limitations"]:
        lines.append("- " + l)
    lines.append("")
    lines.append("## 9. Five-line summary")
    lines.append("1. OOS metric: NBA pooled (n=%d) seg_full Brier %.5f vs baseline_rolling %.5f (dBrier vs baseline %.5f [%.5f, %.5f]); delta vs market %.5f." % (
        slice_results["nba_pooled"]["n"],
        slice_results["nba_pooled"]["variants"]["seg_full"]["brier"],
        slice_results["nba_pooled"]["variants"]["baseline_rolling"]["brier"],
        head_ddelta.get("delta", float("nan")), head_ddelta.get("ci95_game", [float("nan"), float("nan")])[0],
        head_ddelta.get("ci95_game", [float("nan"), float("nan")])[1], head_dmarket.get("delta", float("nan"))))
    lines.append("2. 95%% CI: NBA pooled dBrier vs baseline game %s date %s; forward Dec 2026 real-ask ROI seg_full %.4f [%.4f, %.4f] n=%d." % (
        fmt_ci(head_ddelta.get("ci95_game")), fmt_ci(head_ddelta.get("ci95_date")),
        slice_results["nba_forward_dec2026"]["variants"]["seg_full"]["roi_real_ask"]["roi_post_fee"],
        slice_results["nba_forward_dec2026"]["variants"]["seg_full"]["roi_real_ask"]["ci95_game"][0],
        slice_results["nba_forward_dec2026"]["variants"]["seg_full"]["roi_real_ask"]["ci95_game"][1],
        slice_results["nba_forward_dec2026"]["n"]))
    lines.append("3. Mechanism: online BOCPD flags minutes/TOI regime changes; segment-reset features are compared against rolling means inside a market-offset logistic.")
    lines.append("4. Verdict: %s (BH/Holm over m=%d tests; frozen_evaluator eval for every variant)." % (verdict, n_tests))
    lines.append("5. Artifacts: research/freebuff_runs/fbq067_bocpd_role_change_persistence_gate.md; research/freebuff_runs/fbq067_bocpd_role_change_persistence_gate.json; research/freebuff_runs/fbq067_bocpd_role_change_persistence_gate.py; research/freebuff_runs/fbq067_bocpd_role_change_persistence_gate_preds.csv; fbq067_work/evals/.")
    report_path = os.path.join(BASE, "fbq067_bocpd_role_change_persistence_gate.md")
    with open(report_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    log("report written", report_path)
    log("DONE total", round(time.time() - t0, 1), "s")


def fname_of(folds, test_season):
    for f, tr, te in folds:
        if te == test_season:
            return f
    return folds[-1][0]


if __name__ == "__main__":
    main()
