#!/usr/bin/env python3
"""GB200-040-R2 red-team of R1 (21 PRICE_ASK candidate maps) on new R2 slices + holdout.

Reads only compact R2 inputs (kalshi_ncaaf.csv, holdout_model.csv). Implements R1's
map definitions (copied from R1 work script) and evaluates them out of sample
(leave-one-date-out, 58 dates) on slices NOT used by R1: narrow60m (60m & width<=1c),
side_no, and Total&narrow60m; plus R1's Total/all slices as reproduction checks.
Also scores each map, fitted on all discovery asks, once on the 9 settled distinct
2026-12-29 holdout legs (one game, HOU-ORE).
"""
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out_rt"))
OUT.mkdir(parents=True, exist_ok=True)
EPS = 1e-6


def find_file(name):
    for p in [HERE / "inputs" / name, HERE / name, HERE.parent / "inputs" / name,
              Path("/workspace/master-betting/research/freebuff_runs/gb200_040_r2_work/inputs") / name]:
        if p.exists():
            return p
    raise FileNotFoundError(name)


def logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, float), -35.0, 35.0)))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def cluster_p(delta, clusters):
    delta = np.asarray(delta, float)
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    if len(delta) == 0 or len(np.unique(cl)) < 2:
        return float("nan")
    g = pd.DataFrame({"d": delta, "c": cl}).groupby("c")["d"].agg(["sum", "size"])
    m = len(g); n = int(g["size"].sum()); mean = float(delta.mean())
    var = (m / (m - 1.0)) * float(((g["sum"] - g["size"] * mean) ** 2).sum()) / (n * n)
    if abs(mean) < 1e-8:
        return 1.0
    if var <= 1e-18:
        return 0.0 if mean > 0 else 1.0
    return float(norm_sf(mean / math.sqrt(var)))


def cons_p(delta, df):
    vals = []
    if df["game"].nunique() >= 2:
        vals.append(cluster_p(delta, df["game"].values))
    if df["date"].nunique() >= 2:
        vals.append(cluster_p(delta, df["date"].values))
    vals = [v for v in vals if np.isfinite(v)]
    if not vals or df["game"].nunique() < 2 or df["date"].nunique() < 2:
        return 1.0
    return float(max(vals))


# --- R1 map definitions (copied from R1 work script) -------------------------
def fit_logistic(X, y, w=None, offset=None, pen_vec=None, max_iter=60):
    X = np.asarray(X, float); y = np.asarray(y, float)
    n, k = X.shape
    if w is None:
        w = np.ones(n)
    else:
        w = np.asarray(w, float); wm = w.mean()
        if wm > 0:
            w = w / wm
    if pen_vec is None:
        pen_vec = np.full(k, 1e-6)
    pen_vec = np.asarray(pen_vec, float)
    beta = np.zeros(k)
    base = float(np.clip(y.mean(), 1e-4, 1.0 - 1e-4))
    beta[0] = math.log(base / (1.0 - base))
    off = 0.0 if offset is None else np.asarray(offset, float)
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
    x = logit(p); X = np.column_stack([np.ones(len(x)), x])
    return fit_logistic(X, y, w=w, pen_vec=np.array([1e-8, 1e-4]))


def platt_pred(b, p):
    return sigmoid(b[0] + b[1] * logit(p))


def beta_fit(p, y, w=None):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    X = np.column_stack([np.ones(len(p)), np.log(p), np.log(1.0 - p)])
    b = fit_logistic(X, y, w=w, pen_vec=np.array([1e-8, 1e-3, 1e-3]))
    if not np.all(np.isfinite(b)) or np.max(np.abs(b)) > 100:
        return None
    return b


def beta_pred(b, p):
    if b is None:
        return None
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return sigmoid(b[0] + b[1] * np.log(p) + b[2] * np.log(1.0 - p))


def iso_fit(p, y):
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(np.asarray(p, float), np.asarray(y, float))
    return iso


def ridge_id_fit(p, y, lam):
    x = logit(p); X = np.column_stack([np.ones(len(x)), x]); n = len(x)
    pv = np.array([lam * n / 1000.0, lam * n / 1000.0])
    return fit_logistic(X, y, offset=x, pen_vec=pv)


def ridge_id_pred(b, p):
    x = logit(p)
    return sigmoid(x + b[0] + b[1] * x)


def _group_map(p_tr, y_tr, m_tr, p_te, m_te, kind, min_n=50):
    if kind == "platt":
        pooled = platt_fit(p_tr, y_tr); pred = np.empty(len(p_te))
        for m in np.unique(m_te):
            mt = m_tr == m
            b = platt_fit(p_tr[mt], y_tr[mt]) if (mt.sum() >= min_n and len(np.unique(y_tr[mt])) > 1) else pooled
            pred[m_te == m] = platt_pred(b, p_te[m_te == m])
        return pred
    if kind == "beta":
        pooled = beta_fit(p_tr, y_tr); pk = "beta"
        if pooled is None:
            pooled = platt_fit(p_tr, y_tr); pk = "platt"
        pred = np.empty(len(p_te))
        for m in np.unique(m_te):
            mt = m_tr == m
            if mt.sum() >= min_n and len(np.unique(y_tr[mt])) > 1:
                b = beta_fit(p_tr[mt], y_tr[mt])
                if b is None:
                    b = pooled; kk = pk
                else:
                    kk = "beta"
            else:
                b = pooled; kk = pk
            pred[m_te == m] = beta_pred(b, p_te[m_te == m]) if kk == "beta" else platt_pred(b, p_te[m_te == m])
        return pred
    if kind == "isotonic":
        pooled = iso_fit(p_tr, y_tr); pred = np.empty(len(p_te))
        for m in np.unique(m_te):
            mt = m_tr == m
            iso = iso_fit(p_tr[mt], y_tr[mt]) if (mt.sum() >= min_n and len(np.unique(y_tr[mt])) > 1) else pooled
            pred[m_te == m] = iso.predict(p_te[m_te == m])
        return pred
    raise ValueError(kind)


def predict_variant(name, p_tr, y_tr, d_tr, p_te, d_te):
    p_tr = np.asarray(p_tr, float); p_te = np.asarray(p_te, float)
    y_tr = np.asarray(y_tr, float)
    if name == "platt":
        return platt_pred(platt_fit(p_tr, y_tr), p_te)
    if name == "beta":
        b = beta_fit(p_tr, y_tr)
        return platt_pred(platt_fit(p_tr, y_tr), p_te) if b is None else beta_pred(b, p_te)
    if name == "isotonic":
        return iso_fit(p_tr, y_tr).predict(p_te)
    if name.startswith("shrink_base_"):
        w = float(name.split("_")[-1])
        return (1.0 - w) * p_te + w * float(np.mean(y_tr))
    if name.startswith("logit_shrink_"):
        s = float(name.split("_")[-1])
        return sigmoid(s * logit(p_te))
    if name.startswith("ridge_id_lam"):
        lam = float(name.replace("ridge_id_lam", ""))
        return ridge_id_pred(ridge_id_fit(p_tr, y_tr, lam), p_te)
    if name.startswith("wplatt_hl"):
        hl = float(name.replace("wplatt_hl", ""))
        dates_tr = np.asarray(d_tr["date_ord"].values, float)
        ages = dates_tr.max() - dates_tr
        w = 0.5 ** (ages / hl)
        return platt_pred(platt_fit(p_tr, y_tr, w=w), p_te)
    if name.startswith("per_mkt_"):
        kind = name.replace("per_mkt_", "")
        return _group_map(p_tr, y_tr, d_tr["stat_family"].values.astype(str),
                          p_te, d_te["stat_family"].values.astype(str), kind)
    if name.startswith("hier_platt_a"):
        alpha = float(name.replace("hier_platt_a", ""))
        m_tr = d_tr["stat_family"].values.astype(str)
        m_te = d_te["stat_family"].values.astype(str)
        bp = platt_fit(p_tr, y_tr); pred = np.empty(len(p_te))
        for m in np.unique(m_te):
            mt = m_tr == m
            bm = platt_fit(p_tr[mt], y_tr[mt]) if (mt.sum() >= 50 and len(np.unique(y_tr[mt])) > 1) else bp
            a = alpha * bm[0] + (1 - alpha) * bp[0]
            b = alpha * bm[1] + (1 - alpha) * bp[1]
            pred[m_te == m] = sigmoid(a + b * logit(p_te[m_te == m]))
        return pred
    if name.startswith("xfer_"):
        src, tgt = name.replace("xfer_", "").split("_to_")
        m_tr = d_tr["stat_family"].values.astype(str)
        m_te = d_te["stat_family"].values.astype(str)
        sm = m_tr == src
        if sm.sum() < 30 or len(np.unique(y_tr[sm])) < 2:
            return p_te.copy()
        b = platt_fit(p_tr[sm], y_tr[sm])
        pred = p_te.copy()
        tm = m_te == tgt
        if tm.any():
            pred[tm] = platt_pred(b, p_te[tm])
        return pred
    raise ValueError(name)


CANDIDATES = [
    "beta", "hier_platt_a0.25", "hier_platt_a0.50", "hier_platt_a0.75", "isotonic",
    "logit_shrink_0.80", "logit_shrink_0.90", "logit_shrink_0.95", "per_mkt_beta",
    "per_mkt_isotonic", "per_mkt_platt", "platt", "ridge_id_lam100",
    "shrink_base_0.10", "shrink_base_0.20", "shrink_base_0.30", "shrink_base_0.50",
    "wplatt_hl14", "wplatt_hl28", "wplatt_hl90", "xfer_Spread_to_Total",
]

# data
k = pd.read_csv(find_file("kalshi_ncaaf.csv"))
k["ask"] = k["ask"].astype(float); k["mid"] = k["mid"].astype(float); k["y"] = k["y"].astype(float)
k["date_ord"] = pd.to_datetime(k["date"]).map(pd.Timestamp.toordinal)
slices = {
    "all": np.ones(len(k), bool),
    "Total": (k["stat_family"].values == "Total"),
    "narrow60m": (k["narrow60m"].values == 1),
    "side_no": (k["side"].values == "no"),
    "Total_narrow60m": (k["stat_family"].values == "Total") & (k["narrow60m"].values == 1),
    "ask89_91": (k["ask"].values >= 0.89) & (k["ask"].values < 0.92),
}
dates = sorted(k["date"].unique())
# precompute OOS predictions per candidate via LODO
preds = {}
for name in CANDIDATES:
    pv = np.full(len(k), np.nan)
    for d in dates:
        te = k["date"].values == d; tr = ~te
        p_tr = k.loc[tr, "ask"].values; y_tr = k.loc[tr, "y"].values
        p_te = k.loc[te, "ask"].values
        q = predict_variant(name, p_tr, y_tr, k.loc[tr], p_te, k.loc[te])
        pv[te] = q
    preds[name] = np.clip(pv, 1e-6, 1 - 1e-6)

rows = []
for sname, sm in slices.items():
    sub = k.loc[sm].reset_index(drop=True)
    y = sub["y"].values; ask = sub["ask"].values; mid = sub["mid"].values
    for name in CANDIDATES:
        pv = preds[name][sm]
        d_ask = (ask - y) ** 2 - (pv - y) ** 2
        d_mid = (mid - y) ** 2 - (pv - y) ** 2
        # fold stability on fixed F1/F2/F3
        fold = sub["fold"].values
        pos = valid = 0; fdp = []
        for f in sorted(np.unique(fold)):
            m = fold == f
            fdp.append(float(d_ask[m].mean()))
            if m.sum() >= 20:
                valid += 1; pos += int(d_ask[m].mean() > 0)
        dates_u = sub["date"].values
        pos10 = val10 = 0
        for u in np.unique(dates_u):
            m = dates_u == u
            if m.sum() >= 10:
                val10 += 1; pos10 += int(d_ask[m].mean() > 0)
        rows.append({
            "variant_id": name, "slice": sname, "n": int(len(sub)), "hit": float(y.mean()),
            "ask_mean": float(ask.mean()), "mid_mean": float(mid.mean()), "pred_mean": float(pv.mean()),
            "brier_ask": brier(ask, y), "brier_mid": brier(mid, y), "brier_pred": brier(pv, y),
            "d_brier_vs_ask": float(d_ask.mean()), "d_brier_vs_mid": float(d_mid.mean()),
            "d_ll_vs_ask": logloss(y, ask) - logloss(y, pv),
            "d_ll_vs_mid": logloss(y, mid) - logloss(y, pv),
            "p_cons_ask": cons_p(d_ask, sub), "p_cons_mid": cons_p(d_mid, sub),
            "folds_pos_ask": int(pos), "folds_valid": int(valid),
            "fold_d_ask": ";".join(f"{v:+.6f}" for v in fdp),
            "fold_stable_ask": bool(valid >= 2 and pos == valid and np.mean(d_ask) > 0),
            "unit_pos_frac_n10": float(pos10 / val10) if val10 else float("nan"),
            "unit_valid_n10": int(val10),
        })
rt = pd.DataFrame(rows)
# BH within red-team family (all 126 tests) for ask/mid
def bh(pvals):
    p = np.asarray(pvals, float); q = np.full(len(p), np.nan)
    ok = np.isfinite(p); idx = np.where(ok)[0]; ps = p[idx]; m = len(ps)
    order = np.argsort(ps); ranked = ps[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.clip(ranked, 0, 1); q[idx] = out
    return q
rt["bh_q_ask"] = bh(rt["p_cons_ask"].values)
rt["bh_q_mid"] = bh(rt["p_cons_mid"].values)
rt.to_csv(OUT / "redteam_R1_ledger.csv", index=False)

# holdout scoring (frozen fit on all discovery asks)
h = pd.read_csv(find_file("holdout_model.csv"))
if "stat_family" not in h.columns:
    h["stat_family"] = h["mtype"].map({"Moneyline": "ML", "Spread": "Spread",
                                        "Total": "Total", "TeamTotal": "Total"}).fillna("unknown")
h["date_ord"] = pd.to_datetime(h["date"]).map(pd.Timestamp.toordinal)
hp = h["price"].values.astype(float); hy = h["y"].values.astype(float)
hrows = []
for name in CANDIDATES:
    # fit on all discovery rows using R1 map
    q = predict_variant(name, k["ask"].values, k["y"].values, k, hp, h)
    q = np.clip(q, 1e-6, 1 - 1e-6)
    hrows.append({
        "variant_id": name, "n": int(len(h)), "hit": float(hy.mean()),
        "fill_mean": float(hp.mean()), "pred_mean": float(q.mean()),
        "brier_fill": brier(hp, hy), "brier_model": brier(h["model_p"].values, hy),
        "brier_pred": brier(q, hy),
        "d_brier_vs_fill": brier(hp, hy) - brier(q, hy),
        "d_brier_vs_model": brier(h["model_p"].values, hy) - brier(q, hy),
        "d_ll_vs_fill": logloss(hy, hp) - logloss(hy, q),
    })
hd = pd.DataFrame(hrows)
hd.to_csv(OUT / "redteam_R1_holdout.csv", index=False)

summary = {
    "redteam_tests": int(len(rt)),
    "candidates": CANDIDATES,
    "beat_ask_bh10": int((rt["bh_q_ask"] <= 0.10).sum()),
    "beat_mid_bh10": int((rt["bh_q_mid"] <= 0.10).sum()),
    "positive_vs_ask_rows": int((rt["d_brier_vs_ask"] > 0).sum()),
    "positive_vs_mid_rows": int((rt["d_brier_vs_mid"] > 0).sum()),
    "best_vs_ask": rt.sort_values("d_brier_vs_ask", ascending=False).head(8)[
        ["variant_id", "slice", "n", "d_brier_vs_ask", "d_brier_vs_mid", "p_cons_ask", "bh_q_ask", "fold_stable_ask"]].to_dict("records"),
    "best_vs_mid": rt.sort_values("d_brier_vs_mid", ascending=False).head(5)[
        ["variant_id", "slice", "n", "d_brier_vs_ask", "d_brier_vs_mid", "p_cons_mid", "bh_q_mid"]].to_dict("records"),
    "holdout_best_vs_fill": hd.sort_values("d_brier_vs_fill", ascending=False).head(5)[
        ["variant_id", "pred_mean", "d_brier_vs_fill", "d_brier_vs_model"]].to_dict("records"),
    "holdout_best_vs_model": hd.sort_values("d_brier_vs_model", ascending=False).head(5)[
        ["variant_id", "pred_mean", "d_brier_vs_fill", "d_brier_vs_model"]].to_dict("records"),
}
(OUT / "redteam_summary.json").write_text(json.dumps(summary, indent=1, default=float))
print("REDTEAM_DONE", json.dumps(summary, default=float)[:3500])
