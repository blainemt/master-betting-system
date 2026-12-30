#!/usr/bin/env python3
"""FBQ-FS-20261229-1534-0096 calibration_probability_models refill v2: Agent37 bench stage.

Tests 6 NEW calibration variants walk-forward on the same three protocols as v1:
  - hist_oos: real-vig-only historical panel (2023-24..2025-26, ALL sports; synthetic
    translated_main_fair excluded), walk-forward H1 2023-24 -> 2024-25 and
    H2 2023-24+2024-25 -> 2025-26.
  - f3_oos: Dec-2026 real Kalshi asks (21 ET dates <= 2026-12-26, full multi-date
    quote_time_log+results panel), Design-B rolling-origin 3 folds (17 test dates).
  - f3_priorfit: calibration maps fit on all historical real-vig seasons (<= 2026-04-16)
    and applied zero-refit to all F3 Dec-2026 real-ask rows (FBQ-188 prior-fit protocol).

New variants (family calibration_probability_models, v2 refill):
  RECENCY_WEIGHTED_PLATT      date-recency weighted Platt (half-life 90d), EB shrink K=100
  BIN20_EB_RATE_SHRINK        20-bin empirical rate, EB shrink K=200 to global Platt,
                              monotone PAVA across bins
  SPORT_MARKET_EB_PLATT       Platt per (sport x market), EB shrink K=250 to global Platt
  SIDE_PAIR_SYMMETRIC_PLATT   global Platt + same-line yes/no inverse-side averaging
  LADDER_MONOTONE_CALIBRATED  global Platt + per-ladder PAVA monotone projection
  QUADRATIC_LOGIT_CALIBRATION L2 logistic on standardized logit(fair) + squared term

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
from sklearn.ensemble import HistGradientBoostingClassifier

SEED = 20261229
B_BOOT = 300
K_SEG = 200
K_SPLIT = 50
K_TTT = 100
K_VOL = 100
K_REC = 100
K_BIN = 200
K_SMKT = 250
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

NEW_VARIANTS = [
    "RECENCY_WEIGHTED_PLATT",
    "BIN20_EB_RATE_SHRINK",
    "SPORT_MARKET_EB_PLATT",
    "SIDE_PAIR_SYMMETRIC_PLATT",
    "LADDER_MONOTONE_CALIBRATED",
    "QUADRATIC_LOGIT_CALIBRATION",
]
F3_ONLY_VARIANTS = set()
VARIANTS_HIST = [v for v in NEW_VARIANTS if v not in F3_ONLY_VARIANTS]
VARIANTS_PRIOR = VARIANTS_HIST
REFERENCES = ["RAW_FAIR", "RAW_ASK", "GLOBAL_PLATT"]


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
    return fit_platt(logit(train["p_mkt"].values), train["y"].values)


def predict_global(params, df):
    return apply_platt(params[0], params[1], df["p_mkt"].values)


def onehot_cols(df, cols, prefix):
    """One-hot encode cols with train-fitted categories; unknown levels -> all zeros."""
    mats = []
    names = []
    for c in cols:
        cats = sorted([str(v) for v in df[c].dropna().unique()])
        for cat in cats:
            names.append(f"{prefix}{c}={cat}")
            mats.append((df[c].astype(str) == cat).astype(float).values)
    if not mats:
        return np.zeros((len(df), 0)), names
    return np.column_stack(mats), names


def build_feature_mat(df, feature_names=None):
    """Feature matrix present identically in hist and f3 (prior-fit transfer safe).

    If feature_names is given, build exactly those columns (missing -> 0, extra dropped),
    so train and predict feature counts always match.
    """
    x = logit(df["p_mkt"].values)
    line = pd.to_numeric(df["line"], errors="coerce").fillna(-1.0).values if "line" in df.columns else np.full(len(df), -1.0)
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").fillna(-1.0).values if "alt_dist" in df.columns else np.zeros(len(df))
    blocks = [x, line, alt]
    names = ["logit_fair", "line", "alt_dist"]
    if feature_names is None:
        oh, oh_names = onehot_cols(df, ["sport", "market", "side", "line_role"], "fh::")
        for i in range(oh.shape[1]):
            blocks.append(oh[:, i])
            names.append(oh_names[i])
        return np.column_stack(blocks), names
    cols = {n: i for i, n in enumerate(feature_names)}
    for n in feature_names:
        if n in ("logit_fair", "line", "alt_dist"):
            continue
        if n.startswith("fh::"):
            parts = n[4:].split("=", 1)
            col, val = parts[0], parts[1]
            mask = (df[col].astype(str) == val).astype(float).values if col in df.columns else np.zeros(len(df))
        else:
            mask = np.zeros(len(df))
        blocks.append(mask)
        names.append(n)
    return np.column_stack(blocks), names


def fit_linear_offset(train):
    X, fn = build_feature_mat(train)
    y = train["y"].values.astype(float)
    if len(y) < 20 or len(np.unique(y)) < 2:
        return ("global", fit_global(train), None)
    try:
        clf = LogisticRegression(C=1.0, fit_intercept=True, max_iter=2000, solver="lbfgs")
        clf.fit(X, y)
        return ("linear", clf, fn)
    except Exception:
        return ("global", fit_global(train), None)


def predict_linear_offset(model, df):
    kind, obj, fn = model
    if kind == "global":
        return predict_global(obj, df)
    X, _ = build_feature_mat(df, fn)
    return obj.predict_proba(X)[:, 1]


def fit_histgbm(train, band80=False):
    tr = train
    if band80:
        m = (tr["p_mkt"].values >= 0.80) & (tr["p_mkt"].values <= 0.99)
        tr = tr[m]
    if len(tr) < 100 or len(np.unique(tr["y"].values)) < 2:
        return ("global", fit_global(train), band80, None)
    X, fn = build_feature_mat(tr)
    y = tr["y"].values.astype(float)
    try:
        clf = HistGradientBoostingClassifier(
            max_iter=250, max_leaf_nodes=31, min_samples_leaf=50,
            l2_regularization=1.0, random_state=SEED,
        )
        clf.fit(X, y)
        return ("hgbm", clf, band80, fn)
    except Exception:
        return ("global", fit_global(train), band80, None)


def predict_histgbm(model, df):
    kind, obj, band80, fn = model
    if kind == "global":
        p = predict_global(obj, df)
    else:
        X, _ = build_feature_mat(df, fn)
        p = obj.predict_proba(X)[:, 1]
    if band80:
        p = np.where((df["p_mkt"].values >= 0.80) & (df["p_mkt"].values <= 0.99), p,
                     df["p_mkt"].values)
    return np.clip(p, 0.001, 0.999)


def fit_platt_segments(train, keyfun, k=K_SEG):
    """Platt per keyfun(train) segment, EB-shrunk toward global Platt."""
    gp = fit_global(train)
    params = {}
    for key, sub in train.groupby(train.assign(_k=keyfun(train))["_k"]):
        y = sub["y"].values.astype(float)
        n = len(sub)
        if n >= 30 and len(np.unique(y)) == 2:
            a_s, b_s = fit_platt(logit(sub["p_mkt"].values), y)
            w = n / (n + k)
            params[key] = (w * a_s + (1 - w) * gp[0], w * b_s + (1 - w) * gp[1])
        else:
            params[key] = gp
    return params, gp


def predict_platt_segments(model, df, keyfun):
    params, gp = model
    p = apply_platt(gp[0], gp[1], df["p_mkt"].values)
    keys = keyfun(df)
    for key, (a, b) in params.items():
        m = keys == key
        if m.any():
            p[m] = apply_platt(a, b, df["p_mkt"].values[m])
    return p


def price_band_key(df):
    p = df["p_mkt"].values
    b = np.where(p < 0.65, 0, np.where(p < 0.85, 1, np.where(p < 0.95, 2, 3)))
    return (b.astype(str) + "|" + df["side"].astype(str).str.lower() + "|" +
            df["line_role"].astype(str)).values


def role_side_key(df):
    return (df["line_role"].astype(str) + "|" + df["side"].astype(str).str.lower()).values


def ttt_band_key(df):
    m = pd.to_numeric(df["minutes_to_tip"], errors="coerce")
    b = np.where(m > 135, "180", np.where(m > 75, "90", np.where(m > 45, "60",
             np.where(m > 22.5, "30", "15"))))
    return b


def fit_platt_weighted(train, weight_col="volume"):
    gp = fit_global(train)
    w = np.clip(pd.to_numeric(train[weight_col], errors="coerce").fillna(0.0).values, 0, None) + 1.0
    x = logit(train["p_mkt"].values)
    y = train["y"].values.astype(float)
    if len(y) < 10 or len(np.unique(y)) < 2 or w.sum() <= 0:
        return gp
    X = np.column_stack([np.ones_like(x), x])
    beta = np.array([float(np.clip(y.mean(), 0.01, 0.99) - 0.5), 1.0])
    sw = np.sqrt(np.clip(w, 1e-6, None))
    for _ in range(60):
        z = np.clip(X @ beta, -30, 30)
        p = sig(z)
        v = np.maximum(p * (1.0 - p), 1e-9) * sw
        g = X.T @ (sw * (y - p))
        H = X.T @ (X * v[:, None]) + 1e-6 * np.eye(2)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-7:
            break
    kw = (float(np.clip(beta[0], -20, 20)), float(np.clip(beta[1], -10, 10)))
    # EB shrink weighted fit toward unweighted global
    n = len(y)
    ws = n / (n + K_VOL)
    return (ws * kw[0] + (1 - ws) * gp[0], ws * kw[1] + (1 - ws) * gp[1])


def predict_platt_weighted(model, df):
    return apply_platt(model[0], model[1], df["p_mkt"].values)


def fit_platt_w(x, y, w, max_iter=60):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    if len(y) < 5 or np.nanstd(y) < 1e-9 or np.nanstd(x) < 1e-9 or w.sum() <= 0:
        pbar = float(np.clip(y.mean() if len(y) else 0.5, 0.01, 0.99))
        return math.log(pbar / (1.0 - pbar)), 1.0
    X = np.column_stack([np.ones_like(x), x])
    beta = np.array([float(np.clip(y.mean(), 0.01, 0.99) - 0.5), 1.0])
    for _ in range(max_iter):
        z = np.clip(X @ beta, -30, 30)
        p = sig(z)
        v = np.maximum(p * (1.0 - p), 1e-9) * w
        g = X.T @ (w * (y - p))
        H = X.T @ (X * v[:, None]) + 1e-6 * np.eye(2)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-7:
            break
    if not np.all(np.isfinite(beta)):
        pbar = float(np.clip(y.mean(), 0.01, 0.99))
        return math.log(pbar / (1.0 - pbar)), 1.0
    return float(np.clip(beta[0], -20, 20)), float(np.clip(beta[1], -10, 10))


def fit_recency_weighted_platt(train):
    gp = fit_global(train)
    x = logit(train["p_mkt"].values)
    y = train["y"].values.astype(float)
    if len(y) < 10 or len(np.unique(y)) < 2:
        return gp
    d = pd.to_datetime(train["date"], errors="coerce")
    if d.notna().any():
        age = (d.max() - d).dt.days.fillna(0).clip(lower=0).values.astype(float)
    else:
        age = np.zeros(len(train))
    w = np.exp(-math.log(2.0) * age / 90.0)
    if w.sum() <= 0:
        return gp
    a, b = fit_platt_w(x, y, w)
    neff = float(w.sum() ** 2 / max(float((w ** 2).sum()), 1e-12))
    ws = neff / (neff + K_REC)
    return (ws * a + (1 - ws) * gp[0], ws * b + (1 - ws) * gp[1])


def predict_platt_params(model, df):
    return apply_platt(model[0], model[1], df["p_mkt"].values)


def bin20_key(df):
    p = pd.to_numeric(df["p_mkt"], errors="coerce").fillna(0.5).values.astype(float)
    return np.clip(np.floor(np.clip(p, 0.0, 1.0) * 20.0).astype(int), 0, 19)


def fit_bin20_eb(train):
    gp = fit_global(train)
    p = pd.to_numeric(train["p_mkt"], errors="coerce").fillna(0.5).values.astype(float)
    y = train["y"].values.astype(float)
    bins = bin20_key(train)
    rates = np.zeros(20)
    for b in range(20):
        m = bins == b
        n = int(m.sum())
        center = (b + 0.5) / 20.0
        pg = float(apply_platt(gp[0], gp[1], center))
        if n > 0:
            ybar = float(y[m].mean())
            rates[b] = (n * ybar + K_BIN * pg) / (n + K_BIN)
        else:
            rates[b] = pg
    rates = -pava_nonincreasing(-rates)
    return rates


def predict_bin20_eb(model, df):
    return model[bin20_key(df)]


def sport_market_key(df):
    return df["sport"].astype(str) + "|" + df["market"].astype(str)


def predict_side_pair_symmetric(model, df):
    """Global Platt then average YES/NO calibrated estimates per ladder line."""
    p_side = apply_platt(model[0], model[1], df["p_mkt"].values)
    side = df["_side_l"].astype(str).str.lower().values
    q = np.where(side == "yes", p_side, 1.0 - p_side)
    q2 = q.copy()
    if "ladder" in df.columns and "line_num" in df.columns:
        line_num = pd.to_numeric(df["line_num"], errors="coerce").values
        ok = np.isfinite(line_num)
        if ok.any():
            tmp = pd.DataFrame({
                "date": df["date"].astype(str).values[ok],
                "ladder": df["ladder"].astype(str).values[ok],
                "line_num": line_num[ok],
                "pos": np.where(ok)[0],
                "q": q[ok],
            })
            means = tmp.groupby(["date", "ladder", "line_num"])["q"].transform("mean").values
            q2[tmp["pos"].values] = means
    out = np.where(side == "yes", q2, 1.0 - q2)
    return np.clip(out, 0.001, 0.999)


def predict_ladder_monotone(model, df):
    """Global Platt then per-ladder PAVA non-increasing projection in line."""
    p_side = apply_platt(model[0], model[1], df["p_mkt"].values)
    side = df["_side_l"].astype(str).str.lower().values
    q = np.where(side == "yes", p_side, 1.0 - p_side)
    q2 = q.copy()
    if "ladder" in df.columns and "line_num" in df.columns:
        line_num = pd.to_numeric(df["line_num"], errors="coerce").values
        ok = np.isfinite(line_num)
        if ok.any():
            tmp = pd.DataFrame({
                "ladder": df["ladder"].astype(str).values[ok],
                "line_num": line_num[ok],
                "pos": np.where(ok)[0],
                "q": q[ok],
            })
            for _, grp in tmp.groupby("ladder", sort=False):
                if grp["line_num"].nunique() < 2:
                    continue
                agg = grp.groupby("line_num", sort=True)["q"].mean()
                proj = pava_nonincreasing(agg.values)
                mp = dict(zip(agg.index.values.tolist(), proj.tolist()))
                q2[grp["pos"].values] = grp["line_num"].map(mp).astype(float).values
    out = np.where(side == "yes", q2, 1.0 - q2)
    return np.clip(out, 0.001, 0.999)


def fit_quad_logit(train):
    gp = fit_global(train)
    y = train["y"].values.astype(float)
    x = logit(train["p_mkt"].values)
    if len(y) < 100 or len(np.unique(y)) < 2 or np.nanstd(x) < 1e-9:
        return ("global", gp, 0.0, 1.0)
    mu = float(np.mean(x))
    sd = float(np.std(x))
    if not np.isfinite(sd) or sd < 1e-9:
        sd = 1.0
    xs = (x - mu) / sd
    X = np.column_stack([xs, xs * xs])
    try:
        clf = LogisticRegression(C=1.0, fit_intercept=True, max_iter=2000, solver="lbfgs")
        clf.fit(X, y)
        return ("quad", clf, mu, sd)
    except Exception:
        return ("global", gp, 0.0, 1.0)


def predict_quad_logit(model, df):
    kind, obj, mu, sd = model
    if kind == "global":
        return apply_platt(obj[0], obj[1], df["p_mkt"].values)
    x = logit(df["p_mkt"].values)
    xs = (x - mu) / sd
    X = np.column_stack([xs, xs * xs])
    return np.clip(obj.predict_proba(X)[:, 1], 0.001, 0.999)


def fit_ttt_band_platt(train):
    gp = fit_global(train)
    params = {}
    keys = ttt_band_key(train)
    for key in np.unique(keys):
        m = keys == key
        sub = train[m]
        y = sub["y"].values.astype(float)
        n = int(m.sum())
        if n >= 30 and len(np.unique(y)) == 2:
            a_s, b_s = fit_platt(logit(sub["p_mkt"].values), y)
            w = n / (n + K_TTT)
            params[key] = (w * a_s + (1 - w) * gp[0], w * b_s + (1 - w) * gp[1])
        else:
            params[key] = gp
    return params, gp


def predict_ttt_band_platt(model, df):
    params, gp = model
    p = apply_platt(gp[0], gp[1], df["p_mkt"].values)
    keys = ttt_band_key(df)
    for key, (a, b) in params.items():
        m = keys == key
        if m.any():
            p[m] = apply_platt(a, b, df["p_mkt"].values[m])
    return p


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
    return d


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

    for sname, m in subsets.items():
        if m.sum() < 1:
            continue
        y = y_all[m]
        ask = ask_all[m]
        fair = fair_all[m]
        prof_pre, cap_pre, prof_post, cap_post = flat1_roi_components(y, ask)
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
        pg_all = df["p_GLOBAL_PLATT"].values.astype(float) if "p_GLOBAL_PLATT" in df.columns else np.full(len(df), np.nan)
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
            for bname, base in [("raw_fair", fair), ("global_platt", pg)]:
                okb = np.isfinite(base)
                if okb.sum() < 50:
                    continue
                yy = y[okb]
                pp = p[okb]
                bb = np.clip(base[okb], 0.001, 0.999)
                bdelta = (pp - yy) ** 2 - (bb - yy) ** 2
                ldelta = (-(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))
                          - (-(yy * np.log(bb) + (1 - yy) * np.log(1 - bb))))
                for metric, vec in [("brier_delta", bdelta), ("logloss_delta", ldelta)]:
                    bg = boot_mean_diff(vec, gids, seed=SEED + 11)
                    bd = boot_mean_diff(vec, dates, seed=SEED + 13)
                    if bg["estimate"] is None or bd["estimate"] is None:
                        continue
                    out_ledger.append({
                        "kind": "calibration", "protocol": protocol, "variant": v, "subset": sname,
                        "metric": metric, "baseline": bname, "estimate": float(np.mean(vec)),
                        "ci_game_lo": bg["ci_lo"], "ci_game_hi": bg["ci_hi"],
                        "ci_date_lo": bd["ci_lo"], "ci_date_hi": bd["ci_hi"],
                        "p_game": bg["p_two"], "p_date": bd["p_two"],
                        "p_value": max(bg["p_two"], bd["p_two"]),
                        "n": int(okb.sum()), "n_dates": int(pd.Series(dates).nunique()),
                        "n_gids": int(pd.Series(gids).nunique()),
                    })
            fee = fee1(ask)
            take = p > (ask + fee)
            n_take = int(take.sum())
            if n_take >= 50:
                yt = y[take]
                at = ask[take]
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
    hp = np.empty(m)
    prev = 0.0
    for rank in range(1, m + 1):
        idx = order[rank - 1]
        val = min(1.0, (m - rank + 1) * ranked[rank - 1])
        prev = max(prev, val)
        hp[idx] = prev
    out_h[ok] = hp
    return out_q, out_h


def prep_schema(df, is_f3):
    df = df.copy()
    df["date"] = df["date"].astype(str) if "date" in df.columns else df["slate_date"].astype(str)
    df["gid"] = df["gid"].astype(str) if "gid" in df.columns else df["game_key"].astype(str)
    df["side"] = df["side"].astype(str).str.lower()
    if is_f3:
        df["p_mkt"] = pd.to_numeric(df["mid"], errors="coerce")
        miss = df["p_mkt"].isna()
        if miss.any():
            df.loc[miss, "p_mkt"] = (pd.to_numeric(df["bid"], errors="coerce")[miss] +
                                     pd.to_numeric(df["ask"], errors="coerce")[miss]) / 2.0
        df["market"] = df["market_type"].astype(str)
        df["player_key"] = df["player_n"].fillna("").astype(str)
        df["is_player_market"] = df["market"].str.startswith("prop_")
    else:
        df["p_mkt"] = pd.to_numeric(df["fair"], errors="coerce")
        df["market"] = df["market"].astype(str)
        df["player_key"] = df["player_key"].fillna("").astype(str)
        df["is_player_market"] = df["market"].str.startswith("player_") | df["market"].isin(["pts", "ast", "reb", "tpm"])
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["y"] = pd.to_numeric(df["hit"], errors="coerce")
    df["sport"] = df["sport"].astype(str)
    df["line_role"] = "main"
    df = assign_ladder_roles(df)
    df["_side_l"] = df["side"].values
    return df


def main():
    log("[bench] loading inputs")
    hist = pd.read_parquet(find_file("hist_realvig.parquet"))
    f3 = pd.read_parquet(find_file("f3_realask.parquet"))
    log(f"[bench] hist {hist.shape} f3 {f3.shape}")

    hist = prep_schema(hist, is_f3=False)
    f3 = prep_schema(f3, is_f3=True)

    # coverage
    coverage = {
        "hist_rows": int(len(hist)), "hist_dates": int(hist.date.nunique()),
        "hist_by_sport": hist.sport.value_counts().to_dict(),
        "hist_price_source_synthetic_rows": 0,
        "f3_rows": int(len(f3)), "f3_tickers": int(f3["ticker"].nunique()),
        "f3_dates": int(f3.date.nunique()), "f3_date_min": str(f3.date.min()),
        "f3_date_max": str(f3.date.max()), "f3_by_sport": f3.sport.value_counts().to_dict(),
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

    # monotonic violation diagnostics
    iso_diag = {}
    for name, d in [("hist", hist), ("f3", f3)]:
        tab = d[["ladder", "line_num", "p_mkt"]].dropna(subset=["line_num"])
        pc = tab.groupby(["ladder", "line_num"])["p_mkt"].mean().reset_index()
        n_lad_multi = n_pairs = n_viol = 0
        for lad, g in pc.groupby("ladder"):
            if g["line_num"].nunique() < 2:
                continue
            n_lad_multi += 1
            g = g.sort_values("line_num")
            vals = g["p_mkt"].values
            n_pairs += len(vals) - 1
            n_viol += int((np.diff(vals) > 1e-12).sum())
        iso_diag[name] = {"ladders_multi_rung": int(n_lad_multi), "adjacent_pairs": int(n_pairs),
                          "monotonicity_violations": int(n_viol),
                          "violation_rate": float(n_viol / n_pairs) if n_pairs else None}

    # split audits
    split_audits = {}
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

    # ---- compute OOS predictions ----
    # hist H1/H2
    hist_oos_parts = []
    for fn, train_seasons, test_season in [
        ("H1", ["2023-24"], "2024-25"),
        ("H2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = hist[hist["season"].isin(train_seasons)]
        te = hist[(hist["season"] == test_season) & (~hist["sport"].eq("NCAAB") if fn == "H1" else True)]
        te_idx = te.index
        glob_fit = fit_global(tr)
        models = {
            "GLOBAL_PLATT": glob_fit,
            "RECENCY_WEIGHTED_PLATT": fit_recency_weighted_platt(tr),
            "BIN20_EB_RATE_SHRINK": fit_bin20_eb(tr),
            "SPORT_MARKET_EB_PLATT": fit_platt_segments(tr, sport_market_key, k=K_SMKT),
            "SIDE_PAIR_SYMMETRIC_PLATT": glob_fit,
            "LADDER_MONOTONE_CALIBRATED": glob_fit,
            "QUADRATIC_LOGIT_CALIBRATION": fit_quad_logit(tr),
        }
        predictors = {
            "RECENCY_WEIGHTED_PLATT": predict_platt_params,
            "BIN20_EB_RATE_SHRINK": predict_bin20_eb,
            "SPORT_MARKET_EB_PLATT": lambda m, d: predict_platt_segments(m, d, sport_market_key),
            "SIDE_PAIR_SYMMETRIC_PLATT": predict_side_pair_symmetric,
            "LADDER_MONOTONE_CALIBRATED": predict_ladder_monotone,
            "QUADRATIC_LOGIT_CALIBRATION": predict_quad_logit,
        }
        for v in NEW_VARIANTS:
            hist.loc[te_idx, f"p_{v}"] = predictors[v](models[v], te)
        hist.loc[te_idx, "p_GLOBAL_PLATT"] = predict_global(models["GLOBAL_PLATT"], te)
        hist_oos_parts.append(hist.loc[te_idx])
        log(f"[bench] hist {fn} fit/predict done train={len(tr)} test={len(te)}")
    hist_oos = pd.concat(hist_oos_parts, axis=0).sort_values(["date", "row_id"]).reset_index(drop=True)

    # f3 Design-B walk-forward (fit per fold on F3 train dates; all 7 variants incl. F3-only)
    f3_oos_parts = []
    for fn, tr_s, tr_e, te_s, te_e in f3_folds:
        tr = f3[(f3.date >= tr_s) & (f3.date <= tr_e)]
        te = f3[(f3.date >= te_s) & (f3.date <= te_e)]
        te_idx = te.index
        glob_fit = fit_global(tr)
        models = {
            "GLOBAL_PLATT": glob_fit,
            "RECENCY_WEIGHTED_PLATT": fit_recency_weighted_platt(tr),
            "BIN20_EB_RATE_SHRINK": fit_bin20_eb(tr),
            "SPORT_MARKET_EB_PLATT": fit_platt_segments(tr, sport_market_key, k=K_SMKT),
            "SIDE_PAIR_SYMMETRIC_PLATT": glob_fit,
            "LADDER_MONOTONE_CALIBRATED": glob_fit,
            "QUADRATIC_LOGIT_CALIBRATION": fit_quad_logit(tr),
        }
        predictors = {
            "RECENCY_WEIGHTED_PLATT": predict_platt_params,
            "BIN20_EB_RATE_SHRINK": predict_bin20_eb,
            "SPORT_MARKET_EB_PLATT": lambda m, d: predict_platt_segments(m, d, sport_market_key),
            "SIDE_PAIR_SYMMETRIC_PLATT": predict_side_pair_symmetric,
            "LADDER_MONOTONE_CALIBRATED": predict_ladder_monotone,
            "QUADRATIC_LOGIT_CALIBRATION": predict_quad_logit,
        }
        for v in NEW_VARIANTS:
            f3.loc[te_idx, f"p_{v}"] = predictors[v](models[v], te)
        f3.loc[te_idx, "p_GLOBAL_PLATT"] = predict_global(models["GLOBAL_PLATT"], te)
        f3_oos_parts.append(f3.loc[te_idx])
        log(f"[bench] f3 {fn} fit/predict done train={len(tr)} test={len(te)}")
    f3_oos = pd.concat(f3_oos_parts, axis=0).sort_values(["date", "row_id"]).reset_index(drop=True)

    # f3_priorfit: zero-refit from ALL hist real-vig -> all F3 rows (variants 1-4 only;
    # F3-only variants cannot be fit on historical data and are not applicable)
    f3_prior = f3.copy()
    glob_h = fit_global(hist)
    f3_prior["p_GLOBAL_PLATT"] = predict_global(glob_h, f3_prior)
    models_h = {
        "RECENCY_WEIGHTED_PLATT": fit_recency_weighted_platt(hist),
        "BIN20_EB_RATE_SHRINK": fit_bin20_eb(hist),
        "SPORT_MARKET_EB_PLATT": fit_platt_segments(hist, sport_market_key, k=K_SMKT),
        "SIDE_PAIR_SYMMETRIC_PLATT": glob_h,
        "LADDER_MONOTONE_CALIBRATED": glob_h,
        "QUADRATIC_LOGIT_CALIBRATION": fit_quad_logit(hist),
    }
    predictors_h = {
        "RECENCY_WEIGHTED_PLATT": predict_platt_params,
        "BIN20_EB_RATE_SHRINK": predict_bin20_eb,
        "SPORT_MARKET_EB_PLATT": lambda m, d: predict_platt_segments(m, d, sport_market_key),
        "SIDE_PAIR_SYMMETRIC_PLATT": predict_side_pair_symmetric,
        "LADDER_MONOTONE_CALIBRATED": predict_ladder_monotone,
        "QUADRATIC_LOGIT_CALIBRATION": predict_quad_logit,
    }
    for v in VARIANTS_PRIOR:
        f3_prior[f"p_{v}"] = predictors_h[v](models_h[v], f3_prior)
    for v in F3_ONLY_VARIANTS:
        f3_prior[f"p_{v}"] = np.nan
    split_audits["PRIORFIT"] = {
        "train_rows": int(len(hist)), "train_max_date": str(hist.date.max()),
        "test_min_date": str(f3_prior.date.min()), "test_max_date": str(f3_prior.date.max()),
        "train_after_test": bool(hist.date.max() >= f3_prior.date.min()),
        "gid_overlap": int(len(set(hist.gid) & set(f3_prior.gid))),
    }

    # ---- references ----
    for dfp in [hist_oos, f3_oos, f3_prior]:
        dfp["p_RAW_FAIR"] = dfp["p_mkt"].values
        dfp["p_RAW_ASK"] = dfp["ask"].values

    # ---- evaluate ----
    out_cells, out_ledger, out_near = [], [], []
    variants_f3 = NEW_VARIANTS
    variants_prior = VARIANTS_PRIOR
    for protocol, dfp, variants in [
        ("hist_oos", hist_oos, VARIANTS_HIST),
        ("f3_oos", f3_oos, variants_f3),
        ("f3_priorfit", f3_prior, variants_prior),
    ]:
        evaluate_protocol(dfp, protocol, variants, out_cells, out_ledger, out_near)
        log(f"[bench] evaluated {protocol}: cells={len(out_cells)} ledger={len(out_ledger)}")

    # raw fair/ask reference cell summaries (descriptive, not tested variants)
    for protocol, dfp in [("hist_oos", hist_oos), ("f3_oos", f3_oos), ("f3_priorfit", f3_prior)]:
        for refname, col in [("RAW_FAIR", "p_mkt"), ("RAW_ASK", "ask")]:
            for sname, m in [
                ("all", np.ones(len(dfp), dtype=bool)),
                ("main_yes", (dfp["line_role"] == "main") & (dfp["_side_l"] == "yes")),
                ("main_no", (dfp["line_role"] == "main") & (dfp["_side_l"] == "no")),
                ("near_miss_yes", (dfp["line_role"] == "near_miss") & (dfp["_side_l"] == "yes")),
                ("near_miss_no", (dfp["line_role"] == "near_miss") & (dfp["_side_l"] == "no")),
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
                    "n": int(m.sum()),
                    "n_dates": int(pd.Series(dfp["date"].astype(str).values[m]).nunique()),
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
        ledger["study_id"] = "FBQ-FS-20261229-1534-0096"

    cal_led = ledger[ledger["kind"] == "calibration"] if len(ledger) else ledger
    roi_led = ledger[ledger["kind"] == "roi_take"] if len(ledger) else ledger
    ben = cal_led[(cal_led["estimate"] < 0) & (cal_led["ci_game_hi"] < 0) & (cal_led["ci_date_hi"] < 0) &
                  (cal_led["q_bh"] <= 0.05) & (cal_led["p_holm"] <= 0.05)] if len(cal_led) else cal_led
    harm = cal_led[(cal_led["estimate"] > 0) & (cal_led["q_bh"] <= 0.05) & (cal_led["p_holm"] <= 0.05)] if len(cal_led) else cal_led
    roi_ben = roi_led[(roi_led["estimate"] > 0) & (roi_led["ci_date_lo"] > 0) &
                      (roi_led["p_value"] <= 0.05) & (roi_led["q_bh"] <= 0.05)] if len(roi_led) else roi_led
    summary = {
        "study_id": "FBQ-FS-20261229-1534-0096",
        "family": "calibration_probability_models",
        "seed": SEED, "B_boot": B_BOOT,
        "variants_new": NEW_VARIANTS,
        "variants_hist_oos": VARIANTS_HIST,
        "variants_f3_oos": variants_f3,
        "variants_f3_priorfit": variants_prior,
        "f3_only_variants": sorted(F3_ONLY_VARIANTS),
        "references": REFERENCES,
        "coverage": coverage, "role_counts": role_counts,
        "iso_diag": iso_diag,
        "split_audits": split_audits,
        "leakage_checks": {
            "cutoff": CUTOFF,
            "hist_max_date": str(hist.date.max()), "f3_max_date": str(f3.date.max()),
            "hist_train_after_test": bool(any(split_audits[k]["train_after_test"] for k in ["H1", "H2"])),
            "f3_train_after_test": bool(any(split_audits[k]["train_after_test"] for k in ["F3A", "F3B", "F3C"])),
            "priorfit_train_after_test": bool(split_audits["PRIORFIT"]["train_after_test"]),
            "zero_gid_overlap_hist": bool(split_audits["H1"]["gid_overlap"] == 0 and split_audits["H2"]["gid_overlap"] == 0),
            "zero_gid_overlap_f3": bool(all(split_audits[k]["gid_overlap"] == 0 for k in ["F3A", "F3B", "F3C"])),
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
    cells.to_csv(OUT / "calibration_summary.csv", index=False)
    ledger.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
    near.to_csv(OUT / "near_miss_diagnostics.csv", index=False)
    json.dump(sanitize(summary), open(OUT / "bench_results.json", "w"), indent=2)

    pred_cols = ["row_id", "date", "gid", "sport", "market", "side", "line_role", "ask", "p_mkt", "y",
                 "p_RAW_FAIR", "p_RAW_ASK", "p_GLOBAL_PLATT"] + [f"p_{v}" for v in NEW_VARIANTS]
    if "minutes_to_tip" in f3_oos.columns:
        pred_cols.append("minutes_to_tip")
    if "volume" in f3_oos.columns:
        pred_cols.append("volume")
    for name, dfp in [("preds_hist_oos", hist_oos), ("preds_f3_oos", f3_oos), ("preds_f3_priorfit", f3_prior)]:
        cols = [c for c in pred_cols if c in dfp.columns]
        out = dfp[cols].copy()
        out["outcome"] = out["y"].values
        out["p_market"] = out["ask"].values
        out["group"] = out["gid"].values
        out.to_parquet(OUT / f"{name}.parquet", index=False)
    log(f"[bench] saved outputs; ledger rows={len(ledger)} cells={len(cells)} near={len(near)}")
    print(json.dumps(sanitize({
        "n_ledger_rows": len(ledger), "n_calibration_tests": int(len(cal_led)),
        "n_roi_take_tests": int(len(roi_led)),
        "n_beneficial_cal_survivors": int(len(ben)),
        "n_roi_survivors": int(len(roi_ben)),
        "min_q_bh": summary["min_q_bh"],
    }), indent=2))


if __name__ == "__main__":
    main()
