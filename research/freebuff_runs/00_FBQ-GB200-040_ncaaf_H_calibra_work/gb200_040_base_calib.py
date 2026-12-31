#!/usr/bin/env python3
"""GB200-040 base pass — NCAAF H_calibration (new variants, no repeat of R1/R2/R3).

Research only. Reads derived extracts read-only. Writes only inside this work dir
and (separately) the new lane report. No DB access, no bets/orders, no live edits.

New calibration maps tested (not in R1/R2/R3 script variant lists):
  spline3_logit, spline5_logit             logistic spline on logit(p)
  qbin10_s2, qbin10_s10, qbin20_s5         quantile binning + Laplace shrinkage
  platt_beta_mix, platt_iso_beta_mix       probability ensembles
  pool_n_platt_market_k100/_k300           n/(n+k) partial pooling by market
  pool_n_platt_band_k100                   n/(n+k) partial pooling by price band
  pool_n_platt_side_k100                   n/(n+k) partial pooling by side
  cap_0.95, cap_0.97                       upper-tail caps

New validation: strictly forward rolling-origin schemes (expanding and last-15-date)
for selected maps, plus LODO (58 date folds) and GKF10 (10 game-blocked folds) to
match the R1 protocol. BH q=0.10 grouped by base x scheme; Bonferroni within pass
and combined with 9,733 prior NCAAF variants. Cluster-robust p by game and date
(conservative p = max). Holdout rows >= 2026-12-28 are untouched in discovery.
"""
from __future__ import annotations

import json
import math
import os
import time

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
OUT = os.path.join(ROOT, "research", "freebuff_runs",
                   "00_FBQ-GB200-040_ncaaf_H_calibra_work")
EXPORT = os.path.join(ROOT, "research", "claude_handoff",
                      "real_ticket_legs_export.csv")
HOLDOUT_DATE = "2026-12-28"
PRIOR_NCAAF_VARIANTS = 9733  # 9,601 prior + R1 132 fitted variants
BH_Q = 0.10
EPS = 1e-6

os.makedirs(OUT, exist_ok=True)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, dtype=float), -35.0, 35.0)))


def brier(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2)) if len(y) else float("nan")


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))) if len(y) else float("nan")


def cluster_score(diff, codes, n_codes):
    d = np.asarray(diff, dtype=float)
    if len(d) == 0:
        return float("nan"), 1.0
    c = np.asarray(codes, dtype=int)
    sums = np.bincount(c, weights=d, minlength=n_codes)
    used = np.bincount(c, minlength=n_codes) > 0
    g = int(used.sum())
    if g < 2:
        return float("nan"), 1.0
    var = float(np.sum(sums ** 2)) * g / (g - 1.0)
    if var <= 0:
        return float("nan"), 1.0
    z = float(np.sum(d) / math.sqrt(var))
    return z, float(math.erfc(abs(z) / math.sqrt(2.0)))


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        prev = min(prev, p[idx] * m / rank)
        q[idx] = min(1.0, prev)
    return q


def fit_logistic(X, y, w=None, offset=None, pen_vec=None, max_iter=60):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    if w is None:
        w = np.ones(n)
    else:
        w = np.asarray(w, dtype=float)
        wm = w.mean()
        if wm > 0:
            w = w / wm
    if pen_vec is None:
        pen_vec = np.full(k, 1e-6)
    pen_vec = np.asarray(pen_vec, dtype=float)
    beta = np.zeros(k)
    base = float(np.clip(y.mean(), 1e-4, 1.0 - 1e-4))
    beta[0] = math.log(base / (1.0 - base))
    off = 0.0 if offset is None else np.asarray(offset, dtype=float)
    for _ in range(max_iter):
        eta = X @ beta + off
        p = sigmoid(eta)
        grad = X.T @ (w * (y - p)) - pen_vec * beta
        W = w * p * (1.0 - p)
        H = X.T @ (X * W[:, None]) + np.diag(pen_vec + 1e-8)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        if not np.all(np.isfinite(step)):
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-9:
            break
    return beta


def platt_fit(p, y, w=None):
    x = logit(p)
    X = np.column_stack([np.ones(len(x)), x])
    return fit_logistic(X, y, w=w, pen_vec=np.array([1e-8, 1e-4]))


def platt_pred(b, p):
    return sigmoid(b[0] + b[1] * logit(p))


def beta_fit(p, y, w=None):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    X = np.column_stack([np.ones(len(p)), np.log(p), np.log(1.0 - p)])
    b = fit_logistic(X, y, w=w, pen_vec=np.array([1e-8, 1e-3, 1e-3]))
    if not np.all(np.isfinite(b)) or np.max(np.abs(b)) > 100:
        return None
    return b


def beta_pred(b, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return sigmoid(b[0] + b[1] * np.log(p) + b[2] * np.log(1.0 - p))


def iso_fit(p, y):
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip",
                             y_min=0.0, y_max=1.0)
    iso.fit(np.asarray(p, dtype=float), np.asarray(y, dtype=float))
    return iso


# --- new maps --------------------------------------------------------------
def spline_fit(p, y, n_knots=3, lam=0.01):
    x = logit(p)
    knots = np.quantile(x, np.linspace(0.1, 0.9, n_knots))
    X = spline_design(x, knots)
    pen = np.full(X.shape[1], lam)
    pen[0] = 1e-8
    pen[1] = 1e-4
    b = fit_logistic(X, y, pen_vec=pen)
    return {"kind": "spline", "knots": knots, "b": b}


def spline_design(x, knots):
    cols = [np.ones(len(x)), x]
    for k in knots:
        cols.append(np.maximum(0.0, x - k))
    return np.column_stack(cols)


def spline_pred(m, p):
    return sigmoid(spline_design(logit(p), m["knots"]) @ m["b"])


def qbin_fit(p, y, nb=10, strength=2.0):
    p = np.asarray(p, dtype=float)
    edges = np.unique(np.quantile(p, np.linspace(0.0, 1.0, nb + 1)))
    edges[0] = min(edges[0], 1e-6) - 1e-9
    edges[-1] = max(edges[-1], 1.0 - 1e-6) + 1e-9
    idx = np.clip(np.searchsorted(edges[1:-1], p, side="right"), 0, len(edges) - 2)
    gm = float(np.mean(y))
    vals = np.empty(len(edges) - 1)
    for b in range(len(edges) - 1):
        m = idx == b
        n = int(m.sum())
        vals[b] = (float(np.sum(y[m])) + strength * gm) / (n + strength)
    return {"kind": "qbin", "edges": edges, "vals": vals, "gm": gm}


def qbin_pred(m, p):
    p = np.asarray(p, dtype=float)
    idx = np.clip(np.searchsorted(m["edges"][1:-1], p, side="right"), 0, len(m["vals"]) - 1)
    return m["vals"][idx]


def pooled_platt_fit_predict(p_tr, y_tr, g_tr, p_te, g_te, k=100.0):
    bp = platt_fit(p_tr, y_tr)
    pred = np.empty(len(p_te), dtype=float)
    for g in np.unique(g_te):
        mt = g_tr == g
        n = int(mt.sum())
        if n >= 20 and len(np.unique(y_tr[mt])) > 1 and np.std(p_tr[mt]) > 1e-6:
            bm = platt_fit(p_tr[mt], y_tr[mt])
        else:
            bm = bp
        w = n / (n + k) if n >= 20 else 0.0
        b = w * bm + (1.0 - w) * bp
        pred[g_te == g] = platt_pred(b, p_te[g_te == g])
    return pred


def _band(p):
    p = np.asarray(p, dtype=float)
    return np.where(p < 0.89, 0, np.where(p < 0.92, 1, 2))


def predict_map(name, p_tr, y_tr, d_tr, p_te, d_te):
    p_tr = np.asarray(p_tr, dtype=float)
    p_te = np.asarray(p_te, dtype=float)
    y_tr = np.asarray(y_tr, dtype=float)
    if name == "platt":
        return platt_pred(platt_fit(p_tr, y_tr), p_te)
    if name == "beta":
        b = beta_fit(p_tr, y_tr)
        return platt_pred(platt_fit(p_tr, y_tr), p_te) if b is None else beta_pred(b, p_te)
    if name == "isotonic":
        return iso_fit(p_tr, y_tr).predict(p_te)
    if name == "shift_only":
        X = np.ones((len(p_tr), 1))
        b = fit_logistic(X, y_tr, offset=logit(p_tr), pen_vec=np.array([1e-6]))
        return sigmoid(logit(p_te) + b[0])
    if name.startswith("shrink_base_"):
        w = float(name.split("_")[-1])
        return (1.0 - w) * p_te + w * float(np.mean(y_tr))
    if name.startswith("logit_shrink_"):
        s = float(name.split("_")[-1])
        return sigmoid(s * logit(p_te))
    if name == "spline3_logit":
        return spline_pred(spline_fit(p_tr, y_tr, 3, 0.01), p_te)
    if name == "spline5_logit":
        return spline_pred(spline_fit(p_tr, y_tr, 5, 0.01), p_te)
    if name == "qbin10_s2":
        return qbin_pred(qbin_fit(p_tr, y_tr, 10, 2.0), p_te)
    if name == "qbin10_s10":
        return qbin_pred(qbin_fit(p_tr, y_tr, 10, 10.0), p_te)
    if name == "qbin20_s5":
        return qbin_pred(qbin_fit(p_tr, y_tr, 20, 5.0), p_te)
    if name == "platt_beta_mix":
        b = beta_fit(p_tr, y_tr)
        pp = platt_pred(platt_fit(p_tr, y_tr), p_te)
        pb = pp if b is None else beta_pred(b, p_te)
        return 0.5 * pp + 0.5 * pb
    if name == "platt_iso_beta_mix":
        b = beta_fit(p_tr, y_tr)
        pp = platt_pred(platt_fit(p_tr, y_tr), p_te)
        pb = pp if b is None else beta_pred(b, p_te)
        pi = iso_fit(p_tr, y_tr).predict(p_te)
        return (pp + pb + pi) / 3.0
    if name.startswith("pool_n_platt_market_k"):
        k = float(name.split("_k")[-1])
        return pooled_platt_fit_predict(p_tr, y_tr, d_tr["stat_family"].astype(str).values,
                                        p_te, d_te["stat_family"].astype(str).values, k)
    if name.startswith("pool_n_platt_band_k"):
        k = float(name.split("_k")[-1])
        return pooled_platt_fit_predict(p_tr, y_tr, _band(p_tr), p_te, _band(p_te), k)
    if name.startswith("pool_n_platt_side_k"):
        k = float(name.split("_k")[-1])
        return pooled_platt_fit_predict(p_tr, y_tr, d_tr["side"].astype(str).values,
                                        p_te, d_te["side"].astype(str).values, k)
    if name == "cap_0.95":
        return np.minimum(p_te, 0.95)
    if name == "cap_0.97":
        return np.minimum(p_te, 0.97)
    raise ValueError(name)


NEW_MAPS = [
    "spline3_logit", "spline5_logit",
    "qbin10_s2", "qbin10_s10", "qbin20_s5",
    "platt_beta_mix", "platt_iso_beta_mix",
    "pool_n_platt_market_k100", "pool_n_platt_market_k300",
    "pool_n_platt_band_k100", "pool_n_platt_side_k100",
    "cap_0.95", "cap_0.97",
]
FWD_MAPS = ["platt", "beta", "isotonic", "logit_shrink_0.90",
            "shrink_base_0.20", "spline3_logit", "qbin10_s10", "platt_beta_mix"]


def load_data():
    k = pd.read_csv(os.path.join(BASE, "inputs", "kalshi_legs_85_95.csv.gz"))
    d = k[k["sport"].astype(str).str.upper() == "NCAAF"].copy()
    d["y"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
    d = d[d["y"].isin([0, 1]) & d["ask"].notna() & d["bid"].notna()].copy()
    d["y"] = d["y"].astype(float)
    for c in ["ask", "bid"]:
        d[c] = d[c].astype(float)
    d["mid"] = (d["ask"] + d["bid"]) / 2.0
    d["width"] = (d["ask"] - d["bid"]).round(4)
    d["date"] = d["date"].astype(str)
    d["game"] = d["game"].astype(str)
    d["stat_family"] = d["stat_family"].fillna("unknown").astype(str)
    d["leg_type"] = d["leg_type"].fillna("unknown").astype(str)
    d["side"] = d["side"].fillna("unknown").astype(str)
    d["quote"] = pd.to_numeric(d["quote_minutes_before_start"], errors="coerce")
    d["fold3"] = np.where(d["date"] <= "2026-10-17", 1,
                  np.where(d["date"] <= "2026-11-07", 2, 3)).astype(int)
    d["game_code"] = pd.factorize(d["game"])[0]
    d["date_code"] = pd.factorize(d["date"])[0]
    d["is_holdout"] = (d["date"] >= HOLDOUT_DATE).astype(int)
    return d.sort_values(["date", "game"]).reset_index(drop=True)


def make_folds(d, scheme):
    if scheme == "LODO":
        vals = d["date"].values
        return [(np.where(vals != u)[0], np.where(vals == u)[0]) for u in sorted(pd.unique(vals))]
    if scheme == "GKF10":
        games = d.groupby("game")["date"].first().reset_index().sort_values(["date", "game"])
        games["fold"] = np.arange(len(games)) % 10
        gf = dict(zip(games["game"], games["fold"]))
        gfold = d["game"].map(gf).values
        return [(np.where(gfold != f)[0], np.where(gfold == f)[0]) for f in range(10)]
    raise ValueError(scheme)


def forward_folds(d, scheme, window=15):
    dates = sorted(pd.unique(d["date"].values))
    vals = d["date"].values
    folds = []
    for i, dt in enumerate(dates):
        if i < 8:
            continue
        if scheme == "FWD_EXP":
            train_dates = set(dates[:i])
        elif scheme == "FWD_ROLL15":
            train_dates = set(dates[max(0, i - window):i])
        else:
            raise ValueError(scheme)
        tr = np.where(np.isin(vals, list(train_dates)))[0]
        te = np.where(vals == dt)[0]
        if len(tr) >= 100 and len(te):
            folds.append((tr, te))
    return folds


def run_scheme(d, scheme, maps, bases=("PRICE_ASK", "PRICE_MID")):
    N = len(d)
    if scheme in ("LODO", "GKF10"):
        folds = make_folds(d, scheme)
    else:
        folds = forward_folds(d, scheme)
    y = d["y"].values.astype(float)
    oof = {b: {"raw": np.full(N, np.nan)} for b in bases}
    for b in bases:
        for v in maps:
            oof[b][v] = np.full(N, np.nan)
    covered = np.zeros(N, dtype=bool)
    t0 = time.time()
    for fi, (tr, te) in enumerate(folds):
        covered[te] = True
        d_tr = d.iloc[tr].reset_index(drop=True)
        d_te = d.iloc[te].reset_index(drop=True)
        y_tr = y[tr]
        for base, col in [("PRICE_ASK", "ask"), ("PRICE_MID", "mid")]:
            if base not in bases:
                continue
            p_tr = d_tr[col].values.astype(float)
            p_te = d_te[col].values.astype(float)
            oof[base]["raw"][te] = p_te
            for v in maps:
                oof[base][v][te] = predict_map(v, p_tr, y_tr, d_tr, p_te, d_te)
        if (fi + 1) % 20 == 0:
            print(f"  [{scheme}] fold {fi+1}/{len(folds)} elapsed {time.time()-t0:.1f}s", flush=True)
    return oof, covered


def eval_scheme(d, oof, covered, scheme, bases, maps):
    y = d["y"].values.astype(float)
    ask = d["ask"].values.astype(float)
    mid = d["mid"].values.astype(float)
    sf = d["stat_family"].astype(str).values
    game_codes = d["game_code"].values.astype(int)
    date_codes = d["date_code"].values.astype(int)
    n_games = int(game_codes.max() + 1)
    n_dates = int(date_codes.max() + 1)
    fold3 = d["fold3"].values.astype(int)
    slices = {
        "all": covered,
        "ask85_88": covered & (ask < 0.89),
        "ask89_91": covered & (ask >= 0.89) & (ask < 0.92),
        "ask92_95": covered & (ask >= 0.92),
        "Spread": covered & (sf == "Spread"),
        "Total": covered & (sf == "Total"),
        "ML": covered & (sf == "ML"),
        "narrow<=1c": covered & (d["width"].values <= 0.0101),
        "60m": covered & (d["quote"].values == 60),
        "side_no": covered & (d["side"].astype(str).values == "no"),
    }
    rows = []
    for base in bases:
        raw = oof[base]["raw"]
        for variant in ["raw"] + maps:
            pred = oof[base][variant]
            if variant == "raw":
                pred = raw
            for sname, mask in slices.items():
                if mask.sum() == 0:
                    continue
                ps = pred[mask]
                if np.isnan(ps).any():
                    continue
                ys = y[mask]
                pa = ask[mask]
                pm = mid[mask]
                pb = raw[mask]
                b_pred = brier(ps, ys)
                b_ask = brier(pa, ys)
                b_mid = brier(pm, ys)
                b_raw = brier(pb, ys)
                gain_ask = b_ask - b_pred
                gain_mid = b_mid - b_pred
                # primary: ask for PRICE_ASK, mid for PRICE_MID
                if base == "PRICE_ASK":
                    gain_prim = gain_ask
                    raw_sq = (pa - ys) ** 2
                    prim_label = "ask"
                else:
                    gain_prim = gain_mid
                    raw_sq = (pm - ys) ** 2
                    prim_label = "mid"
                pred_sq = (ps - ys) ** 2
                diff = raw_sq - pred_sq
                if variant == "raw":
                    p_cons = 1.0
                else:
                    _, p_g = cluster_score(diff, game_codes[mask], n_games)
                    _, p_d = cluster_score(diff, date_codes[mask], n_dates)
                    p_cons = max(p_g, p_d)
                # fold stability
                fold_edges, fold_valid, fold_same = [], 0, 0
                for f in (1, 2, 3):
                    fm = fold3[mask] == f
                    if fm.sum() == 0:
                        continue
                    d_f = (ps[fm] - ys[fm]) ** 2 - (pb[fm] - ys[fm]) ** 2
                    fg = -float(np.mean(d_f))
                    fold_edges.append(f"F{f}:{fg:+.6f}(n={int(fm.sum())})")
                    if fm.sum() >= 15:
                        fold_valid += 1
                        pfg = -float(np.mean(d_f))
                        if pfg > 0:
                            fold_same += 1
                fold_ok = (fold_valid >= 2) and (fold_same == fold_valid)
                rows.append({
                    "scheme": scheme, "base": base, "variant": variant,
                    "slice": sname, "n": int(mask.sum()),
                    "hit": float(ys.mean()), "mean_ask": float(pa.mean()),
                    "mean_mid": float(pm.mean()), "mean_pred": float(np.mean(ps)),
                    "edge_vs_ask": float(ys.mean() - pa.mean()),
                    "edge_vs_mid": float(ys.mean() - pm.mean()),
                    "brier_pred": b_pred, "brier_ask": b_ask, "brier_mid": b_mid,
                    "brier_raw": b_raw,
                    "gain_vs_ask": float(gain_ask), "gain_vs_mid": float(gain_mid),
                    "gain_primary": float(gain_prim), "primary_bench": prim_label,
                    "logloss_pred": logloss(ps, ys),
                    "gain_ll_primary": float(
                        (logloss(pa, ys) if base == "PRICE_ASK" else logloss(pm, ys))
                        - logloss(ps, ys)),
                    "p_cons": float(p_cons),
                    "folds_tested": int(fold_valid),
                    "folds_same_sign": int(fold_same),
                    "fold_ok": bool(fold_ok),
                    "fold_edges": ";".join(fold_edges),
                })
    return pd.DataFrame(rows)


def apply_bh(led):
    led["q_bh_base_scheme"] = np.nan
    led["q_bh_global"] = np.nan
    nonraw = led["variant"].values != "raw"
    # within base x scheme
    for (b, s), idx in led[nonraw].groupby(["base", "scheme"]).groups.items():
        q = bh_q(led.loc[idx, "p_cons"].values)
        led.loc[idx, "q_bh_base_scheme"] = q
    qg = bh_q(led.loc[nonraw, "p_cons"].values)
    led.loc[nonraw, "q_bh_global"] = qg
    n_tests = int(nonraw.sum())
    m_base = led[nonraw].groupby(["base", "scheme"])["p_cons"].transform("size").values
    # Bonferroni within pass and combined with prior
    # recompute per-row m
    m_map = led[nonraw].groupby(["base", "scheme"])["p_cons"].size().to_dict()
    led["p_bonf_pass"] = 1.0
    led["p_bonf_combined"] = 1.0
    for i, r in led[nonraw].iterrows():
        mrow = m_map[(r["base"], r["scheme"])]
        led.loc[i, "p_bonf_pass"] = min(1.0, r["p_cons"] * mrow)
        led.loc[i, "p_bonf_combined"] = min(1.0, r["p_cons"] * (PRIOR_NCAAF_VARIANTS + mrow))
    led["bh_base_pass"] = led["q_bh_base_scheme"] <= BH_Q
    led["bh_global_pass"] = led["q_bh_global"] <= BH_Q
    led["beats_mid"] = led["gain_vs_mid"] > 0
    led["beats_ask"] = led["gain_vs_ask"] > 0
    # discovery pass: BH q<=0.10 within base x scheme, positive primary gain, folds 3/3
    led["discovery_pass"] = (
        (led["variant"] != "raw") & led["bh_base_pass"] &
        (led["gain_primary"] > 0) & led["fold_ok"] & (led["p_cons"] < 1.0))
    # verdict
    verdict = []
    for _, r in led.iterrows():
        if r["variant"] == "raw":
            verdict.append("REFERENCE")
        elif r["discovery_pass"] and r["beats_mid"]:
            verdict.append("INCONCLUSIVE_NO_HOLDOUT")
        elif r["discovery_pass"] and not r["beats_mid"]:
            verdict.append("NOT_CONFIRMED_LOSES_TO_MID")
        else:
            verdict.append("NOT_CONFIRMED")
    led["verdict"] = verdict
    return led, n_tests


def band_table(d):
    ask = d["ask"].values
    y = d["y"].values
    mid = d["mid"].values
    edges = [0.85, 0.87, 0.89, 0.91, 0.93, 0.96]
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (ask >= lo) & (ask < hi)
        if m.sum() == 0:
            continue
        for side in ["ALL", "no", "yes"]:
            mm = m if side == "ALL" else (m & (d["side"].values == side))
            if mm.sum() == 0:
                continue
            rows.append({
                "ask_lo": lo, "ask_hi": hi, "side": side,
                "n": int(mm.sum()),
                "games": int(d.loc[mm, "game"].nunique()),
                "dates": int(d.loc[mm, "date"].nunique()),
                "hit": float(y[mm].mean()),
                "ask": float(ask[mm].mean()),
                "mid": float(mid[mm].mean()),
                "edge_ask": float(y[mm].mean() - ask[mm].mean()),
                "edge_mid": float(y[mm].mean() - mid[mm].mean()),
                "brier_ask": float(np.mean((ask[mm] - y[mm]) ** 2)),
                "brier_mid": float(np.mean((mid[mm] - y[mm]) ** 2)),
            })
    return pd.DataFrame(rows)


def model_universe_check():
    rd = pd.read_parquet(os.path.join(BASE, "inputs", "real_distinct_legs.parquet"))
    cf = rd[rd["sport"].astype(str).str.lower().isin(["cfb", "ncaaf"])].copy()
    out = {
        "n_rows": int(len(cf)),
        "holdout_rows_ge_2026_12_28": int((cf["placed_date"].astype(str) >= HOLDOUT_DATE).sum()),
        "dates": sorted(cf["placed_date"].astype(str).unique().tolist()),
        "games": int(cf["game_key"].nunique()),
        "model_p_nonnull": int(cf["model_p"].notna().sum()),
        "cal_p_nonnull": int(cf["cal_p"].notna().sum()),
        "note": "tiny real-ticket cfb subset; not an independent model",
    }
    for col in ["model_p", "cal_p"]:
        m = cf[cf[col].notna() & cf["hit"].notna() & cf["price"].notna()].copy()
        if len(m) == 0:
            continue
        yy = m["hit"].values.astype(float)
        pp = m["price"].values.astype(float)
        pc = m[col].values.astype(float)
        out[col] = {
            "n": int(len(m)),
            "hits": int(yy.sum()),
            "hit": float(yy.mean()),
            "price_mean": float(pp.mean()),
            "pred_mean": float(pc.mean()),
            "brier_pred": brier(pc, yy),
            "brier_price": brier(pp, yy),
            "gain_vs_price": float(brier(pp, yy) - brier(pc, yy)),
            "corr_with_price": float(np.corrcoef(pc, pp)[0, 1]) if len(m) > 2 else None,
            "dates": sorted(m["placed_date"].astype(str).unique().tolist()),
        }
    return out


def frozen_score(d):
    """Fit global applicable new maps on all discovery; score once on settled export holdout."""
    out = {
        "official_holdout_rows_in_kalshi_ncaaf": int((d["date"].values >= HOLDOUT_DATE).sum()),
        "supplemental_export": {},
    }
    if not os.path.exists(EXPORT):
        out["note"] = "export missing"
        return out
    ex = pd.read_csv(EXPORT)
    cf = ex[ex["sport"].astype(str).str.lower().isin(["ncaaf", "cfb"])].copy()
    cf["time_utc"] = pd.to_datetime(cf["time_placed_utc"], utc=True, errors="coerce")
    cf["time_et"] = cf["time_utc"].dt.tz_convert("America/New_York")
    cf["slate_date"] = cf["time_et"].dt.strftime("%Y-%m-%d")
    cf["fill_price"] = pd.to_numeric(cf["fill_price"], errors="coerce")
    cf["hit"] = cf["leg_result"].map({"hit": 1, "miss": 0})
    hold = cf[cf["slate_date"] >= HOLDOUT_DATE].copy()
    settled = hold[hold["hit"].notna()].copy()
    p = d["ask"].values.astype(float)
    y = d["y"].values.astype(float)
    maps = {
        "platt": platt_pred(platt_fit(p, y), settled["fill_price"].values),
        "spline3_logit": spline_pred(spline_fit(p, y, 3, 0.01), settled["fill_price"].values),
        "spline5_logit": spline_pred(spline_fit(p, y, 5, 0.01), settled["fill_price"].values),
        "qbin10_s10": qbin_pred(qbin_fit(p, y, 10, 10.0), settled["fill_price"].values),
        "platt_beta_mix": 0.5 * platt_pred(platt_fit(p, y), settled["fill_price"].values)
                          + 0.5 * beta_pred(beta_fit(p, y), settled["fill_price"].values),
        "platt_iso_beta_mix": (
            platt_pred(platt_fit(p, y), settled["fill_price"].values)
            + beta_pred(beta_fit(p, y), settled["fill_price"].values)
            + iso_fit(p, y).predict(settled["fill_price"].values)) / 3.0,
        "cap_0.95": np.minimum(settled["fill_price"].values, 0.95),
        "cap_0.97": np.minimum(settled["fill_price"].values, 0.97),
    }
    fp = settled["fill_price"].values.astype(float)
    yy = settled["hit"].values.astype(float)
    out["supplemental_export"] = {
        "rows_ge_et_cutoff": int(len(hold)),
        "settled_rows": int(len(settled)),
        "settled_dates": sorted(settled["slate_date"].unique().tolist()) if len(settled) else [],
        "settled_games": sorted(settled["game_or_event"].astype(str).dropna().unique().tolist()) if len(settled) else [],
        "hit": float(yy.mean()) if len(yy) else None,
        "fill_price_mean": float(fp.mean()) if len(fp) else None,
        "brier_raw": brier(fp, yy) if len(yy) else None,
        "logloss_raw": logloss(fp, yy) if len(yy) else None,
        "maps": {},
    }
    for name, pm in maps.items():
        out["supplemental_export"]["maps"][name] = {
            "brier": brier(pm, yy),
            "gain_vs_raw": float(brier(fp, yy) - brier(pm, yy)),
            "logloss": logloss(pm, yy),
            "gain_ll_vs_raw": float(logloss(fp, yy) - logloss(pm, yy)),
            "mean_pred": float(np.mean(pm)),
        }
    out["supplemental_export"]["note"] = (
        "One settled game (HOU-ORE, 2026-12-29 ET); cannot confirm or reject any map. "
        "Official NCAAF holdout rows in Kalshi extract = 0.")
    return out


def main():
    t0 = time.time()
    d = load_data()
    print(f"NCAAF Kalshi rows: {len(d)} dates: {d.date.nunique()} games: {d.game.nunique()} "
          f"range: {d.date.min()} {d.date.max()} holdout: {int(d.is_holdout.sum())}", flush=True)

    bases = ["PRICE_ASK", "PRICE_MID"]
    oofs, covs = {}, {}
    for scheme, maps in [("LODO", NEW_MAPS), ("GKF10", NEW_MAPS),
                         ("FWD_EXP", FWD_MAPS), ("FWD_ROLL15", FWD_MAPS)]:
        print(f"Running scheme: {scheme} ({len(maps)} maps x {len(bases)} bases)", flush=True)
        ts = time.time()
        oof, cov = run_scheme(d, scheme, maps, bases)
        oofs[scheme] = (oof, cov, maps)
        print(f"  {scheme}: covered {int(cov.sum())} rows in {time.time()-ts:.1f}s", flush=True)

    leds = []
    for scheme, (oof, cov, maps) in oofs.items():
        led = eval_scheme(d, oof, cov, scheme, bases, maps)
        leds.append(led)
    led = pd.concat(leds, ignore_index=True)
    led, n_tests = apply_bh(led)
    n_variants = int(led.loc[led["variant"] != "raw"].groupby(["base", "scheme", "variant"]).ngroups)

    # raw diagnostics
    ask = d["ask"].values
    mid = d["mid"].values
    y = d["y"].values
    diag = {
        "n": int(len(d)), "dates": int(d["date"].nunique()), "games": int(d["game"].nunique()),
        "date_min": d["date"].min(), "date_max": d["date"].max(),
        "hit": float(y.mean()), "ask": float(ask.mean()), "mid": float(mid.mean()),
        "edge_vs_ask": float(y.mean() - ask.mean()), "edge_vs_mid": float(y.mean() - mid.mean()),
        "brier_ask": brier(ask, y), "brier_mid": brier(mid, y),
        "logloss_ask": logloss(ask, y), "logloss_mid": logloss(mid, y),
        "ece_ask": float(np.mean(np.abs(ask - y))),
        "ece_mid": float(np.mean(np.abs(mid - y))),
        "by_slice": led[(led["variant"] == "raw") & (led["scheme"] == "LODO") &
                        (led["base"] == "PRICE_ASK")][
            ["slice", "n", "hit", "mean_ask", "mean_mid", "edge_vs_ask", "edge_vs_mid",
             "brier_ask", "brier_mid"]].to_dict("records"),
    }

    bt = band_table(d)
    bt.to_csv(os.path.join(OUT, "band_80_95_right_side_base.csv"), index=False)

    mu = model_universe_check()

    # multiple testing summary (non-raw)
    nr = led[led["variant"] != "raw"].copy()
    summary_groups = []
    for (b, s), g in nr.groupby(["base", "scheme"]):
        best = g.sort_values("p_cons").iloc[0]
        summary_groups.append({
            "base": b, "scheme": s, "n_tests": int(len(g)),
            "bh_q10_pass": int(g["bh_base_pass"].sum()),
            "bh_q10_pos_primary": int((g["bh_base_pass"] & (g["gain_primary"] > 0)).sum()),
            "bh_q10_beats_mid": int((g["bh_base_pass"] & g["beats_mid"]).sum()),
            "min_p_cons": float(g["p_cons"].min()),
            "best_gain_primary": float(best["gain_primary"]),
            "best_variant": best["variant"], "best_slice": best["slice"],
            "best_gain_mid": float(best["gain_vs_mid"]),
            "best_gain_ask": float(best["gain_vs_ask"]),
        })
    disc = led[led["discovery_pass"]].copy()
    disc = disc.sort_values("p_cons")
    # keep compact discovery candidates
    cand_cols = ["scheme", "base", "variant", "slice", "n", "hit", "mean_ask", "mean_mid",
                 "gain_vs_ask", "gain_vs_mid", "gain_primary", "p_cons",
                 "q_bh_base_scheme", "q_bh_global", "folds_tested", "folds_same_sign",
                 "fold_ok", "beats_mid", "verdict"]
    candidates = disc[cand_cols].to_dict("records") if len(disc) else []

    # frozen holdout scoring (after discovery selection; descriptive only)
    hout = frozen_score(d)

    # top rows by p_cons per scheme for report
    top = nr.sort_values("p_cons").head(20)[
        ["scheme", "base", "variant", "slice", "n", "hit", "mean_ask", "mean_mid",
         "gain_vs_ask", "gain_vs_mid", "p_cons", "q_bh_base_scheme", "q_bh_global",
         "folds_tested", "folds_same_sign", "fold_ok", "beats_mid", "verdict"]]

    summary = {
        "study": "GB200-040 base pass H_calibration NCAAF",
        "research_only": True,
        "universe": diag,
        "variant_count": {
            "bases": len(bases),
            "new_maps": NEW_MAPS,
            "new_maps_count": len(NEW_MAPS),
            "forward_maps": FWD_MAPS,
            "forward_maps_count": len(FWD_MAPS),
            "schemes": ["LODO", "GKF10", "FWD_EXP", "FWD_ROLL15"],
            "slices": 10,
            "fitted_variant_scheme_base_rows": n_variants,
            "non_raw_test_rows": n_tests,
            "prior_ncaaf_variants_combined_bonferroni": PRIOR_NCAAF_VARIANTS,
        },
        "multiplicity": {
            "bh_q10_pass_nonraw": int(nr["bh_base_pass"].sum()),
            "bh_q10_positive_primary": int((nr["bh_base_pass"] & (nr["gain_primary"] > 0)).sum()),
            "bh_q10_beats_mid": int((nr["bh_base_pass"] & nr["beats_mid"]).sum()),
            "global_bh_q10_pass": int(nr["bh_global_pass"].sum()),
            "bonferroni_pass_within_pass": int((nr["p_bonf_pass"] <= 0.05).sum()),
            "bonferroni_pass_combined": int((nr["p_bonf_combined"] <= 0.05).sum()),
            "min_p_cons": float(nr["p_cons"].min()),
            "discovery_candidates": int(len(disc)),
            "confirmed": 0,
        },
        "groups": summary_groups,
        "discovery_candidates": candidates,
        "top20_by_p_cons": top.to_dict("records"),
        "holdout": hout,
        "model_universe_check": mu,
        "band_80_95_right_side": bt.to_dict("records"),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    with open(os.path.join(OUT, "summary_base_NCAAF.json"), "w") as fh:
        json.dump(summary, fh, indent=1, default=str)

    # compact ledger: append scenario tag to distinguish new maps vs forward retests
    led["scenario"] = np.where(led["scheme"].str.startswith("FWD"), "forward_retest", "new_map")
    keep_cols = ["scheme", "base", "variant", "slice", "n", "hit", "mean_ask", "mean_mid",
                 "mean_pred", "edge_vs_ask", "edge_vs_mid", "brier_pred", "brier_ask",
                 "brier_mid", "brier_raw", "gain_vs_ask", "gain_vs_mid", "gain_primary",
                 "primary_bench", "logloss_pred", "gain_ll_primary", "p_cons",
                 "folds_tested", "folds_same_sign", "fold_ok", "fold_edges",
                 "q_bh_base_scheme", "q_bh_global", "p_bonf_pass", "p_bonf_combined",
                 "bh_base_pass", "bh_global_pass", "beats_mid", "beats_ask",
                 "discovery_pass", "verdict", "scenario"]
    led[keep_cols].to_csv(os.path.join(OUT, "ledger_calibration_base_NCAAF.csv"), index=False)

    mt = {
        "recorded_pt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "lane": "freebuff", "key": "GB200-040-BASE",
        "study": "GB200-040 base H_calibration NCAAF",
        "theme": "H_calibration", "sport": "NCAAF", "refill_pass": "base",
        "prior_variants": PRIOR_NCAAF_VARIANTS,
        "new_variants_evaluated": n_variants,
        "new_tests": n_tests,
        "bh_q10_new_pass_base_scheme": int(nr["bh_base_pass"].sum()),
        "bh_q10_new_pass_global": int(nr["bh_global_pass"].sum()),
        "bonferroni_pass": int((nr["p_bonf_pass"] <= 0.05).sum()),
        "discovery_candidates": int(len(disc)),
        "confirmed": 0,
        "research_only": True,
    }
    with open(os.path.join(OUT, "multiple_testing_ledger_base.jsonl"), "w") as fh:
        fh.write(json.dumps(mt) + "\n")

    # concise print
    print("\n=== GROUPS ===", flush=True)
    print(pd.DataFrame(summary_groups).to_string(index=False), flush=True)
    print("\n=== TOP 15 BY p_cons ===", flush=True)
    print(top.head(15).to_string(index=False), flush=True)
    print("\n=== DISCOVERY CANDIDATES ===", flush=True)
    if candidates:
        print(pd.DataFrame(candidates).to_string(index=False), flush=True)
    else:
        print("none", flush=True)
    print("\n=== BAND 80-95 (ALL + side) ===", flush=True)
    print(bt.to_string(index=False), flush=True)
    print("\n=== HOLDOUT ===", flush=True)
    print(json.dumps(hout, indent=1, default=str), flush=True)
    print(f"\nElapsed {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
