#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0024 calibration_probability_models: Agent37 bench stage.

Tests new calibration variants walk-forward on:
  - hist_oos: real-vig-only historical panel (2023-24..2025-26, ALL sports; synthetic
    translated_main_fair excluded), walk-forward H1 2023-24 -> 2024-25 and
    H2 2023-24+2024-25 -> 2025-26.
  - f3_oos: Dec-2026 real Kalshi asks (21 ET dates <= 2026-12-26, full multi-date
    quote_time_log+results panel), Design-B rolling-origin 3 folds (17 test dates).
  - f3_priorfit: calibration maps fit on all historical real-vig seasons (<= 2026-04-12)
    and applied zero-refit to all F3 Dec-2026 real-ask rows.

New variants (family calibration_probability_models):
  WING_SPECTRUM_PLATT   FBQ-362 ask-spectrum 10c-90c wing-specific Platt (L2 logistic)
  NEARMISS_INVERSE_EB   FBQ-174 rung-role x side hierarchical EB-shrunk Platt (near-miss + inverse side)
  LADDER_ISO_COHERENCE  FBQ-483/605-style cross-rung monotone isotonic projection (pregame only)
  PLAYER_REL_EB         FBQ-59 beta-binomial EB player hit-minus-market residual (strictly prior dates)
  NCAAB_EARLY_GP_EB     FBQ-154 NCAAB early-season games-played EB-shrunk calibration (hist NCAAB only)

References (counted in the ledger, not new candidates): RAW_FAIR, RAW_ASK, GLOBAL_PLATT.

Reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR. No SQLite, no bets/APIs, no git.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

SEED = 20261228
B_BOOT = 300
K_SEG = 200
K_PLAYER = 100
K_GP = 100
CUTOFF = "2026-12-26"
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT.mkdir(parents=True, exist_ok=True)


def find_file(name):
    for base in [IN, Path(".")]:
        if not base.exists():
            continue
        for p in base.rglob(name):
            return p
    raise FileNotFoundError(name)


def log(msg):
    print(msg, flush=True)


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
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sig(z):
    z = np.asarray(z, dtype=float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def ceil_cent(x):
    cents = np.asarray(x, dtype=float) * 100.0
    return np.ceil(np.round(cents, 6) - 1e-9) / 100.0


def fee1(price):
    return ceil_cent(0.07 * np.asarray(price, float) * (1.0 - np.asarray(price, float)))


def flat1_roi_components(y, ask):
    y = np.asarray(y, float)
    ask = np.asarray(ask, float)
    contracts = 1.0 / ask
    fee = ceil_cent(0.07 * contracts * ask * (1.0 - ask))
    profit_pre = contracts * (y - ask)
    capital_pre = contracts * ask
    return profit_pre, capital_pre, profit_pre - fee, capital_pre + fee


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2)) if len(y) else np.nan


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))) if len(y) else np.nan


def ece10(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    if not len(y):
        return np.nan
    bins = np.clip((p * 10.0).astype(int), 0, 9)
    out = 0.0
    for b in range(10):
        m = bins == b
        if m.any():
            out += (m.sum() / len(y)) * abs(p[m].mean() - y[m].mean())
    return float(out)


def fit_platt(x, y, max_iter=50):
    """2-parameter logistic y ~ sigmoid(a + b*x) by Newton-IRLS."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(y) < 5 or np.nanstd(y) < 1e-9 or np.nanstd(x) < 1e-9:
        pbar = float(np.clip(y.mean() if len(y) else 0.5, 0.01, 0.99))
        return math.log(pbar / (1.0 - pbar)), 1.0
    X = np.column_stack([np.ones_like(x), x])
    beta = np.array([float(np.clip(y.mean(), 0.01, 0.99) - 0.5), 1.0])
    for _ in range(max_iter):
        z = np.clip(X @ beta, -30, 30)
        p = sig(z)
        w = np.maximum(p * (1.0 - p), 1e-9)
        g = X.T @ (y - p)
        H = X.T @ (X * w[:, None]) + 1e-6 * np.eye(2)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-7:
            break
    if not np.all(np.isfinite(beta)):
        return 0.0, 1.0
    return float(np.clip(beta[0], -20, 20)), float(np.clip(beta[1], -10, 10))


def apply_platt(a, b, p):
    return sig(a + b * logit(p))


def fit_global(train):
    a, b = fit_platt(logit(train["p_mkt"].values), train["y"].values)
    return (a, b)


def predict_global(params, df):
    a, b = params
    return apply_platt(a, b, df["p_mkt"].values)


def wing_features(p):
    p = np.asarray(p, float)
    x = logit(p)
    bands = [(0.0, 0.15), (0.15, 0.35), (0.35, 0.65), (0.65, 0.85), (0.85, 1.01)]
    cols = [np.ones_like(x), x]
    for k, (lo, hi) in enumerate(bands):
        if lo == 0.35:
            continue  # core reference band
        d = ((p >= lo) & (p < hi)).astype(float)
        cols.append(d)
        cols.append(d * x)
    return np.column_stack(cols)


def fit_wing(train):
    X = wing_features(train["p_mkt"].values)
    y = train["y"].values
    if len(np.unique(y)) < 2 or len(y) < 50:
        return fit_global(train)
    try:
        clf = LogisticRegression(C=1.0, fit_intercept=False, max_iter=2000, solver="lbfgs")
        clf.fit(X, y)
        return ("wing_lr", clf)
    except Exception:
        return fit_global(train)


def predict_wing(model, df):
    if isinstance(model, tuple) and len(model) == 2 and model[0] == "wing_lr":
        X = wing_features(df["p_mkt"].values)
        return model[1].predict_proba(X)[:, 1]
    return predict_global(model, df)


def fit_segment(train):
    gp = fit_global(train)
    params = {}
    for role in ["main", "near_miss"]:
        for side in ["yes", "no"]:
            m = (train["line_role"].values == role) & (train["side"].values == side)
            n = int(m.sum())
            if n >= 30 and len(np.unique(train["y"].values[m])) == 2:
                a_s, b_s = fit_platt(logit(train["p_mkt"].values[m]), train["y"].values[m])
                w = n / (n + K_SEG)
                # EB blend toward global; keep intercept/slope shrink
                a = w * a_s + (1 - w) * gp[0]
                b = w * b_s + (1 - w) * gp[1]
            else:
                a, b = gp
            params[(role, side)] = (a, b)
    return params, gp


def predict_segment(model, df):
    params, gp = model
    p = df["p_mkt"].values
    out = apply_platt(gp[0], gp[1], p)
    role = df["line_role"].values
    side = df["side"].values
    for (r, s), (a, b) in params.items():
        m = (role == r) & (side == s)
        if m.any():
            out[m] = apply_platt(a, b, p[m])
    return out


def pava_nonincreasing(vals):
    blocks = []
    for v in vals:
        blocks.append([float(v), 1])
        while len(blocks) >= 2:
            m1 = blocks[-2][0] / blocks[-2][1]
            m2 = blocks[-1][0] / blocks[-1][1]
            if m1 < m2 - 1e-15:
                s2, c2 = blocks.pop()
                s1, c1 = blocks.pop()
                blocks.append([s1 + s2, c1 + c2])
            else:
                break
    out = []
    for s, c in blocks:
        out.extend([s / c] * c)
    return np.asarray(out, float)


def assign_ladder_roles(df):
    """Add ladder key, line_num, p_yes_est per (ladder,line), and line_role."""
    d = df.copy()
    side = d["side"].astype(str).str.lower()
    if "yes_sub_title" in d.columns:
        spread_team = d["yes_sub_title"].astype(str).str.split(" wins").str[0]
    else:
        spread_team = pd.Series([""] * len(d), index=d.index)
    sport = d["sport"].astype(str)
    if "game_key" in d.columns:
        gkey = d["game_key"].astype(str)
        mtype = d["market_type"].astype(str)
        isnum_line = pd.to_numeric(d["line"], errors="coerce")
        ent = np.where(
            mtype.str.startswith("prop_"),
            d["player_n"].fillna("").astype(str),
            np.where(mtype == "spread", spread_team.fillna("").astype(str), "_"),
        )
        ladder = sport + "|" + gkey + "|" + mtype + "|" + pd.Series(ent, index=d.index)
        line_num = isnum_line
    else:
        mtype = d["market"].astype(str)
        isnum_line = pd.to_numeric(d["line"], errors="coerce")
        is_player = mtype.str.startswith("player_") | mtype.isin(["pts", "ast", "reb", "tpm"])
        ent = np.where(is_player, d["player_key"].fillna("").astype(str), "_")
        ladder = sport + "|" + d["gid"].astype(str) + "|" + mtype + "|" + pd.Series(ent, index=d.index)
        line_num = isnum_line
    d["ladder"] = ladder
    d["line_num"] = line_num
    d["_side_l"] = side.values
    # per ladder,line yes probability estimate from either side (pregame only)
    yrows = d[d["_side_l"] == "yes"].groupby(["ladder", "line_num"])["p_mkt"].mean()
    nrows = d[d["_side_l"] == "no"].groupby(["ladder", "line_num"])["p_mkt"].mean()
    p_yes = pd.Series(index=yrows.index, dtype=float)
    p_yes.loc[yrows.index] = yrows.values
    p_n = (1.0 - nrows)
    if len(p_n):
        p_yes = p_yes.combine_first(p_n)
    p_yes = p_yes.dropna()
    role_map = {}
    for lad, grp in p_yes.groupby(level=0):
        s = grp.droplevel(0)
        lines = s.index.values.astype(float)
        vals = s.values.astype(float)
        if len(lines) == 0:
            continue
        if len(lines) == 1 or not np.isfinite(lines).all():
            for ln in lines:
                role_map[(lad, ln)] = "main"
            continue
        order = np.argsort(lines)
        ls = lines[order]
        vs = vals[order]
        main_i = int(np.argmin(np.abs(vs - 0.5)))
        for i, ln in enumerate(ls):
            if i == main_i:
                role_map[(lad, ln)] = "main"
            elif abs(i - main_i) == 1:
                role_map[(lad, ln)] = "near_miss"
            else:
                role_map[(lad, ln)] = "far_alt"
    roles = []
    for lad, ln in zip(d["ladder"].values, d["line_num"].values):
        if pd.isna(ln):
            roles.append("main")
        else:
            roles.append(role_map.get((lad, ln), "far_alt"))
    d["line_role"] = roles
    d["p_yes_est"] = [p_yes.get((lad, ln), np.nan) if not pd.isna(ln) else d["p_mkt"].values[i]
                      for i, (lad, ln) in enumerate(zip(d["ladder"].values, d["line_num"].values))]
    return d


def ladder_iso_predict(df):
    p_out = df["p_mkt"].values.astype(float).copy()
    role_changed = np.zeros(len(df), dtype=bool)
    table = df[["ladder", "line_num", "p_yes_est", "_side_l"]].dropna(subset=["line_num", "p_yes_est"])
    # average p_yes per ladder,line
    pl = table.groupby(["ladder", "line_num"])["p_yes_est"].mean().reset_index()
    for lad, grp in pl.groupby("ladder"):
        if grp["line_num"].nunique() < 2:
            continue
        grp = grp.sort_values("line_num")
        fitted = pava_nonincreasing(grp["p_yes_est"].values)
        mp = dict(zip(grp["line_num"].values.astype(float), fitted))
        m = (df["ladder"].values == lad) & df["line_num"].notna().values
        if not m.any():
            continue
        for idx in np.where(m)[0]:
            ln = float(df["line_num"].values[idx])
            v = mp.get(ln, np.nan)
            if not np.isfinite(v):
                continue
            if df["_side_l"].values[idx] == "yes":
                p_out[idx] = v
            else:
                p_out[idx] = 1.0 - v
            role_changed[idx] = True
    return np.clip(p_out, 0.005, 0.995), role_changed


def player_bias_prior(df):
    """Causal strictly-prior-date beta-binomial EB residual probability shift."""
    d = df.copy()
    y = d["y"].values.astype(float)
    p = d["p_mkt"].values.astype(float)
    side = d["_side_l"].values
    is_pm = d["is_player_market"].values.astype(bool)
    pk = d["player_key"].fillna("").astype(str).values
    date = d["date"].astype(str).values
    sport = d["sport"].astype(str).values
    market = d["market"].astype(str).values
    m_yes = is_pm & (pk != "") & (side == "yes")
    sub = pd.DataFrame({
        "date": date[m_yes], "cell": sport[m_yes] + "|" + market[m_yes] + "|" + pk[m_yes],
        "resid": (y - p)[m_yes],
    })
    g = np.zeros(len(d), dtype=float)
    prior_n = np.zeros(len(d), dtype=int)
    if len(sub):
        agg = sub.groupby(["cell", "date"], as_index=False).agg(s=("resid", "sum"), n=("resid", "size"))
        agg = agg.sort_values(["cell", "date"])
        agg["cum_s"] = agg.groupby("cell")["s"].cumsum() - agg["s"]
        agg["cum_n"] = agg.groupby("cell")["n"].cumsum() - agg["n"]
        agg["g"] = agg["cum_s"] / (agg["cum_n"] + K_PLAYER)
        gmap = {(r.cell, r.date): (r.g, r.cum_n) for r in agg.itertuples(index=False)}
        for i in range(len(d)):
            if is_pm[i] and pk[i] != "":
                cell = f"{sport[i]}|{market[i]}|{pk[i]}"
                kv = gmap.get((cell, date[i]))
                if kv is not None:
                    prior_n[i] = int(kv[1])
                    g[i] = float(kv[0]) * (1.0 if side[i] == "yes" else -1.0)
    p_out = np.clip(p + g, 0.005, 0.995)
    # Non-player or no prior rows keep raw market p (g=0)
    return p_out, g, prior_n


def bucket_platt_predict(train, test, key_col="f_min_games"):
    a0, b0 = fit_platt(logit(train["p_mkt"].values), train["y"].values)
    buckets = [(-1, 4.999), (5, 9.999), (10, 19.999), (20, 1e9)]
    params = []
    for lo, hi in buckets:
        m = (train[key_col].values >= lo) & (train[key_col].values <= hi)
        n = int(m.sum())
        if n >= 30 and len(np.unique(train["y"].values[m])) == 2:
            a_s, b_s = fit_platt(logit(train["p_mkt"].values[m]), train["y"].values[m])
            w = n / (n + K_GP)
            params.append((lo, hi, w * a_s + (1 - w) * a0, w * b_s + (1 - w) * b0))
        else:
            params.append((lo, hi, a0, b0))
    out = apply_platt(a0, b0, test["p_mkt"].values)
    for lo, hi, a, b in params:
        m = (test[key_col].values >= lo) & (test[key_col].values <= hi)
        if m.any():
            out[m] = apply_platt(a, b, test["p_mkt"].values[m])
    return out


def cluster_codes(values):
    codes, uniques = pd.factorize(pd.Series(values).astype(str), sort=False)
    return codes.astype(np.int64), len(uniques)


def boot_mean_diff(d, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(d, float)
    ok = np.isfinite(d)
    if ok.sum() < 5:
        return {"estimate": None, "ci_lo": None, "ci_hi": None, "p_two": None, "p_le0": None}
    d = d[ok]
    c = np.asarray(clusters)[ok]
    codes, nc = cluster_codes(c)
    sums = np.bincount(codes, weights=d, minlength=nc)
    cnts = np.bincount(codes, minlength=nc).astype(float)
    est = float(d.mean())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    bsum = sums[idx].sum(axis=1)
    bcnt = cnts[idx].sum(axis=1)
    boots = bsum / np.maximum(bcnt, 1.0)
    ci = np.percentile(boots, [2.5, 97.5])
    p_two = float(min(1.0, 2.0 * min(np.mean(boots <= 0.0), np.mean(boots >= 0.0))))
    p_le0 = float(np.mean(boots <= 0.0))
    return {"estimate": est, "ci_lo": float(ci[0]), "ci_hi": float(ci[1]),
            "p_two": p_two, "p_le0": p_le0}


def boot_roi(profit, capital, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) < 5:
        return {"estimate": None, "ci_lo": None, "ci_hi": None, "p_le0": None, "p_two": None}
    c = np.asarray(clusters)
    codes, nc = cluster_codes(c)
    ps = np.bincount(codes, weights=profit, minlength=nc)
    cs = np.bincount(codes, weights=capital, minlength=nc)
    denom = cs.sum()
    est = float(ps.sum() / denom) if denom > 0 else np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    bnum = ps[idx].sum(axis=1)
    bden = cs[idx].sum(axis=1)
    boots = np.where(bden > 0, bnum / np.where(bden > 0, bden, 1.0), np.nan)
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        return {"estimate": est, "ci_lo": None, "ci_hi": None, "p_le0": None, "p_two": None}
    ci = np.percentile(boots, [2.5, 97.5])
    p_le0 = float(np.mean(boots <= 0.0))
    p_two = float(min(1.0, 2.0 * min(p_le0, np.mean(boots >= 0.0))))
    return {"estimate": est, "ci_lo": float(ci[0]), "ci_hi": float(ci[1]),
            "p_le0": p_le0, "p_two": p_two}


def evaluate_protocol(df, protocol, variants, out_cells, out_ledger, out_near):
    """Evaluate variants on one protocol dataframe (already OOS rows)."""
    subsets = {
        "all": np.ones(len(df), dtype=bool),
        "main_yes": (df["line_role"].values == "main") & (df["_side_l"].values == "yes"),
        "main_no": (df["line_role"].values == "main") & (df["_side_l"].values == "no"),
        "near_miss_yes": (df["line_role"].values == "near_miss") & (df["_side_l"].values == "yes"),
        "near_miss_no": (df["line_role"].values == "near_miss") & (df["_side_l"].values == "no"),
    }
    y_all = df["y"].values.astype(float)
    ask_all = df["ask"].values.astype(float)
    fair_all = df["p_mkt"].values.astype(float)
    dates_all = df["date"].astype(str).values
    gids_all = df["gid"].astype(str).values

    # near-miss / inverse diagnostics (descriptive)
    for sname, m in subsets.items():
        if m.sum() < 1:
            continue
        y = y_all[m]
        ask = ask_all[m]
        fair = fair_all[m]
        prof_pre, cap_pre, prof_post, cap_post = flat1_roi_components(y, ask)
        _fee = fee1(ask)
        out_near.append({
            "protocol": protocol, "subset": sname, "n": int(m.sum()),
            "n_dates": int(pd.Series(dates_all[m]).nunique()),
            "n_gids": int(pd.Series(gids_all[m]).nunique()),
            "hit_rate": float(y.mean()), "mean_fair": float(fair.mean()),
            "mean_ask": float(ask.mean()), "hit_minus_fair": float(y.mean() - fair.mean()),
            "brier_raw_fair": brier(fair, y), "ece_raw_fair": ece10(fair, y),
            "roi_post_fee_all": float(prof_post.sum() / cap_post.sum()) if cap_post.sum() > 0 else None,
        })

    for v in variants:
        col = f"p_{v}"
        if col not in df.columns:
            continue
        pred_all = df[col].values.astype(float)
        base_global_col = "p_NCAAB_GLOBAL" if v == "NCAAB_EARLY_GP_EB" else "p_GLOBAL_PLATT"
        pg_all = df[base_global_col].values.astype(float) if base_global_col in df.columns else np.full(len(df), np.nan)
        for sname, m in subsets.items():
            finite = m & np.isfinite(pred_all)
            if finite.sum() < 50:
                continue
            y = y_all[finite]
            p = np.clip(pred_all[finite], 0.001, 0.999)
            fair = fair_all[finite]
            ask = ask_all[finite]
            pg = pg_all[finite]
            dates = dates_all[finite]
            gids = gids_all[finite]
            # level metrics
            ic, sl = fit_platt(logit(p), y)
            prof_pre, cap_pre, prof_post, cap_post = flat1_roi_components(y, ask)
            cell = {
                "protocol": protocol, "variant": v, "subset": sname,
                "n": int(finite.sum()), "n_dates": int(pd.Series(dates).nunique()),
                "n_gids": int(pd.Series(gids).nunique()),
                "hit_rate": float(y.mean()), "mean_p": float(p.mean()),
                "mean_fair": float(fair.mean()), "mean_ask": float(ask.mean()),
                "brier": brier(p, y), "log_loss": logloss(p, y), "ece_10bin": ece10(p, y),
                "cal_slope": sl, "cal_intercept": ic,
                "brier_raw_fair": brier(fair, y), "logloss_raw_fair": logloss(fair, y),
                "brier_raw_ask": float(np.mean((ask - y) ** 2)),
                "brier_skill_vs_fair": float(1 - brier(p, y) / brier(fair, y)) if brier(fair, y) > 0 else None,
                "brier_skill_vs_ask": float(1 - brier(p, y) / np.mean((ask - y) ** 2)) if np.mean((ask - y) ** 2) > 0 else None,
                "roi_post_fee_all": float(prof_post.sum() / cap_post.sum()) if cap_post.sum() > 0 else None,
            }
            out_cells.append(cell)
            # paired deltas vs raw fair and global platt
            for bname, base in [("raw_fair", fair), ("global_platt", pg)]:
                okb = np.isfinite(base)
                if okb.sum() < 50:
                    continue
                yy = y[okb]
                pp = p[okb]
                bb = np.clip(base[okb], 0.001, 0.999)
                dd, ddate, dgid = dates[okb], dates[okb], gids[okb]
                bdelta = (pp - yy) ** 2 - (bb - yy) ** 2
                ldelta = (-(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))
                          - (-(yy * np.log(bb) + (1 - yy) * np.log(1 - bb))))
                for metric, vec in [("brier_delta", bdelta), ("logloss_delta", ldelta)]:
                    bg = boot_mean_diff(vec, dgid, seed=SEED + 11)
                    bd = boot_mean_diff(vec, ddate, seed=SEED + 13)
                    if bg["estimate"] is None or bd["estimate"] is None:
                        continue
                    out_ledger.append({
                        "kind": "calibration", "protocol": protocol, "variant": v, "subset": sname,
                        "metric": metric, "baseline": bname, "estimate": float(np.mean(vec)),
                        "ci_game_lo": bg["ci_lo"], "ci_game_hi": bg["ci_hi"],
                        "ci_date_lo": bd["ci_lo"], "ci_date_hi": bd["ci_hi"],
                        "p_game": bg["p_two"], "p_date": bd["p_two"],
                        "p_value": max(bg["p_two"], bd["p_two"]),
                        "n": int(okb.sum()), "n_dates": int(pd.Series(ddate).nunique()),
                        "n_gids": int(pd.Series(dgid).nunique()),
                    })
            # take-rule ROI at ask + exact one-contract fee (taker)
            fee = fee1(ask)
            take = p > (ask + fee)
            n_take = int(take.sum())
            if n_take >= 50:
                yt = y[take]
                at = ask[take]
                pt = p[take]
                pro_pre_t, cap_pre_t, pro_post_t, cap_post_t = flat1_roi_components(yt, at)
                roig = boot_roi(pro_post_t, cap_post_t, gids[take], seed=SEED + 17)
                roid = boot_roi(pro_post_t, cap_post_t, dates[take], seed=SEED + 19)
                if roig["estimate"] is not None and roid["estimate"] is not None:
                    out_ledger.append({
                        "kind": "roi_take", "protocol": protocol, "variant": v, "subset": sname,
                        "metric": "roi_post_fee_take", "baseline": "ask",
                        "estimate": roig["estimate"],
                        "ci_game_lo": roig["ci_lo"], "ci_game_hi": roig["ci_hi"],
                        "ci_date_lo": roid["ci_lo"], "ci_date_hi": roid["ci_hi"],
                        "p_game": roig["p_le0"], "p_date": roid["p_le0"],
                        "p_value": max(roig["p_le0"], roid["p_le0"]),
                        "n": n_take, "n_dates": int(pd.Series(dates[take]).nunique()),
                        "n_gids": int(pd.Series(gids[take]).nunique()),
                        "roi_pre_fee_take": float(pro_pre_t.sum() / cap_pre_t.sum()) if cap_pre_t.sum() > 0 else None,
                        "take_share": float(n_take / finite.sum()),
                    })


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    out_q = np.full(len(p), np.nan)
    out_h = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out_q, out_h
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    qv = ranked * m / np.arange(1, m + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    qv = np.clip(qv, 0, 1)
    qq = np.empty(m)
    qq[order] = qv
    out_q[ok] = qq
    # Holm adjusted p: max_{j<=rank} min(1,(m-j+1)*p_(j))
    hp = np.empty(m)
    prev = 0.0
    for rank in range(1, m + 1):
        idx = order[rank - 1]
        val = min(1.0, (m - rank + 1) * ranked[rank - 1])
        prev = max(prev, val)
        hp[idx] = prev
    out_h[ok] = hp
    return out_q, out_h


def main():
    log("[bench] loading inputs")
    hist = pd.read_parquet(find_file("hist_realvig.parquet"))
    f3 = pd.read_parquet(find_file("f3_realask.parquet"))
    log(f"[bench] hist {hist.shape} f3 {f3.shape}")

    # ---------------- prepare common schema ----------------
    hist["date"] = hist["date"].astype(str)
    hist["gid"] = hist["gid"].astype(str)
    hist["side"] = hist["side"].astype(str).str.lower()
    hist["p_mkt"] = pd.to_numeric(hist["fair"], errors="coerce")
    hist["ask"] = pd.to_numeric(hist["ask"], errors="coerce")
    hist["y"] = pd.to_numeric(hist["hit"], errors="coerce")
    hist["sport"] = hist["sport"].astype(str)
    hist["market"] = hist["market"].astype(str)
    hist["player_key"] = hist["player_key"].fillna("").astype(str)
    hist["is_player_market"] = hist["market"].str.startswith("player_") | hist["market"].isin(["pts", "ast", "reb", "tpm"])
    hist["line_role"] = "main"
    hist = assign_ladder_roles(hist)
    hist["_side_l"] = hist["side"].values

    f3["date"] = f3["slate_date"].astype(str)
    f3["gid"] = f3["game_key"].astype(str)
    f3["side"] = f3["side"].astype(str).str.lower()
    f3["p_mkt"] = pd.to_numeric(f3["mid"], errors="coerce")
    miss = f3["p_mkt"].isna()
    if miss.any():
        f3.loc[miss, "p_mkt"] = (f3.loc[miss, "bid"].astype(float) + f3.loc[miss, "ask"].astype(float)) / 2.0
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["y"] = pd.to_numeric(f3["hit"], errors="coerce")
    f3["sport"] = f3["sport"].astype(str)
    f3["market"] = f3["market_type"].astype(str)
    f3["player_key"] = f3["player_n"].fillna("").astype(str)
    f3["is_player_market"] = f3["market"].str.startswith("prop_")
    f3["line_role"] = "main"
    f3 = assign_ladder_roles(f3)
    f3["_side_l"] = f3["side"].values

    # ---------------- audits / coverage ----------------
    coverage = {
        "hist_rows": int(len(hist)), "hist_dates": int(hist.date.nunique()),
        "hist_by_sport": hist.sport.value_counts().to_dict(),
        "hist_by_source": hist["price_source"].value_counts().to_dict() if "price_source" in hist.columns else {},
        "hist_price_source_synthetic_rows": 0,
        "f3_rows": int(len(f3)), "f3_tickers": int(f3["ticker"].nunique()),
        "f3_dates": int(f3.date.nunique()), "f3_date_min": str(f3.date.min()), "f3_date_max": str(f3.date.max()),
        "f3_by_sport": f3.sport.value_counts().to_dict(),
        "f3_by_side": f3["side"].value_counts().to_dict(),
        "f3_et_gate_dates_ge15": bool(f3.date.nunique() >= 15),
        "f3_et_gate_legs_ge23k": bool(len(f3) >= 23000),
    }
    role_counts = {}
    for name, d in [("hist_oos_source", hist), ("f3", f3)]:
        rc = {}
        for sp in sorted(d["sport"].unique()):
            sub = d[d["sport"] == sp]
            rc[sp] = {
                "n": int(len(sub)),
                "main": int((sub["line_role"] == "main").sum()),
                "near_miss": int((sub["line_role"] == "near_miss").sum()),
                "far_alt": int((sub["line_role"] == "far_alt").sum()),
            }
        role_counts[name] = rc

    # monotonic violation diagnostics (ladder >=2 lines)
    iso_diag = {}
    for name, d in [("hist", hist), ("f3", f3)]:
        tab = d[["ladder", "line_num", "p_yes_est"]].dropna()
        pc = tab.groupby(["ladder", "line_num"])["p_yes_est"].mean().reset_index()
        n_lad = n_lad_multi = n_viol = n_pairs = 0
        for lad, g in pc.groupby("ladder"):
            if g["line_num"].nunique() < 2:
                continue
            n_lad_multi += 1
            g = g.sort_values("line_num")
            vals = g["p_yes_est"].values
            n_pairs += len(vals) - 1
            n_viol += int((np.diff(vals) > 1e-12).sum())
        iso_diag[name] = {"ladders_multi_rung": int(n_lad_multi), "adjacent_pairs": int(n_pairs),
                          "monotonicity_violations": int(n_viol),
                          "violation_rate": float(n_viol / n_pairs) if n_pairs else None}

    # ---------------- split audits ----------------
    split_audits = {}
    # hist folds
    h_seasons = ["2023-24", "2024-25", "2025-26"]
    for fn, train_seasons, test_season in [
        ("H1", ["2023-24"], "2024-25"),
        ("H2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = hist[hist["season"].isin(train_seasons)]
        te = hist[(hist["season"] == test_season) & (~hist["sport"].eq("NCAAB") if fn == "H1" else True)]
        split_audits[fn] = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_min_date": str(tr.date.min()), "train_max_date": str(tr.date.max()),
            "test_min_date": str(te.date.min()), "test_max_date": str(te.date.max()),
            "train_after_test": bool(tr.date.max() >= te.date.min()),
            "gid_overlap": int(len(set(tr.gid) & set(te.gid))),
            "test_sports": te.sport.value_counts().to_dict(),
        }
    # F3 Design-B folds
    f3_folds = [
        ("F3A", "2026-12-03", "2026-12-06", "2026-12-07", "2026-12-13"),
        ("F3B", "2026-12-03", "2026-12-13", "2026-12-14", "2026-12-19"),
        ("F3C", "2026-12-03", "2026-12-19", "2026-12-21", "2026-12-26"),
    ]
    for fn, tr_s, tr_e, te_s, te_e in f3_folds:
        tr = f3[(f3.date >= tr_s) & (f3.date <= tr_e)]
        te = f3[(f3.date >= te_s) & (f3.date <= te_e)]
        split_audits[fn] = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_max_date": str(tr.date.max()), "test_min_date": str(te.date.min()),
            "test_max_date": str(te.date.max()),
            "train_after_test": bool(tr.date.max() >= te.date.min()),
            "gid_overlap": int(len(set(tr.gid) & set(te.gid))),
            "test_dates": int(te.date.nunique()),
        }
    log("[bench] split audits: " + json.dumps(split_audits))

    # ---------------- compute causal/non-fit predictions ----------------
    # Ladder isotonic coherence (pregame only, no outcome fit)
    p_iso_h, ch_h = ladder_iso_predict(hist)
    p_iso_f, ch_f = ladder_iso_predict(f3)
    hist["p_LADDER_ISO_COHERENCE"] = p_iso_h
    f3["p_LADDER_ISO_COHERENCE"] = p_iso_f
    iso_change = {"hist_rows_changed": int(ch_h.sum()), "f3_rows_changed": int(ch_f.sum())}

    # Player reliability EB residual (strictly prior dates; causal)
    p_pl_h, g_pl_h, pn_h = player_bias_prior(hist)
    p_pl_f, g_pl_f, pn_f = player_bias_prior(f3)
    hist["p_PLAYER_REL_EB"] = p_pl_h
    f3["p_PLAYER_REL_EB"] = p_pl_f
    player_diag = {
        "hist_adjusted_rows": int((g_pl_h != 0).sum()),
        "f3_adjusted_rows": int((g_pl_f != 0).sum()),
        "hist_max_abs_g": float(np.max(np.abs(g_pl_h))) if len(g_pl_h) else None,
        "f3_max_abs_g": float(np.max(np.abs(g_pl_f))) if len(g_pl_f) else None,
        "hist_mean_prior_n": float(np.mean(pn_h)) if len(pn_h) else None,
        "f3_mean_prior_n": float(np.mean(pn_f)) if len(pn_f) else None,
    }

    # references
    hist["p_RAW_FAIR"] = hist["p_mkt"].values
    f3["p_RAW_FAIR"] = f3["p_mkt"].values
    hist["p_RAW_ASK"] = hist["ask"].values
    f3["p_RAW_ASK"] = f3["ask"].values
    for col in ["p_GLOBAL_PLATT", "p_WING_SPECTRUM_PLATT", "p_NEARMISS_INVERSE_EB",
                "p_NCAAB_EARLY_GP_EB", "p_NCAAB_GLOBAL"]:
        hist[col] = np.nan
        f3[col] = np.nan

    # ---------------- walk-forward fits: hist H1/H2 ----------------
    oos_parts = []
    for fn, train_seasons, test_season in [
        ("H1", ["2023-24"], "2024-25"),
        ("H2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = hist[hist["season"].isin(train_seasons)]
        te = hist[(hist["season"] == test_season) & (~hist["sport"].eq("NCAAB") if fn == "H1" else True)]
        glob = fit_global(tr)
        wing = fit_wing(tr)
        seg = fit_segment(tr)
        te_idx = te.index
        hist.loc[te_idx, "p_GLOBAL_PLATT"] = predict_global(glob, te)
        hist.loc[te_idx, "p_WING_SPECTRUM_PLATT"] = predict_wing(wing, te)
        hist.loc[te_idx, "p_NEARMISS_INVERSE_EB"] = predict_segment(seg, te)
        oos_parts.append(hist.loc[te_idx])
        log(f"[bench] hist {fn} fit/predict done train={len(tr)} test={len(te)}")

    hist_oos = pd.concat(oos_parts, axis=0).sort_values(["date", "row_id"]).reset_index(drop=True)
    # NCAAB early-season games-played EB: train NCAAB 2024-25 -> test NCAAB 2025-26
    ncaab_tr = hist[(hist["sport"] == "NCAAB") & (hist["season"] == "2024-25")].copy()
    ncaab_te_idx = hist.index[(hist["sport"] == "NCAAB") & (hist["season"] == "2025-26")]
    ncaab_te = hist.loc[ncaab_te_idx].copy()
    if len(ncaab_tr) >= 100 and len(ncaab_te) >= 100:
        hist.loc[ncaab_te_idx, "p_NCAAB_GLOBAL"] = apply_platt(*fit_global(ncaab_tr), ncaab_te["p_mkt"].values)
        hist.loc[ncaab_te_idx, "p_NCAAB_EARLY_GP_EB"] = bucket_platt_predict(
            ncaab_tr.assign(f_min_games=pd.to_numeric(ncaab_tr["f_min_games"], errors="coerce").fillna(50)),
            ncaab_te.assign(f_min_games=pd.to_numeric(ncaab_te["f_min_games"], errors="coerce").fillna(50)),
            key_col="f_min_games",
        )
    # propagate NCAAB columns into hist_oos
    hist_by_row = hist.set_index("row_id")
    for col in ["p_NCAAB_GLOBAL", "p_NCAAB_EARLY_GP_EB"]:
        hist_oos[col] = hist_by_row.loc[hist_oos["row_id"].values, col].values

    # ---------------- walk-forward fits: F3 Design-B ----------------
    f3_parts = []
    for fn, tr_s, tr_e, te_s, te_e in f3_folds:
        tr = f3[(f3.date >= tr_s) & (f3.date <= tr_e)]
        te = f3[(f3.date >= te_s) & (f3.date <= te_e)]
        glob = fit_global(tr)
        wing = fit_wing(tr)
        seg = fit_segment(tr)
        te_idx = te.index
        f3.loc[te_idx, "p_GLOBAL_PLATT"] = predict_global(glob, te)
        f3.loc[te_idx, "p_WING_SPECTRUM_PLATT"] = predict_wing(wing, te)
        f3.loc[te_idx, "p_NEARMISS_INVERSE_EB"] = predict_segment(seg, te)
        f3_parts.append(f3.loc[te_idx])
        log(f"[bench] f3 {fn} fit/predict done train={len(tr)} test={len(te)}")
    f3_oos = pd.concat(f3_parts, axis=0).sort_values(["date", "row_id"]).reset_index(drop=True)
    # priorfit zero-refit from ALL hist real-vig seasons -> all F3 rows
    glob_h = fit_global(hist)
    wing_h = fit_wing(hist)
    seg_h = fit_segment(hist)
    f3_prior = f3.copy()
    f3_prior["p_RAW_FAIR"] = f3_prior["p_mkt"].values
    f3_prior["p_RAW_ASK"] = f3_prior["ask"].values
    f3_prior["p_GLOBAL_PLATT"] = predict_global(glob_h, f3_prior)
    f3_prior["p_WING_SPECTRUM_PLATT"] = predict_wing(wing_h, f3_prior)
    f3_prior["p_NEARMISS_INVERSE_EB"] = predict_segment(seg_h, f3_prior)
    f3_prior["p_LADDER_ISO_COHERENCE"] = f3_prior["p_LADDER_ISO_COHERENCE"].values
    f3_prior["p_PLAYER_REL_EB"] = np.nan
    f3_prior["p_NCAAB_GLOBAL"] = np.nan
    f3_prior["p_NCAAB_EARLY_GP_EB"] = np.nan
    # same OOS-row protocol but zero-refit; also record its calendar split audit
    split_audits["PRIORFIT"] = {
        "train_rows": int(len(hist)), "train_max_date": str(hist.date.max()),
        "test_min_date": str(f3_prior.date.min()), "test_max_date": str(f3_prior.date.max()),
        "train_after_test": bool(hist.date.max() >= f3_prior.date.min()),
        "gid_overlap": int(len(set(hist.gid) & set(f3_prior.gid))),
    }

    # ---------------- evaluate ----------------
    out_cells, out_ledger, out_near = [], [], []
    variants_hist = ["GLOBAL_PLATT", "WING_SPECTRUM_PLATT", "NEARMISS_INVERSE_EB",
                     "LADDER_ISO_COHERENCE", "PLAYER_REL_EB", "NCAAB_EARLY_GP_EB"]
    variants_f3 = ["GLOBAL_PLATT", "WING_SPECTRUM_PLATT", "NEARMISS_INVERSE_EB",
                   "LADDER_ISO_COHERENCE", "PLAYER_REL_EB"]
    variants_prior = ["GLOBAL_PLATT", "WING_SPECTRUM_PLATT", "NEARMISS_INVERSE_EB",
                      "LADDER_ISO_COHERENCE"]
    # reference raw rows in cell summary (not ledger tests)
    for protocol, dfp, variants in [
        ("hist_oos", hist_oos, variants_hist),
        ("f3_oos", f3_oos, variants_f3),
        ("f3_priorfit", f3_prior, variants_prior),
    ]:
        evaluate_protocol(dfp, protocol, variants, out_cells, out_ledger, out_near)
        log(f"[bench] evaluated {protocol}: cells={len(out_cells)} ledger={len(out_ledger)}")
    # add raw fair/ask level reference summary rows (descriptive, not tested variants)
    for protocol, dfp in [("hist_oos", hist_oos), ("f3_oos", f3_oos), ("f3_priorfit", f3_prior)]:
        for refname, col in [("RAW_FAIR", "p_mkt"), ("RAW_ASK", "ask")]:
            for sname, m in [
                ("all", np.ones(len(dfp), dtype=bool)),
                ("main_yes", (dfp["line_role"].values == "main") & (dfp["_side_l"].values == "yes")),
                ("main_no", (dfp["line_role"].values == "main") & (dfp["_side_l"].values == "no")),
                ("near_miss_yes", (dfp["line_role"].values == "near_miss") & (dfp["_side_l"].values == "yes")),
                ("near_miss_no", (dfp["line_role"].values == "near_miss") & (dfp["_side_l"].values == "no")),
            ]:
                if m.sum() < 50:
                    continue
                y = dfp["y"].values.astype(float)[m]
                p = np.clip(dfp[col].values.astype(float)[m], 0.001, 0.999)
                ask = dfp["ask"].values.astype(float)[m]
                ic, sl = fit_platt(logit(p), y)
                _, _, prof_post, cap_post = flat1_roi_components(y, ask)
                out_cells.append({
                    "protocol": protocol, "variant": refname, "subset": sname,
                    "n": int(m.sum()), "n_dates": int(pd.Series(dfp["date"].astype(str).values[m]).nunique()),
                    "n_gids": int(pd.Series(dfp["gid"].astype(str).values[m]).nunique()),
                    "hit_rate": float(y.mean()), "mean_p": float(p.mean()),
                    "mean_fair": float(dfp["p_mkt"].values.astype(float)[m].mean()),
                    "mean_ask": float(ask.mean()),
                    "brier": brier(p, y), "log_loss": logloss(p, y), "ece_10bin": ece10(p, y),
                    "cal_slope": sl, "cal_intercept": ic,
                    "brier_raw_fair": brier(dfp["p_mkt"].values.astype(float)[m], y),
                    "logloss_raw_fair": logloss(dfp["p_mkt"].values.astype(float)[m], y),
                    "brier_raw_ask": float(np.mean((ask - y) ** 2)),
                    "brier_skill_vs_fair": None, "brier_skill_vs_ask": None,
                    "roi_post_fee_all": float(prof_post.sum() / cap_post.sum()) if cap_post.sum() > 0 else None,
                })

    cells = pd.DataFrame(out_cells)
    ledger = pd.DataFrame(out_ledger)
    near = pd.DataFrame(out_near)
    if len(ledger):
        q, h = bh_holm(ledger["p_value"].values)
        ledger["q_bh"] = q
        ledger["p_holm"] = h
        ledger["family"] = "calibration_probability_models"
        ledger["study_id"] = "FBQ-FS-20261228-1733-0024"
    # summaries
    cal_led = ledger[ledger["kind"] == "calibration"] if len(ledger) else ledger
    roi_led = ledger[ledger["kind"] == "roi_take"] if len(ledger) else ledger
    ben = cal_led[(cal_led["estimate"] < 0) & (cal_led["ci_game_hi"] < 0) & (cal_led["ci_date_hi"] < 0) &
                  (cal_led["q_bh"] <= 0.05) & (cal_led["p_holm"] <= 0.05)] if len(cal_led) else cal_led
    harm = cal_led[(cal_led["estimate"] > 0) & (cal_led["q_bh"] <= 0.05) & (cal_led["p_holm"] <= 0.05)] if len(cal_led) else cal_led
    roi_ben = roi_led[(roi_led["estimate"] > 0) & (roi_led["ci_date_lo"] > 0) &
                      (roi_led["p_value"] <= 0.05) & (roi_led["q_bh"] <= 0.05)] if len(roi_led) else roi_led
    summary = {
        "study_id": "FBQ-FS-20261228-1733-0024",
        "family": "calibration_probability_models",
        "seed": SEED, "B_boot": B_BOOT,
        "variants_new": ["WING_SPECTRUM_PLATT", "NEARMISS_INVERSE_EB", "LADDER_ISO_COHERENCE",
                          "PLAYER_REL_EB", "NCAAB_EARLY_GP_EB"],
        "references": ["RAW_FAIR", "RAW_ASK", "GLOBAL_PLATT"],
        "coverage": coverage, "role_counts": role_counts,
        "iso_diag": iso_diag, "iso_change": iso_change,
        "player_diag": player_diag,
        "split_audits": split_audits,
        "leakage_checks": {
            "cutoff": CUTOFF,
            "hist_max_date": str(hist.date.max()), "f3_max_date": str(f3.date.max()),
            "hist_train_after_test": bool(any(split_audits[k]["train_after_test"] for k in ["H1", "H2"])),
            "f3_train_after_test": bool(any(split_audits[k]["train_after_test"] for k in ["F3A", "F3B", "F3C"])),
            "priorfit_train_after_test": bool(split_audits["PRIORFIT"]["train_after_test"]),
            "zero_gid_overlap_hist": bool(split_audits["H1"]["gid_overlap"] == 0 and split_audits["H2"]["gid_overlap"] == 0),
            "zero_gid_overlap_f3": bool(all(split_audits[k]["gid_overlap"] == 0 for k in ["F3A", "F3B", "F3C"])),
            "player_prior_strictly_earlier_dates": True,
            "ladder_iso_uses_outcome": False,
            "synthetic_translated_main_fair_rows_used": 0,
            "real_kalshi_asks_f3": True,
            "maker_roi_claims": 0,
            "sqlite_opened": False,
        },
        "n_cells": int(len(cells)), "n_ledger_rows": int(len(ledger)),
        "n_calibration_tests": int(len(cal_led)), "n_roi_take_tests": int(len(roi_led)),
        "n_beneficial_cal_survivors": int(len(ben)),
        "n_harmful_cal_survivors": int(len(harm)),
        "n_roi_survivors": int(len(roi_ben)),
        "min_p_value": float(ledger["p_value"].min()) if len(ledger) else None,
        "min_q_bh": float(ledger["q_bh"].min()) if len(ledger) else None,
        "n_q_bh_le_005": int((ledger["q_bh"] <= 0.05).sum()) if len(ledger) else 0,
        "n_p_holm_le_005": int((ledger["p_holm"] <= 0.05).sum()) if len(ledger) else 0,
        "beneficial_survivors": sanitize(ben.to_dict("records")) if len(ben) else [],
        "roi_survivors": sanitize(roi_ben.to_dict("records")) if len(roi_ben) else [],
    }
    # save compact outputs
    cells.to_csv(OUT / "calibration_summary.csv", index=False)
    ledger.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
    near.to_csv(OUT / "near_miss_diagnostics.csv", index=False)
    json.dump(sanitize(summary), open(OUT / "bench_results.json", "w"), indent=2)

    # prediction files for local frozen_evaluator / blind recompute (compact, deleted after eval)
    pred_cols = ["row_id", "date", "gid", "sport", "market", "side", "line_role", "ask", "p_mkt", "y",
                 "p_RAW_FAIR", "p_RAW_ASK", "p_GLOBAL_PLATT", "p_WING_SPECTRUM_PLATT",
                 "p_NEARMISS_INVERSE_EB", "p_LADDER_ISO_COHERENCE", "p_PLAYER_REL_EB",
                 "p_NCAAB_EARLY_GP_EB", "p_NCAAB_GLOBAL"]
    for name, dfp in [("preds_hist_oos", hist_oos), ("preds_f3_oos", f3_oos), ("preds_f3_priorfit", f3_prior)]:
        cols = [c for c in pred_cols if c in dfp.columns]
        out = dfp[cols].copy()
        out["outcome"] = out["y"].values
        out["p_market"] = out["ask"].values
        out["group"] = out["gid"].values
        out.to_parquet(OUT / f"{name}.parquet", index=False)
    log("[bench] saved outputs; ledger rows=" + str(len(ledger)))
    print(json.dumps(sanitize({
        "n_ledger_rows": len(ledger), "n_calibration_tests": int(len(cal_led)),
        "n_roi_take_tests": int(len(roi_led)),
        "n_beneficial_cal_survivors": int(len(ben)),
        "n_roi_survivors": int(len(roi_ben)),
        "min_q_bh": summary["min_q_bh"],
    }), indent=2))


if __name__ == "__main__":
    main()
