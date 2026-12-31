#!/usr/bin/env python3
"""GH-039 worker: StatScout-style trust-score composite ablation and cross-book
same-line consensus vs raw Kalshi ask.

Runs on Agent37/Runpod (CoS-108/111). Reads only exported parquet inputs from
AGENT37_INPUT_DIR (or --inputs). Writes gh039_results.json (+ small parquet)
to AGENT37_OUTPUT_DIR (or --out-dir).

Arms:
  A  historical multi-season walk-forward (NBA/NFL/NHL, seasons 2023-24..2025-26):
     ask baseline vs components added one at a time, all-five, exact StatScout
     fixed weighting, and GBDT; Brier/log-loss/calibration slope, date-clustered
     bootstrap delta-Brier, BH q-values; fee-adjusted selection ROI.
  B1 real Kalshi 85-95 player props (k85, 46 ET dates, Nov 28-29 excluded):
     frozen historical models transferred OOS; selection ROI vs ask+fee.
  B2 F3 Dec-2026 real Kalshi panel (quote_time_log + results.jsonl coverage gate):
     same frozen transfer; primary band 80-95.
  C  consensus artifact test: coverage buckets vs haircut/spread/residual edge.
  D  cross-book consensus fair vs raw Kalshi ask (sharp close quotes, Dec 15-27).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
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
    print(f"[gh039 {time.time() - T0:7.1f}s] {msg}", flush=True)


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
    if isinstance(o, (datetime,)):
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
    return (zlib.crc32(s.encode("utf-8")) ^ SEED) & 0xFFFFFFFF


def bh_q(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(q, 0, 1)
    return out


def holm_p(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    adj = np.maximum.accumulate(ranked * (m - np.arange(m)))
    adj = np.clip(adj, 0, 1)
    out = np.empty(m)
    out[order] = adj
    return out


# --------------------------------------------------------------- features
def name_key_of(full: str) -> str:
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", str(full))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    toks = [t for t in re.sub(r"\s+", " ", s).strip().split(" ") if t]
    if not toks:
        return ""
    if len(toks) == 1:
        return toks[0].upper()
    return (toks[0][0] + toks[-1]).upper()


def compute_components(legs: pd.DataFrame, logs: pd.DataFrame, sport: str) -> pd.DataFrame:
    """Leakage-controlled trailing components per leg (games strictly before leg date)."""
    colmap = MKT_COL[sport]
    legs = legs.copy()
    legs["_row"] = np.arange(len(legs))
    legs["comp_H"] = np.nan
    legs["comp_N"] = np.nan
    legs["comp_L"] = np.nan
    legs["comp_T"] = np.nan
    legs["n_prior"] = np.nan
    legs["prior_mean"] = np.nan
    legs["prior_sd"] = np.nan
    legs["trend_raw"] = np.nan

    for market, col in colmap.items():
        li = legs[legs["market"] == market]
        if li.empty:
            continue
        sub = logs[["player", "date", col]].dropna(subset=[col]).copy()
        if sub.empty:
            continue
        sub = sub.sort_values(["player", "date"])
        sub["ord"] = pd.to_datetime(sub["date"], errors="coerce").map(
            lambda d: d.toordinal() if pd.notna(d) else np.nan)
        sub = sub[sub["ord"].notna()]
        lsub = li.copy()
        lsub["ord"] = pd.to_datetime(lsub["date"], errors="coerce").map(
            lambda d: d.toordinal() if pd.notna(d) else np.nan)
        lsub = lsub[lsub["ord"].notna()]
        if lsub.empty:
            continue
        glogs = {p: (g["ord"].to_numpy(dtype=np.float64), g[col].to_numpy(dtype=np.float64))
                 for p, g in sub.groupby("player", sort=False)}
        for p, gl in lsub.groupby("player", sort=False):
            arr = glogs.get(p)
            if arr is None:
                continue
            dates, vals = arr
            ords = gl["ord"].to_numpy(dtype=np.float64)
            idx = np.searchsorted(dates, ords, side="left")
            lines = gl["line"].to_numpy(dtype=np.float64)
            sides = gl["side"].astype(str).str.upper().to_numpy()
            rows = gl["_row"].to_numpy(dtype=np.int64)
            for k in range(len(gl)):
                i = int(idx[k])
                if i < 3:
                    continue
                prior = vals[:i]
                line = lines[k]
                n = i
                sd = float(prior.std(ddof=1)) if n > 1 else np.nan
                mu = float(prior.mean())
                h_over = float(np.mean(prior > line))
                h = h_over if sides[k] == "YES" else 1.0 - h_over
                z = (line - mu) / sd if sd and np.isfinite(sd) and sd > 1e-9 else np.nan
                trend = np.nan
                if n >= 8:
                    rest = prior[:-5]
                    last5 = prior[-5:]
                    sd_rest = float(rest.std(ddof=1)) if len(rest) > 1 else np.nan
                    if sd_rest and np.isfinite(sd_rest) and sd_rest > 1e-9:
                        trend = (float(last5.mean()) - float(rest.mean())) / sd_rest
                r = rows[k]
                legs.at[r, "comp_H"] = min(max(h, 0.0), 1.0)
                legs.at[r, "comp_N"] = min(n, 30) / 30.0
                legs.at[r, "comp_L"] = (1.0 / (1.0 + abs(z))) if np.isfinite(z) else np.nan
                legs.at[r, "comp_T"] = (0.5 + 0.5 * np.tanh(trend)) if np.isfinite(trend) else np.nan
                legs.at[r, "n_prior"] = n
                legs.at[r, "prior_mean"] = mu
                legs.at[r, "prior_sd"] = sd
                legs.at[r, "trend_raw"] = trend
    return legs.drop(columns=["_row"])


def add_consensus(legs: pd.DataFrame, cons: pd.DataFrame, sport: str) -> pd.DataFrame:
    mk = MKT_KEY[sport]
    l = legs.copy()
    l["market_k"] = l["market"].map(mk)
    c = cons[cons["sport"] == sport].copy()
    j = l.merge(c, left_on=["date", "market_k", "player_norm", "line"],
                right_on=["et_date", "market", "player_norm", "line"],
                how="left", suffixes=("", "_c"))
    j = j.drop(columns=[c for c in ["market_c", "et_date"] if c in j.columns])
    return j


def composite_score(df: pd.DataFrame) -> pd.Series:
    """Exact StatScout weights over [0,1] components; renormalize over present comps."""
    w = {"comp_H": 0.30, "comp_N": 0.20, "comp_L": 0.25, "comp_T": 0.15, "comp_C": 0.10}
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
    # require hit-rate and sample-size components present (core of the composite)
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
    X["Traw"] = pd.to_numeric(df.get("trend_raw"), errors="coerce")
    X["Clog"] = np.log1p(pd.to_numeric(df.get("n_books_close"), errors="coerce"))
    return X


def fit_standardizer(Xtr: pd.DataFrame) -> dict:
    mu = Xtr.mean(skipna=True)
    sd = Xtr.std(skipna=True).replace(0.0, 1.0)
    return {"mu": mu, "sd": sd}


def apply_standardizer(X: pd.DataFrame, st: dict) -> pd.DataFrame:
    Z = (X - st["mu"]) / st["sd"]
    return Z.fillna(0.0)


def market_dummies(train: pd.DataFrame, test: pd.DataFrame) -> (pd.DataFrame, pd.DataFrame):
    cats = sorted(set(train["market"].astype(str)) | set(test["market"].astype(str)))
    tr = pd.DataFrame({f"mkt_{c}": (train["market"].astype(str) == c).astype(float) for c in cats},
                      index=train.index)
    te = pd.DataFrame({f"mkt_{c}": (test["market"].astype(str) == c).astype(float) for c in cats},
                      index=test.index)
    # drop first to avoid collinearity with intercept
    if len(cats) > 1:
        tr = tr.drop(columns=[f"mkt_{cats[0]}"])
        te = te.drop(columns=[f"mkt_{cats[0]}"])
    return tr, te


def logistic_fit_predict(Xtr, ytr, Xte, C=1.0):
    from sklearn.linear_model import LogisticRegression
    clf = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    clf.fit(np.asarray(Xtr, dtype=np.float64), np.asarray(ytr, dtype=np.int64))
    p = clf.predict_proba(np.asarray(Xte, dtype=np.float64))[:, 1]
    return clf, p


def gbdt_fit_predict(Xtr, ytr, Xte, seed):
    from sklearn.ensemble import HistGradientBoostingClassifier
    clf = HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.08, max_leaf_nodes=31,
        min_samples_leaf=40, l2_regularization=1.0, random_state=seed)
    clf.fit(np.asarray(Xtr, dtype=np.float64), np.asarray(ytr, dtype=np.int64))
    p = clf.predict_proba(np.asarray(Xte, dtype=np.float64))[:, 1]
    return clf, p


def calib_slope(y, p):
    from sklearn.linear_model import LogisticRegression
    y = np.asarray(y, dtype=np.int64)
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-5, 1 - 1e-5)
    if len(np.unique(y)) < 2:
        return np.nan, np.nan
    X = qlogit(p).reshape(-1, 1)
    clf = LogisticRegression(C=1e6, max_iter=2000, solver="lbfgs")
    clf.fit(X, y)
    return float(clf.coef_[0][0]), float(clf.intercept_[0])


def metrics(y, p):
    y = np.asarray(y, dtype=np.float64)
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1 - 1e-6)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    slope, icept = calib_slope(y, p)
    return {"n": int(len(y)), "brier": brier, "logloss": ll,
            "calib_slope": slope, "calib_intercept": icept,
            "hit_rate": float(np.mean(y)), "mean_p": float(np.mean(p))}


def cluster_bootstrap_delta(test: pd.DataFrame, col_a: str, col_b: str,
                            date_col: str, R=R_BOOT, seed=0):
    """Date-clustered bootstrap of Brier(A) - Brier(B); returns delta, CI, p."""
    y = test["hit"].to_numpy(dtype=np.float64)
    a = np.clip(test[col_a].to_numpy(dtype=np.float64), 1e-6, 1 - 1e-6)
    b = np.clip(test[col_b].to_numpy(dtype=np.float64), 1e-6, 1 - 1e-6)
    ea = (a - y) ** 2
    eb = (b - y) ** 2
    d = test[date_col].astype(str).to_numpy()
    uniq, inv = np.unique(d, return_inverse=True)
    k = len(uniq)
    sa = np.bincount(inv, weights=ea, minlength=k)
    sb = np.bincount(inv, weights=eb, minlength=k)
    nn = np.bincount(inv, minlength=k).astype(np.float64)
    rng = np.random.default_rng(seed)
    stats = np.empty(R)
    for r in range(R):
        pick = rng.integers(0, k, k)
        stats[r] = sa[pick].sum() / nn[pick].sum() - sb[pick].sum() / nn[pick].sum()
    point = float(ea.mean() - eb.mean())
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_two = min(1.0, 2 * min(float(np.mean(stats <= 0)), float(np.mean(stats >= 0))))
    p_two = max(p_two, 1.0 / (R + 1))
    return {"delta_brier": point, "ci95": [float(lo), float(hi)],
            "p_value": float(p_two), "boot_reps": R}


def cluster_bootstrap_roi(sel: pd.DataFrame, date_col: str, R=R_BOOT, seed=0):
    """Date-clustered bootstrap of mean edge (hit - ask - fee) on selected legs."""
    if sel.empty:
        return {"n": 0}
    ask = sel["ask"].to_numpy(dtype=np.float64)
    y = sel["hit"].to_numpy(dtype=np.float64)
    edge = y - ask - fee_cent(ask)
    d = sel[date_col].astype(str).to_numpy()
    uniq, inv = np.unique(d, return_inverse=True)
    k = len(uniq)
    se = np.bincount(inv, weights=edge, minlength=k)
    nn = np.bincount(inv, minlength=k).astype(np.float64)
    rng = np.random.default_rng(seed)
    stats = np.empty(R)
    for r in range(R):
        pick = rng.integers(0, k, k)
        stats[r] = se[pick].sum() / nn[pick].sum()
    point = float(edge.mean())
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_two = min(1.0, 2 * min(float(np.mean(stats <= 0)), float(np.mean(stats >= 0))))
    p_two = max(p_two, 1.0 / (R + 1))
    roi = point / float(ask.mean())
    return {"n": int(len(sel)), "n_dates": int(k), "edge": point,
            "ci95": [float(lo), float(hi)], "p_value": float(p_two),
            "roi": float(roi), "hit_rate": float(y.mean()),
            "ask_mean": float(ask.mean()),
            "fee_mean": float(fee_cent(ask).mean())}


def band_of(x):
    for i, (lo, hi) in enumerate(BANDS):
        if lo <= x < hi:
            return BAND_LABELS[i]
    return "na"


# --------------------------------------------------------------- arm A
def run_arm_a(legs: pd.DataFrame, cons: pd.DataFrame, results: dict):
    from sklearn.linear_model import LogisticRegression

    arm = {}
    models = ["B0_ask", "B1_hit", "B2_n", "B3_linedev", "B4_trend", "B5_consensus",
              "B6_all5", "B7_scout", "B8_ask_scout", "B9_gbdt"]
    oos_frames = []
    for sport in ["NBA", "NFL", "NHL"]:
        sp = legs[legs["sport"] == sport].copy()
        sp = sp[sp["hit"].notna() & sp["ask"].notna() & sp["line"].notna()]
        seasons = sorted(sp["season"].unique())
        if len(seasons) < 2:
            log(f"armA {sport}: <2 seasons, skip")
            continue
        folds = []
        for i in range(1, len(seasons)):
            train = sp[sp["season"].isin(seasons[:i])].copy()
            test = sp[sp["season"] == seasons[i]].copy()
            folds.append((f"{seasons[0]}->{seasons[i]}", train, test))
        sport_rows = {}
        oos_all = []
        for fold_name, train, test in folds:
            # standardization on train
            Xtr_raw = raw_features(train)
            st = fit_standardizer(Xtr_raw)
            Ztr = apply_standardizer(Xtr_raw, st)
            Zte = apply_standardizer(raw_features(test), st)
            Mdtr, Mdte = market_dummies(train, test)
            ytr = train["hit"].to_numpy(dtype=np.int64)
            preds = {}
            # B0: ask + market dummies
            X0tr = pd.concat([Ztr[["ask_logit"]], Mdtr], axis=1)
            X0te = pd.concat([Zte[["ask_logit"]], Mdte], axis=1)
            _, p0 = logistic_fit_predict(X0tr, ytr, X0te)
            preds["B0_ask"] = p0
            single = {"B1_hit": "H", "B2_n": "Nlog", "B3_linedev": "Labs",
                      "B4_trend": "Traw", "B5_consensus": "Clog"}
            for name, col in single.items():
                Xtr = pd.concat([Ztr[["ask_logit", col]], Mdtr], axis=1)
                Xte = pd.concat([Zte[["ask_logit", col]], Mdte], axis=1)
                _, p = logistic_fit_predict(Xtr, ytr, Xte)
                preds[name] = p
            cols5 = ["ask_logit", "H", "Nlog", "Labs", "Traw", "Clog"]
            X6tr = pd.concat([Ztr[cols5], Mdtr], axis=1)
            X6te = pd.concat([Zte[cols5], Mdte], axis=1)
            _, p6 = logistic_fit_predict(X6tr, ytr, X6te)
            preds["B6_all5"] = p6
            # B7/B8: StatScout composite (fixed weights, [0,1] components)
            for d in (train, test):
                d["S"] = composite_score(d)
            tr_ok = train["S"].notna()
            te_ok = test["S"].notna()
            if tr_ok.sum() > 200 and te_ok.sum() > 50:
                _, ps7 = logistic_fit_predict(
                    train.loc[tr_ok, ["S"]].to_numpy().reshape(-1, 1),
                    train.loc[tr_ok, "hit"].to_numpy(dtype=np.int64),
                    test.loc[te_ok, ["S"]].to_numpy().reshape(-1, 1))
                p7 = np.full(len(test), np.nan)
                p7[test.loc[te_ok].index.get_indexer(test.index) if False else
                   np.where(te_ok.to_numpy())[0]] = ps7
                preds["B7_scout"] = p7
                X8tr = pd.concat([Ztr.loc[tr_ok, ["ask_logit"]], Mdtr.loc[tr_ok],
                                  train.loc[tr_ok, ["S"]].reset_index(drop=True)], axis=1)
                X8te = pd.concat([Zte.loc[te_ok, ["ask_logit"]], Mdte.loc[te_ok],
                                  test.loc[te_ok, ["S"]].reset_index(drop=True)], axis=1)
                _, ps8 = logistic_fit_predict(X8tr, train.loc[tr_ok, "hit"].to_numpy(dtype=np.int64),
                                              X8te)
                p8 = np.full(len(test), np.nan)
                p8[np.where(te_ok.to_numpy())[0]] = ps8
                preds["B8_ask_scout"] = p8
            # B9 GBDT
            Xgtr = pd.concat([Ztr[cols5], Mdtr], axis=1)
            Xgte = pd.concat([Zte[cols5], Mdte], axis=1)
            _, pg = gbdt_fit_predict(Xgtr, ytr, Xgte, stable_seed(sport, fold_name, "gbdt"))
            preds["B9_gbdt"] = pg

            t = test.copy()
            for k, v in preds.items():
                t[f"p_{k}"] = v
            t["fold"] = fold_name
            oos_all.append(t)
        oat = pd.concat(oos_all, ignore_index=True)
        # metrics + bootstrap vs B0 on rows where model predicts
        mrows = {}
        for name in models:
            pc = f"p_{name}"
            if pc not in oat.columns:
                continue
            sub = oat[oat[pc].notna()]
            if sub.empty:
                continue
            m = metrics(sub["hit"].to_numpy(), sub[pc].to_numpy())
            if name != "B0_ask":
                boot = cluster_bootstrap_delta(
                    oat[oat[pc].notna() & oat["p_B0_ask"].notna()], pc, "p_B0_ask",
                    "date", seed=stable_seed(sport, name, "boot"))
                m.update(boot)
            else:
                m["delta_brier"] = 0.0
                m["ci95"] = [0.0, 0.0]
                m["p_value"] = 1.0
            # selection ROI (fee-adjusted) on test rows
            sel = sub[sub[pc] > (sub["ask"] + fee_cent(sub["ask"]))]
            m["selection"] = cluster_bootstrap_roi(
                sel, "date", seed=stable_seed(sport, name, "roi"))
            mrows[name] = m
        arm[sport] = {"folds": [f[0] for f in folds],
                      "n_oos": int(len(oat)),
                      "n_dates": int(oat["date"].nunique()),
                      "price_source": oat["price_source"].value_counts().to_dict(),
                      "models": mrows}
        oat["sport"] = sport
        oos_frames.append(oat)
        log(f"armA {sport}: oos={len(oat):,} dates={oat['date'].nunique()} "
            f"B0_brier={mrows.get('B0_ask', {}).get('brier')} "
            f"B7_brier={mrows.get('B7_scout', {}).get('brier')}")
    # BH over delta-brier family (models B1..B9 x sports)
    fam = []
    for sport, d in arm.items():
        for name, m in d["models"].items():
            if name == "B0_ask":
                continue
            fam.append({"sport": sport, "model": name, "p_value": m.get("p_value")})
    if fam:
        qs = bh_q([f["p_value"] for f in fam])
        hs = holm_p([f["p_value"] for f in fam])
        for i, f in enumerate(fam):
            f["q_BH"] = float(qs[i])
            f["p_Holm"] = float(hs[i])
    results["arm_a"] = {"per_sport": arm, "delta_brier_family": fam}
    oos = pd.concat(oos_frames, ignore_index=True) if oos_frames else pd.DataFrame()
    return oos


# --------------------------------------------------------------- frozen transfer
def train_frozen(legs: pd.DataFrame, sport: str, seed_base: int):
    """Train final per-sport models on all historical seasons; return dict with
    predict function pieces (standardizer, market cats, models)."""
    from sklearn.linear_model import LogisticRegression
    sp = legs[legs["sport"] == sport].copy()
    sp = sp[sp["hit"].notna() & sp["ask"].notna() & sp["line"].notna()]
    if len(sp) < 500:
        return None
    sp["S"] = composite_score(sp)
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
            "seasons": sorted(sp["season"].unique().tolist())}

    def fit_lr(cols, key, frame=Ztr, extra=None):
        X = frame[cols].copy() if cols else pd.DataFrame(index=frame.index)
        if extra is not None:
            X = pd.concat([X, extra], axis=1)
        X = pd.concat([X, Md], axis=1) if not key.endswith("_pure") else X
        clf = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs")
        clf.fit(np.asarray(X, dtype=np.float64), y)
        pack["models"][key] = {"type": "lr", "cols": list(X.columns),
                               "coef": clf.coef_.tolist(), "intercept": float(clf.intercept_[0])}

    fit_lr(["ask_logit"], "B0_ask")
    for name, col in {"B1_hit": "H", "B2_n": "Nlog", "B3_linedev": "Labs",
                      "B4_trend": "Traw", "B5_consensus": "Clog"}.items():
        fit_lr(["ask_logit", col], name)
    fit_lr(["ask_logit", "H", "Nlog", "Labs", "Traw", "Clog"], "B6_all5")
    # composite-only and ask+composite
    ok = sp["S"].notna().to_numpy()
    if ok.sum() > 500:
        clf = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs")
        clf.fit(sp.loc[ok, ["S"]].to_numpy(), y[ok])
        pack["models"]["B7_scout"] = {"type": "lr", "cols": ["S"],
                                      "coef": clf.coef_.tolist(),
                                      "intercept": float(clf.intercept_[0]), "pure": True}
        X8 = pd.concat([Ztr.loc[ok, ["ask_logit"]], Md.loc[ok],
                        sp.loc[ok, ["S"]].reset_index(drop=True)], axis=1)
        clf8 = LogisticRegression(C=1.0, max_iter=2000, solver="lbfgs")
        clf8.fit(np.asarray(X8, dtype=np.float64), y[ok])
        pack["models"]["B8_ask_scout"] = {"type": "lr", "cols": list(X8.columns),
                                          "coef": clf8.coef_.tolist(),
                                          "intercept": float(clf8.intercept_[0])}
    # GBDT
    Xg = pd.concat([Ztr[["ask_logit", "H", "Nlog", "Labs", "Traw", "Clog"]], Md], axis=1)
    from sklearn.ensemble import HistGradientBoostingClassifier
    g = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08, max_leaf_nodes=31,
                                       min_samples_leaf=40, l2_regularization=1.0,
                                       random_state=stable_seed(sport, "frozen"))
    g.fit(np.asarray(Xg, dtype=np.float64), y)
    pack["models"]["B9_gbdt"] = {"type": "gbdt", "est": g}
    return pack


def predict_frozen(pack: dict, legs: pd.DataFrame) -> pd.DataFrame:
    out = legs.copy()
    out["S"] = composite_score(out)
    Xr = raw_features(out)
    Z = apply_standardizer(Xr, pack["st"])
    cats = pack["cats"]
    Md = pd.DataFrame({f"mkt_{c}": (out["market"].astype(str) == c).astype(float) for c in cats},
                      index=out.index)
    if len(cats) > 1:
        Md = Md.drop(columns=[f"mkt_{cats[0]}"])
    for key, m in pack["models"].items():
        if m["type"] == "gbdt":
            X = pd.concat([Z[["ask_logit", "H", "Nlog", "Labs", "Traw", "Clog"]], Md], axis=1)
            out[f"p_{key}"] = m["est"].predict_proba(
                np.asarray(X, dtype=np.float64))[:, 1]
            continue
        cols = m["cols"]
        if m.get("pure"):
            X = out[["S"]].to_numpy(dtype=np.float64)
        else:
            parts = []
            for c in cols:
                if c.startswith("mkt_"):
                    parts.append(Md[c] if c in Md.columns else 0.0)
                elif c == "S":
                    parts.append(out["S"])
                else:
                    parts.append(Z[c])
            X = np.column_stack([np.asarray(p, dtype=np.float64).ravel() for p in parts])
        z = X @ np.asarray(m["coef"], dtype=np.float64).ravel() + m["intercept"]
        out[f"p_{key}"] = 1.0 / (1.0 + np.exp(-z))
    return out


def selection_block(pred: pd.DataFrame, date_col: str, family_prefix: str,
                    results_list: list, band_filter=None):
    """Selection ROI for each model on executable legs; appends cells for multiplicity."""
    cells = {}
    models = [c[2:] for c in pred.columns if c.startswith("p_")]
    for model in models:
        pc = f"p_{model}"
        sub = pred[pred[pc].notna()].copy()
        if band_filter is not None:
            sub = sub[sub["ask"].between(band_filter[0], band_filter[1], inclusive="left")]
        if sub.empty:
            continue
        ask = sub["ask"].to_numpy(dtype=np.float64)
        fee = fee_cent(ask)
        sel = sub[sub[pc] > (ask + fee)]
        m = metrics(sub["hit"].to_numpy(), sub[pc].to_numpy())
        roi = cluster_bootstrap_roi(sel, date_col, seed=stable_seed(family_prefix, model, "roi"))
        cells[model] = {"metrics": m, "selection": roi}
        results_list.append({"family": family_prefix, "model": model,
                             "p_value": roi.get("p_value", 1.0),
                             "edge": roi.get("edge"), "n": roi.get("n", 0),
                             "ci95": roi.get("ci95")})
    return cells


# --------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.environ.get("AGENT37_INPUT_DIR", "."))
    ap.add_argument("--out-dir", default=os.environ.get("AGENT37_OUTPUT_DIR", "."))
    args = ap.parse_args()
    IN = Path(args.inputs)
    OUT = Path(args.out_dir)
    OUT.mkdir(parents=True, exist_ok=True)
    results = {
        "study": "GH-039",
        "title": "StatScout-style trust-score composite ablation and cross-book "
                 "same-line consensus vs raw Kalshi ask",
        "date": "2026-12-30",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "boot_reps": R_BOOT,
        "fee_rule": "ceil(0.07*p*(1-p)*100)/100 (exact Kalshi taker fee)",
    }

    legs = pd.read_parquet(IN / "legs_hist.parquet")
    logs = pd.read_parquet(IN / "logs_hist.parquet")
    logs26 = pd.read_parquet(IN / "logs_2026.parquet")
    cons = pd.read_parquet(IN / "consensus_hist.parquet")
    f3 = pd.read_parquet(IN / "f3_legs.parquet")
    k85 = pd.read_parquet(IN / "k85_legs.parquet")
    sharp = pd.read_parquet(IN / "sharp_cons_f3.parquet")
    log(f"inputs loaded: legs={len(legs):,} logs={len(logs):,} logs26={len(logs26):,} "
        f"cons={len(cons):,} f3={len(f3):,} k85={len(k85):,} sharp={len(sharp):,}")

    # ---------------- features for historical legs
    feat_parts = []
    match_audit = {}
    for sport in ["NBA", "NFL", "NHL"]:
        sp = legs[legs["sport"] == sport].copy()
        n0 = len(sp)
        sp = compute_components(sp, logs, sport)
        sp = add_consensus(sp, cons, sport)
        sp["abs_z"] = (sp["line"] - sp["prior_mean"]).abs() / sp["prior_sd"].replace(0, np.nan)
        sp["comp_C"] = np.where(sp["n_books_close"].notna(),
                                np.minimum(sp["n_books_close"].fillna(0), 10) / 10.0, np.nan)
        has_log = sp["n_prior"].notna()
        feat_parts.append(sp)
        match_audit[sport] = {
            "legs": int(n0),
            "with_trailing_logs": float(has_log.mean()),
            "with_consensus_join": float(sp["n_books_all"].notna().mean()),
            "with_close_books": float((sp["n_books_close"].fillna(0) > 0).mean()),
            "mean_n_books_close": float(sp["n_books_close"].fillna(0).mean()),
        }
    hist = pd.concat(feat_parts, ignore_index=True)
    log(f"hist features: rows={len(hist):,} match_audit={match_audit}")
    results["data_info"] = {"match_audit": match_audit}

    # ---------------- Arm A
    oos = run_arm_a(hist, cons, results)

    # ---------------- frozen models on all historical
    frozen = {}
    for sport in ["NBA", "NFL", "NHL"]:
        pack = train_frozen(hist, sport, SEED)
        if pack is not None:
            pack["models"] = {k: v for k, v in pack["models"].items()}
            # drop non-serializable estimator for JSON (keep for predict in-memory)
            frozen[sport] = pack
            log(f"frozen {sport}: n_train={pack['n_train']:,} "
                f"models={sorted(pack['models'])}")

    # ---------------- Arm B1: k85 real Kalshi 85-95
    mult_cells = []
    k85_feat_parts = []
    k85_audit = {}
    # ticker -> player_norm from f3 (Dec tickers) for consensus join
    t2p = f3.dropna(subset=["player_norm"]).drop_duplicates("ticker")[["ticker", "player_norm"]]
    k85m = k85.merge(t2p, on="ticker", how="left")
    logs_all = pd.concat([logs, logs26], ignore_index=True).drop_duplicates(
        ["sport", "player", "date"])
    for sport in ["NBA", "NFL", "NHL"]:
        sp = k85m[k85m["sport"] == sport].copy()
        if sp.empty:
            continue
        sp = sp.rename(columns={"date": "date"})
        # match k85 name_key to logs player via (team, name_key)
        logs_s = logs_all[logs_all["sport"] == sport].copy()
        logs_s["nk"] = logs_s["player"].map(name_key_of)
        pair = logs_s[["team", "nk", "player"]].drop_duplicates()
        by_pair = {(str(t).upper(), nk): p for t, nk, p in
                   pair[["team", "nk", "player"]].itertuples(index=False)}
        by_nk = {}
        for nk, p in pair[["nk", "player"]].drop_duplicates().itertuples(index=False):
            by_nk.setdefault(nk, set()).add(p)
        # full-name direct path for f3-matched Dec rows
        direct = set(logs_s["player"].unique())

        def resolve(row):
            if isinstance(row.get("player_norm"), str) and row["player_norm"] in direct:
                return row["player_norm"]
            nk = str(row.get("name_key") or "").upper()
            team = str(row.get("team_code") or "").upper()
            hit = by_pair.get((team, nk))
            if hit:
                return hit
            cands = by_nk.get(nk, set())
            if len(cands) == 1:
                return next(iter(cands))
            return None

        sp["player_norm"] = sp.apply(resolve, axis=1)
        k85_audit[sport] = {
            "legs": int(len(sp)),
            "player_matched": float(sp["player_norm"].notna().mean()),
            "ticker_fullname_from_f3": float(sp["player_norm"].where(
                sp["player_norm"].isin(direct)).notna().mean()) if False else
            float(k85m.loc[sp.index, "player_norm"].notna().mean()) if False else None,
        }
        # features
        sp = compute_components(sp, logs_s.rename(columns={}), sport) if False else compute_components(
            sp.assign(player=sp["player_norm"]).drop(columns=["player"], errors="ignore")
            if False else sp, logs_s, sport)
        # NOTE: compute_components joins legs.player_norm? it uses logs 'player' vs legs group key
        k85_feat_parts.append(sp)
    # --- recompute properly: compute_components groups legs by `player_norm`? see below
    results["placeholder"] = True
    (OUT / "gh039_results_partial.json").write_text(json.dumps(to_jsonable(results), indent=2))
    log("partial written")


if __name__ == "__main__":
    main()
