#!/usr/bin/env python3
"""GB200-040-R3 H_calibration — NCAAF (refill pass 3).

Research only. Read-only derived extracts. No DB access/writes, no bets/orders,
no live-system edits, no git operations.

NEW in pass 3 (not tested in R1/R2): 18 calibration maps (quadratic logit,
probit, cloglog, power, iso+Platt blend, smoothed/recency isotonic, segment
hierarchical Platt on price band / side / width / quote phase, band logit shift,
model-price logit blends) x 6 bases (adds PIT-enriched MODEL_PIT and
MODEL_PIT_PRICE) x 3 outer schemes (LODO, GKF10, and NEW chronological
WALKFWD = train strictly on prior dates). Red-team of 039-R2/R3/R3right KEEP
candidates with PIT spread/total/rest features under the new calibration maps;
frozen map scored once on the settled supplemental holdout (13 rows, 1 game).

Prior NCAAF variants before this pass: 9,601 through 039 + 132 from R1 = 9,733.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import ndtr, ndtri
from sklearn.isotonic import IsotonicRegression

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
OUT = os.path.join(ROOT, "research", "freebuff_runs",
                   "00_FBQ-GB200-040-R3_ncaaf_H_cali_work")
EXPORT = os.path.join(ROOT, "research", "claude_handoff",
                      "real_ticket_legs_export.csv")
HOLDOUT_DATE = "2026-12-28"
PRIOR_NCAAF_VARIANTS = 9733
FIX_MAP = {
    "NCAAF:26SEP19SUUUST": "401868159",
    "NCAAF:26SEP05USTUND": "401867875",
    "NCAAF:26OCT24USTMRST": "401868266",
    "NCAAF:26OCT31MEURI": "401866676",
    "NCAAF:26NOV21UNHME": "401866699",
    "NCAAF:26NOV14DRKEUST": "401868260",
    "NCAAF:26OCT24SEMOEIU": "401868182",
    "NCAAF:26SEP12SEMOSIU": "401867890",
    "NCAAF:26NOV07SEMOTNST": "401868200",
}
BH_Q = 0.10
ALPHA_BONF = 0.05
EPS = 1e-6

os.makedirs(OUT, exist_ok=True)


# ---------------------------------------------------------------------------
# Small numeric utilities
# ---------------------------------------------------------------------------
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
    """Cluster-robust score z and two-sided p under null E[diff]=0."""
    d = np.asarray(diff, dtype=float)
    n = len(d)
    if n == 0:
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
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return z, float(p)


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
        val = p[idx] * m / rank
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


# ---------------------------------------------------------------------------
# Logistic fits (IRLS / Newton with ridge)
# ---------------------------------------------------------------------------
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
    b = fit_logistic(X, y, w=w, pen_vec=np.array([1e-8, 1e-4]))
    return b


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
    if b is None:
        return None
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return sigmoid(b[0] + b[1] * np.log(p) + b[2] * np.log(1.0 - p))


def iso_fit(p, y):
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip",
                             y_min=0.0, y_max=1.0)
    iso.fit(np.asarray(p, dtype=float), np.asarray(y, dtype=float))
    return iso


def ridge_id_fit(p, y, lam):
    x = logit(p)
    X = np.column_stack([np.ones(len(x)), x])
    n = len(x)
    pv = np.array([lam * n / 1000.0, lam * n / 1000.0])
    return fit_logistic(X, y, offset=x, pen_vec=pv)


def ridge_id_pred(b, p):
    x = logit(p)
    return sigmoid(x + b[0] + b[1] * x)


def shift_fit(p, y, w=None):
    x = logit(p)
    X = np.ones((len(x), 1))
    return fit_logistic(X, y, w=w, offset=x, pen_vec=np.array([1e-6]))


def shift_pred(b, p):
    return sigmoid(logit(p) + b[0])


# ---------------------------------------------------------------------------
# NEW R3 calibration maps (not in R1's 33-map grid)
def probit_fit(p, y):
    x = ndtri(np.clip(np.asarray(p, dtype=float), 0.02, 0.98))
    X = np.column_stack([np.ones(len(x)), x])
    return fit_logistic(X, y, pen_vec=np.array([1e-8, 1e-4]))


def probit_pred(b, p):
    x = ndtri(np.clip(np.asarray(p, dtype=float), 0.02, 0.98))
    return ndtr(b[0] + b[1] * x)


def cloglog_pred(b, p):
    x = logit(p)
    eta = b[0] + b[1] * x
    return 1.0 - np.exp(-np.exp(np.clip(eta, -30.0, 3.0)))


def cloglog_fit(p, y):
    x = logit(p)
    y = np.asarray(y, dtype=float)

    def nll(b):
        pr = np.clip(1.0 - np.exp(-np.exp(np.clip(b[0] + b[1] * x, -30.0, 3.0))),
                     1e-6, 1.0 - 1e-6)
        return float(-np.mean(y * np.log(pr) + (1.0 - y) * np.log(1.0 - pr))) + 1e-4 * (b[0] ** 2 + b[1] ** 2)

    res = minimize(nll, np.array([0.0, 1.0]), method="Nelder-Mead",
                   options={"maxiter": 400, "xatol": 1e-4, "fatol": 1e-7})
    b = res.x
    if not np.all(np.isfinite(b)) or np.max(np.abs(b)) > 50:
        return shift_fit(p, y)
    return b


def quad_fit(p, y):
    x = logit(p)
    X = np.column_stack([np.ones(len(x)), x, x * x])
    return fit_logistic(X, y, pen_vec=np.array([1e-8, 1e-4, 1e-2]))


def quad_pred(b, p):
    x = logit(p)
    return sigmoid(b[0] + b[1] * x + b[2] * x * x)


def _grp_vals(d, kind):
    if kind == "side":
        return d["side"].astype(str).values
    if kind == "band":
        return np.where(d["ask"].values < 0.90, "lo", "hi")
    if kind == "width":
        return np.where(d["width"].values <= 0.0101, "narrow", "wide")
    if kind == "quote":
        q = d["quote_minutes_before_start"].values.astype(float)
        return np.select([q <= 29, q <= 44, q <= 59, q == 60],
                         ["q_le29", "q_30_44", "q_45_59", "q60"], default="q_gt60")
    raise ValueError(kind)


def _hier_group_platt(p_tr, y_tr, g_tr, p_te, g_te, alpha, min_n=50):
    bp = platt_fit(p_tr, y_tr)
    pred = np.empty(len(p_te), dtype=float)
    for g in np.unique(g_te):
        gt = (g_tr == g)
        if gt.sum() >= min_n and len(np.unique(y_tr[gt])) > 1:
            bm = platt_fit(p_tr[gt], y_tr[gt])
        else:
            bm = bp
        a = alpha * bm[0] + (1.0 - alpha) * bp[0]
        b = alpha * bm[1] + (1.0 - alpha) * bp[1]
        pred[g_te == g] = sigmoid(a + b * logit(p_te[g_te == g]))
    return pred


def band_shift_pred(p, d, b_pool, b_band, alpha=0.5):
    x = logit(p)
    band = _grp_vals(d, "band")
    out = np.empty(len(x), dtype=float)
    for g, bb in b_band.items():
        sh = alpha * float(bb[0]) + (1.0 - alpha) * float(b_pool[0])
        m = (band == g)
        out[m] = sigmoid(x[m] + sh)
    if not np.all(np.isfinite(out)):
        out = sigmoid(x + float(b_pool[0]))
    return out


def _group_map(p_tr, y_tr, m_tr, p_te, m_te, kind, min_n=50):
    """Per-market map with pooled fallback."""
    if kind == "platt":
        pooled = platt_fit(p_tr, y_tr)
        pred = np.empty(len(p_te), dtype=float)
        for m in np.unique(m_te):
            mt = (m_tr == m)
            if mt.sum() >= min_n and len(np.unique(y_tr[mt])) > 1:
                b = platt_fit(p_tr[mt], y_tr[mt])
            else:
                b = pooled
            pred[m_te == m] = platt_pred(b, p_te[m_te == m])
        return pred
    if kind == "beta":
        pooled = beta_fit(p_tr, y_tr)
        if pooled is None:
            pooled = platt_fit(p_tr, y_tr)
            pooled_kind = "platt"
        else:
            pooled_kind = "beta"
        pred = np.empty(len(p_te), dtype=float)
        for m in np.unique(m_te):
            mt = (m_tr == m)
            if mt.sum() >= min_n and len(np.unique(y_tr[mt])) > 1:
                b = beta_fit(p_tr[mt], y_tr[mt])
                if b is None:
                    b = pooled
                    kk = pooled_kind
                else:
                    kk = "beta"
            else:
                b = pooled
                kk = pooled_kind
            if kk == "beta":
                pred[m_te == m] = beta_pred(b, p_te[m_te == m])
            else:
                pred[m_te == m] = platt_pred(b, p_te[m_te == m])
        return pred
    if kind == "isotonic":
        pooled = iso_fit(p_tr, y_tr)
        pred = np.empty(len(p_te), dtype=float)
        for m in np.unique(m_te):
            mt = (m_tr == m)
            if mt.sum() >= min_n and len(np.unique(y_tr[mt])) > 1:
                iso = iso_fit(p_tr[mt], y_tr[mt])
            else:
                iso = pooled
            pred[m_te == m] = iso.predict(p_te[m_te == m])
        return pred
    if kind == "shift":
        pooled = shift_fit(p_tr, y_tr)
        pred = np.empty(len(p_te), dtype=float)
        for m in np.unique(m_te):
            mt = (m_tr == m)
            if mt.sum() >= min_n and len(np.unique(y_tr[mt])) > 1:
                b = shift_fit(p_tr[mt], y_tr[mt])
            else:
                b = pooled
            pred[m_te == m] = shift_pred(b, p_te[m_te == m])
        return pred
    raise ValueError(kind)


BASE_VARIANTS = [
    "quad_logit", "probit_platt", "cloglog_platt",
    "power_0.90", "power_1.05", "power_1.10",
    "logit_shrink_1.10", "iso_platt_50", "wiso_hl28", "wplatt_hl7",
    "hier_band_a0.50", "hier_side_a0.50", "hier_width_a0.50", "hier_quote_a0.50",
    "band_shift_a0.50",
    "blend_mid_w25", "blend_mid_w50", "blend_mid_w75",
]
R1_MAPS = [
    "platt", "beta", "isotonic", "shift_only",
    "shrink_base_0.10", "shrink_base_0.20", "shrink_base_0.30", "shrink_base_0.50",
    "shrink_half_0.20",
    "logit_shrink_0.80", "logit_shrink_0.90", "logit_shrink_0.95", "logit_shrink_1.05",
    "ridge_id_lam0.5", "ridge_id_lam1", "ridge_id_lam5", "ridge_id_lam25", "ridge_id_lam100",
    "wplatt_hl14", "wplatt_hl28", "wplatt_hl90",
    "per_mkt_platt", "per_mkt_beta", "per_mkt_isotonic", "per_mkt_shift",
    "hier_platt_a0.25", "hier_platt_a0.50", "hier_platt_a0.75",
    "xfer_Spread_to_Total", "xfer_Total_to_Spread", "xfer_Spread_to_ML",
    "xfer_Total_to_ML", "xfer_ML_to_Spread",
]


def predict_variant(name, p_tr, y_tr, d_tr, p_te, d_te):
    """Fit calibration map on train rows; return predictions on test rows."""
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
        return shift_pred(shift_fit(p_tr, y_tr), p_te)
    if name.startswith("shrink_base_"):
        w = float(name.split("_")[-1])
        base = float(np.mean(y_tr))
        return (1.0 - w) * p_te + w * base
    if name == "shrink_half_0.20":
        return 0.80 * p_te + 0.20 * 0.5
    if name == "quad_logit":
        return quad_pred(quad_fit(p_tr, y_tr), p_te)
    if name == "probit_platt":
        return probit_pred(probit_fit(p_tr, y_tr), p_te)
    if name == "cloglog_platt":
        return cloglog_pred(cloglog_fit(p_tr, y_tr), p_te)
    if name.startswith("power_"):
        g = float(name.split("_")[-1])
        return np.clip(p_te, 1e-6, 1.0 - 1e-6) ** g
    if name == "iso_platt_50":
        return 0.5 * iso_fit(p_tr, y_tr).predict(p_te) + 0.5 * platt_pred(platt_fit(p_tr, y_tr), p_te)
    if name == "wiso_hl28":
        dates_tr = np.asarray(d_tr["date_ord"].values, dtype=float)
        ages = dates_tr.max() - dates_tr
        w = 0.5 ** (ages / 28.0)
        iso = IsotonicRegression(increasing=True, out_of_bounds="clip", y_min=0.0, y_max=1.0)
        iso.fit(np.asarray(p_tr, dtype=float), np.asarray(y_tr, dtype=float), sample_weight=w)
        return iso.predict(p_te)
    if name == "wplatt_hl7":
        dates_tr = np.asarray(d_tr["date_ord"].values, dtype=float)
        ages = dates_tr.max() - dates_tr
        w = 0.5 ** (ages / 7.0)
        return platt_pred(platt_fit(p_tr, y_tr, w=w), p_te)
    if name.startswith("hier_band_a") or name.startswith("hier_side_a") or name.startswith("hier_width_a") or name.startswith("hier_quote_a"):
        alpha = float(name.split("_a")[-1])
        kind = name.split("_")[1]
        return _hier_group_platt(p_tr, y_tr, _grp_vals(d_tr, kind),
                                 p_te, _grp_vals(d_te, kind), alpha)
    if name.startswith("band_shift_a"):
        alpha = float(name.split("_a")[-1])
        bp = shift_fit(p_tr, y_tr)
        gtr = _grp_vals(d_tr, "band")
        gte = _grp_vals(d_te, "band")
        bb = {}
        for g in np.unique(gtr):
            gm = (gtr == g)
            if gm.sum() >= 100 and len(np.unique(y_tr[gm])) > 1:
                bb[g] = shift_fit(p_tr[gm], y_tr[gm])
            else:
                bb[g] = bp
        for g in np.unique(gte):
            if g not in bb:
                bb[g] = bp
        return band_shift_pred(p_te, d_te, bp, bb, alpha=alpha)
    if name.startswith("blend_mid_w"):
        w = float(name.replace("blend_mid_w", "")) / 100.0
        mid_te = d_te["mid"].values.astype(float)
        return sigmoid(w * logit(p_te) + (1.0 - w) * logit(mid_te))
    if name.startswith("logit_shrink_"):
        s = float(name.split("_")[-1])
        return sigmoid(s * logit(p_te))
    if name.startswith("ridge_id_lam"):
        lam = float(name.replace("ridge_id_lam", ""))
        return ridge_id_pred(ridge_id_fit(p_tr, y_tr, lam), p_te)
    if name.startswith("wplatt_hl"):
        hl = float(name.replace("wplatt_hl", ""))
        dates_tr = np.asarray(d_tr["date_ord"].values, dtype=float)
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
        bp = platt_fit(p_tr, y_tr)
        pred = np.empty(len(p_te), dtype=float)
        for m in np.unique(m_te):
            mt = (m_tr == m)
            if mt.sum() >= 50 and len(np.unique(y_tr[mt])) > 1:
                bm = platt_fit(p_tr[mt], y_tr[mt])
            else:
                bm = bp
            a = alpha * bm[0] + (1.0 - alpha) * bp[0]
            b = alpha * bm[1] + (1.0 - alpha) * bp[1]
            pred[m_te == m] = sigmoid(a + b * logit(p_te[m_te == m]))
        return pred
    if name.startswith("xfer_"):
        rest = name.replace("xfer_", "")
        src, tgt = rest.split("_to_")
        m_tr = d_tr["stat_family"].values.astype(str)
        m_te = d_te["stat_family"].values.astype(str)
        src_mask = (m_tr == src)
        if src_mask.sum() < 30 or len(np.unique(y_tr[src_mask])) < 2:
            return p_te.copy()
        b = platt_fit(p_tr[src_mask], y_tr[src_mask])
        pred = p_te.copy()
        tgt_mask = (m_te == tgt)
        if tgt_mask.any():
            pred[tgt_mask] = platt_pred(b, p_te[tgt_mask])
        return pred
    raise ValueError(name)


# ---------------------------------------------------------------------------
# Feature build for NCAAF Kalshi 85-95 universe
# ---------------------------------------------------------------------------
def load_ncaaf():
    k = pd.read_csv(os.path.join(BASE, "inputs", "kalshi_legs_85_95.csv.gz"))
    d = k[k["sport"] == "NCAAF"].copy()
    d["date"] = d["date"].astype(str)
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
    d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
    d = d[d["ask"].notna() & d["hit"].notna()].copy().reset_index(drop=True)
    d["mid"] = ((d["ask"] + d["bid"]) / 2.0).round(4)
    d["width"] = (d["ask"] - d["bid"]).round(4)
    d["date_ord"] = pd.to_datetime(d["date"]).map(pd.Timestamp.toordinal)

    # ticker parsing (same conventions as prior NCAAF lanes)
    d["gamecode"] = d["kalshi_ticker"].str.split("-").str[1].str.replace(
        r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
    d["legcode"] = d["kalshi_ticker"].str.split("-").str[2]
    d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)

    def team_pos(row):
        gc = str(row["gamecode"])
        tm = str(row["team_tok"])
        if row["stat_family"] == "Total" or not tm:
            return "na"
        if gc.startswith(tm):
            return "away"
        if gc.endswith(tm):
            return "home"
        return "other"

    d["pos"] = d.apply(team_pos, axis=1)
    d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")
    d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)
    d["cluster"] = d["date"] + "|" + d["game"].astype(str)

    def fold_of(dt):
        if dt <= "2026-10-17":
            return 1
        if dt <= "2026-11-07":
            return 2
        return 3

    d["fold3"] = d["date"].map(fold_of)

    # game max lines mapped to each row
    sp = d[d["stat_family"] == "Spread"].groupby(["date", "gamecode"])["leg_line"].max()
    tt = d[d["stat_family"] == "Total"].groupby(["date", "gamecode"])["leg_line"].max()
    d["game_spread"] = pd.MultiIndex.from_frame(d[["date", "gamecode"]]).map(sp)
    d["game_total"] = pd.MultiIndex.from_frame(d[["date", "gamecode"]]).map(tt)
    d.loc[d["stat_family"] == "Spread", "game_spread"] = d.loc[
        d["stat_family"] == "Spread", "game_spread"].fillna(
        d.loc[d["stat_family"] == "Spread", "leg_line"])
    d.loc[d["stat_family"] == "Total", "game_total"] = d.loc[
        d["stat_family"] == "Total", "game_total"].fillna(
        d.loc[d["stat_family"] == "Total", "leg_line"])

    d["fam_max_line"] = d.groupby(["game_key", "stat_family"])["leg_line"].transform("max")
    d["alt_dist"] = (d["fam_max_line"] - d["leg_line"]).round(4)
    d["team_fam_max"] = d.groupby(["game_key", "stat_family", "team_tok"])["leg_line"].transform("max")
    d["team_alt_dist"] = (d["team_fam_max"] - d["leg_line"]).round(4)

    sp_mask = d["stat_family"] == "Spread"
    key_gt = pd.MultiIndex.from_frame(d[["game_key", "team_tok"]])
    lad_n = d[sp_mask].groupby(["game_key", "team_tok"])["leg_line"].nunique().rename("ladder_len")
    lad_min = d[sp_mask].groupby(["game_key", "team_tok"])["leg_line"].min().rename("ladder_min")
    lad_max = d[sp_mask].groupby(["game_key", "team_tok"])["leg_line"].max().rename("ladder_max")
    d["ladder_len"] = pd.Series(key_gt.map(lad_n)).where(sp_mask)
    d["ladder_min"] = pd.Series(key_gt.map(lad_min)).where(sp_mask)
    d["ladder_max"] = pd.Series(key_gt.map(lad_max)).where(sp_mask)
    d["ladder_bin"] = "na"
    d.loc[sp_mask, "ladder_bin"] = pd.cut(
        d.loc[sp_mask, "ladder_len"], bins=[0, 1, 2, 4, 6, 7, 100],
        labels=["1", "2", "3-4", "5-6", "7", "8+"]).astype(str)

    tot_mask = d["stat_family"] == "Total"
    key_g = pd.Series(d["game_key"])
    tl = d[tot_mask].groupby("game_key")["leg_line"].nunique().rename("total_ladder")
    d["total_ladder"] = key_g.map(tl).where(tot_mask)

    d["tickers_game"] = d.groupby("game_key")["kalshi_ticker"].transform("nunique")
    d["game_tickers_bin2"] = pd.cut(
        d["tickers_game"], bins=[0, 1, 3, 6, 10, 100000],
        labels=["1", "2-3", "4-6", "7-10", ">10"]).astype(str)
    d["rows_in_game"] = d.groupby("game_key")["kalshi_ticker"].transform("size")
    d["game_rows_bin2"] = pd.cut(
        d["rows_in_game"], bins=[0, 2, 4, 8, 13, 1000],
        labels=["1-2", "3-4", "5-8", "9-13", "14+"]).astype(str)
    d["games_on_date"] = d.groupby("date")["gamecode"].transform("nunique")

    pair_n = d.groupby(["game_key", "kalshi_ticker"])["side"].transform("nunique")
    d["paired_ticker"] = np.where(pair_n > 1, "yes", "no")

    ml_rows = d[d["stat_family"] == "ML"].copy()
    ml_team = ml_rows.groupby(["game_key", "team_tok"])["side"].first()
    d["team_has_ml"] = np.where(key_gt.map(ml_team).notna(), "yes", "no")
    d["team_has_ml"] = d["team_has_ml"].where(~tot_mask, "na")
    games_ml = set(d.loc[d["stat_family"] == "ML", "game_key"].unique())
    d["has_ML_in_game"] = np.where(d["game_key"].isin(games_ml), "yes", "no")

    t = d["quote_minutes_before_start"].astype(float)
    d["quote_phase"] = np.select(
        [t <= 15, t <= 29, t == 30, t <= 44, t == 45, t <= 59, t == 60, t < 120],
        ["<=15m", "16-29m", "30m", "31-44m", "45m", "46-59m", "60m", "61-119m"],
        default=">=120m")
    dt = pd.to_datetime(d["date"])
    d["dow_bin"] = np.select([dt.dt.dayofweek == 5, dt.dt.dayofweek == 4],
                             ["Sat", "Fri"], default="other")
    d["month_phase"] = np.select(
        [d["date"] <= "2026-09-30", d["date"] <= "2026-10-31"],
        ["Aug-Sep", "Oct"], default="Nov")

    # ---- NEW R3: schedule rest/prev-margin + PIT pregame market/form join
    j = pd.read_csv(os.path.join(
        ROOT, "research", "freebuff_runs",
        "00_FBQ-GB200-038-R1_ncaaf_F_subm_work", "join_games_038.csv"))
    j["game_id"] = j["game_id"].astype(str)
    for game, gid in FIX_MAP.items():
        j.loc[j["game"] == game, "game_id"] = gid
    j = j.drop_duplicates(subset=["date", "game"]).copy()

    s = pd.read_parquet(os.path.join(
        ROOT, "data", "lake", "sport=ncaaf", "table=schedule",
        "season=2026", "part.parquet")).copy()
    s["game_id"] = s["game_id"].astype(str)
    s["start_utc"] = pd.to_datetime(s["start_date"], utc=True)
    s["et"] = s["start_utc"].dt.tz_convert("America/New_York")
    s["et_date"] = s["et"].dt.strftime("%Y-%m-%d")
    s["dt"] = pd.to_datetime(s["et_date"])
    rows_s = []
    for side_ in ("home", "away"):
        opp = "away" if side_ == "home" else "home"
        rows_s.append(pd.DataFrame({
            "game_id": s["game_id"].values,
            "et_date": s["et_date"].values, "dt": s["dt"].values,
            "start_utc": s["start_utc"].values,
            "team_id": s[f"{side_}_id"].astype(str).values,
            "is_home": int(side_ == "home"),
            "pf": pd.to_numeric(s[f"{side_}_points"], errors="coerce").values,
            "pa": pd.to_numeric(s[f"{opp}_points"], errors="coerce").values,
        }))
    long = pd.concat(rows_s, ignore_index=True).sort_values(
        ["team_id", "start_utc", "game_id"]).reset_index(drop=True)
    long["margin"] = long["pf"] - long["pa"]
    feat_rows = []
    for tid, grp in long.groupby("team_id", sort=False):
        grp = grp.sort_values(["start_utc", "game_id"]).reset_index(drop=True)
        dts = grp["dt"].to_numpy()
        starts = grp["start_utc"].to_numpy()
        margins = grp["margin"].to_numpy(dtype=float)
        out = []
        for i in range(len(grp)):
            pj = [jj for jj in range(i) if starts[jj] < starts[i]]
            rest = float((dts[i] - dts[pj[-1]]).astype("timedelta64[D]").astype(int)) if pj else np.nan
            prev_margin = margins[pj[-1]] if pj else np.nan
            pm = margins[pj] if pj else np.array([])
            pm = pm[np.isfinite(pm)]
            l4 = float(np.mean(pm[-4:])) if len(pm) else np.nan
            out.append({"rest": rest, "prev_margin": prev_margin,
                        "l4_margin": l4, "nprior": len(pj)})
        fdf = pd.DataFrame(out)
        fdf["game_id"] = grp["game_id"].values
        fdf["is_home"] = grp["is_home"].values
        feat_rows.append(fdf)
    long_f = pd.concat(feat_rows, ignore_index=True)
    hf = long_f[long_f["is_home"] == 1].drop(columns=["is_home"]).rename(
        columns={c: f"h_{c}" for c in long_f.columns if c not in ("game_id", "is_home")})
    af = long_f[long_f["is_home"] == 0].drop(columns=["is_home"]).rename(
        columns={c: f"a_{c}" for c in long_f.columns if c not in ("game_id", "is_home")})
    games = pd.DataFrame({"game_id": s["game_id"].values})
    games = games.merge(hf, on="game_id", how="left").merge(af, on="game_id", how="left")
    smeta = s[["game_id", "neutral_site", "conference_game", "home_rank", "away_rank",
               "fbs_game", "week"]].copy()
    smeta = smeta.rename(columns={c: f"s_{c}" for c in smeta.columns if c != "game_id"})
    games = games.merge(smeta, on="game_id", how="left")

    PIT_COLS = ["game_id", "home_spread", "total_line", "abs_spread", "spread_std",
                "total_std", "n_books", "h_l4_pf", "h_l4_pa", "h_l4_m", "h_l4_wp",
                "h_l8_m", "a_l4_pf", "a_l4_pa", "a_l4_m", "a_l4_wp", "a_l8_m",
                "l4_margin_diff", "l8_margin_diff", "exp_total_l4", "total_gap_l4",
                "spread_gap_l4", "spread_gap_l8"]
    pit = pd.read_parquet(os.path.join(
        ROOT, "research", "main_line_75", "datasets", "ncaaf_games_pit.parquet"))
    pit = pit[pit["season"] == 2026].copy()
    pit["game_id"] = pit["game_id"].astype(str)
    pit = pit[PIT_COLS].drop_duplicates("game_id")
    games = games.merge(pit, on="game_id", how="left")
    d = d.merge(j[["date", "game", "game_id"]], on=["date", "game"], how="left")
    d = d.merge(games, on="game_id", how="left")

    pos = d["pos"].to_numpy()
    d["team_rest"] = np.where(pos == "home", d["h_rest"], np.where(pos == "away", d["a_rest"], np.nan))
    d["opp_rest"] = np.where(pos == "home", d["a_rest"], np.where(pos == "away", d["h_rest"], np.nan))
    d["team_prev_margin"] = np.where(pos == "home", d["h_prev_margin"], np.where(pos == "away", d["a_prev_margin"], np.nan))
    d["opp_prev_margin"] = np.where(pos == "home", d["a_prev_margin"], np.where(pos == "away", d["h_prev_margin"], np.nan))
    d["team_l4_margin"] = np.where(pos == "home", d["h_l4_margin"], np.where(pos == "away", d["a_l4_margin"], np.nan))
    d["opp_l4_margin"] = np.where(pos == "home", d["a_l4_margin"], np.where(pos == "away", d["h_l4_margin"], np.nan))
    d["team_l4_pf"] = np.where(pos == "home", d["h_l4_pf"], np.where(pos == "away", d["a_l4_pf"], np.nan))
    d["team_l4_pa"] = np.where(pos == "home", d["h_l4_pa"], np.where(pos == "away", d["a_l4_pa"], np.nan))
    d["rest_diff"] = d["team_rest"] - d["opp_rest"]
    d["pit_matched"] = d["home_spread"].notna() & d["total_line"].notna()
    d["abs_spread"] = d["home_spread"].abs()
    d["team_is_fav"] = (((pos == "home") & (d["home_spread"] < 0)) |
                         ((pos == "away") & (d["home_spread"] > 0))) & d["pit_matched"]
    d["team_is_dog"] = (((pos == "home") & (d["home_spread"] > 0)) |
                         ((pos == "away") & (d["home_spread"] < 0))) & d["pit_matched"]
    home_implied = d["total_line"] / 2.0 - d["home_spread"] / 2.0
    away_implied = d["total_line"] / 2.0 + d["home_spread"] / 2.0
    d["team_implied_total"] = np.where(pos == "home", home_implied, np.where(pos == "away", away_implied, np.nan))
    d["spread_gap"] = np.where(d["stat_family"] == "Spread", d["abs_spread"] - d["leg_line"], np.nan)
    d["total_gap"] = np.where(d["stat_family"] == "Total", d["leg_line"] - d["total_line"], np.nan)
    hr = pd.to_numeric(d["s_home_rank"], errors="coerce")
    ar = pd.to_numeric(d["s_away_rank"], errors="coerce")
    d["team_ranked"] = np.where(pos == "home", hr.notna(), np.where(pos == "away", ar.notna(), False))
    d["opp_ranked"] = np.where(pos == "home", ar.notna(), np.where(pos == "away", hr.notna(), False))
    d["is_team"] = d["pos"].isin(["home", "away"])
    d["quote60"] = d["quote_minutes_before_start"].astype(float) == 60

    # factorized cluster codes
    d["game_code"] = pd.factorize(d["game_key"])[0]
    d["date_code"] = pd.factorize(d["date"])[0]
    return d


def build_design(d):
    F = pd.DataFrame(index=d.index)
    sf = d["stat_family"].astype(str)
    F["spread_line"] = np.where(sf == "Spread", d["leg_line"].fillna(0.0), 0.0)
    F["total_line"] = np.where(sf == "Total", d["leg_line"].fillna(0.0), 0.0)
    F["is_total"] = (sf == "Total").astype(float)
    F["is_ml"] = (sf == "ML").astype(float)
    F["side_no"] = (d["side"].astype(str) == "no").astype(float)
    F["pos_away"] = (d["pos"].astype(str) == "away").astype(float)
    F["pos_home"] = (d["pos"].astype(str) == "home").astype(float)
    F["quote_log"] = np.log1p(d["quote_minutes_before_start"].astype(float))
    F["quote_minutes"] = d["quote_minutes_before_start"].astype(float)
    F["game_spread"] = d["game_spread"].fillna(0.0).astype(float)
    F["game_total"] = d["game_total"].fillna(0.0).astype(float)
    F["alt_dist"] = d["alt_dist"].fillna(0.0).astype(float)
    F["team_alt_dist"] = d["team_alt_dist"].fillna(0.0).astype(float)
    F["ladder_len"] = d["ladder_len"].fillna(0.0).astype(float)
    F["total_ladder"] = d["total_ladder"].fillna(0.0).astype(float)
    F["tickers_game"] = d["tickers_game"].astype(float)
    F["rows_in_game"] = d["rows_in_game"].astype(float)
    F["games_on_date"] = d["games_on_date"].astype(float)
    F["paired_ticker"] = (d["paired_ticker"].astype(str) == "yes").astype(float)
    F["team_has_ml"] = (d["team_has_ml"].astype(str) == "yes").astype(float)
    F["has_ml_game"] = (d["has_ML_in_game"].astype(str) == "yes").astype(float)
    F["leg_type_total"] = (d["leg_type"].astype(str) == "game_total").astype(float)
    for ph in ["<=15m", "16-29m", "30m", "31-44m", "45m", "46-59m", "60m", "61-119m", ">=120m"]:
        F["qph_" + ph] = (d["quote_phase"].astype(str) == ph).astype(float)
    F["dow_Sat"] = (d["dow_bin"].astype(str) == "Sat").astype(float)
    F["dow_Fri"] = (d["dow_bin"].astype(str) == "Fri").astype(float)
    F["month_AugSep"] = (d["month_phase"].astype(str) == "Aug-Sep").astype(float)
    F["month_Oct"] = (d["month_phase"].astype(str) == "Oct").astype(float)
    # NEW R3 PIT / schedule / rest / market-gap features (price-free block)
    F["pit_matched"] = d["pit_matched"].astype(float)
    F["abs_spread"] = d["abs_spread"].fillna(0.0).astype(float)
    F["home_spread"] = d["home_spread"].fillna(0.0).astype(float)
    F["pit_total_line"] = d["total_line"].fillna(0.0).astype(float)
    F["spread_std"] = d["spread_std"].fillna(0.0).astype(float)
    F["total_std"] = d["total_std"].fillna(0.0).astype(float)
    F["n_books"] = d["n_books"].fillna(0.0).astype(float)
    F["h_l4_pf"] = d["h_l4_pf"].fillna(0.0).astype(float)
    F["h_l4_pa"] = d["h_l4_pa"].fillna(0.0).astype(float)
    F["a_l4_pf"] = d["a_l4_pf"].fillna(0.0).astype(float)
    F["a_l4_pa"] = d["a_l4_pa"].fillna(0.0).astype(float)
    F["h_l4_m"] = d["h_l4_m"].fillna(0.0).astype(float)
    F["a_l4_m"] = d["a_l4_m"].fillna(0.0).astype(float)
    F["l4_margin_diff"] = d["l4_margin_diff"].fillna(0.0).astype(float)
    F["exp_total_l4"] = d["exp_total_l4"].fillna(0.0).astype(float)
    F["total_gap_l4"] = d["total_gap_l4"].fillna(0.0).astype(float)
    F["spread_gap_l4"] = d["spread_gap_l4"].fillna(0.0).astype(float)
    F["team_rest"] = d["team_rest"].fillna(7.0).astype(float)
    F["rest_diff"] = d["rest_diff"].fillna(0.0).astype(float)
    F["team_prev_margin"] = d["team_prev_margin"].fillna(0.0).astype(float)
    F["team_l4_margin"] = d["team_l4_margin"].fillna(0.0).astype(float)
    F["team_l4_pf"] = d["team_l4_pf"].fillna(0.0).astype(float)
    F["team_l4_pa"] = d["team_l4_pa"].fillna(0.0).astype(float)
    F["team_implied_total"] = d["team_implied_total"].fillna(0.0).astype(float)
    F["spread_gap"] = d["spread_gap"].fillna(0.0).astype(float)
    F["total_gap"] = d["total_gap"].fillna(0.0).astype(float)
    F["team_is_dog"] = d["team_is_dog"].astype(float)
    F["team_is_fav"] = d["team_is_fav"].astype(float)
    F["conf_game"] = d["s_conference_game"].fillna(0).astype(float)
    F["neutral_site"] = d["s_neutral_site"].fillna(0).astype(float)
    F["fbs_game"] = d["s_fbs_game"].fillna(0).astype(float)
    F["team_ranked"] = d["team_ranked"].astype(float)
    F["opp_ranked"] = d["opp_ranked"].astype(float)
    F["week"] = pd.to_numeric(d["s_week"], errors="coerce").fillna(0).astype(float)
    # price-level / microstructure columns (used only by pricier model bases)
    F["width"] = d["width"].astype(float)
    F["rel_width"] = (d["width"] / d["ask"]).astype(float)
    F["logit_mid"] = logit(d["mid"].values)
    return F


def fit_model(X, y, lam=25.0):
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd < 1e-8, 1.0, sd)
    Z = (X - mu) / sd
    Xd = np.column_stack([np.ones(len(Z)), Z])
    pv = np.full(Xd.shape[1], lam)
    pv[0] = 1e-8
    beta = fit_logistic(Xd, np.asarray(y, dtype=float), pen_vec=pv)
    return mu, sd, beta


def predict_model(X, model):
    mu, sd, beta = model
    Z = (X - mu) / sd
    Xd = np.column_stack([np.ones(len(Z)), Z])
    return sigmoid(Xd @ beta)


# ---------------------------------------------------------------------------
# Outer schemes
# ---------------------------------------------------------------------------
def make_folds(d, scheme):
    n = len(d)
    if scheme == "LODO":
        dates = sorted(d["date"].unique())
        folds = []
        for dt in dates:
            test_idx = np.where(d["date"].values == dt)[0]
            folds.append(test_idx)
        return folds
    if scheme == "WALKFWD":
        dates = sorted(d["date"].unique())
        folds = []
        for dt in dates[10:]:
            test_idx = np.where(d["date"].values == dt)[0]
            folds.append(test_idx)
        return folds
    if scheme == "GKF10":
        games = d.groupby("game_key")["date"].first().reset_index()
        games = games.sort_values(["date", "game_key"]).reset_index(drop=True)
        games["fold"] = np.arange(len(games)) % 10
        gf = dict(zip(games["game_key"], games["fold"]))
        gfold = d["game_key"].map(gf).values
        return [np.where(gfold == f)[0] for f in range(10)]
    raise ValueError(scheme)


def run_scheme(d, X_np, feat_noprice, feat_pfeat, feat_pit, feat_pit_p, scheme, quick=False):
    N = len(d)
    t0 = time.time()
    folds = make_folds(d, scheme)
    if quick:
        folds = folds[: (4 if scheme == "LODO" else 3)]
    y_all = d["hit"].values.astype(float)
    ask_all = d["ask"].values.astype(float)
    mid_all = d["mid"].values.astype(float)
    date_all = d["date"].values
    bases = ["PRICE_ASK", "PRICE_MID", "MODEL_NOPRICE", "MODEL_PFEAT",
             "MODEL_PIT", "MODEL_PIT_P"]
    oof = {b: {"raw": np.full(N, np.nan)} for b in bases}
    for b in bases:
        for v in BASE_VARIANTS:
            oof[b][v] = np.full(N, np.nan)

    covered = np.zeros(N, dtype=bool)
    for fi, test_idx in enumerate(folds):
        covered[test_idx] = True
        if scheme == "WALKFWD":
            test_date = date_all[test_idx[0]]
            train_mask = date_all < test_date
        else:
            train_mask = np.ones(N, dtype=bool)
            train_mask[test_idx] = False
        train_idx = np.where(train_mask)[0]
        d_tr = d.iloc[train_idx].reset_index(drop=True)
        d_te = d.iloc[test_idx].reset_index(drop=True)
        y_tr = y_all[train_idx]

        # price bases (observed forecast)
        for base, col in [("PRICE_ASK", "ask"), ("PRICE_MID", "mid")]:
            p_tr = d_tr[col].values.astype(float)
            p_te = d_te[col].values.astype(float)
            oof[base]["raw"][test_idx] = p_te
            for v in BASE_VARIANTS:
                oof[base][v][test_idx] = predict_variant(
                    v, p_tr, y_tr, d_tr, p_te, d_te)

        # model bases (nested inner 3-fold on train dates for calibration fit)
        train_dates = np.sort(d_tr["date"].unique())
        groups = np.array_split(train_dates, 3)
        for base, cols in [("MODEL_NOPRICE", feat_noprice),
                           ("MODEL_PFEAT", feat_pfeat),
                           ("MODEL_PIT", feat_pit),
                           ("MODEL_PIT_P", feat_pit_p)]:
            X_tr = X_np[np.ix_(train_idx, cols)]
            X_te = X_np[np.ix_(test_idx, cols)]
            p_inner = np.full(len(train_idx), np.nan)
            for g in groups:
                gi = np.isin(d_tr["date"].values, g)
                fitm = ~gi
                if gi.sum() == 0 or fitm.sum() == 0:
                    continue
                inner_model = fit_model(X_tr[fitm], y_tr[fitm], lam=25.0)
                p_inner[gi] = predict_model(X_tr[gi], inner_model)
            # guard against any date not assigned (should not happen)
            if np.isnan(p_inner).any():
                p_inner[np.isnan(p_inner)] = float(np.mean(y_tr))
            final_model = fit_model(X_tr, y_tr, lam=25.0)
            p_te = predict_model(X_te, final_model)
            oof[base]["raw"][test_idx] = p_te
            for v in BASE_VARIANTS:
                oof[base][v][test_idx] = predict_variant(
                    v, p_inner, y_tr, d_tr, p_te, d_te)
        if (fi + 1) % 10 == 0 or fi == len(folds) - 1:
            print(f"  [{scheme}] fold {fi+1}/{len(folds)} elapsed {time.time()-t0:.1f}s",
                  flush=True)

    # any uncovered rows (quick mode): drop from evaluation via covered
    return oof, covered


def evaluate(d, oof, covered, scheme):
    y = d["hit"].values.astype(float)
    ask = d["ask"].values.astype(float)
    mid = d["mid"].values.astype(float)
    game_codes = d["game_code"].values.astype(int)
    date_codes = d["date_code"].values.astype(int)
    n_games = int(game_codes.max() + 1)
    n_dates = int(date_codes.max() + 1)
    fold3 = d["fold3"].values.astype(int)
    sf = d["stat_family"].astype(str).values

    slices = {
        "all": covered,
        "ask85_88": covered & (ask < 0.89),
        "ask89_91": covered & (ask >= 0.89) & (ask < 0.92),
        "ask92_95": covered & (ask >= 0.92),
        "Spread": covered & (sf == "Spread"),
        "Total": covered & (sf == "Total"),
        "ML": covered & (sf == "ML"),
        "narrow<=1c": covered & (d["width"].values <= 0.0101),
        "60m": covered & (d["quote_minutes_before_start"].values == 60),
    }
    # keep only game/date codes observed in covered rows
    rows = []
    for base in ["PRICE_ASK", "PRICE_MID", "MODEL_NOPRICE", "MODEL_PFEAT",
                 "MODEL_PIT", "MODEL_PIT_P"]:
        raw_base = oof[base]["raw"]
        for variant in ["raw"] + BASE_VARIANTS:
            pred = oof[base][variant]
            for sname, mask in slices.items():
                if mask.sum() == 0:
                    continue
                ys = y[mask]
                ps = pred[mask]
                pa = ask[mask]
                pm = mid[mask]
                pb = raw_base[mask]
                if np.isnan(ps).any():
                    continue
                b_pred = brier(ps, ys)
                b_ask = brier(pa, ys)
                b_mid = brier(pm, ys)
                b_base = brier(pb, ys)
                ll_pred = logloss(ps, ys)
                ll_ask = logloss(pa, ys)
                ll_mid = logloss(pm, ys)
                ll_base = logloss(pb, ys)

                if base == "PRICE_MID":
                    prim_name = "mid"
                    prim_pred = pm
                else:
                    prim_name = "ask"
                    prim_pred = pa
                b_prim = brier(prim_pred, ys)
                ll_prim = logloss(prim_pred, ys)
                gain_prim = b_prim - b_pred
                gain_ll_prim = ll_prim - ll_pred

                d_loss = (ps - ys) ** 2 - (prim_pred - ys) ** 2
                z_g, p_g = cluster_score(
                    d_loss, game_codes[mask],
                    int(game_codes[mask].max() + 1) if len(ys) else 1)
                z_d, p_d = cluster_score(
                    d_loss, date_codes[mask],
                    int(date_codes[mask].max() + 1) if len(ys) else 1)
                p_cons = max(p_g, p_d)

                # fold stability on same scheme OOS predictions
                fold_edges = []
                fold_valid = 0
                fold_same = 0
                fold3_s = fold3[mask]
                ps_s = pred[mask]
                ys_s = y[mask]
                prim_s = prim_pred
                for f in (1, 2, 3):
                    fm = fold3_s == f
                    if fm.sum() == 0:
                        continue
                    d_f = (ps_s[fm] - ys_s[fm]) ** 2 - (prim_s[fm] - ys_s[fm]) ** 2
                    mean_gain = -float(np.mean(d_f))
                    fold_edges.append(f"F{f}:{mean_gain:+.6f}(n={int(fm.sum())})")
                    if fm.sum() >= 15:
                        fold_valid += 1
                        if mean_gain > 0:
                            fold_same += 1
                fold_ok = (fold_valid >= 2) and (fold_same == fold_valid)

                rows.append({
                    "scheme": scheme,
                    "base": base,
                    "variant": variant,
                    "slice": sname,
                    "n": int(mask.sum()),
                    "hit": float(np.mean(ys)),
                    "mean_ask": float(np.mean(pa)),
                    "mean_mid": float(np.mean(pm)),
                    "mean_pred": float(np.mean(ps)),
                    "edge_vs_ask": float(np.mean(ys) - np.mean(pa)),
                    "edge_vs_mid": float(np.mean(ys) - np.mean(pm)),
                    "brier_pred": b_pred,
                    "brier_ask": b_ask,
                    "brier_mid": b_mid,
                    "brier_base_raw": b_base,
                    "gain_vs_ask": b_ask - b_pred,
                    "gain_vs_mid": b_mid - b_pred,
                    "gain_vs_base": b_base - b_pred,
                    "logloss_pred": ll_pred,
                    "logloss_ask": ll_ask,
                    "logloss_mid": ll_mid,
                    "logloss_base_raw": ll_base,
                    "gain_ll_vs_ask": ll_ask - ll_pred,
                    "gain_ll_vs_mid": ll_mid - ll_pred,
                    "gain_ll_vs_base": ll_base - ll_pred,
                    "primary_bench": prim_name,
                    "gain_primary": gain_prim,
                    "gain_ll_primary": gain_ll_prim,
                    "z_game": z_g,
                    "p_game": p_g,
                    "z_date": z_d,
                    "p_date": p_d,
                    "p_cons": p_cons,
                    "folds_tested": fold_valid,
                    "folds_same_sign": fold_same,
                    "fold_ok": bool(fold_ok),
                    "fold_edges": ";".join(fold_edges),
                })
    return pd.DataFrame(rows)


def calib_diagnostics(d):
    """Raw calibration diagnostics for ask and mid (discovery only)."""
    out = {}
    y = d["hit"].values.astype(float)
    for name, p in [("ask", d["ask"].values.astype(float)),
                    ("mid", d["mid"].values.astype(float))]:
        b = platt_fit(p, y)
        # ECE with 10 quantile bins
        order = np.argsort(p)
        chunks = np.array_split(order, 10)
        ece = 0.0
        bins = []
        for ch in chunks:
            if len(ch) == 0:
                continue
            pm = float(np.mean(p[ch]))
            ym = float(np.mean(y[ch]))
            ece += (len(ch) / len(p)) * abs(ym - pm)
            bins.append({"n": int(len(ch)), "pred": pm, "hit": ym})
        out[name] = {
            "n": int(len(p)),
            "mean_pred": float(np.mean(p)),
            "hit": float(np.mean(y)),
            "brier": brier(p, y),
            "logloss": logloss(p, y),
            "platt_intercept": float(b[0]),
            "platt_slope": float(b[1]),
            "ece_10bin": float(ece),
            "bins": bins,
        }
    # by market
    out["by_market"] = {}
    for m in ["Spread", "Total", "ML"]:
        sub = d[d["stat_family"] == m]
        yy = sub["hit"].values.astype(float)
        out["by_market"][m] = {
            "n": int(len(sub)),
            "hit": float(yy.mean()) if len(yy) else None,
            "ask": float(sub["ask"].mean()) if len(sub) else None,
            "mid": float(sub["mid"].mean()) if len(sub) else None,
            "edge_ask": float(yy.mean() - sub["ask"].mean()) if len(sub) else None,
            "edge_mid": float(yy.mean() - sub["mid"].mean()) if len(sub) else None,
            "brier_ask": brier(sub["ask"].values, yy) if len(sub) else None,
            "brier_mid": brier(sub["mid"].values, yy) if len(sub) else None,
        }
    return out


# ---------------------------------------------------------------------------
# NEW R3 red-team of 039-R2/R3/R3right KEEP candidates + calibration residual
# ---------------------------------------------------------------------------
def redteam_prior(d, oof_lodo, new_maps):
    sf = d["stat_family"].astype(str)
    is_team = d["is_team"].to_numpy()
    pos = d["pos"].astype(str).to_numpy()
    dog = d["team_is_dog"].to_numpy(dtype=bool)
    fav = d["team_is_fav"].to_numpy(dtype=bool)
    pitm = d["pit_matched"].to_numpy(dtype=bool)
    abst = pd.to_numeric(d["abs_spread"], errors="coerce").to_numpy()
    imp = pd.to_numeric(d["team_implied_total"], errors="coerce").to_numpy()
    q60 = d["quote60"].to_numpy(dtype=bool)
    rest = pd.to_numeric(d["team_rest"], errors="coerce").to_numpy()
    prevm = pd.to_numeric(d["team_prev_margin"], errors="coerce").to_numpy()
    l4pf = pd.to_numeric(d["team_l4_pf"], errors="coerce").to_numpy()
    sgap = pd.to_numeric(d["spread_gap"], errors="coerce").to_numpy()
    tgap4 = pd.to_numeric(d["total_gap_l4"], errors="coerce").to_numpy()
    tline = pd.to_numeric(d["total_line"], errors="coerce").to_numpy()
    oppr = d["opp_ranked"].to_numpy(dtype=bool)
    side = d["side"].astype(str).to_numpy()
    specs = [
        ("RT_039R2_KEEP_dog_big_ge14_pos_home", "039-R2",
         (pos == "home") & dog & (abst >= 14)),
        ("RT_039R2_KEEP_implied_le17_pos_home", "039-R2",
         (pos == "home") & (imp <= 17)),
        ("RT_039R2_KEEP_implied_le17_quote60", "039-R2",
         (imp <= 17) & q60),
        ("RT_039R2_KEEP_prev_blowout21_total_le45", "039-R2",
         is_team & (np.abs(prevm) >= 21) & pitm & (tline <= 45)),
        ("RT_039R2_KEEP_spread_gap_ge10_quote60", "039-R2",
         (sf == "Spread").values & pitm & (sgap >= 10) & q60),
        ("RT_039R3right_KEEP_team_rest_10_12_dog", "039-R3right",
         is_team & (rest >= 10) & (rest <= 12) & dog),
        ("RT_039R3right_KEEP_team_rest_10_12_side_no", "039-R3right",
         is_team & (rest >= 10) & (rest <= 12) & (side == "no")),
        ("RT_039R3_KEEP_x_dog_total_gap_l4_le-5", "039-R3",
         dog & pitm & (tgap4 <= -5)),
        ("RT_039R3_KEEP_pit_team_l4_pf_le17", "039-R3",
         (sf != "").values & (l4pf <= 17)),
        ("RT_039R3_KEEP_x_opp_ranked_prev_blowout21", "039-R3",
         is_team & (np.abs(prevm) >= 21) & oppr),
    ]
    y = d["hit"].values.astype(float)
    ask = d["ask"].values.astype(float)
    mid = d["mid"].values.astype(float)
    gc = d["game_code"].values.astype(int)
    dc = d["date_code"].values.astype(int)
    fold3 = d["fold3"].values.astype(int)
    cal_ask = oof_lodo["PRICE_ASK"]["probit_platt"]
    cal_ask2 = oof_lodo["PRICE_ASK"]["hier_band_a0.50"]
    cal_mid = oof_lodo["PRICE_MID"]["probit_platt"]
    rows = []
    for name, src, m in specs:
        m = np.asarray(m, dtype=bool) & ~np.isnan(ask)
        if m.sum() == 0:
            continue
        yy = y[m]
        pa = ask[m]
        pm = mid[m]
        z_g, p_g = cluster_score(yy - pa, gc[m], int(gc[m].max() + 1))
        z_d, p_d = cluster_score(yy - pa, dc[m], int(dc[m].max() + 1))
        fe = []
        for f in (1, 2, 3):
            fm = fold3[m] == f
            if fm.sum() > 0:
                fe.append(f"F{f}:{float(np.mean(yy[fm] - pa[fm])):+.4f}(n={int(fm.sum())})")
        # binomial two-sided p
        k = int(yy.sum())
        n = int(len(yy))
        p0 = float(pa.mean())
        z_b = (k - n * p0) / math.sqrt(max(n * p0 * (1 - p0), 1e-9))
        rec = {
            "redteam_id": name, "source": src,
            "n": n, "dates": int(d["date"][m].nunique()),
            "games": int(d["game_key"][m].nunique()),
            "hit": float(yy.mean()), "ask": float(pa.mean()),
            "mid": float(pm.mean()),
            "edge_ask": float(yy.mean() - pa.mean()),
            "edge_mid": float(yy.mean() - pm.mean()),
            "p_game": float(p_g), "p_date": float(p_d),
            "p_binom": float(math.erfc(abs(z_b) / math.sqrt(2.0))),
            "p_cons": float(max(p_g, p_d, math.erfc(abs(z_b) / math.sqrt(2.0)))),
            "fold_edges": ";".join(fe),
            "brier_ask": brier(pa, yy),
            "brier_mid": brier(pm, yy),
            "cal_ask_probit_mean": float(np.mean(cal_ask[m])),
            "resid_ask_probit": float(yy.mean() - np.mean(cal_ask[m])),
            "brier_gain_ask_probit": float(brier(pa, yy) - brier(cal_ask[m], yy)),
            "cal_ask_hier_band_mean": float(np.mean(cal_ask2[m])),
            "resid_ask_hier_band": float(yy.mean() - np.mean(cal_ask2[m])),
            "brier_gain_ask_hier_band": float(brier(pa, yy) - brier(cal_ask2[m], yy)),
            "cal_mid_probit_mean": float(np.mean(cal_mid[m])),
            "resid_mid_probit": float(yy.mean() - np.mean(cal_mid[m])),
            "brier_gain_mid_probit": float(brier(pm, yy) - brier(cal_mid[m], yy)),
        }
        rows.append(rec)
    return pd.DataFrame(rows)


def model_universe_check():
    rd = pd.read_parquet(os.path.join(BASE, "inputs", "real_distinct_legs.parquet"))
    cf = rd[rd["sport"].astype(str).str.lower() == "cfb"].copy()
    out = {
        "n_rows": int(len(cf)),
        "n_holdout_ge_2026_12_28": int((cf["placed_date"].astype(str) >= HOLDOUT_DATE).sum()),
        "dates": sorted(cf["placed_date"].astype(str).unique().tolist()),
        "games": int(cf["game_key"].nunique()) if "game_key" in cf else None,
        "model_p_nonnull": int(cf["model_p"].notna().sum()),
        "cal_p_nonnull": int(cf["cal_p"].notna().sum()),
    }
    m = cf[cf["model_p"].notna() & cf["hit"].notna() & cf["price"].notna()].copy()
    if len(m):
        y = m["hit"].values.astype(float)
        p_model = m["model_p"].values.astype(float)
        p_price = m["price"].values.astype(float)
        diff = p_model - p_price
        out["with_model_p"] = {
            "n": int(len(m)),
            "dates": sorted(m["placed_date"].astype(str).unique().tolist()),
            "games": int(m["game_key"].nunique()),
            "hit": float(y.mean()),
            "price": float(p_price.mean()),
            "model_p": float(p_model.mean()),
            "model_minus_price_mean": float(diff.mean()),
            "model_minus_price_min": float(diff.min()),
            "model_minus_price_max": float(diff.max()),
            "brier_model": brier(p_model, y),
            "brier_price": brier(p_price, y),
            "gain_model_vs_price": brier(p_price, y) - brier(p_model, y),
            "logloss_model": logloss(p_model, y),
            "logloss_price": logloss(p_price, y),
            "note": "model_p is essentially price - 0.0055 (not an independent model); 2 dates; no OOS calibration possible",
        }
    # real_legs_preholdout NCAAF rows (pre-holdout only)
    rows = []
    with open(os.path.join(BASE, "inputs", "real_legs_preholdout.jsonl")) as f:
        for line in f:
            if "ncaaf" in line.lower() or "cfb" in line.lower():
                rows.append(json.loads(line))
    out["real_legs_preholdout_ncaaf_rows"] = int(len(rows))
    return out


def fit_global_map_params(name, p, y):
    """Fit a price-only global map on all discovery rows and return params."""
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    if name == "platt":
        return {"kind": "platt", "b": [float(x) for x in platt_fit(p, y)]}
    if name == "beta":
        b = beta_fit(p, y)
        return {"kind": "beta", "b": [float(x) for x in b]} if b is not None else None
    if name == "isotonic":
        iso = iso_fit(p, y)
        return {"kind": "isotonic", "x": [float(x) for x in iso.X_thresholds_],
                "y": [float(x) for x in iso.y_thresholds_]}
    if name == "shift_only":
        return {"kind": "shift_only", "b": [float(x) for x in shift_fit(p, y)]}
    if name.startswith("shrink_base_"):
        w = float(name.split("_")[-1])
        return {"kind": "shrink_base", "w": w, "base": float(np.mean(y))}
    if name == "shrink_half_0.20":
        return {"kind": "shrink_half", "w": 0.20}
    if name.startswith("logit_shrink_"):
        s = float(name.split("_")[-1])
        return {"kind": "logit_shrink", "s": s}
    if name.startswith("ridge_id_lam"):
        lam = float(name.replace("ridge_id_lam", ""))
        return {"kind": "ridge_id", "b": [float(x) for x in ridge_id_fit(p, y, lam)]}
    if name == "quad_logit":
        return {"kind": "quad", "b": [float(x) for x in quad_fit(p, y)]}
    if name == "probit_platt":
        return {"kind": "probit", "b": [float(x) for x in probit_fit(p, y)]}
    if name == "cloglog_platt":
        return {"kind": "cloglog", "b": [float(x) for x in cloglog_fit(p, y)]}
    if name.startswith("power_"):
        return {"kind": "power", "g": float(name.split("_")[-1])}
    if name == "iso_platt_50":
        iso = iso_fit(p, y)
        return {"kind": "iso_platt", "x": [float(x) for x in iso.X_thresholds_],
                "y": [float(x) for x in iso.y_thresholds_],
                "b": [float(x) for x in platt_fit(p, y)]}
    if name == "band_shift_a0.50":
        bp = shift_fit(p, y)
        bb = {}
        for lab, mask in [("lo", p < 0.90), ("hi", p >= 0.90)]:
            if mask.sum() >= 100 and len(np.unique(y[mask])) > 1:
                bb[lab] = shift_fit(p[mask], y[mask])
            else:
                bb[lab] = bp
        return {"kind": "band_shift", "alpha": 0.50,
                "b_pool": [float(x) for x in bp],
                "b_lo": [float(x) for x in bb["lo"]],
                "b_hi": [float(x) for x in bb["hi"]]}
    return None


def apply_global_map(params, p):
    p = np.asarray(p, dtype=float)
    k = params["kind"]
    if k == "platt":
        return platt_pred(params["b"], p)
    if k == "beta":
        return beta_pred(params["b"], p)
    if k == "isotonic":
        return np.interp(p, np.array(params["x"], dtype=float),
                         np.array(params["y"], dtype=float))
    if k == "shift_only":
        return shift_pred(params["b"], p)
    if k == "shrink_base":
        return (1.0 - params["w"]) * p + params["w"] * params["base"]
    if k == "shrink_half":
        return (1.0 - params["w"]) * p + params["w"] * 0.5
    if k == "logit_shrink":
        return sigmoid(params["s"] * logit(p))
    if k == "ridge_id":
        return ridge_id_pred(params["b"], p)
    if k == "quad":
        return quad_pred(params["b"], p)
    if k == "probit":
        return probit_pred(params["b"], p)
    if k == "cloglog":
        return cloglog_pred(params["b"], p)
    if k == "power":
        return np.clip(p, 1e-6, 1.0 - 1e-6) ** params["g"]
    if k == "iso_platt":
        ip = np.interp(p, np.array(params["x"], dtype=float),
                       np.array(params["y"], dtype=float))
        return 0.5 * ip + 0.5 * platt_pred(params["b"], p)
    if k == "band_shift":
        x = logit(p)
        a = params["alpha"]
        bp = params["b_pool"][0]
        sh_lo = a * params["b_lo"][0] + (1.0 - a) * bp
        sh_hi = a * params["b_hi"][0] + (1.0 - a) * bp
        sh = np.where(p < 0.90, sh_lo, sh_hi)
        return sigmoid(x + sh)
    raise ValueError(k)


def holdout_export_score(d, merged):
    """Freeze discovery-selected ask maps, score once on settled holdout rows."""
    out = {
        "official_holdout_rows_in_kalshi_ncaaf": int((d["date"].values >= HOLDOUT_DATE).sum()),
        "official_holdout_rows_in_real_distinct_cfb": 0,
        "supplemental_export": {},
    }
    if not os.path.exists(EXPORT):
        out["note"] = "export missing"
        return out, None
    ex = pd.read_csv(EXPORT)
    cf = ex[ex["sport"].astype(str).str.lower().isin(["ncaaf", "cfb"])].copy()
    cf["time_utc"] = pd.to_datetime(cf["time_placed_utc"], utc=True, errors="coerce")
    cf["time_et"] = cf["time_utc"].dt.tz_convert("America/New_York")
    cf["slate_date"] = cf["time_et"].dt.strftime("%Y-%m-%d")
    cf["fill_price"] = pd.to_numeric(cf["fill_price"], errors="coerce")
    cf["hit"] = cf["leg_result"].map({"hit": 1, "miss": 0})
    hold_all = cf[cf["slate_date"] >= HOLDOUT_DATE].copy()
    settled = hold_all[hold_all["hit"].notna()].copy()

    # discovery-only selection of frozen ask maps (never uses holdout outcomes)
    # Only price-only global maps that can be applied to fill_price (export has
    # no bid / width / market-family detail for per-market maps).
    GLOBAL_APPLICABLE = {
        "platt", "beta", "isotonic", "shift_only",
        "shrink_base_0.10", "shrink_base_0.20", "shrink_base_0.30", "shrink_base_0.50",
        "shrink_half_0.20", "logit_shrink_0.80", "logit_shrink_0.90",
        "logit_shrink_0.95", "logit_shrink_1.05",
        "ridge_id_lam0.5", "ridge_id_lam1", "ridge_id_lam5",
        "ridge_id_lam25", "ridge_id_lam100",
        "quad_logit", "probit_platt", "cloglog_platt",
        "power_0.90", "power_1.05", "power_1.10", "logit_shrink_1.10",
        "iso_platt_50", "band_shift_a0.50",
    }
    cand = merged[(merged["base"] == "PRICE_ASK") &
                  (merged["variant"] != "raw") &
                  (merged["variant"].isin(GLOBAL_APPLICABLE)) &
                  (merged["slice"] == "all")].copy()
    # pivot LODO / GKF10 by variant
    piv = cand.pivot_table(index="variant", columns="scheme",
                           values=["gain_primary", "q_bh_base_scheme",
                                   "fold_ok", "p_cons"], aggfunc="first")
    disc_pass = []
    for v in piv.index:
        try:
            ok = (piv.loc[v, ("q_bh_base_scheme", "LODO")] <= BH_Q and
                  piv.loc[v, ("q_bh_base_scheme", "GKF10")] <= BH_Q and
                  piv.loc[v, ("gain_primary", "LODO")] > 1e-5 and
                  piv.loc[v, ("gain_primary", "GKF10")] > 1e-5 and
                  bool(piv.loc[v, ("fold_ok", "LODO")]) and
                  bool(piv.loc[v, ("fold_ok", "GKF10")]))
            if ok:
                disc_pass.append(v)
        except KeyError:
            pass
    if disc_pass:
        # select by LODO gain, deterministic
        best_variants = sorted(disc_pass, key=lambda v: -float(piv.loc[v, ("gain_primary", "LODO")]))[:3]
        selection = "discovery_pass_ask_maps"
    else:
        # fallback: best discovery ask map on all rows with fold_ok and family BH
        near = []
        for v in piv.index:
            try:
                q_l = piv.loc[v, ("q_bh_base_scheme", "LODO")]
                q_g = piv.loc[v, ("q_bh_base_scheme", "GKF10")]
                fl = bool(piv.loc[v, ("fold_ok", "LODO")])
                ff = bool(piv.loc[v, ("fold_ok", "GKF10")])
                if q_l <= BH_Q and q_g <= BH_Q and fl and ff:
                    near.append(v)
            except KeyError:
                pass
        best_variants = sorted(
            near if near else list(piv.index),
            key=lambda v: -float(piv.loc[v, ("gain_primary", "LODO")]))[:3]
        selection = "no_discovery_pass_fallback_best_ask_maps"

    y_d = d["hit"].values.astype(float)
    p_d = d["ask"].values.astype(float)
    frozen = {"selection": selection, "selected_variants": best_variants,
              "candidate_variants_pool": sorted(piv.index.tolist()),
              "selection_uses_holdout": False,
              "maps": {}}
    for v in best_variants:
        params = fit_global_map_params(v, p_d, y_d)
        if params is not None:
            frozen["maps"][v] = params
    if settled.empty:
        out["supplemental_export"] = {
            "holdout_rows_ge_et_cutoff": int(len(hold_all)),
            "settled_holdout_rows": 0,
        }
        return out, frozen

    fy = settled["hit"].values.astype(float)
    fp = settled["fill_price"].values.astype(float)
    res = {
        "holdout_rows_ge_et_cutoff": int(len(hold_all)),
        "settled_holdout_rows": int(len(settled)),
        "settled_dates": sorted(settled["slate_date"].unique().tolist()),
        "settled_games": int(settled["game_or_event"].nunique()),
        "settled_games_list": sorted(settled["game_or_event"].astype(str).unique().tolist()),
        "hit": float(fy.mean()),
        "fill_price": float(fp.mean()),
        "brier_raw_fill_price": brier(fp, fy),
        "logloss_raw_fill_price": logloss(fp, fy),
        "maps": {},
    }
    for v, params in frozen["maps"].items():
        pred = apply_global_map(params, fp)
        res["maps"][v] = {
            "brier": brier(pred, fy),
            "gain_vs_raw": brier(fp, fy) - brier(pred, fy),
            "logloss": logloss(pred, fy),
            "gain_ll_vs_raw": logloss(fp, fy) - logloss(pred, fy),
            "mean_pred": float(np.mean(pred)),
        }
    res["verdict_note"] = (
        "13 settled holdout rows, one game (HOU-ORE, 2026-12-29 ET), 13/13 hit, "
        "all side=no Total/TeamTotal. One game cannot confirm or reject any map; "
        "official NCAAF holdout rows in the Kalshi extract = 0.")
    out["supplemental_export"] = res
    return out, frozen


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    t_start = time.time()

    d = load_ncaaf()
    assert len(d) == 10816, len(d)
    assert d["date"].max() < HOLDOUT_DATE
    print("NCAAF Kalshi rows:", len(d), "dates:", d["date"].nunique(),
          "games:", d["game_key"].nunique(),
          "range:", d["date"].min(), d["date"].max(), flush=True)
    print("PIT matched rows:", int(d["pit_matched"].sum()),
          "games:", int(d.loc[d["pit_matched"], "game"].nunique()),
          "rest nonnull:", int(d["team_rest"].notna().sum()), flush=True)

    F = build_design(d)
    all_cols = list(F.columns)
    c_pit = all_cols.index("pit_matched")
    price_cols = ("width", "rel_width", "logit_mid")
    price_idx = [all_cols.index(c) for c in price_cols]
    feat_noprice = list(range(c_pit))
    feat_pfeat = feat_noprice + price_idx
    feat_pit = [i for i, c in enumerate(all_cols) if c not in price_cols]
    feat_pit_p = list(range(len(all_cols)))
    X_np = F.to_numpy(dtype=float)
    print("design matrix:", X_np.shape, "basic noprice:", len(feat_noprice),
          "basic+pfeat:", len(feat_pfeat), "pit noprice:", len(feat_pit),
          "pit+pfeat:", len(feat_pit_p), flush=True)

    # references and calibration diagnostics
    ref_rows = []
    y = d["hit"].values.astype(float)
    for sname, mask in [
        ("all", np.ones(len(d), bool)),
        ("ask85_88", (d["ask"].values < 0.89)),
        ("ask89_91", (d["ask"].values >= 0.89) & (d["ask"].values < 0.92)),
        ("ask92_95", (d["ask"].values >= 0.92)),
        ("Spread", (d["stat_family"] == "Spread").values),
        ("Total", (d["stat_family"] == "Total").values),
        ("ML", (d["stat_family"] == "ML").values),
        ("narrow<=1c", (d["width"].values <= 0.0101)),
        ("60m", (d["quote_minutes_before_start"].values == 60)),
    ]:
        sub = d[mask]
        yy = sub["hit"].values.astype(float)
        ref_rows.append({
            "slice": sname, "n": int(len(sub)),
            "dates": int(sub["date"].nunique()), "games": int(sub["game_key"].nunique()),
            "hit": float(yy.mean()),
            "ask": float(sub["ask"].mean()), "mid": float(sub["mid"].mean()),
            "edge_ask": float(yy.mean() - sub["ask"].mean()),
            "edge_mid": float(yy.mean() - sub["mid"].mean()),
            "brier_ask": brier(sub["ask"].values, yy),
            "brier_mid": brier(sub["mid"].values, yy),
            "logloss_ask": logloss(sub["ask"].values, yy),
            "logloss_mid": logloss(sub["mid"].values, yy),
            "width_mean": float(sub["width"].mean()),
        })
    ref = pd.DataFrame(ref_rows)
    ref.to_csv(os.path.join(OUT, "references_R3_NCAAF.csv"), index=False)
    print(ref.to_string(index=False), flush=True)

    diag = calib_diagnostics(d)
    diag["model_universe"] = model_universe_check()
    diag["pit_join"] = {
        "rows_pit_matched": int(d["pit_matched"].sum()),
        "games_pit_matched": int(d.loc[d["pit_matched"], "game"].nunique()),
        "rows_rest_nonnull": int(d["team_rest"].notna().sum()),
        "rows_prev_margin_nonnull": int(d["team_prev_margin"].notna().sum()),
        "rows_team_ranked": int(d["team_ranked"].sum()),
    }

    schemes = ["LODO", "GKF10", "WALKFWD"] if not args.quick else ["LODO"]
    oof_by_scheme = {}
    ledgers = []
    for scheme in schemes:
        print("Running scheme:", scheme, flush=True)
        oof, covered = run_scheme(d, X_np, feat_noprice, feat_pfeat,
                                  feat_pit, feat_pit_p, scheme, quick=args.quick)
        oof_by_scheme[scheme] = (oof, covered)
        led = evaluate(d, oof, covered, scheme)
        ledgers.append(led)
        print(f"  {scheme}: {len(led)} test rows in {time.time()-t_start:.1f}s",
              flush=True)

    led = pd.concat(ledgers, ignore_index=True)

    # multiplicity: BH within base x scheme (primary benchmark), global BH,
    # Bonferroni within pass and combined with prior NCAAF variants.
    led["q_bh_base_scheme"] = np.nan
    led["q_bh_global"] = np.nan
    for (base, scheme), idx in led.groupby(["base", "scheme"]).groups.items():
        sub = led.loc[idx]
        mask_v = sub["variant"] != "raw"
        pv = sub.loc[mask_v, "p_cons"].to_numpy()
        qv = bh_q(pv)
        led.loc[sub.index[mask_v], "q_bh_base_scheme"] = qv
    mask_all = led["variant"] != "raw"
    q_global = bh_q(led.loc[mask_all, "p_cons"].to_numpy())
    led["q_bh_global"] = 1.0
    led.loc[led.index[mask_all], "q_bh_global"] = q_global
    n_tests = int(mask_all.sum())
    led["p_bonf_pass"] = np.minimum(1.0, led["p_cons"] * n_tests)
    led["p_bonf_combined"] = np.minimum(
        1.0, led["p_cons"] * (PRIOR_NCAAF_VARIANTS + n_tests))
    led["bh_base_pass"] = led["q_bh_base_scheme"] <= BH_Q
    led["bh_global_pass"] = led["q_bh_global"] <= BH_Q

    # candidate gate across LODO + GKF10 (matching R1) with WALKFWD robustness
    key = ["base", "variant", "slice"]
    bases_all = ["PRICE_ASK", "PRICE_MID", "MODEL_NOPRICE", "MODEL_PFEAT",
                 "MODEL_PIT", "MODEL_PIT_P"]
    if set(schemes) >= {"LODO", "GKF10"}:
        a = led[led["scheme"] == "LODO"].set_index(key)
        b = led[led["scheme"] == "GKF10"].set_index(key)
        c = led[led["scheme"] == "WALKFWD"].set_index(key) if "WALKFWD" in set(schemes) else None
        common = a.index.intersection(b.index)
        if c is not None:
            common = common.intersection(c.index)
        gate = pd.DataFrame(index=common)
        gate["n"] = a.loc[common, "n"]
        gate["gain_primary_LODO"] = a.loc[common, "gain_primary"]
        gate["gain_primary_GKF10"] = b.loc[common, "gain_primary"]
        gate["gain_mid_LODO"] = a.loc[common, "gain_vs_mid"]
        gate["gain_mid_GKF10"] = b.loc[common, "gain_vs_mid"]
        gate["gain_ask_LODO"] = a.loc[common, "gain_vs_ask"]
        gate["gain_ask_GKF10"] = b.loc[common, "gain_vs_ask"]
        gate["q_base_LODO"] = a.loc[common, "q_bh_base_scheme"]
        gate["q_base_GKF10"] = b.loc[common, "q_bh_base_scheme"]
        gate["fold_ok_LODO"] = a.loc[common, "fold_ok"]
        gate["fold_ok_GKF10"] = b.loc[common, "fold_ok"]
        if c is not None:
            gate["gain_primary_WALKFWD"] = c.loc[common, "gain_primary"]
            gate["gain_mid_WALKFWD"] = c.loc[common, "gain_vs_mid"]
            gate["q_base_WALKFWD"] = c.loc[common, "q_bh_base_scheme"]
            gate["fold_ok_WALKFWD"] = c.loc[common, "fold_ok"]
        gate["is_raw"] = gate.index.get_level_values("variant") == "raw"
        gate["base_name"] = gate.index.get_level_values("base")
        gate["bh_fold_ok"] = (
            (gate["q_base_LODO"] <= BH_Q) & (gate["q_base_GKF10"] <= BH_Q) &
            gate["fold_ok_LODO"].astype(bool) & gate["fold_ok_GKF10"].astype(bool) &
            (gate["gain_primary_LODO"] > 1e-5) & (gate["gain_primary_GKF10"] > 1e-5) &
            (gate["n"] >= 100) & (~gate["is_raw"]))
        model_base = gate["base_name"].isin(["MODEL_NOPRICE", "MODEL_PFEAT",
                                             "MODEL_PIT", "MODEL_PIT_P"])
        gate["model_mid_gate"] = (~model_base) | (
            (gate["gain_mid_LODO"] > 0) & (gate["gain_mid_GKF10"] > 0))
        if c is not None:
            gate["walk_ok"] = (gate["gain_primary_WALKFWD"] > 0) & gate["fold_ok_WALKFWD"].astype(bool)
        else:
            gate["walk_ok"] = True
        gate["discovery_pass"] = gate["bh_fold_ok"] & gate["model_mid_gate"] & gate["walk_ok"]
        gate["verdict"] = np.where(
            gate["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT",
            np.where(gate["bh_fold_ok"] & gate["model_mid_gate"],
                     "NOT_CONFIRMED_WALKFAIL", "NOT_CONFIRMED"))
        led["discovery_pass"] = False
        led["verdict"] = "NOT_CONFIRMED"
        for idx in common:
            m = ((led["base"] == idx[0]) & (led["variant"] == idx[1]) &
                 (led["slice"] == idx[2]))
            led.loc[m, "discovery_pass"] = bool(gate.loc[idx, "discovery_pass"])
            led.loc[m, "verdict"] = gate.loc[idx, "verdict"]
    else:
        gate = pd.DataFrame()
        led["discovery_pass"] = False
        led["verdict"] = "NOT_CONFIRMED"

    led.to_csv(os.path.join(OUT, "ledger_calibration_R3_NCAAF.csv"), index=False)

    # red-team using LODO oof
    oof_lodo, covered_lodo = oof_by_scheme["LODO"]
    rt = redteam_prior(d, oof_lodo, BASE_VARIANTS) if not args.quick else pd.DataFrame()
    if len(rt):
        rt.to_csv(os.path.join(OUT, "redteam_R3_NCAAF.csv"), index=False)

    n_variants = len(bases_all) * len(BASE_VARIANTS)
    if len(gate):
        disc = gate[gate["discovery_pass"]].edge.reset_index() if False else gate[gate["discovery_pass"]].reset_index()
    else:
        disc = pd.DataFrame()
    summary = {
        "study": "GB200-040-R3 H_calibration NCAAF",
        "research_only": True,
        "universe": {
            "n": int(len(d)), "dates": int(d["date"].nunique()),
            "games": int(d["game_key"].nunique()),
            "date_min": d["date"].min(), "date_max": d["date"].max(),
            "holdout_rows_ge_2026_12_28": int((d["date"] >= HOLDOUT_DATE).sum()),
            "hit": float(d["hit"].mean()),
            "ask": float(d["ask"].mean()), "mid": float(d["mid"].mean()),
            "edge_vs_ask": float(d["hit"].mean() - d["ask"].mean()),
            "edge_vs_mid": float(d["hit"].mean() - d["mid"].mean()),
            "brier_ask": brier(d["ask"].values, d["hit"].values),
            "brier_mid": brier(d["mid"].values, d["hit"].values),
        },
        "variant_count": {
            "bases": len(bases_all), "bases_list": bases_all,
            "maps_per_base": len(BASE_VARIANTS), "maps": BASE_VARIANTS,
            "fitted_calibration_variants": n_variants,
            "schemes": schemes,
            "test_rows": int(len(led)),
            "non_raw_test_rows": n_tests,
            "slices": 9,
            "prior_ncaaf_variants": PRIOR_NCAAF_VARIANTS,
            "total_considered_variants": PRIOR_NCAAF_VARIANTS + n_variants,
        },
        "multiplicity": {
            "bh_q10_base_scheme_pass_nonraw": int(led.loc[mask_all, "bh_base_pass"].sum()),
            "bh_q10_base_scheme_pass_positive_gain": int((led.loc[mask_all, "bh_base_pass"] & (led.loc[mask_all, "gain_primary"] > 0)).sum()),
            "bh_q10_global_pass_nonraw": int(led.loc[mask_all, "bh_global_pass"].sum()),
            "bh_q10_global_pass_positive_gain": int((led.loc[mask_all, "bh_global_pass"] & (led.loc[mask_all, "gain_primary"] > 0)).sum()),
            "bonferroni_pass_within_pass": int((led.loc[mask_all, "p_bonf_pass"] <= 0.05).sum()),
            "bonferroni_pass_combined_prior": int((led.loc[mask_all, "p_bonf_combined"] <= 0.05).sum()),
            "min_p_cons_nonraw": float(led.loc[mask_all, "p_cons"].min()),
            "discovery_candidates": int(len(disc)),
            "confirmed": 0,
        },
        "discovery_candidates": [],
        "diagnostics": diag,
        "redteam_rows": int(len(rt)),
        "elapsed_sec": round(time.time() - t_start, 1),
    }
    if len(disc):
        for _, r in disc.iterrows():
            summary["discovery_candidates"].append({
                "base": r["base"], "variant": r["variant"], "slice": r["slice"],
                "n": int(r["n"]),
                "gain_ask_LODO": float(r["gain_ask_LODO"]),
                "gain_ask_GKF10": float(r["gain_ask_GKF10"]),
                "gain_mid_LODO": float(r["gain_mid_LODO"]),
                "gain_mid_GKF10": float(r["gain_mid_GKF10"]),
                "q_base_LODO": float(r["q_base_LODO"]),
                "q_base_GKF10": float(r["q_base_GKF10"]),
                "verdict": r["verdict"],
            })

    hout, frozen = holdout_export_score(d, led)
    summary["holdout"] = hout
    if frozen is not None:
        with open(os.path.join(OUT, "frozen_maps_R3.json"), "w") as fh:
            json.dump(frozen, fh, indent=1, default=str)

    with open(os.path.join(OUT, "summary_R3_NCAAF.json"), "w") as fh:
        json.dump(summary, fh, indent=1, default=str)
    with open(os.path.join(OUT, "diagnostics_R3.json"), "w") as fh:
        json.dump(diag, fh, indent=1, default=str)

    mt = {
        "recorded_pt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "lane": "freebuff",
        "key": "GB200-040-R3",
        "study": "GB200-040-R3 H_calibration NCAAF",
        "theme": "H_calibration",
        "sport": "NCAAF",
        "refill_pass": 3,
        "prior_variants": PRIOR_NCAAF_VARIANTS,
        "new_variants_evaluated": n_variants,
        "new_tests": n_tests,
        "bh_q10_new_pass_base_scheme": int(led.loc[mask_all, "bh_base_pass"].sum()),
        "bh_q10_new_pass_global": int(led.loc[mask_all, "bh_global_pass"].sum()),
        "bonferroni_pass": int((led.loc[mask_all, "p_bonf_pass"] <= 0.05).sum()),
        "discovery_candidates": int(len(disc)),
        "confirmed": 0,
        "not_confirmed": int(n_tests - len(disc)),
        "redteam_checks": int(len(rt)),
        "research_only": True,
    }
    with open(os.path.join(OUT, "multiple_testing_ledger_R3.jsonl"), "w") as fh:
        fh.write(json.dumps(mt) + "\n")

    print("\n=== SUMMARY ===", flush=True)
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("diagnostics",)}, indent=1, default=str), flush=True)
    print("\nTop 15 non-raw rows by p_cons:", flush=True)
    cols = ["scheme", "base", "variant", "slice", "n", "gain_vs_ask",
            "gain_vs_mid", "p_cons", "q_bh_base_scheme", "q_bh_global",
            "folds_same_sign", "fold_ok", "discovery_pass", "verdict"]
    print(led.loc[mask_all].sort_values("p_cons").head(15)[cols].to_string(index=False),
          flush=True)
    print("\nTop 15 non-raw LODO rows by gain_primary:", flush=True)
    m_lodo = mask_all & (led["scheme"] == "LODO") & (led["slice"] == "all")
    print(led.loc[m_lodo].sort_values("gain_primary", ascending=False).head(15)[cols].to_string(index=False),
          flush=True)
    if len(rt):
        print("\nRed-team:", flush=True)
        print(rt[["redteam_id", "n", "hit", "ask", "mid", "edge_ask",
                  "p_cons", "resid_ask_probit", "resid_mid_probit"]].to_string(index=False),
              flush=True)


if __name__ == "__main__":
    main()
