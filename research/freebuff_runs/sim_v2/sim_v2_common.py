#!/usr/bin/env python3
"""Shared metrics, fees, ROI, safety-cushion and percentile-calibration helpers for V2 simulators.

All asks used in ROI cells are real side-specific Kalshi asks (never synthetic translated_main_fair).
Kalshi taker fee: ceil(0.07 * P * (1-P) * 100) / 100 dollars per contract.
"""
import json
import math
import os
import numpy as np
import pandas as pd


def log(*a):
    print("[sim_v2]", *a, flush=True)


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def auc_score(y, score):
    y = np.asarray(y, dtype=float)
    score = np.asarray(score, dtype=float)
    m = np.isfinite(y) & np.isfinite(score)
    y = y[m]
    score = score[m]
    n1 = (y == 1).sum()
    n0 = (y == 0).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    order = np.argsort(score, kind="mergesort")
    s = score[order]
    ranks = np.empty(len(s), dtype=float)
    ranks[order] = np.arange(1, len(s) + 1, dtype=float)
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        if j > i:
            avg = 0.5 * (i + 1 + j + 1)
            ranks[order[i:j + 1]] = avg
        i = j + 1
    r1 = ranks[y == 1].sum()
    return float((r1 - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def calib_metrics(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    m = np.isfinite(y) & np.isfinite(p)
    y = y[m]
    p = p[m]
    if len(y) == 0:
        return {"n": 0}
    p = np.clip(p, 1e-6, 1 - 1e-6)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    bins = np.linspace(0, 1, 11)
    ece = 0.0
    for i in range(10):
        lo, hi = bins[i], bins[i + 1]
        mask = (p >= lo) & (p < hi if i < 9 else p <= hi)
        if mask.sum() > 0:
            ece += mask.mean() * abs(p[mask].mean() - y[mask].mean())
    out = {
        "n": int(len(y)),
        "mean_p": float(p.mean()),
        "hit_rate": float(y.mean()),
        "brier": brier,
        "logloss": ll,
        "ece": float(ece),
        "auc": auc_score(y, p),
        "brier_skill_vs_0.5": float(1.0 - brier / 0.25),
    }

    def band(lo, hi):
        mask = (p >= lo) if hi is None else ((p >= lo) & (p < hi))
        if mask.sum() == 0:
            return {"n": 0}
        yy = y[mask]
        pp = p[mask]
        return {
            "n": int(mask.sum()),
            "mean_p": float(pp.mean()),
            "hit_rate": float(yy.mean()),
            "gap": float(yy.mean() - pp.mean()),
            "brier": float(np.mean((pp - yy) ** 2)),
        }

    out["floor_85_95"] = band(0.85, 0.95)
    out["floor_95p"] = band(0.95, None)
    out["floor_85p"] = band(0.85, None)
    return out


def date_boot_roi(dates, profit, cost, n_boot=500, seed=12345):
    dates = np.asarray(dates)
    ud = np.unique(dates)
    if len(ud) < 3:
        return [float("nan"), float("nan")], float("nan")
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"d": dates, "p": profit, "c": cost})
    agg = df.groupby("d")[["p", "c"]].sum()
    P = agg["p"].to_numpy()
    C = agg["c"].to_numpy()
    idx = rng.integers(0, len(P), size=(n_boot, len(P)))
    roi = P[idx].sum(1) / np.maximum(C[idx].sum(1), 1e-9)
    ci = [float(np.quantile(roi, 0.025)), float(np.quantile(roi, 0.975))]
    per_date_roi = P / np.maximum(C, 1e-9)
    se = per_date_roi.std(ddof=1) / math.sqrt(len(per_date_roi)) if len(per_date_roi) > 1 else float("nan")
    if se and np.isfinite(se) and se > 0:
        z = np.mean(per_date_roi) / se
        pv = float(math.erfc(abs(z) / math.sqrt(2.0)))
    else:
        pv = float("nan")
    return ci, pv


def roi_cells(df, prob_col, ask_col="ask", hit_col="hit", date_col="game_date_pt",
              edges=(0.02, 0.04, 0.07, 0.10), p_bands=((0.0, 1.01), (0.85, 0.95), (0.95, 1.01)),
              label="", min_n=25):
    """Taker ROI at real side asks after Kalshi ceil fee. Returns compact cells."""
    d = df.copy()
    for c in (prob_col, ask_col, hit_col):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[np.isfinite(d[prob_col]) & np.isfinite(d[ask_col]) & np.isfinite(d[hit_col])]
    d = d[(d[ask_col] > 0.001) & (d[ask_col] < 0.999)]
    cells = []
    if len(d) == 0:
        return cells
    p = d[prob_col].to_numpy(dtype=float)
    ask = d[ask_col].to_numpy(dtype=float)
    hit = d[hit_col].to_numpy(dtype=float)
    fee = fee_taker(ask)
    cost = ask + fee
    profit = hit - cost
    dates = d[date_col].astype(str).to_numpy()
    for lo, hi in p_bands:
        for edge in edges:
            mask = (p >= lo) & (p < hi) & ((p - ask) >= edge)
            n = int(mask.sum())
            if n < min_n:
                continue
            pp = p[mask]
            cc = cost[mask]
            pr = profit[mask]
            aa = ask[mask]
            ci, pv = date_boot_roi(dates[mask], pr, cc, n_boot=400)
            cells.append({
                "label": label, "p_lo": lo, "p_hi": hi, "edge": edge, "n": n,
                "n_dates": int(len(np.unique(dates[mask]))),
                "mean_p": float(pp.mean()), "ask": float(aa.mean()),
                "mean_cost": float(cc.mean()), "hit_rate": float(hit[mask].mean()),
                "edge_realized": float(hit[mask].mean() - aa.mean() - fee[mask].mean()),
                "roi": float(pr.sum() / cc.sum()), "roi_ci95": ci, "p_value": pv,
            })
    return cells


def bh_qvalues(cells, pkey="p_value", qkey="q_value"):
    pv = np.array([c.get(pkey, np.nan) for c in cells], dtype=float)
    ok = np.isfinite(pv)
    q = np.full(len(cells), np.nan)
    if ok.sum() == 0:
        return cells
    idx = np.where(ok)[0]
    order = idx[np.argsort(pv[idx])]
    m = len(order)
    qs = np.empty(m)
    prev = 1.0
    for k in range(m - 1, -1, -1):
        i = order[k]
        val = pv[i] * m / (k + 1)
        prev = min(prev, val)
        qs[k] = min(prev, 1.0)
    for k, i in enumerate(order):
        cells[i][qkey] = float(qs[k])
    return cells


def save_json(obj, path):
    def conv(x):
        if isinstance(x, dict):
            return {str(k): conv(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [conv(v) for v in x]
        if isinstance(x, (np.floating,)):
            return float(x)
        if isinstance(x, (np.integer,)):
            return int(x)
        if isinstance(x, (np.bool_,)):
            return bool(x)
        if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
            return None
        return x

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(conv(obj), f, indent=1, default=str)


def parse_team_suffix(suffix, codes):
    """Parse ticker suffix like UTA9 / LAR8 / TIE. Returns (code or 'TIE' or None, digits or None)."""
    s = str(suffix).strip().upper()
    if s == "TIE":
        return "TIE", None
    codes = sorted({str(c).upper() for c in codes if c is not None and str(c) != ""}, key=len, reverse=True)
    for c in codes:
        if s.startswith(c):
            rest = s[len(c):]
            if rest == "":
                return c, None
            if rest.isdigit():
                return c, int(rest)
    return None, None


def quantile_coverage(actual, sim_quantiles):
    """sim_quantiles: dict p -> predicted quantile value. Returns coverage per percentile and calibration error."""
    a = np.asarray(actual, dtype=float)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return {}
    out = {}
    for p, qv in sim_quantiles.items():
        if qv is None or not np.isfinite(qv):
            continue
        emp = float(np.mean(a <= qv))
        out[f"p{int(round(p * 100))}"] = {
            "sim_q": float(qv),
            "empirical_coverage": emp,
            "coverage_error": float(emp - p),
            "calibration_error": float(abs(emp - p)),
        }
    return out


def safety_cushion(actual, threshold, sigma, side):
    """Signed margin of safety for the bought side, normalized by sigma.

    side='over'/'yes_floor' means the leg needs actual > threshold; 'under'/'no_ceiling' needs actual < threshold.
    Positive cushion = cleared; negative = failed.
    """
    a = np.asarray(actual, dtype=float)
    t = np.asarray(threshold, dtype=float)
    s = np.maximum(np.asarray(sigma, dtype=float), 1e-6)
    raw = (a - t) if side in ("over", "yes", "yes_floor", "home", "away") else (t - a)
    return raw / s


def barely_hit_flag(actual, threshold, sigma, side, hit, rel_cushion=0.20, raw_slack=0.51):
    """Flag winning legs that cleared by a razor-thin margin.

    A win is 'barely hit' if signed raw margin <= raw_slack (e.g. landing on the line)
    OR normalized cushion <= rel_cushion sigma.
    """
    a = np.asarray(actual, dtype=float)
    t = np.asarray(threshold, dtype=float)
    s = np.maximum(np.asarray(sigma, dtype=float), 1e-6)
    if side in ("over", "yes", "yes_floor", "home", "away"):
        raw = a - t
    else:
        raw = t - a
    hit = np.asarray(hit, dtype=float)
    return (hit > 0.5) & ((raw <= raw_slack) | ((raw / s) <= rel_cushion))


def add_pair(acc, fam, actual_joint, sim_joint, sim_ind, mkt_ind):
    r = acc.setdefault(fam, {"n": 0, "actual": 0.0, "sim": 0.0, "sim_ind": 0.0, "mkt_ind": 0.0})
    r["n"] += 1
    r["actual"] += float(actual_joint)
    r["sim"] += float(sim_joint)
    r["sim_ind"] += float(sim_ind)
    r["mkt_ind"] += float(mkt_ind)


def pair_summary(acc):
    out = {}
    for fam, r in acc.items():
        if r["n"] == 0:
            continue
        n = r["n"]
        out[fam] = {
            "n_pairs": n,
            "actual_joint": r["actual"] / n,
            "sim_joint": r["sim"] / n,
            "sim_independent": r["sim_ind"] / n,
            "market_independent": r["mkt_ind"] / n,
            "sim_lift_vs_indep": (r["sim"] / n) / max(r["sim_ind"] / n, 1e-9),
            "actual_lift_vs_market": (r["actual"] / n) / max(r["mkt_ind"] / n, 1e-9),
        }
    return out


def mean_sd_bias(pred, actual):
    p = np.asarray(pred, dtype=float)
    a = np.asarray(actual, dtype=float)
    m = np.isfinite(p) & np.isfinite(a)
    p = p[m]
    a = a[m]
    if len(p) == 0:
        return {"n": 0}
    err = p - a
    return {
        "n": int(len(p)),
        "pred_mean": float(p.mean()),
        "actual_mean": float(a.mean()),
        "bias": float(err.mean()),
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "corr": float(np.corrcoef(p, a)[0, 1]) if len(p) > 2 and p.std() > 0 and a.std() > 0 else float("nan"),
    }
