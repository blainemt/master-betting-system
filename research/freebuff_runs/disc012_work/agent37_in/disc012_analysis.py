#!/usr/bin/env python3
"""DISC-012: Base-rate prior shift for 90%+ sports legs, walk-forward across seasons.

Runs on Agent37.  Reads panel.parquet + coverage.json from AGENT37_INPUT_DIR
(or cwd) and writes result.json to AGENT37_OUTPUT_DIR.

Primary blocks (strict prior-season walk-forward; 4 season blocks):
  1. NBA   2024-25  train 2023-24
  2. NBA   2025-26  train 2023-24 + 2024-25
  3. NCAAB 2025-26  train 2024-25
  4. NCAAB 2026-27  train 2024-25 + 2025-26  (forward Nov 1-Dec 16 2026, real Kalshi ask)

Raw p = side probability implied by the panel ask (DISC-005/006 "raw ask").
NBA historical primary calibration uses translated_main_fair zero-vig rows
(calibration shape only; no ROI/EDGE claim is made from them).  NCAAB forward
2026-27 uses real Kalshi asks.  A separate NCAAB provided-model-p sensitivity
(f_p_model) and an NBA Dec-2026 real-ask sensitivity are also reported.

Predictors: raw p, Platt, isotonic, p_shift = clip(p + lam*(base_rate - mean_p_train)),
production baseline cap95 = min(p, 0.95) (cap94 sensitivity).
Metrics: ECE in the 90%+ bin (single-bin |mean p - mean hit|), fixed-bin ECE,
Brier, log-loss, and fee-adjusted ROI at real asks where available.
Clustered bootstrap CIs (date primary, game secondary), B=5000.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from sklearn.isotonic import IsotonicRegression

SEED = 20261228
B_BOOT = 5000
ASK_MIN = 0.90
FEE_RATE = 0.07
RFQ_H = 0.95
BAD_DATES = {"2026-11-28", "2026-11-29"}
CLIP_LO, CLIP_HI = 0.01, 0.99
ECE_EDGES = np.array([0.0, 0.50, 0.80, 0.85, 0.90, 0.92, 0.94, 0.96, 0.98, 1.0000001])


# ---------------------------------------------------------------------------
# find inputs / output dirs
# ---------------------------------------------------------------------------
def find_file(name):
    cands = []
    if os.environ.get("AGENT37_INPUT_DIR"):
        cands.append(Path(os.environ["AGENT37_INPUT_DIR"]))
    cands += [Path.cwd(), Path(__file__).resolve().parent]
    for base in cands:
        p = base / name
        if p.exists():
            return p
        hits = list(base.rglob(name)) if base.exists() and base.is_dir() else []
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# math helpers
# ---------------------------------------------------------------------------
def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), CLIP_LO, CLIP_HI)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def ll_vec(y, p):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return (y - p) ** 2


def ece90(y, p):
    """Single-bin calibration gap in the 90%+ selected panel."""
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return float(abs(p.mean() - y.mean()))


def ece_fixed(y, p, edges=ECE_EDGES):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    idx = np.digitize(p, edges[1:-1], right=False)
    total = 0.0
    n = len(y)
    for b in np.unique(idx):
        m = idx == b
        if m.sum() == 0:
            continue
        total += (m.sum() / n) * abs(float(p[m].mean() - y[m].mean()))
    return float(total)


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, ranked[i] * m / (i + 1))
        q_sorted[i] = prev
    q = np.empty(m)
    q[order] = q_sorted
    holm_sorted = np.empty(m)
    running = 0.0
    for i in range(m):
        running = max(running, min(1.0, ranked[i] * (m - i)))
        holm_sorted[i] = running
    holm = np.empty(m)
    holm[order] = holm_sorted
    return q, holm


# ---------------------------------------------------------------------------
# model fits
# ---------------------------------------------------------------------------
def fit_platt(q, y):
    z = logit(clip_p(q))
    y = np.asarray(y, float)

    def nll(th):
        a, b = th
        p = sigmoid(a + b * z)
        return float(np.mean(ll_vec(y, p)))

    res = minimize(nll, x0=np.array([0.0, 1.0]), method="Nelder-Mead",
                   options={"xatol": 1e-9, "fatol": 1e-12, "maxiter": 5000})
    a, b = float(res.x[0]), float(res.x[1])
    return {"a": a, "b": b}


def apply_platt(q, par):
    return clip_p(sigmoid(par["a"] + par["b"] * logit(clip_p(q))))


def fit_isotonic(q, y):
    qr = np.round(clip_p(q), 2)
    iso = IsotonicRegression(y_min=CLIP_LO, y_max=CLIP_HI, out_of_bounds="clip")
    iso.fit(qr, np.asarray(y, float))
    return iso


def apply_isotonic(q, iso):
    return clip_p(iso.predict(np.round(clip_p(q), 2)))


def fit_lambda(q, y, delta, metric="logloss"):
    q = clip_p(q)
    y = np.asarray(y, float)
    d = np.asarray(delta, float)
    if not np.isfinite(d).any() or np.all(d == 0):
        return 0.0, float(np.mean(ll_vec(y, q))) if metric == "logloss" else float(np.mean(brier_vec(y, q)))

    def obj(lam):
        p = clip_p(q + lam * d)
        return float(np.mean(ll_vec(y, p) if metric == "logloss" else brier_vec(y, p)))

    res = minimize_scalar(obj, bounds=(0.0, 3.0), method="bounded")
    return float(res.x), float(res.fun)


def add_delta(train, test, key_cols=("market", "side"), min_n=100):
    """Base rate and mean train p per sport x stat x side with fallback hierarchy."""
    t = train.copy()
    g_cell = t.groupby(list(key_cols), as_index=False).agg(
        base_rate=("hit", "mean"), mean_p=("p", "mean"), n=("hit", "size"))
    g_side = t.groupby(["side"], as_index=False).agg(
        base_rate_s=("hit", "mean"), mean_p_s=("p", "mean"), n_s=("hit", "size"))
    base_overall = float(t["hit"].mean())
    mp_overall = float(t["p"].mean())
    n_overall = int(len(t))

    out = {}
    for name, df in [("train", train), ("test", test)]:
        x = df.merge(g_cell, on=list(key_cols), how="left")
        x = x.merge(g_side, on="side", how="left")
        use_cell = x["n"].fillna(0) >= min_n
        use_side = (~use_cell) & (x["n_s"].fillna(0) >= min_n)
        use_overall = ~(use_cell | use_side) & (n_overall >= min_n)
        br = np.where(use_cell, x["base_rate"], np.where(use_side, x["base_rate_s"], base_overall))
        mp = np.where(use_cell, x["mean_p"], np.where(use_side, x["mean_p_s"], mp_overall))
        x["base_rate_used"] = br
        x["mean_p_used"] = mp
        x["delta"] = br - mp
        x["fallback_level"] = np.where(use_cell, "cell", np.where(use_side, "side", "sport"))
        out[name] = x
    return out["train"], out["test"], {
        "overall_base_rate": base_overall, "overall_mean_p": mp_overall,
        "overall_n": n_overall,
        "cell_table": g_cell.to_dict("records"),
    }


# ---------------------------------------------------------------------------
# bootstrap helpers
# ---------------------------------------------------------------------------
def make_boot_idx(clusters, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    G = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    return codes, G, idx


def boot_mean_diff(diff_rows, codes, idx):
    diff_rows = np.asarray(diff_rows, float)
    G = idx.shape[1]
    csum = np.bincount(codes, weights=diff_rows, minlength=G)
    ccnt = np.bincount(codes, minlength=G).astype(float)
    vals = csum[idx].sum(axis=1) / np.maximum(ccnt[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_one = (1.0 + np.sum(vals <= 0.0)) / (len(vals) + 1.0)
    p_two = min(1.0, 2.0 * min(p_one, 1.0 - p_one))
    return {
        "point": float(diff_rows.mean()),
        "ci95": [float(lo), float(hi)],
        "p_two_sided": float(p_two),
        "n": int(len(diff_rows)), "n_clusters": int(G),
    }


def boot_ece90_diff(y, pred_raw, pred_cand, codes, idx):
    y = np.asarray(y, float)
    pred_raw = np.asarray(pred_raw, float)
    pred_cand = np.asarray(pred_cand, float)
    G = idx.shape[1]
    nb_g = np.bincount(codes, minlength=G)
    sp_r = np.bincount(codes, weights=pred_raw, minlength=G)
    sp_c = np.bincount(codes, weights=pred_cand, minlength=G)
    sy = np.bincount(codes, weights=y, minlength=G)
    nb = nb_g[idx].sum(axis=1)
    my = sy[idx].sum(axis=1) / np.maximum(nb, 1e-12)
    gr = np.abs(sp_r[idx].sum(axis=1) / np.maximum(nb, 1e-12) - my)
    gc = np.abs(sp_c[idx].sum(axis=1) / np.maximum(nb, 1e-12) - my)
    vals = gr - gc
    point = abs(pred_raw.mean() - y.mean()) - abs(pred_cand.mean() - y.mean())
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_one = (1.0 + np.sum(vals <= 0.0)) / (len(vals) + 1.0)
    p_two = min(1.0, 2.0 * min(p_one, 1.0 - p_one))
    return {
        "point": float(point), "ci95": [float(lo), float(hi)],
        "p_two_sided": float(p_two), "n": int(len(y)), "n_clusters": int(G),
    }


def _ece_fixed_cluster_sums(y, p, codes, G):
    nb = len(ECE_EDGES) - 1
    idx = np.digitize(p, ECE_EDGES[1:-1], right=False)
    cn = np.zeros((G, nb))
    cp = np.zeros((G, nb))
    cy = np.zeros((G, nb))
    for g in range(G):
        m = codes == g
        if not m.any():
            continue
        for b in np.unique(idx[m]):
            mb = m & (idx == b)
            cn[g, b] = mb.sum()
            cp[g, b] = p[mb].sum()
            cy[g, b] = y[mb].sum()
    return cn, cp, cy


def boot_ece_fixed_diff(y, pred_raw, pred_cand, codes, idx):
    y = np.asarray(y, float)
    pred_raw = np.asarray(pred_raw, float)
    pred_cand = np.asarray(pred_cand, float)
    G = idx.shape[1]
    M = np.zeros((idx.shape[0], G))
    for b in range(idx.shape[0]):
        M[b] = np.bincount(idx[b], minlength=G)
    cn_r, cp_r, cy_r = _ece_fixed_cluster_sums(y, pred_raw, codes, G)
    cn_c, cp_c, cy_c = _ece_fixed_cluster_sums(y, pred_cand, codes, G)

    def reps(cn, cp, cy):
        n_tot = M @ cn.sum(axis=1)
        n_b = M @ cn
        p_b = M @ cp
        y_b = M @ cy
        with np.errstate(divide="ignore", invalid="ignore"):
            gaps = np.where(n_b > 0, np.abs(p_b - y_b) / np.maximum(n_b, 1), 0.0)
            val = (n_b * gaps).sum(axis=1) / np.maximum(n_tot, 1)
        return val

    vals = reps(cn_r, cp_r, cy_r) - reps(cn_c, cp_c, cy_c)
    point = ece_fixed(y, pred_raw) - ece_fixed(y, pred_cand)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_one = (1.0 + np.sum(vals <= 0.0)) / (len(vals) + 1.0)
    p_two = min(1.0, 2.0 * min(p_one, 1.0 - p_one))
    return {"point": float(point), "ci95": [float(lo), float(hi)],
            "p_two_sided": float(p_two), "n": int(len(y)), "n_clusters": int(G)}


def boot_roi(net, cost, codes, idx):
    """Cluster bootstrap of ROI = sum(net)/sum(cost)."""
    net = np.asarray(net, float)
    cost = np.asarray(cost, float)
    if len(net) == 0 or cost.sum() <= 0:
        return {"n": int(len(net)), "roi": None, "ci95": [None, None],
                "p_one_sided": None, "sum_net": 0.0, "sum_cost": 0.0}
    G = idx.shape[1]
    sn = np.bincount(codes, weights=net, minlength=G)
    sc = np.bincount(codes, weights=cost, minlength=G)
    num = sn[idx].sum(axis=1)
    den = sc[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        vals = np.where(den > 0, num / den, np.nan)
    vals = vals[np.isfinite(vals)]
    point = float(net.sum() / cost.sum())
    lo, hi = np.percentile(vals, [2.5, 97.5]) if len(vals) else (np.nan, np.nan)
    p_one = ((1.0 + np.sum(vals <= 0.0)) / (len(vals) + 1.0)) if len(vals) else np.nan
    return {"n": int(len(net)), "roi": point, "ci95": [float(lo), float(hi)],
            "p_one_sided": float(p_one), "sum_net": float(net.sum()),
            "sum_cost": float(cost.sum())}


# ---------------------------------------------------------------------------
# data loading / selection
# ---------------------------------------------------------------------------
def load_panel():
    path = find_file("panel.parquet")
    d = pd.read_parquet(path)
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    for c in ["ask", "fair", "hit", "p_model"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[~d["date"].isin(BAD_DATES)].copy()
    return d


def select_rows(d, panel, seasons, uses_model_p=False, ask_min=ASK_MIN):
    x = d[(d["panel"] == panel) & (d["season"].isin(seasons))].copy()
    x = x[(x["ask"] > 0) & (x["ask"] < 1.0) & (x["hit"].isin([0, 1]))].copy()
    if uses_model_p:
        x = x[x["p_model"].notna() & (x["p_model"] >= ask_min) & (x["p_model"] < 1.0)].copy()
        x["p"] = clip_p(x["p_model"])
    else:
        x = x[(x["ask"] >= ask_min) & (x["ask"] < 1.0)].copy()
        x["p"] = clip_p(x["ask"])
    x = x.sort_values(["date", "gid"]).reset_index(drop=True)
    return x


# ---------------------------------------------------------------------------
# block evaluation
# ---------------------------------------------------------------------------
def evaluate_block(block, d):
    bid = block["id"]
    uses_mp = block.get("uses_model_p", False)
    train_panel = block.get("train_panel", block["panel"])
    test_panel = block.get("test_panel", block["panel"])
    test_seasons = block["test"] if isinstance(block["test"], list) else [block["test"]]

    tr = select_rows(d, train_panel, block["train"], uses_model_p=uses_mp)
    te = select_rows(d, test_panel, test_seasons, uses_model_p=uses_mp)
    if len(tr) == 0 or len(te) == 0:
        return {"id": bid, "error": "empty", "n_train": len(tr), "n_test": len(te)}

    tr, te, brmeta = add_delta(tr, te)

    # fits
    lam_ll, _ = fit_lambda(tr["p"].to_numpy(), tr["hit"].to_numpy(),
                           tr["delta"].to_numpy(), "logloss")
    lam_br, _ = fit_lambda(tr["p"].to_numpy(), tr["hit"].to_numpy(),
                           tr["delta"].to_numpy(), "brier")
    platt_par = fit_platt(tr["p"].to_numpy(), tr["hit"].to_numpy())
    iso = fit_isotonic(tr["p"].to_numpy(), tr["hit"].to_numpy())

    y = te["hit"].to_numpy(float)
    raw_p = clip_p(te["p"].to_numpy(float))
    delta_te = te["delta"].to_numpy(float)
    preds = {
        "raw": raw_p,
        "platt": apply_platt(raw_p, platt_par),
        "isotonic": apply_isotonic(raw_p, iso),
        "p_shift": clip_p(raw_p + lam_ll * delta_te),
        "p_shift_lam1": clip_p(raw_p + 1.0 * delta_te),
        "p_shift_brier": clip_p(raw_p + lam_br * delta_te),
        "cap95": clip_p(np.minimum(raw_p, 0.95)),
        "cap94": clip_p(np.minimum(raw_p, 0.94)),
    }

    # clusters
    date_vals = te["date"].astype(str).to_numpy()
    gid_vals = (te["gid"].astype(str) + "|" + te["date"].astype(str)).to_numpy()
    codes_d, Gd, idx_d = make_boot_idx(date_vals, seed=SEED)
    codes_g, Gg, idx_g = make_boot_idx(gid_vals, seed=SEED + 1)

    metrics = {}
    for name, p in preds.items():
        metrics[name] = {
            "n": int(len(y)),
            "mean_p": float(p.mean()), "mean_hit": float(y.mean()),
            "ece90": ece90(y, p), "ece_fixed": ece_fixed(y, p),
            "brier": float(np.mean(brier_vec(y, p))),
            "logloss": float(np.mean(ll_vec(y, p))),
            "cal_gap_pp": float(100.0 * (p.mean() - y.mean())),
        }

    contrasts = [("p_shift", "raw"), ("p_shift_lam1", "raw"), ("platt", "raw"),
                 ("isotonic", "raw"), ("cap95", "raw"), ("cap94", "raw"),
                 ("p_shift", "platt"), ("p_shift", "isotonic"),
                 ("p_shift", "cap95"), ("p_shift", "cap94")]
    tests = []
    for cand, base in contrasts:
        pc = preds[cand]
        pb = preds[base]
        for metric in ["ece90", "brier", "logloss"]:
            if metric == "ece90":
                r_d = boot_ece90_diff(y, pb, pc, codes_d, idx_d)
                r_g = boot_ece90_diff(y, pb, pc, codes_g, idx_g)
            else:
                fn = brier_vec if metric == "brier" else ll_vec
                diff = fn(y, pb) - fn(y, pc)  # positive = candidate better
                r_d = boot_mean_diff(diff, codes_d, idx_d)
                r_g = boot_mean_diff(diff, codes_g, idx_g)
            tests.append({
                "block": bid, "metric": metric, "candidate": cand, "baseline": base,
                "date_cluster": r_d, "game_cluster": r_g,
            })

    # ROI / fee / RFQ surveillance
    roi = None
    if block.get("real_ask") or block.get("proxy_ask"):
        ask = te["ask"].to_numpy(float)
        fee = taker_fee(ask)
        cost = ask + fee
        codes_r, Gr, idx_r = make_boot_idx(date_vals, seed=SEED + 2)
        roi = {"kind": "real_kalshi_ask" if block.get("real_ask") else "book_game_vig_proxy",
               "real_ask": bool(block.get("real_ask")),
               "n": int(len(y)),
               "realized_all_rows": {
                   "mean_hit": float(y.mean()), "mean_ask": float(ask.mean()),
                   "mean_fee": float(fee.mean()),
                   "gross_edge_pp": float(100.0 * (y.mean() - ask.mean())),
                   "post_fee_edge_pp": float(100.0 * np.mean(y - ask - fee)),
                   "post_fee_roi": boot_roi(y - ask - fee, cost, codes_r, idx_r),
                   "post_fee_rfq95_edge_pp": float(100.0 * np.mean(RFQ_H * y - ask - fee)),
                   "post_fee_rfq95_roi": boot_roi(RFQ_H * y - ask - fee, cost, codes_r, idx_r),
               },
               "by_model": {}}
        for name, p in preds.items():
            edge = p - ask - fee
            take = edge > 0
            p_model_edge = {
                "n_take": int(take.sum()),
                "take_frac": float(take.mean()),
                "mean_model_edge_all_pp": float(100.0 * edge.mean()),
                "mean_model_edge_rfq95_all_pp": float(100.0 * (RFQ_H * p - ask - fee).mean()),
            }
            if take.sum() > 0:
                codes_t, G_t, idx_t = make_boot_idx(date_vals[take], seed=SEED + 2)
                r_all = boot_roi(y[take] - ask[take] - fee[take], cost[take], codes_t, idx_t)
                codes_th, G_th, idx_th = make_boot_idx(date_vals[take], seed=SEED + 2)
                r_h = boot_roi(RFQ_H * y[take] - ask[take] - fee[take], cost[take], codes_th, idx_th)
                p_model_edge["take_post_fee"] = r_all
                p_model_edge["take_post_fee_rfq95"] = r_h
            roi["by_model"][name] = p_model_edge

    fallback_counts = te["fallback_level"].value_counts().to_dict()
    train_fallback = tr["fallback_level"].value_counts().to_dict()
    res = {
        "id": bid,
        "sport": block["sport"],
        "train_panel": train_panel,
        "test_panel": test_panel,
        "train_seasons": block["train"],
        "test_seasons": test_seasons,
        "uses_model_p": uses_mp,
        "selection": f"p_model>={ASK_MIN}" if uses_mp else f"ask>={ASK_MIN}",
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "train_dates": int(tr["date"].nunique()), "test_dates": int(te["date"].nunique()),
        "train_games": int(tr["gid"].nunique()), "test_games": int(te["gid"].nunique()),
        "dmin": str(te["date"].min()), "dmax": str(te["date"].max()),
        "mean_ask_test": float(te["ask"].mean()),
        "mean_p_train": float(tr["p"].mean()),
        "mean_hit_train": float(tr["hit"].mean()),
        "base_rate_meta": {
            "overall_base_rate": brmeta["overall_base_rate"],
            "overall_mean_p": brmeta["overall_mean_p"],
            "overall_n": brmeta["overall_n"],
            "test_fallback_counts": fallback_counts,
            "train_fallback_counts": train_fallback,
            "cell_table": brmeta["cell_table"],
        },
        "lambda_logloss": lam_ll,
        "lambda_brier": lam_br,
        "platt": platt_par,
        "isotonic_n": int(len(np.unique(np.round(tr["p"].to_numpy(), 2)))),
        "metrics": metrics,
        "tests": tests,
        "roi": roi,
        "gate_n_days_ge_14": bool(te["date"].nunique() >= 14),
    }
    # keep predictions for pooled tests (not written to disk)
    te_pred = pd.DataFrame({
        "block_id": bid, "sport": block["sport"], "date": date_vals,
        "gid": te["gid"].astype(str).to_numpy(), "season": te["season"].astype(str).to_numpy(),
        "y": y, "ask": te["ask"].to_numpy(float),
        "raw": preds["raw"], "platt": preds["platt"], "isotonic": preds["isotonic"],
        "p_shift": preds["p_shift"], "p_shift_lam1": preds["p_shift_lam1"],
        "p_shift_brier": preds["p_shift_brier"], "cap95": preds["cap95"],
        "cap94": preds["cap94"],
    })
    return res, te_pred


def evaluate_pooled(pred_df, label, base_candidates=("p_shift", "platt", "isotonic", "cap95", "p_shift_lam1")):
    y = pred_df["y"].to_numpy(float)
    date_vals = (pred_df["block_id"].astype(str) + "|" + pred_df["date"].astype(str)).to_numpy()
    gid_vals = (pred_df["block_id"].astype(str) + "|" + pred_df["gid"].astype(str)).to_numpy()
    codes_d, Gd, idx_d = make_boot_idx(date_vals, seed=SEED + 10)
    codes_g, Gg, idx_g = make_boot_idx(gid_vals, seed=SEED + 11)
    metrics = {}
    for c in ["raw"] + list(base_candidates):
        p = pred_df[c].to_numpy(float)
        metrics[c] = {
            "n": int(len(y)), "mean_p": float(p.mean()), "mean_hit": float(y.mean()),
            "ece90": ece90(y, p), "ece_fixed": ece_fixed(y, p),
            "brier": float(np.mean(brier_vec(y, p))),
            "logloss": float(np.mean(ll_vec(y, p))),
        }
    tests = []
    for cand in base_candidates:
        for metric in ["ece90", "brier", "logloss"]:
            if metric == "ece90":
                r_d = boot_ece90_diff(y, pred_df["raw"].to_numpy(), pred_df[cand].to_numpy(), codes_d, idx_d)
                r_g = boot_ece90_diff(y, pred_df["raw"].to_numpy(), pred_df[cand].to_numpy(), codes_g, idx_g)
            else:
                fn = brier_vec if metric == "brier" else ll_vec
                diff = fn(y, pred_df["raw"].to_numpy()) - fn(y, pred_df[cand].to_numpy())
                r_d = boot_mean_diff(diff, codes_d, idx_d)
                r_g = boot_mean_diff(diff, codes_g, idx_g)
            tests.append({"pooled": label, "metric": metric, "candidate": cand,
                          "baseline": "raw", "date_cluster": r_d, "game_cluster": r_g})
    return {
        "label": label, "n": int(len(y)),
        "dates": int(pred_df["date"].nunique()), "games": int(pred_df["gid"].nunique()),
        "blocks": sorted(pred_df["block_id"].unique().tolist()),
        "metrics": metrics, "tests": tests,
    }


def main():
    d = load_panel()
    coverage_path = find_file("coverage.json")
    coverage = json.loads(coverage_path.read_text())

    blocks = [
        {"id": "NBA_2024-25", "panel": "nba_translated_proxy", "sport": "NBA",
         "train": ["2023-24"], "test": "2024-25", "real_ask": False, "proxy_ask": False},
        {"id": "NBA_2025-26", "panel": "nba_translated_proxy", "sport": "NBA",
         "train": ["2023-24", "2024-25"], "test": "2025-26", "real_ask": False, "proxy_ask": False},
        {"id": "NCAAB_2025-26", "panel": "ncaab_hist", "sport": "NCAAB",
         "train": ["2024-25"], "test": "2025-26", "real_ask": False, "proxy_ask": True},
        {"id": "NCAAB_2026-27", "panel": "ncaab_fwd", "sport": "NCAAB",
         "train_panel": "ncaab_hist", "test_panel": "ncaab_fwd",
         "train": ["2024-25", "2025-26"], "test": "2026-27",
         "real_ask": True, "proxy_ask": False},
    ]

    results = {"study_id": "DISC-012", "seed": SEED, "B": B_BOOT,
               "ask_min": ASK_MIN, "fee_rate": FEE_RATE, "rfq_h": RFQ_H,
               "coverage": coverage, "blocks": [], "pooled": [],
               "sensitivities": {}, "multiplicity": {}}
    pred_frames = {}
    for b in blocks:
        r = evaluate_block(b, d)
        if isinstance(r, tuple):
            res, pdf = r
            results["blocks"].append(res)
            pred_frames[res["id"]] = pdf
        else:
            results["blocks"].append(r)

    # lineage / split checks
    for res in results["blocks"]:
        res.setdefault("split_check", {})
    # pooled
    nba_pdf = pd.concat([pred_frames[k] for k in ["NBA_2024-25", "NBA_2025-26"]
                         if k in pred_frames], ignore_index=True)
    nca_pdf = pd.concat([pred_frames[k] for k in ["NCAAB_2025-26", "NCAAB_2026-27"]
                         if k in pred_frames], ignore_index=True)
    if len(nba_pdf):
        results["pooled"].append(evaluate_pooled(nba_pdf, "NBA_2024-26_OOS"))
    if len(nca_pdf):
        results["pooled"].append(evaluate_pooled(nca_pdf, "NCAAB_2025-27_OOS"))

    # multiplicity families -------------------------------------------------
    primary_tests = []
    secondary_tests = []
    for res in results["blocks"]:
        for t in res.get("tests", []):
            if t["metric"] not in ("ece90", "brier"):
                continue
            if t["candidate"] == "p_shift" and t["baseline"] == "raw":
                primary_tests.append(t)
            else:
                secondary_tests.append(t)

    def apply_bh_holm(tests, fam_name):
        pv = [t["date_cluster"]["p_two_sided"] for t in tests]
        q, holm = bh_holm(pv)
        for t, qv, hv in zip(tests, q, holm):
            t[f"{fam_name}_bh_q"] = float(qv)
            t[f"{fam_name}_holm_p"] = float(hv)
        return [{"block": t.get("block", t.get("pooled")), "metric": t["metric"],
                 "candidate": t["candidate"],
                 "baseline": t["baseline"], "point": t["date_cluster"]["point"],
                 "ci95": t["date_cluster"]["ci95"],
                 "p2": t["date_cluster"]["p_two_sided"],
                 "bh_q": float(qv), "holm_p": float(hv)}
                for t, qv, hv in zip(tests, q, holm)]

    results["multiplicity"]["primary_p_shift_vs_raw"] = apply_bh_holm(primary_tests, "primary")
    results["multiplicity"]["secondary_all_contrasts"] = apply_bh_holm(secondary_tests, "secondary")
    pooled_tests = [t for p in results["pooled"] for t in p["tests"]
                    if t["metric"] in ("ece90", "brier")]
    results["multiplicity"]["pooled"] = apply_bh_holm(pooled_tests, "pooled")

    # pass gate flags ------------------------------------------------------
    blocks_pass = 0
    gate_detail = []
    for res in results["blocks"]:
        pt = [t for t in res.get("tests", [])
              if t["metric"] == "ece90" and t["candidate"] == "p_shift" and t["baseline"] == "raw"]
        bt = [t for t in res.get("tests", [])
              if t["metric"] == "brier" and t["candidate"] == "p_shift" and t["baseline"] == "raw"]
        if not pt or not bt:
            gate_detail.append({"block": res["id"], "valid": False})
            continue
        pt, bt = pt[0], bt[0]
        ece_ok = (pt["date_cluster"]["point"] > 0 and
                  pt["date_cluster"]["ci95"][0] > 0 and
                  pt["date_cluster"]["p_two_sided"] <= 0.05 and
                  pt.get("primary_bh_q", 1.0) <= 0.05)
        brier_ok = (bt["date_cluster"]["point"] > 0 and
                    bt["date_cluster"]["ci95"][0] > 0 and
                    bt["date_cluster"]["p_two_sided"] <= 0.05 and
                    bt.get("primary_bh_q", 1.0) <= 0.05)
        block_ok = bool(ece_ok and brier_ok and res.get("gate_n_days_ge_14", False))
        blocks_pass += int(block_ok)
        gate_detail.append({
            "block": res["id"], "valid": True,
            "ece_point": pt["date_cluster"]["point"],
            "ece_ci": pt["date_cluster"]["ci95"], "ece_p2": pt["date_cluster"]["p_two_sided"],
            "ece_q": pt.get("primary_bh_q"), "ece_ok": bool(ece_ok),
            "brier_point": bt["date_cluster"]["point"],
            "brier_ci": bt["date_cluster"]["ci95"], "brier_p2": bt["date_cluster"]["p_two_sided"],
            "brier_q": bt.get("primary_bh_q"), "brier_ok": bool(brier_ok),
            "n_days_ok": bool(res.get("gate_n_days_ge_14", False)),
            "block_ok": block_ok,
        })
    results["pass_gate"] = {
        "blocks_required": 3, "blocks_total": 4,
        "blocks_pass": int(blocks_pass),
        "rule": "p_shift vs raw: ΔECE90 and ΔBrier CI lower>0, p2<=0.05, primary BH q<=0.05, n_days>=14",
        "detail": gate_detail,
        "pass": bool(blocks_pass >= 3),
    }

    # sensitivities --------------------------------------------------------
    sens = {}
    # (a) NCAAB 2026-27 split Nov vs Dec (real ask)
    if "NCAAB_2026-27" in pred_frames:
        p26 = pred_frames["NCAAB_2026-27"]
        split_res = {}
        for part, mask in [("Nov", p26["date"].to_numpy() < "2026-12-01"),
                           ("Dec", p26["date"].to_numpy() >= "2026-12-01")]:
            sub = p26.loc[mask].reset_index(drop=True)
            if len(sub) == 0:
                continue
            codes, G, idx = make_boot_idx(sub["date"].astype(str).to_numpy(), seed=SEED + 20)
            y = sub["y"].to_numpy()
            r_e = boot_ece90_diff(y, sub["raw"].to_numpy(), sub["p_shift"].to_numpy(), codes, idx)
            r_b = boot_mean_diff(brier_vec(y, sub["raw"].to_numpy()) -
                                 brier_vec(y, sub["p_shift"].to_numpy()), codes, idx)
            split_res[part] = {
                "n": int(len(sub)), "dates": int(sub["date"].nunique()),
                "games": int(sub["gid"].nunique()),
                "raw_brier": float(np.mean(brier_vec(y, sub["raw"].to_numpy()))),
                "p_shift_brier": float(np.mean(brier_vec(y, sub["p_shift"].to_numpy()))),
                "raw_ece90": ece90(y, sub["raw"].to_numpy()),
                "p_shift_ece90": ece90(y, sub["p_shift"].to_numpy()),
                "ece90_diff": r_e, "brier_diff": r_b,
            }
        sens["ncaab_2026_27_split_nov_dec"] = split_res

    # (b) NCAAB provided model p (f_p_model) sensitivity blocks
    mp_blocks = [
        {"id": "NCAAB_2025-26_modelp", "panel": "ncaab_hist", "sport": "NCAAB",
         "train": ["2024-25"], "test": "2025-26", "uses_model_p": True,
         "real_ask": False, "proxy_ask": True},
        {"id": "NCAAB_2026-27_modelp", "panel": "ncaab_fwd", "sport": "NCAAB",
         "train_panel": "ncaab_hist", "test_panel": "ncaab_fwd",
         "train": ["2024-25", "2025-26"], "test": "2026-27",
         "uses_model_p": True, "real_ask": True, "proxy_ask": False},
    ]
    mp_out = []
    for b in mp_blocks:
        r = evaluate_block(b, d)
        if isinstance(r, tuple):
            res, _ = r
        else:
            res = r
        mp_out.append(res)
    sens["ncaab_model_p"] = mp_out

    # (c) NBA Dec-2026 real-ask sensitivity (13 dates < 15 gate)
    nba_fwd_block = {
        "id": "NBA_2026-27_Dec_fwd", "panel": "nba_fwd_dec", "sport": "NBA",
        "train_panel": "nba_translated_proxy", "test_panel": "nba_fwd_dec",
        "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27",
        "real_ask": True, "proxy_ask": False,
    }
    r = evaluate_block(nba_fwd_block, d)
    sens["nba_2026_27_dec_fwd"] = r[0] if isinstance(r, tuple) else r
    results["sensitivities"] = sens

    # write compact result
    out_path = OUT_DIR / "result.json"
    out_path.write_text(json.dumps(results, indent=1, default=float))
    print("WROTE", out_path, out_path.stat().st_size)
    # concise stdout summary
    for res in results["blocks"]:
        if "error" in res:
            print(res["id"], "ERROR", res["error"])
            continue
        m = res["metrics"]["raw"]
        ms = res["metrics"]["p_shift"]
        print(f"{res['id']}: n={res['n_test']} dates={res['test_dates']} lam={res['lambda_logloss']:.4f} "
              f"raw_ece90={m['ece90']:.5f} shift_ece90={ms['ece90']:.5f} "
              f"raw_brier={m['brier']:.5f} shift_brier={ms['brier']:.5f}")
    print("PASS", json.dumps(results["pass_gate"], default=float))


if __name__ == "__main__":
    main()
