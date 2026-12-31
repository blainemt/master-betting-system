#!/usr/bin/env python3
"""GH-039 worker v2 (finished successor to gh039_worker.py v1, which stopped at a
partial write): StatScout-style trust-score composite ablation + cross-book
same-line consensus vs raw ask.

Reads exported parquet inputs from AGENT37_INPUT_DIR (or --inputs); writes
gh039_results.json + gh039_oos.parquet to AGENT37_OUTPUT_DIR (or --out-dir).

Design:
- Historical legs: fs_parlay_legs alt_dist==0 NBA/NFL/NHL main lines only,
  price_source in {consensus_main, book_contract} (real vig; translated_main_fair
  synthetic rows are excluded at prep stage and never used for any ROI claim).
- Components recomputed leakage-free from player game logs: strictly prior dates
  only (searchsorted 'left' on ET/slate date ordinal), expanding window.
  Original v1 operationalization kept (unsigned |z| closeness, unsigned tanh
  trend) AND side-aware corrections added as separate arms (z_side, trend_side,
  S_sa) so conclusions do not hinge on the v1 side-flip flaw.
- Season-by-season walk-forward: train seasons[:i] -> test seasons[i].
- Transfer arms: frozen historical models -> real Kalshi 85-95 legs (k85) and
  Dec-2026 F3 real Kalshi legs (80-95 gated). Taker fee ceil(0.07*p*(1-p)*100)/100.
  No maker claim is made anywhere in this study.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import time
import unicodedata
import zlib
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 390039
R_BOOT = 1000
FEE_K = 0.07
BANDS = [(0.0, 0.35), (0.35, 0.50), (0.50, 0.65), (0.65, 0.80), (0.80, 0.95), (0.95, 1.01)]
BAND_LABELS = ["<35", "35-50", "50-65", "65-80", "80-95", ">95"]
MKT_COL = {
    "NBA": {"pts": "m_pts", "reb": "m_reb", "ast": "m_ast", "tpm": "m_tpm"},
    "NFL": {"player_receptions": "m_receptions", "player_reception_yds": "m_rec_yds",
            "player_rush_yds": "m_rush_yds", "player_pass_yds": "m_pass_yds"},
    "NHL": {"player_points": "m_points", "player_shots_on_goal": "m_sog"},
}
MKT_KEY = {"NBA": {"pts": "player_points", "reb": "player_rebounds",
                   "ast": "player_assists", "tpm": "player_threes"},
           "NFL": {"player_receptions": "player_receptions",
                   "player_reception_yds": "player_reception_yds",
                   "player_rush_yds": "player_rush_yds",
                   "player_pass_yds": "player_pass_yds"},
           "NHL": {"player_points": "player_points",
                   "player_shots_on_goal": "player_shots_on_goal"}}
T0 = time.time()


def log(msg):
    print(f"[gh039v2 {time.time() - T0:7.1f}s] {msg}", flush=True)


def to_jsonable(o):
    if isinstance(o, dict):
        return {str(k): to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, np.ndarray):
        return to_jsonable(o.tolist())
    if o is pd.NaT or o is None:
        return None
    try:
        if pd.isna(o):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(o, datetime):
        return o.isoformat()
    return o


def fee_cent(price):
    p = np.asarray(price, dtype=np.float64)
    return np.ceil(FEE_K * p * (1.0 - p) * 100.0) / 100.0


def qlogit(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=np.float64), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def stable_seed(*args):
    s = "|".join(str(a) for a in args)
    return (zlib.crc32(s.encode()) ^ SEED) % (2 ** 31 - 1)


def bh_q(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    n = len(p)
    order = np.argsort(p)
    ranks = np.empty(n)
    ranks[order] = np.arange(1, n + 1)
    q = p * n / ranks
    # enforce monotonicity from largest p down
    qs = q[order][::-1]
    qs = np.minimum.accumulate(qs)[::-1]
    out = np.empty(n)
    out[order] = np.clip(qs, 0, 1)
    return out


def holm_p(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    n = len(p)
    order = np.argsort(p)
    adj = (n - np.arange(n)) * p[order]
    adj = np.maximum.accumulate(adj)
    out = np.empty(n)
    out[order] = np.clip(adj, 0, 1)
    return out


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_key_of(full: str) -> str:
    n = norm_name(full)
    if not n:
        return ""
    toks = [t for t in n.split(" ") if t]
    if len(toks) == 1:
        return toks[0].upper()
    return (toks[0][0] + toks[-1]).upper()


def date_ord(series):
    d = pd.to_datetime(series.astype(str), errors="coerce")
    arr = d.to_numpy(dtype="datetime64[D]").astype(np.float64)
    arr[d.isna().to_numpy()] = np.nan
    return d, pd.Series(arr, index=series.index)


# --------------------------------------------------------------- components
def compute_components(legs: pd.DataFrame, logs: pd.DataFrame, sport: str) -> pd.DataFrame:
    """Leakage-free trailing components. legs need: player_norm, date, market
    (MKT_COL keys for sport), side (YES/NO), line. logs need: player, date,
    <stat cols>. Strictly prior dates only (searchsorted left)."""
    legs = legs.copy().reset_index(drop=True)
    n = len(legs)
    for c in ["comp_H", "comp_N", "comp_L", "comp_T", "n_prior", "prior_mean",
              "prior_sd", "trend_raw", "z_side", "trend_side", "comp_L_sa", "comp_T_sa"]:
        legs[c] = np.nan
    if n == 0:
        return legs
    logs = logs.copy()
    logs["player_norm"] = logs["player"].map(norm_name)
    _, legs_ord = date_ord(legs["date"])
    legs["_ord"] = legs_ord
    legs["_side_yes"] = (legs["side"].astype(str).str.upper() == "YES").to_numpy()
    _d, logs_ord = date_ord(logs["date"])
    logs["_ord"] = logs_ord
    H = legs["comp_H"].to_numpy(dtype=np.float64, copy=True)
    NN = legs["comp_N"].to_numpy(dtype=np.float64, copy=True)
    CL = legs["comp_L"].to_numpy(dtype=np.float64, copy=True)
    CT = legs["comp_T"].to_numpy(dtype=np.float64, copy=True)
    NPR = legs["n_prior"].to_numpy(dtype=np.float64, copy=True)
    PM = legs["prior_mean"].to_numpy(dtype=np.float64, copy=True)
    PSD = legs["prior_sd"].to_numpy(dtype=np.float64, copy=True)
    TR = legs["trend_raw"].to_numpy(dtype=np.float64, copy=True)
    ZS = legs["z_side"].to_numpy(dtype=np.float64, copy=True)
    TS = legs["trend_side"].to_numpy(dtype=np.float64, copy=True)
    CLS = legs["comp_L_sa"].to_numpy(dtype=np.float64, copy=True)
    CTS = legs["comp_T_sa"].to_numpy(dtype=np.float64, copy=True)
    for market, col in MKT_COL[sport].items():
        li = np.where((legs["market"] == market).to_numpy())[0]
        if len(li) == 0 or col not in logs.columns:
            continue
        sub = logs[["player_norm", "date", col, "_ord"]].dropna(subset=[col]).copy()
        sub = sub[np.isfinite(sub["_ord"].to_numpy(dtype=np.float64))]
        sub = sub.drop_duplicates(subset=["player_norm", "date"], keep="first")
        sub = sub.sort_values(["player_norm", "_ord"])
        glogs = {}
        for p, g in sub.groupby("player_norm", sort=False):
            vals = g[col].to_numpy(dtype=np.float64)
            glogs[p] = (g["_ord"].to_numpy(dtype=np.float64), vals,
                        np.concatenate([[0.0], np.cumsum(vals)]),
                        np.concatenate([[0.0], np.cumsum(vals * vals)]))
        lsub = legs.iloc[li]
        for p, gl in lsub.groupby("player_norm", sort=False):
            arr = glogs.get(p)
            if arr is None:
                continue
            ords, vals, cum, cum2 = arr
            pos = gl.index.to_numpy(dtype=np.int64)
            leg_ords = gl["_ord"].to_numpy(dtype=np.float64)
            lines = gl["line"].to_numpy(dtype=np.float64)
            yes = gl["_side_yes"].to_numpy(dtype=bool)
            idx = np.searchsorted(ords, leg_ords, side="left")
            for k in range(len(pos)):
                i = int(idx[k])
                if i < 3:
                    continue
                r = int(pos[k])
                line = float(lines[k])
                mu = cum[i] / i
                var = cum2[i] / i - mu * mu
                sd = math.sqrt(var * i / (i - 1)) if i > 1 and var > 0 else np.nan
                h_over = float(np.count_nonzero(vals[:i] > line)) / i
                h = h_over if yes[k] else 1.0 - h_over
                z_over = (mu - line) / sd if np.isfinite(sd) and sd > 1e-9 else np.nan
                trend = np.nan
                if i >= 8:
                    last5_mean = (cum[i] - cum[i - 5]) / 5.0
                    rest_n = i - 5
                    rest_mean = cum[rest_n] / rest_n
                    rest_var = cum2[rest_n] / rest_n - rest_mean * rest_mean
                    rest_sd = math.sqrt(rest_var * rest_n / (rest_n - 1)) if rest_var > 0 else np.nan
                    if np.isfinite(rest_sd) and rest_sd > 1e-9:
                        trend = (last5_mean - rest_mean) / rest_sd
                sign = 1.0 if yes[k] else -1.0
                H[r] = min(max(h, 0.0), 1.0)
                NN[r] = min(i, 30) / 30.0
                CL[r] = (1.0 / (1.0 + abs(z_over))) if np.isfinite(z_over) else np.nan
                CT[r] = (0.5 + 0.5 * math.tanh(trend)) if np.isfinite(trend) else np.nan
                NPR[r] = float(i)
                PM[r] = mu
                PSD[r] = sd
                TR[r] = trend
                ZS[r] = sign * z_over if np.isfinite(z_over) else np.nan
                TS[r] = sign * trend if np.isfinite(trend) else np.nan
                CLS[r] = ((1.0 / (1.0 + math.exp(-max(min(sign * z_over, 30), -30))))
                          if np.isfinite(z_over) else np.nan)
                CTS[r] = (0.5 + 0.5 * math.tanh(sign * trend)) if np.isfinite(trend) else np.nan
    legs["comp_H"], legs["comp_N"], legs["comp_L"], legs["comp_T"] = H, NN, CL, CT
    legs["n_prior"], legs["prior_mean"], legs["prior_sd"] = NPR, PM, PSD
    legs["trend_raw"] = TR
    legs["z_side"], legs["trend_side"] = ZS, TS
    legs["comp_L_sa"], legs["comp_T_sa"] = CLS, CTS
    legs["abs_z"] = (legs["line"] - legs["prior_mean"]).abs() / legs["prior_sd"].replace(0, np.nan)
    return legs.drop(columns=["_ord", "_side_yes"], errors="ignore")


def add_consensus(legs: pd.DataFrame, cons: pd.DataFrame, sport: str) -> pd.DataFrame:
    mk = MKT_KEY[sport]
    l = legs.copy()
    l["market_k"] = l["market"].map(mk)
    c = cons[cons["sport"] == sport].copy()
    j = l.merge(c, left_on=["date", "market_k", "player_norm", "line"],
                right_on=["et_date", "market", "player_norm", "line"],
                how="left", suffixes=("", "_c"))
    return j.drop(columns=[c for c in ["market_c", "et_date"] if c in j.columns])


def add_comp_c(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "n_books_close" in df.columns:
        df["comp_C"] = np.where(df["n_books_close"].notna(),
                                np.minimum(df["n_books_close"].fillna(0).to_numpy(dtype=float), 10) / 10.0,
                                np.nan)
    else:
        df["comp_C"] = np.nan
        df["n_books_close"] = np.nan
    return df


def composite_score(df: pd.DataFrame, side_aware: bool = False) -> pd.Series:
    w = {"comp_H": 0.30, "comp_N": 0.20,
         "comp_L_sa" if side_aware else "comp_L": 0.25,
         "comp_T_sa" if side_aware else "comp_T": 0.15,
         "comp_C": 0.10}
    num = np.zeros(len(df))
    den = np.zeros(len(df))
    for k, wk in w.items():
        if k not in df.columns:
            continue
        v = pd.to_numeric(df[k], errors="coerce").to_numpy(dtype=np.float64)
        ok = np.isfinite(v)
        num += np.where(ok, wk * np.clip(v, 0.0, 1.0), 0.0)
        den += np.where(ok, wk, 0.0)
    out = np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)
    core_ok = (pd.to_numeric(df.get("comp_H"), errors="coerce").notna().to_numpy()
               & pd.to_numeric(df.get("comp_N"), errors="coerce").notna().to_numpy())
    out = np.where(core_ok, out, np.nan)
    return pd.Series(out, index=df.index)


def raw_features(df: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=df.index)
    X["ask_logit"] = qlogit(pd.to_numeric(df["ask"], errors="coerce"))
    X["H"] = pd.to_numeric(df.get("comp_H"), errors="coerce")
    X["Nlog"] = np.log1p(pd.to_numeric(df.get("n_prior"), errors="coerce"))
    X["Labs"] = pd.to_numeric(df.get("abs_z"), errors="coerce")
    X["Zside"] = pd.to_numeric(df.get("z_side"), errors="coerce")
    X["Traw"] = pd.to_numeric(df.get("trend_raw"), errors="coerce")
    X["Tside"] = pd.to_numeric(df.get("trend_side"), errors="coerce")
    X["Clog"] = np.log1p(pd.to_numeric(df.get("n_books_close"), errors="coerce"))
    return X


def fit_standardizer(Xtr: pd.DataFrame) -> dict:
    mu = Xtr.mean(skipna=True)
    sd = Xtr.std(skipna=True).replace(0.0, 1.0).fillna(1.0)
    return {"mu": mu, "sd": sd}


def apply_standardizer(X: pd.DataFrame, st: dict) -> pd.DataFrame:
    return ((X - st["mu"]) / st["sd"]).fillna(0.0)


def market_dummies(train: pd.DataFrame, test: pd.DataFrame):
    cats = sorted(set(train["market"].astype(str)) | set(test["market"].astype(str)))
    tr = pd.DataFrame({f"mkt_{c}": (train["market"].astype(str) == c).astype(float) for c in cats},
                      index=train.index)
    te = pd.DataFrame({f"mkt_{c}": (test["market"].astype(str) == c).astype(float) for c in cats},
                      index=test.index)
    if len(cats) > 1:
        tr = tr.drop(columns=[f"mkt_{cats[0]}"])
        te = te.drop(columns=[f"mkt_{cats[0]}"])
    return tr, te


def logistic_fit_predict(Xtr, ytr, Xte, C=1.0):
    from sklearn.linear_model import LogisticRegression
    clf = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    clf.fit(np.asarray(Xtr, dtype=np.float64), np.asarray(ytr, dtype=np.int64))
    return clf, clf.predict_proba(np.asarray(Xte, dtype=np.float64))[:, 1]


def gbdt_fit_predict(Xtr, ytr, Xte, seed):
    from sklearn.ensemble import HistGradientBoostingClassifier
    clf = HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.08, max_leaf_nodes=31,
        min_samples_leaf=40, l2_regularization=1.0, random_state=seed)
    clf.fit(np.asarray(Xtr, dtype=np.float64), np.asarray(ytr, dtype=np.int64))
    return clf, clf.predict_proba(np.asarray(Xte, dtype=np.float64))[:, 1]


def calib_slope(y, p):
    from sklearn.linear_model import LogisticRegression
    y = np.asarray(y, dtype=np.int64)
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-5, 1 - 1e-5)
    if len(np.unique(y)) < 2 or len(y) < 20:
        return np.nan, np.nan
    clf = LogisticRegression(C=1e6, max_iter=2000, solver="lbfgs")
    clf.fit(qlogit(p).reshape(-1, 1), y)
    return float(clf.coef_[0][0]), float(clf.intercept_[0])


def metrics(y, p):
    y = np.asarray(y, dtype=np.float64)
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1 - 1e-6)
    slope, icept = calib_slope(y, p)
    return {"n": int(len(y)),
            "brier": float(np.mean((p - y) ** 2)),
            "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
            "calib_slope": slope, "calib_intercept": icept,
            "hit_rate": float(np.mean(y)), "mean_p": float(np.mean(p))}


def _per_date_sums(df, vals_list, date_col):
    d = df[date_col].astype(str).to_numpy()
    uniq, inv = np.unique(d, return_inverse=True)
    k = len(uniq)
    sums = [np.bincount(inv, weights=np.asarray(v, dtype=np.float64), minlength=k) for v in vals_list]
    nn = np.bincount(inv, minlength=k).astype(np.float64)
    return sums, nn, k


def cluster_bootstrap_delta(test: pd.DataFrame, col_a: str, col_b: str,
                            date_col: str, R=R_BOOT, seed=0):
    """Date-clustered bootstrap of delta (A-B) for Brier and log-loss."""
    y = test["hit"].to_numpy(dtype=np.float64)
    a = np.clip(test[col_a].to_numpy(dtype=np.float64), 1e-6, 1 - 1e-6)
    b = np.clip(test[col_b].to_numpy(dtype=np.float64), 1e-6, 1 - 1e-6)
    ea, eb = (a - y) ** 2, (b - y) ** 2
    la = -y * np.log(a) - (1 - y) * np.log(1 - a)
    lb = -y * np.log(b) - (1 - y) * np.log(1 - b)
    (sa, sb, sla, slb), nn, k = _per_date_sums(test, [ea, eb, la, lb], date_col)
    rng = np.random.default_rng(seed)
    sb_stats = np.empty(R)
    sl_stats = np.empty(R)
    for r in range(R):
        pick = rng.integers(0, k, k)
        tot = nn[pick].sum()
        sb_stats[r] = sa[pick].sum() / tot - sb[pick].sum() / tot
        sl_stats[r] = sla[pick].sum() / tot - slb[pick].sum() / tot

    def summ(stats, point):
        lo, hi = np.percentile(stats, [2.5, 97.5])
        p_two = min(1.0, 2 * min(float(np.mean(stats <= 0)), float(np.mean(stats >= 0))))
        return {"point": float(point), "ci95": [float(lo), float(hi)],
                "p_value": float(max(p_two, 1.0 / (R + 1)))}

    return {"delta_brier": float(ea.mean() - eb.mean()),
            "brier": summ(sb_stats, ea.mean() - eb.mean()),
            "delta_logloss": float(la.mean() - lb.mean()),
            "logloss": summ(sl_stats, la.mean() - lb.mean()),
            "boot_reps": R}


def cluster_bootstrap_roi(sel: pd.DataFrame, date_col: str, R=R_BOOT, seed=0):
    if sel.empty:
        return {"n": 0}
    ask = sel["ask"].to_numpy(dtype=np.float64)
    y = sel["hit"].to_numpy(dtype=np.float64)
    edge = y - ask - fee_cent(ask)
    (se,), nn, k = _per_date_sums(sel, [edge], date_col)
    rng = np.random.default_rng(seed)
    stats = np.empty(R)
    for r in range(R):
        pick = rng.integers(0, k, k)
        stats[r] = se[pick].sum() / nn[pick].sum()
    point = float(edge.mean())
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_two = min(1.0, 2 * min(float(np.mean(stats <= 0)), float(np.mean(stats >= 0))))
    return {"n": int(len(sel)), "n_dates": int(k), "edge": point,
            "ci95": [float(lo), float(hi)],
            "p_value": float(max(p_two, 1.0 / (R + 1))),
            "roi_vs_ask_stake": float(point / float(ask.mean())) if ask.mean() > 0 else None,
            "hit_rate": float(y.mean()), "ask_mean": float(ask.mean()),
            "fee_mean": float(fee_cent(ask).mean())}


def band_of(x):
    for i, (lo, hi) in enumerate(BANDS):
        if lo <= x < hi:
            return BAND_LABELS[i]
    return "na"


# --------------------------------------------------------------- Arm A
MODELS_A = ["B0_ask", "B1_hit", "B2_n", "B3_linedev", "B3s_zside", "B4_trend",
            "B4s_trendside", "B5_consensus", "B6_all5", "B6s_all5_sa",
            "B7_scout", "B7s_scout_sa", "B8_ask_scout", "B8s_ask_scout_sa",
            "B9_gbdt", "B9s_gbdt_sa"]


def fit_models_fold(train, test, sport, fold_name):
    Xtr_raw = raw_features(train)
    st = fit_standardizer(Xtr_raw)
    Ztr = apply_standardizer(Xtr_raw, st)
    Zte = apply_standardizer(raw_features(test), st)
    Mdtr, Mdte = market_dummies(train, test)
    ytr = train["hit"].to_numpy(dtype=np.int64)
    preds = {}

    def lr(cols, name, extra_tr=None, extra_te=None, mask_tr=None, mask_te=None):
        Xtr = pd.concat([Ztr[cols], Mdtr], axis=1) if cols else Mdtr
        Xte = pd.concat([Zte[cols], Mdte], axis=1) if cols else Mdte
        if extra_tr is not None:
            Xtr = pd.concat([Xtr.reset_index(drop=True), extra_tr.reset_index(drop=True)], axis=1)
            Xte = pd.concat([Xte.reset_index(drop=True), extra_te.reset_index(drop=True)], axis=1)
        if mask_tr is not None:
            _, p_sub = logistic_fit_predict(Xtr.loc[mask_tr.to_numpy()], ytr[mask_tr.to_numpy()],
                                            Xte.loc[mask_te.to_numpy()])
            p = np.full(len(test), np.nan)
            p[np.where(mask_te.to_numpy())[0]] = p_sub
            preds[name] = p
        else:
            _, preds[name] = logistic_fit_predict(Xtr, ytr, Xte)

    lr(["ask_logit"], "B0_ask")
    for name, col in {"B1_hit": "H", "B2_n": "Nlog", "B3_linedev": "Labs",
                      "B3s_zside": "Zside", "B4_trend": "Traw", "B4s_trendside": "Tside",
                      "B5_consensus": "Clog"}.items():
        lr(["ask_logit", col], name)
    lr(["ask_logit", "H", "Nlog", "Labs", "Traw", "Clog"], "B6_all5")
    lr(["ask_logit", "H", "Nlog", "Zside", "Tside", "Clog"], "B6s_all5_sa")
    for sa, nm_only, nm_ask in [(False, "B7_scout", "B8_ask_scout"),
                                (True, "B7s_scout_sa", "B8s_ask_scout_sa")]:
        scol = "S_sa" if sa else "S"
        for d in (train, test):
            d[scol] = composite_score(d, side_aware=sa)
        tr_ok = train[scol].notna()
        te_ok = test[scol].notna()
        if tr_ok.sum() > 200 and te_ok.sum() > 50:
            _, ps = logistic_fit_predict(train.loc[tr_ok, [scol]].to_numpy().reshape(-1, 1),
                                         train.loc[tr_ok, "hit"].to_numpy(dtype=np.int64),
                                         test.loc[te_ok, [scol]].to_numpy().reshape(-1, 1))
            p = np.full(len(test), np.nan)
            p[np.where(te_ok.to_numpy())[0]] = ps
            preds[nm_only] = p
            lr(["ask_logit"], nm_ask,
               extra_tr=train[[scol]], extra_te=test[[scol]],
               mask_tr=tr_ok, mask_te=te_ok)
    for cols, nm in [(["ask_logit", "H", "Nlog", "Labs", "Traw", "Clog"], "B9_gbdt"),
                     (["ask_logit", "H", "Nlog", "Zside", "Tside", "Clog"], "B9s_gbdt_sa")]:
        _, preds[nm] = gbdt_fit_predict(
            pd.concat([Ztr[cols], Mdtr], axis=1), ytr,
            pd.concat([Zte[cols], Mdte], axis=1), stable_seed(sport, fold_name, nm))
    return preds


def run_arm_a(hist, results):
    arm = {}
    oos_frames = []
    fam = []
    pooled_oos = []
    for sport in ["NBA", "NFL", "NHL"]:
        sp = hist[hist["sport"] == sport].copy()
        sp = sp[sp["hit"].notna() & sp["ask"].notna() & sp["line"].notna()]
        seasons = sorted(sp["season"].astype(str).unique())
        if len(seasons) < 2:
            continue
        folds = []
        for i in range(1, len(seasons)):
            folds.append((f"{seasons[0]}->{seasons[i]}",
                          sp[sp["season"].isin(seasons[:i])].copy(),
                          sp[sp["season"] == seasons[i]].copy()))
        oos_all = []
        for fold_name, train, test in folds:
            preds = fit_models_fold(train, test, sport, fold_name)
            t = test.copy()
            for k, v in preds.items():
                t[f"p_{k}"] = v
            t["fold"] = fold_name
            oos_all.append(t)
            log(f"armA {sport} {fold_name}: train={len(train):,} test={len(test):,}")
        oat = pd.concat(oos_all, ignore_index=True)
        oat["sport"] = sport
        pooled_oos.append(oat)
        oos_frames.append(oat)
        mrows = {}
        # raw ask baseline (no fitting at all) on all OOS rows
        raw = {"raw_ask": metrics(oat["hit"].to_numpy(), oat["ask"].to_numpy())}
        for name in MODELS_A:
            pc = f"p_{name}"
            if pc not in oat.columns:
                continue
            sub = oat[oat[pc].notna()]
            if sub.empty:
                continue
            m = metrics(sub["hit"].to_numpy(), sub[pc].to_numpy())
            if name != "B0_ask" and "p_B0_ask" in oat.columns:
                common = oat[oat[pc].notna() & oat["p_B0_ask"].notna()]
                boot = cluster_bootstrap_delta(common, pc, "p_B0_ask", "date",
                                               seed=stable_seed(sport, name, "boot"))
                m["vs_B0_brier"] = boot["brier"]
                m["vs_B0_logloss"] = boot["logloss"]
                m["delta_brier"] = boot["delta_brier"]
                m["delta_logloss"] = boot["delta_logloss"]
                fam.append({"sport": sport, "model": name,
                            "p_brier": boot["brier"]["p_value"],
                            "p_logloss": boot["logloss"]["p_value"],
                            "delta_brier": boot["delta_brier"],
                            "delta_logloss": boot["delta_logloss"]})
            sel = sub[sub[pc] > (sub["ask"] + fee_cent(sub["ask"]))]
            m["selection"] = cluster_bootstrap_roi(sel, "date",
                                                   seed=stable_seed(sport, name, "roi"))
            mrows[name] = m
        # band table: raw ask vs B6s vs B8s by ask band
        bands = {}
        oat_b = oat.copy()
        oat_b["band"] = oat_b["ask"].map(band_of)
        for bname, g in oat_b.groupby("band"):
            cell = {"n": int(len(g)), "hit_rate": float(g["hit"].mean())}
            cell["raw_ask"] = metrics(g["hit"].to_numpy(), g["ask"].to_numpy())
            for mn in ["B0_ask", "B6s_all5_sa", "B8s_ask_scout_sa"]:
                pc = f"p_{mn}"
                if pc in g.columns:
                    gg = g[g[pc].notna()]
                    if len(gg) >= 20:
                        cell[mn] = metrics(gg["hit"].to_numpy(), gg[pc].to_numpy())
            bands[bname] = cell
        arm[sport] = {"folds": [f[0] for f in folds], "n_oos": int(len(oat)),
                      "n_dates": int(oat["date"].nunique()),
                      "price_source": {str(k): int(v) for k, v in
                                       oat["price_source"].value_counts().to_dict().items()},
                      "raw_ask_baseline": raw["raw_ask"],
                      "models": mrows, "bands": bands}
        log(f"armA {sport}: B0logloss={mrows.get('B0_ask', {}).get('logloss')} "
            f"B6s={mrows.get('B6s_all5_sa', {}).get('logloss')} "
            f"B8s={mrows.get('B8s_ask_scout_sa', {}).get('logloss')}")
    if fam:
        qs = bh_q([f["p_brier"] for f in fam])
        hs = holm_p([f["p_brier"] for f in fam])
        ql = bh_q([f["p_logloss"] for f in fam])
        hl = holm_p([f["p_logloss"] for f in fam])
        for i, f in enumerate(fam):
            f["q_BH_brier"] = float(qs[i])
            f["p_Holm_brier"] = float(hs[i])
            f["q_BH_logloss"] = float(ql[i])
            f["p_Holm_logloss"] = float(hl[i])
    results["arm_a"] = {"per_sport": arm, "delta_family": fam,
                        "family_note": "BH/Holm over all B1..B9s x sport delta-Brier and delta-logloss tests vs B0 (ask_logit Platt)."}
    pooled = pd.concat(pooled_oos, ignore_index=True) if pooled_oos else pd.DataFrame()
    return pooled


# --------------------------------------------------------------- Arm C
def run_arm_c(oos: pd.DataFrame, results):
    if oos.empty:
        results["arm_c"] = {}
        return
    df = oos.copy()
    df["fair_side"] = np.where(df["side"].astype(str).str.upper() == "YES",
                               df["fair"], 1.0 - df["fair"])
    df["haircut"] = df["ask"] - df["fair_side"]
    df["resid"] = df["hit"] - df["ask"]

    def bucket_ci(sub, value_col, seed):
        if sub.empty or sub["date"].nunique() < 3:
            return None
        (s,), nn, k = _per_date_sums(sub, [sub[value_col].to_numpy(dtype=float)], "date")
        rng = np.random.default_rng(seed)
        stats = np.empty(R_BOOT)
        for r in range(R_BOOT):
            pick = rng.integers(0, k, k)
            stats[r] = s[pick].sum() / nn[pick].sum()
        lo, hi = np.percentile(stats, [2.5, 97.5])
        return [float(lo), float(hi)]

    def cov_table(col, edges_labels):
        out = {}
        vals = pd.to_numeric(df.get(col), errors="coerce")
        for lab, (lo, hi) in edges_labels:
            sub = df[(vals >= lo) & (vals < hi)] if hi is not None else df[vals >= lo]
            if sub.empty:
                out[lab] = {"n": 0}
                continue
            out[lab] = {"n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                        "mean_resid_hit_minus_ask": float(sub["resid"].mean()),
                        "resid_ci95": bucket_ci(sub, "resid", stable_seed("armc", col, lab)),
                        "mean_haircut_ask_minus_fair": float(sub["haircut"].mean()),
                        "haircut_ci95": bucket_ci(sub, "haircut", stable_seed("armcH", col, lab)),
                        "hit_rate": float(sub["hit"].mean()),
                        "ask_mean": float(sub["ask"].mean()),
                        "mean_fair_side": float(sub["fair_side"].mean())}
        return out

    cov_close = cov_table("n_books_close",
                          [("0", (0, 1)), ("1", (1, 2)), ("2", (2, 3)), ("3-4", (3, 5)),
                           ("5-6", (5, 7)), ("7+", (7, None)), ("missing", (np.nan, np.nan))])
    cov_all = cov_table("n_books_all",
                        [("1-2", (1, 3)), ("3-4", (3, 5)), ("5-6", (5, 7)), ("7+", (7, None))])
    # sample-size buckets: ask Brier vs side-aware models
    npr = pd.to_numeric(df.get("n_prior"), errors="coerce")
    samp = {}
    for lab, (lo, hi) in [("<8", (0, 8)), ("8-29", (8, 30)), (">=30", (30, None)),
                          (">=100", (100, None))]:
        sub = df[(npr >= lo) & (npr < hi)] if hi is not None else df[npr >= lo]
        cell = {"n": int(len(sub))}
        if len(sub) >= 20:
            cell["raw_ask"] = metrics(sub["hit"].to_numpy(), sub["ask"].to_numpy())
            for mn in ["B0_ask", "B6s_all5_sa", "B8s_ask_scout_sa", "B7s_scout_sa"]:
                pc = f"p_{mn}"
                if pc in sub.columns:
                    gg = sub[sub[pc].notna()]
                    if len(gg) >= 20:
                        cell[mn] = metrics(gg["hit"].to_numpy(), gg[pc].to_numpy())
            cell["mean_resid"] = float(sub["resid"].mean())
        samp[lab] = cell
    # high vs low coverage residual difference (date-cluster bootstrap, dates resampled globally)
    hi_sub = df[pd.to_numeric(df.get("n_books_close"), errors="coerce") >= 5]
    lo_sub = df[pd.to_numeric(df.get("n_books_close"), errors="coerce") <= 2]
    diff = {"point": float(hi_sub["resid"].mean() - lo_sub["resid"].mean()) if len(hi_sub) and len(lo_sub) else None,
            "n_hi": int(len(hi_sub)), "n_lo": int(len(lo_sub))}
    if len(hi_sub) > 50 and len(lo_sub) > 50:
        d2 = df[pd.to_numeric(df.get("n_books_close"), errors="coerce").isin(
            list(range(0, 3)) + list(range(5, 100)))].copy()
        d2["grp"] = np.where(pd.to_numeric(d2["n_books_close"], errors="coerce") >= 5, "hi", "lo")
        (shi, slo), nn_all, k = _per_date_sums(d2, [(d2["grp"] == "hi") * d2["resid"],
                                                  (d2["grp"] == "lo") * d2["resid"]], "date")
        (nhi, nlo), _nn, _k = _per_date_sums(d2, [(d2["grp"] == "hi").astype(float),
                                                (d2["grp"] == "lo").astype(float)], "date")
        rng = np.random.default_rng(stable_seed("armc", "hilo"))
        stats = []
        for r in range(R_BOOT):
            pick = rng.integers(0, k, k)
            thi, tlo = nhi[pick].sum(), nlo[pick].sum()
            if thi > 0 and tlo > 0:
                stats.append(shi[pick].sum() / thi - slo[pick].sum() / tlo)
        if stats:
            lo_q, hi_q = np.percentile(stats, [2.5, 97.5])
            diff["ci95"] = [float(lo_q), float(hi_q)]
            diff["p_value"] = float(min(1.0, 2 * min(np.mean(np.array(stats) <= 0),
                                                     np.mean(np.array(stats) >= 0))))
    results["arm_c"] = {"coverage_close_buckets": cov_close,
                        "coverage_all_buckets": cov_all,
                        "sample_size_buckets": samp,
                        "hi_ge5_minus_lo_le2_resid": diff,
                        "note": "Coverage from odds_hist.db exact-line distinct-book counts "
                                "(close = final 6h pre-tip). Residual = hit-ask on main-line "
                                "real-vig legs; haircut = ask - side fair (no-vig consensus)."}


# --------------------------------------------------------------- frozen transfer
def train_frozen(legs: pd.DataFrame, sport: str):
    sp = legs[legs["sport"] == sport].copy()
    sp = sp[sp["hit"].notna() & sp["ask"].notna() & sp["line"].notna()]
    if len(sp) < 500:
        return None
    sp["S_sa"] = composite_score(sp, side_aware=True)
    sp["S"] = composite_score(sp, side_aware=False)
    Xtr_raw = raw_features(sp)
    st = fit_standardizer(Xtr_raw)
    Ztr = apply_standardizer(Xtr_raw, st)
    cats = sorted(sp["market"].astype(str).unique())
    Md = pd.DataFrame({f"mkt_{c}": (sp["market"].astype(str) == c).astype(float) for c in cats},
                      index=sp.index)
    if len(cats) > 1:
        Md = Md.drop(columns=[f"mkt_{cats[0]}"])
    y = sp["hit"].to_numpy(dtype=np.int64)
    pack = {"st": st, "cats": cats, "models": {}, "n_train": int(len(sp)),
            "seasons": sorted(sp["season"].astype(str).unique().tolist())}
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit_lr(cols, key):
        X = pd.concat([Ztr[cols], Md], axis=1)
        clf = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs")
        clf.fit(np.asarray(X, dtype=np.float64), y)
        pack["models"][key] = {"type": "lr", "cols": list(X.columns),
                               "coef": clf.coef_.tolist(), "intercept": float(clf.intercept_[0])}

    fit_lr(["ask_logit"], "B0_ask")
    fit_lr(["ask_logit", "H", "Nlog", "Zside", "Tside", "Clog"], "B6s_all5_sa")
    for scol, key in [("S_sa", "B7s_scout_sa")]:
        ok = sp[scol].notna().to_numpy()
        if ok.sum() > 500:
            clf = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs")
            clf.fit(sp.loc[ok, [scol]].to_numpy(), y[ok])
            pack["models"][key] = {"type": "lr_pure", "cols": [scol],
                                   "coef": clf.coef_.tolist(), "intercept": float(clf.intercept_[0])}
            X8 = pd.concat([Ztr.loc[ok, ["ask_logit"]].reset_index(drop=True),
                            Md.loc[ok].reset_index(drop=True),
                            sp.loc[ok, [scol]].reset_index(drop=True)], axis=1)
            clf8 = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs")
            clf8.fit(np.asarray(X8, dtype=np.float64), y[ok])
            pack["models"]["B8s_ask_scout_sa"] = {"type": "lr", "cols": list(X8.columns),
                                                  "coef": clf8.coef_.tolist(),
                                                  "intercept": float(clf8.intercept_[0])}
    g = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08, max_leaf_nodes=31,
                                       min_samples_leaf=40, l2_regularization=1.0,
                                       random_state=stable_seed(sport, "frozen_sa"))
    Xg = pd.concat([Ztr[["ask_logit", "H", "Nlog", "Zside", "Tside", "Clog"]], Md], axis=1)
    g.fit(np.asarray(Xg, dtype=np.float64), y)
    pack["models"]["B9s_gbdt_sa"] = {"type": "gbdt",
                                     "cols": ["ask_logit", "H", "Nlog", "Zside", "Tside", "Clog"]}
    pack["gbdt_est"] = g
    return pack


def predict_frozen(pack: dict, legs: pd.DataFrame) -> pd.DataFrame:
    out = legs.copy()
    out["S_sa"] = composite_score(out, side_aware=True)
    out["S"] = composite_score(out, side_aware=False)
    Z = apply_standardizer(raw_features(out), pack["st"])
    cats = pack["cats"]
    Md = pd.DataFrame({f"mkt_{c}": (out["market"].astype(str) == c).astype(float) for c in cats},
                      index=out.index)
    if len(cats) > 1:
        Md = Md.drop(columns=[f"mkt_{cats[0]}"])
    for key, m in pack["models"].items():
        pc = f"p_{key}"
        if m["type"] == "gbdt":
            X = pd.concat([Z[m["cols"]], Md], axis=1)
            out[pc] = pack["gbdt_est"].predict_proba(np.asarray(X, dtype=np.float64))[:, 1]
            continue
        if m["type"] == "lr_pure":
            scol = m["cols"][0]
            z = out[scol].to_numpy(dtype=np.float64) * float(np.asarray(m["coef"], dtype=np.float64).ravel()[0]) + m["intercept"]
            out[pc] = np.where(np.isfinite(z), 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30))), np.nan)
            continue
        parts = []
        for c in m["cols"]:
            if c.startswith("mkt_"):
                parts.append(Md[c] if c in Md.columns else 0.0)
            elif c in ("S_sa", "S"):
                parts.append(out[c])
            else:
                parts.append(Z[c])
        X = np.column_stack([np.asarray(p, dtype=np.float64).ravel() for p in parts])
        z = X @ np.asarray(m["coef"], dtype=np.float64).ravel() + m["intercept"]
        out[pc] = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
    return out


def transfer_block(pred: pd.DataFrame, date_col: str, bands_to_eval, prefix: str, results_list: list):
    models = [c[2:] for c in pred.columns if c.startswith("p_")]
    out = {}
    for bname, (lo, hi) in bands_to_eval.items():
        sub_all = pred[pred["ask"] >= lo] if hi is None else pred[pred["ask"].between(lo, hi, inclusive="left")]
        cell = {"n_legs": int(len(sub_all)), "n_dates": int(sub_all[date_col].nunique()) if len(sub_all) else 0}
        if len(sub_all):
            cell["raw_ask"] = metrics(sub_all["hit"].to_numpy(), sub_all["ask"].to_numpy())
            cell["buy_all_roi"] = cluster_bootstrap_roi(sub_all, date_col,
                                                        seed=stable_seed(prefix, bname, "buyall"))
        for model in models:
            pc = f"p_{model}"
            sub = sub_all[sub_all[pc].notna()].copy()
            if len(sub) < 20:
                continue
            ask = sub["ask"].to_numpy(dtype=np.float64)
            sel = sub[sub[pc] > (ask + fee_cent(ask))]
            roi = cluster_bootstrap_roi(sel, date_col, seed=stable_seed(prefix, bname, model, "roi"))
            cell[model] = {"metrics": metrics(sub["hit"].to_numpy(), sub[pc].to_numpy()),
                           "selection": roi}
            results_list.append({"family": f"{prefix}:{bname}", "model": model,
                                 "p_value": roi.get("p_value", 1.0), "edge": roi.get("edge"),
                                 "n": roi.get("n", 0), "ci95": roi.get("ci95"),
                                 "roi_vs_ask_stake": roi.get("roi_vs_ask_stake")})
        out[bname] = cell
    return out


def resolve_k85_players(k85, f3, logs_all):
    k = k85.copy()
    t2p = f3.dropna(subset=["player_norm"]).drop_duplicates("ticker")[["ticker", "player_norm"]]
    k = k.merge(t2p, left_on="kalshi_ticker", right_on="ticker", how="left", suffixes=("", "_f3"))
    audit = {}
    resolved = []
    for sport in ["NBA", "NFL", "NHL"]:
        ks = k[k["sport"] == sport].copy()
        if ks.empty:
            continue
        logs_s = logs_all[logs_all["sport"] == sport].copy()
        logs_s["player_norm_log"] = logs_s["player"].map(norm_name)
        logs_s["nk"] = logs_s["player"].map(name_key_of)
        direct = set(logs_s["player_norm_log"].unique())
        pair = logs_s.assign(team_up=logs_s["team"].astype(str).str.upper())[
            ["team_up", "nk", "player_norm_log"]].drop_duplicates()
        by_pair = {}
        ambiguous_pair = set()
        for t, nk, p in pair.itertuples(index=False):
            key = (t, nk)
            if key in by_pair and by_pair[key] != p:
                ambiguous_pair.add(key)
            by_pair[key] = p
        by_nk = {}
        for nk, p in logs_s[["nk", "player_norm_log"]].drop_duplicates().itertuples(index=False):
            by_nk.setdefault(nk, set()).add(p)

        def resolve(row):
            pn = row.get("player_norm")
            if isinstance(pn, str) and pn in direct:
                return pn
            nk = str(row.get("name_key") or "").upper()
            team = str(row.get("team_code") or "").upper()
            if (team, nk) in by_pair and (team, nk) not in ambiguous_pair:
                return by_pair[(team, nk)]
            cands = by_nk.get(nk, set())
            if len(cands) == 1:
                return next(iter(cands))
            return None

        ks["player_match"] = ks.apply(resolve, axis=1)
        audit[sport] = {"legs": int(len(ks)),
                        "player_matched_frac": float(ks["player_match"].notna().mean()) if len(ks) else None,
                        "n_log_players": int(len(direct))}
        resolved.append(ks)
    out = pd.concat(resolved, ignore_index=True) if resolved else k.assign(player_match=np.nan)
    return out, audit


# --------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.environ.get("AGENT37_INPUT_DIR", "."))
    ap.add_argument("--out-dir", default=os.environ.get("AGENT37_OUTPUT_DIR", "."))
    args = ap.parse_args()
    IN, OUT = Path(args.inputs), Path(args.out_dir)
    OUT.mkdir(parents=True, exist_ok=True)
    results = {"study": "GH-039",
               "title": "StatScout-style trust-score composite ablation and cross-book same-line consensus vs raw ask",
               "date": "2026-12-30",
               "generated_utc": datetime.now(timezone.utc).isoformat(),
               "seed": SEED, "boot_reps": R_BOOT,
               "fee_rule": "ceil(0.07*p*(1-p)*100)/100 per contract (Kalshi taker fee)",
               "roi_definition": "edge = mean(hit-ask-fee) per contract; roi_vs_ask_stake = edge/mean(ask)",
               "synthetic_ask_policy": "translated_main_fair rows excluded everywhere; "
                                       "all ask/ROI on consensus_main/book_contract or real Kalshi asks",
               "worker_version": "v2 (successor to incomplete v1 in gh039_work/gh039_worker.py)"}
    legs = pd.read_parquet(IN / "legs_hist.parquet")
    logs = pd.read_parquet(IN / "logs_hist.parquet")
    logs26 = pd.read_parquet(IN / "logs_2026.parquet")
    cons = pd.read_parquet(IN / "consensus_hist.parquet")
    f3 = pd.read_parquet(IN / "f3_legs.parquet")
    k85 = pd.read_parquet(IN / "k85_legs.parquet")
    sharp = pd.read_parquet(IN / "sharp_cons_f3.parquet")
    log(f"inputs: legs={len(legs):,} logs={len(logs):,} logs26={len(logs26):,} "
        f"cons={len(cons):,} f3={len(f3):,} k85={len(k85):,} sharp={len(sharp):,}")
    results["inputs_info"] = {
        "legs_by_sport_source": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                 legs.groupby(["sport", "price_source"]).size().items()},
        "legs_seasons": legs.groupby("sport")["season"].agg(["min", "max"]).to_dict("index"),
        "f3_dates": int(f3["slate_date"].nunique()), "f3_legs": int(len(f3)),
        "f3_coverage_gate_15dates_23k": bool(f3["slate_date"].nunique() >= 15 and len(f3) >= 23000),
        "k85_legs": int(len(k85)), "k85_dates": int(k85["date"].nunique()),
        "k85_ask_range": [float(k85["ask"].min()), float(k85["ask"].max())] if len(k85) else None,
    }

    # ---- historical features
    feat_parts, match_audit = [], {}
    for sport in ["NBA", "NFL", "NHL"]:
        sp = legs[legs["sport"] == sport].copy()
        n0 = len(sp)
        sp = compute_components(sp, logs[logs["sport"] == sport].copy(), sport)
        sp = add_consensus(sp, cons, sport)
        sp = add_comp_c(sp)
        sp["S"] = composite_score(sp, side_aware=False)
        sp["S_sa"] = composite_score(sp, side_aware=True)
        feat_parts.append(sp)
        match_audit[sport] = {
            "legs": int(n0),
            "with_trailing_logs_frac": float(sp["n_prior"].notna().mean()),
            "with_consensus_close_frac": float((sp["n_books_close"].fillna(0) > 0).mean()),
            "with_consensus_all_frac": float(sp["n_books_all"].notna().mean()),
            "mean_n_books_close": float(sp["n_books_close"].fillna(0).mean()),
            "mean_n_prior": float(sp["n_prior"].mean())}
        log(f"hist {sport}: logs={float(sp['n_prior'].notna().mean()):.3f} "
            f"close={float((sp['n_books_close'].fillna(0) > 0).mean()):.3f}")
    hist = pd.concat(feat_parts, ignore_index=True)
    results["data_info"] = {"match_audit": match_audit}

    # ---- Arm A + C
    oos = run_arm_a(hist, results)
    run_arm_c(oos, results)
    keep_cols = ["sport", "season", "date", "fold", "market", "side", "line", "ask", "fair",
                 "hit", "n_prior", "n_books_close", "n_books_all", "S", "S_sa",
                 "p_B0_ask", "p_B6_all5", "p_B6s_all5_sa", "p_B7_scout", "p_B7s_scout_sa",
                 "p_B8_ask_scout", "p_B8s_ask_scout_sa", "p_B9s_gbdt_sa"]
    keep_cols = [c for c in keep_cols if c in oos.columns]
    oos[keep_cols].to_parquet(OUT / "gh039_oos.parquet", index=False)
    log(f"armA/C done; oos rows={len(oos):,}")

    # ---- frozen transfer
    frozen = {}
    for sport in ["NBA", "NFL", "NHL"]:
        pack = train_frozen(hist, sport)
        if pack is not None:
            frozen[sport] = pack
            log(f"frozen {sport}: n={pack['n_train']:,} seasons={pack['seasons']}")
    logs_all = pd.concat([logs, logs26], ignore_index=True)
    logs_all = logs_all.drop_duplicates(subset=["sport", "player", "date"])
    mult_cells = []

    # B1: k85 real Kalshi 85-95
    k85r, k85_audit = resolve_k85_players(k85, f3, logs_all)
    results["arm_b_k85_audit"] = k85_audit
    k85_parts = []
    for sport in ["NBA", "NFL", "NHL"]:
        sp = k85r[(k85r["sport"] == sport) & k85r["player_match"].notna()].copy()
        if sp.empty or sport not in frozen:
            continue
        sp = sp.drop(columns=["player_norm"], errors="ignore")
        sp = sp.rename(columns={"player_match": "player_norm", "date": "date"})
        sp["side"] = sp["side"].astype(str).str.upper()
        sp = compute_components(sp, logs_all[logs_all["sport"] == sport].copy(), sport)
        sp = add_comp_c(sp)  # no odds_hist close coverage for 2026-27 -> NaN
        sp = predict_frozen(frozen[sport], sp)
        k85_parts.append(sp)
    if k85_parts:
        kpred = pd.concat(k85_parts, ignore_index=True)
        kpred["date"] = kpred["date"].astype(str)
        results["arm_b_k85"] = {}
        for sport, g in kpred.groupby("sport"):
            # per-sport transfer must use frozen pack of that sport: already applied per-sport above (concat after predict)
            results["arm_b_k85"][sport] = transfer_block(
                g, "date", {"85-95_all": (0.85, 0.95), "all_asks": (0.0, None)},
                f"k85:{sport}", mult_cells)
        results["arm_b_k85"]["_pooled_note"] = "per-sport blocks; pooled ROI in report from per-sport cells"
        log(f"k85 predicted rows={len(kpred):,}")
    else:
        results["arm_b_k85"] = {"note": "no matched legs"}

    # B2: F3 Dec-2026
    SERIES_MKT_LOGS = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
                       "KXNBA3PT": "tpm", "KXNHLPTS": "player_points",
                       "KXNHLSOG": "player_shots_on_goal", "KXNHLGOALS": "player_goals"}
    SERIES_MKT_ODDS = {"KXNBAPTS": "player_points", "KXNBAREB": "player_rebounds",
                       "KXNBAAST": "player_assists", "KXNBA3PT": "player_threes",
                       "KXNHLPTS": "player_points", "KXNHLSOG": "player_shots_on_goal"}
    f = f3.copy()
    f["market_logs"] = f["series"].map(SERIES_MKT_LOGS)
    f["market_odds"] = f["series"].map(SERIES_MKT_ODDS)
    f = f[f["sport"].isin(["NBA", "NHL"]) & f["market_logs"].notna() & f["player_norm"].notna()].copy()
    f["side_u"] = f["side"].astype(str).str.upper()
    f_parts = []
    for sport in ["NBA", "NHL"]:
        sp = f[f["sport"] == sport].copy()
        if sp.empty or sport not in frozen:
            continue
        sp = sp.drop(columns=["side", "market_odds"], errors="ignore")
        sp = sp.rename(columns={"market_logs": "market", "slate_date": "date", "side_u": "side"})
        # sharp close coverage for Dec-2026 (n_books_close) by et_date/player/market/line
        sh = sharp.copy()
        sh["market_logs"] = sh["market"].map({v: k for k, v in MKT_KEY[sport].items()})
        sp = sp.merge(sh[["et_date", "player_norm", "market_logs", "line", "n_books_close", "cons_fair_over"]],
                      left_on=["date", "player_norm", "market", "line"],
                      right_on=["et_date", "player_norm", "market_logs", "line"], how="left")
        sp = sp.drop(columns=["et_date", "market_logs"], errors="ignore")
        sp = compute_components(sp, logs_all[logs_all["sport"] == sport].copy(), sport)
        # compute_components resets index but keeps player_norm/date/market/side/line/ask/hit
        sp = add_comp_c(sp) if "n_books_close" in sp.columns else sp.assign(n_books_close=np.nan)
        sp = add_comp_c(sp)
        sp = predict_frozen(frozen[sport], sp)
        f_parts.append(sp)
    if f_parts:
        fpred = pd.concat(f_parts, ignore_index=True)
        fpred["date"] = fpred["date"].astype(str)
        results["arm_b_f3"] = {}
        for sport, g in fpred.groupby("sport"):
            results["arm_b_f3"][sport] = transfer_block(
                g, "date", {"80-95": (0.80, 0.95), "all_asks": (0.0, None)},
                f"f3:{sport}", mult_cells)
        results["arm_b_f3_audit"] = {
            "f3_input_legs_nba_nhl_player_matched": int(len(fpred)),
            "f3_matched_dates": int(fpred["date"].nunique()),
            "by_sport": {str(k): int(v) for k, v in fpred.groupby("sport").size().items()}}
        log(f"f3 predicted rows={len(fpred):,}")
    else:
        results["arm_b_f3"] = {"note": "no matched legs"}
        results["arm_b_f3_audit"] = {}

    # multiplicity over transfer selection cells
    if mult_cells:
        qs = bh_q([c["p_value"] for c in mult_cells])
        hs = holm_p([c["p_value"] for c in mult_cells])
        for i, c in enumerate(mult_cells):
            c["q_BH"] = float(qs[i])
            c["p_Holm"] = float(hs[i])
    results["transfer_selection_family"] = mult_cells
    results["elapsed_s"] = time.time() - T0
    (OUT / "gh039_results.json").write_text(json.dumps(to_jsonable(results), indent=2))
    log(f"done in {results['elapsed_s']:.0f}s -> {OUT / 'gh039_results.json'}")


if __name__ == "__main__":
    main()
