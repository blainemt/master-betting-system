#!/usr/bin/env python3
"""XRES-040 walk-forward evaluation, maker-fill audit, frozen eval, report.

Research only. Read-only inputs; writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
WORK = HERE / "xres040_work"
STEM = "xres040_clob_microprice_kyle_lambda_entry_gate"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
EVAL_DIR = WORK / "eval"
TMP_DIR = WORK / "tmp"
PANEL = WORK / "panel_entries.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

sys.path.insert(0, str(HERE))
import maker_fill_simulator as MS  # noqa: E402

SEED = 402026
B_BOOT = 1000
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
STAKE_FRAC = 0.01
ET = "America/New_York"
T0 = time.time()


def log(msg):
    print(f"[XRES-040 {time.time() - T0:6.1f}s] {msg}", flush=True)


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def bh_holm(pvals):
    items = [(k, float(p)) for k, p in pvals.items() if p is not None and np.isfinite(p)]
    m = len(items)
    order = sorted(items, key=lambda z: z[1])
    q_bh, p_holm = {}, {}
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        k, p = order[rank]
        q = min(prev, p * m / (rank + 1))
        q_bh[k] = float(min(1.0, q))
        prev = q
    run = 0.0
    for rank, (k, p) in enumerate(order):
        adj = min(1.0, p * (m - rank))
        run = max(run, adj)
        p_holm[k] = float(run)
    return {k: {"p": p, "q_bh": q_bh[k], "p_holm": p_holm[k]} for k, p in items}


def fold_of(dates):
    s = pd.Series(dates).astype(str)
    out = np.full(len(s), "other", dtype=object)
    out[(s >= "2026-12-03") & (s <= "2026-12-10")] = "F1"
    out[(s >= "2026-12-11") & (s <= "2026-12-17")] = "F2"
    out[(s >= "2026-12-18") & (s <= "2026-12-25")] = "F3"
    return out


def t_stat(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return None
    sd = v.std(ddof=1)
    if sd <= 0:
        return None
    return float(v.mean() / (sd / math.sqrt(len(v))))


def cluster_t(vals, clusters):
    vals = np.asarray(vals, float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    clusters = np.asarray(clusters)[ok]
    n = len(vals)
    if n < 2:
        return None, None
    mean = vals.mean()
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return float(vals.std(ddof=1) > 0 and mean / (vals.std(ddof=1) / math.sqrt(n)) or 0.0), C
    S = np.bincount(codes, weights=vals)
    Ng = np.bincount(codes)
    var_mean = (C / (C - 1.0)) * np.sum((S - mean * Ng) ** 2) / (n * n)
    if var_mean <= 0:
        return None, C
    return float(mean / math.sqrt(var_mean)), int(C)


def boot_delta(profit, cost, mask, clusters, B, seed):
    """Cluster-bootstrap ROI(variant)-ROI(base) and ROI(variant)<=0 p."""
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    mask = np.asarray(mask, bool).astype(float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return {"ci_delta": [None, None], "p_delta_le0": None,
                "ci_roi_var": [None, None], "p_roi_le0": None, "n_clusters": C}
    pb = np.bincount(codes, weights=profit)
    cb = np.bincount(codes, weights=cost)
    pv = np.bincount(codes, weights=profit * mask)
    cv = np.bincount(codes, weights=cost * mask)
    rng = np.random.default_rng(seed)
    deltas, rois = [], []
    step = 200
    for s in range(0, B, step):
        b = min(step, B - s)
        idx = rng.integers(0, C, size=(b, C))
        Pb = pb[idx].sum(1); Cb = cb[idx].sum(1)
        Pv = pv[idx].sum(1); Cv = cv[idx].sum(1)
        rb = np.where(Cb > 1e-12, Pb / np.maximum(Cb, 1e-12), np.nan)
        rv = np.where(Cv > 1e-12, Pv / np.maximum(Cv, 1e-12), np.nan)
        deltas.append(rv - rb)
        rois.append(rv)
    deltas = np.concatenate(deltas)
    rois = np.concatenate(rois)
    d = deltas[np.isfinite(deltas)]
    r = rois[np.isfinite(rois)]
    return {
        "ci_delta": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))] if len(d) else [None, None],
        "p_delta_le0": float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)) if len(d) else None,
        "ci_roi_var": [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))] if len(r) else [None, None],
        "p_roi_le0": float((np.sum(r <= 0.0) + 1.0) / (len(r) + 1.0)) if len(r) else None,
        "n_clusters": int(C),
    }


def wealth_stats(profit, cost, ts, f=STAKE_FRAC):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    ok = cost > 1e-12
    if ok.sum() == 0:
        return {"n_trades": 0, "log_growth": 0.0, "max_drawdown": 0.0, "end_wealth": 1.0}
    p = profit[ok]
    c = cost[ok]
    t = np.asarray(ts)[ok]
    order = np.argsort(t)
    p, c = p[order], c[order]
    r = p / c
    W = 1.0
    peak = 1.0
    mdd = 0.0
    for x in r:
        W *= (1.0 + f * x)
        if W > peak:
            peak = W
        dd = 1.0 - W / peak if peak > 0 else 0.0
        if dd > mdd:
            mdd = dd
    return {"n_trades": int(ok.sum()), "log_growth": float(math.log(max(W, 1e-12))),
            "max_drawdown": float(mdd), "end_wealth": float(W)}


def prepare_arrays(df):
    """Add execution cost/profit columns and key markouts (causal)."""
    d = df.copy()
    hit = d["hit"].to_numpy(float)
    bid = d["bid"].to_numpy(float)
    ask = d["ask"].to_numpy(float)
    # taker at ask
    d["cost_ta"] = ask + fee_ceil(ask, TAKER_RATE)
    d["profit_ta"] = hit - d["cost_ta"].to_numpy(float)
    # taker at L2 VWAP proxy ($25 primary) and $5/$100/$250 sensitivity
    for S in [5, 25, 100, 250]:
        v = d[f"vwap_{S}"].to_numpy(float)
        c = v + fee_ceil(v, TAKER_RATE)
        d[f"cost_tv{S}"] = c
        d[f"profit_tv{S}"] = hit - c
    # taker at conservative VWAP ($25, decay 0.5)
    vc = d["vwap_25_cons"].to_numpy(float)
    cc = vc + fee_ceil(vc, TAKER_RATE)
    d["cost_tv25_cons"] = cc
    d["profit_tv25_cons"] = hit - cc
    # maker at bid (strict future min ask <= bid) and bid+1c passive
    known = d["future_min_ask"].notna().to_numpy()
    fma = d["future_min_ask"].to_numpy(float)
    L = bid.copy()
    fill = known & (fma <= L + 1e-9)
    fee_m = fee_ceil(L, MAKER_RATE)
    cost_m = L + fee_m
    d["maker_known"] = known
    d["fill_bid"] = fill.astype(int)
    d["cost_mb"] = np.where(fill, cost_m, 0.0)
    d["profit_mb"] = np.where(fill, hit - cost_m, 0.0)
    d["fill1c"] = (known & (fma <= np.minimum(bid + 0.01, ask - 0.01) + 1e-9)).astype(int)
    L1 = np.minimum(bid + 0.01, ask - 0.01)
    cost_m1 = L1 + fee_ceil(L1, MAKER_RATE)
    fill1 = d["fill1c"].to_numpy(int) == 1
    d["cost_m1c"] = np.where(fill1, cost_m1, 0.0)
    d["profit_m1c"] = np.where(fill1, hit - cost_m1, 0.0)
    # markouts in cents
    mid = d["mid"].to_numpy(float)
    for h, col in [(30, "mid_30m"), (60, "mid_60m"), ("close", "mid_close")]:
        mh = d[col].to_numpy(float)
        d[f"mo_{h}_mid_c"] = (mh - mid) * 100.0
        d[f"mo_{h}_bid_c"] = (mh - bid) * 100.0
        d[f"mo_{h}_ask_c"] = (mh - ask) * 100.0
    d["gap30_min"] = (pd.to_datetime(d["ts_30m"], utc=True) - pd.to_datetime(d["ts"], utc=True)).dt.total_seconds() / 60.0
    return d


def eval_selected(d, mask, mode):
    """Metrics for a selected boolean mask over candidate rows d."""
    mask = np.asarray(mask, bool)
    n_cand = len(d)
    n_sel = int(mask.sum())
    base = {"n_candidates": n_cand, "n_selected": n_sel,
            "retention": float(n_sel / n_cand) if n_cand else None}
    if n_sel == 0:
        base.update({"empty": True})
        return base
    hit = d["hit"].to_numpy(float)
    ts = d["ts"].to_numpy()
    out = dict(base)
    if mode in ("taker_ask", "taker_vwap25", "taker_vwap5", "taker_vwap100",
                "taker_vwap250", "taker_vwap25_cons"):
        if mode == "taker_ask":
            cost = d["cost_ta"].to_numpy(float); profit = d["profit_ta"].to_numpy(float)
            px = d["ask"].to_numpy(float)
        elif mode == "taker_vwap25_cons":
            cost = d["cost_tv25_cons"].to_numpy(float); profit = d["profit_tv25_cons"].to_numpy(float)
            px = d["vwap_25_cons"].to_numpy(float)
        else:
            S = mode.replace("taker_vwap", "")
            cost = d[f"cost_tv{S}"].to_numpy(float); profit = d[f"profit_tv{S}"].to_numpy(float)
            px = d[f"vwap_{S}"].to_numpy(float)
        c = cost[mask]; p = profit[mask]; y = hit[mask]
        tbl_g, cg = cluster_t(p, d["gid"].to_numpy()[mask])
        tbl_d, cd = cluster_t(p, d["slate_et"].to_numpy()[mask])
        out.update({
            "n_exec": int(n_sel),
            "hit_rate": float(y.mean()),
            "mean_price": float(np.nanmean(px[mask])),
            "mean_cost": float(np.nanmean(c)),
            "net_cents_per_contract": float(np.mean(p) * 100.0),
            "roi": float(np.sum(p) / np.sum(c)) if np.sum(c) > 0 else None,
            "t_row": t_stat(p),
            "t_gid": tbl_g, "t_date": tbl_d,
            "n_gid": cg, "n_date": cd,
            "markout30_mid_c": float(np.nanmean(d["mo_30_mid_c"].to_numpy()[mask])),
            "markout60_mid_c": float(np.nanmean(d["mo_60_mid_c"].to_numpy()[mask])),
            "markout_close_mid_c": float(np.nanmean(d["mo_close_mid_c"].to_numpy()[mask])),
            "wealth": wealth_stats(p, c, ts[mask]),
        })
    elif mode in ("maker_bid", "maker_bid1c"):
        known = d["maker_known"].to_numpy(bool)
        if mode == "maker_bid":
            fill = d["fill_bid"].to_numpy(int) == 1
            cost_all = np.where(fill, d["cost_mb"].to_numpy(float), 0.0)
            profit_all = np.where(fill, d["profit_mb"].to_numpy(float), 0.0)
            limit = d["bid"].to_numpy(float)
        else:
            fill = d["fill1c"].to_numpy(int) == 1
            cost_all = np.where(fill, d["cost_m1c"].to_numpy(float), 0.0)
            profit_all = np.where(fill, d["profit_m1c"].to_numpy(float), 0.0)
            limit = np.minimum(d["bid"].to_numpy(float) + 0.01, d["ask"].to_numpy(float) - 0.01)
        sel_known = mask & known
        nk = int(sel_known.sum())
        fills = sel_known & fill
        nf = int(fills.sum())
        unf = sel_known & ~fill
        y_all = float(hit[sel_known].mean()) if nk else None
        y_fill = float(hit[fills].mean()) if nf else None
        y_unf = float(hit[unf].mean()) if int(unf.sum()) else None
        pnl_f = profit_all[fills]
        cost_f = cost_all[fills]
        mo30_fill = float(np.nanmean((d["mid_30m"].to_numpy(float)[fills] - limit[fills]) * 100.0)) if nf else None
        mo30_unf = float(np.nanmean((d["mid_30m"].to_numpy(float)[unf] - limit[unf]) * 100.0)) if int(unf.sum()) else None
        mo60_fill = float(np.nanmean((d["mid_60m"].to_numpy(float)[fills] - limit[fills]) * 100.0)) if nf else None
        mo60_unf = float(np.nanmean((d["mid_60m"].to_numpy(float)[unf] - limit[unf]) * 100.0)) if int(unf.sum()) else None
        tg, cg = cluster_t(pnl_f, d["gid"].to_numpy()[fills]) if nf else (None, None)
        td, cd = cluster_t(pnl_f, d["slate_et"].to_numpy()[fills]) if nf else (None, None)
        tug, _ = cluster_t(profit_all[sel_known], d["gid"].to_numpy()[sel_known]) if nk else (None, None)
        tud, _ = cluster_t(profit_all[sel_known], d["slate_et"].to_numpy()[sel_known]) if nk else (None, None)
        out.update({
            "n_known": nk, "n_fills": nf,
            "fill_rate": float(nf / nk) if nk else None,
            "hit_all": y_all, "hit_fill": y_fill, "hit_unfilled": y_unf,
            "adverse_hit_vs_all_pp": float((y_fill - y_all) * 100.0) if y_fill is not None and y_all is not None else None,
            "adverse_hit_vs_unfilled_pp": float((y_fill - y_unf) * 100.0) if y_fill is not None and y_unf is not None else None,
            "roi_fill": float(np.sum(pnl_f) / np.sum(cost_f)) if np.sum(cost_f) > 0 else None,
            "net_cents_fill": float(np.mean(pnl_f) * 100.0) if nf else None,
            "uncond_ev_cents_per_entry": float(np.mean(profit_all[sel_known]) * 100.0) if nk else None,
            "t_fill_row": t_stat(pnl_f),
            "t_fill_gid": tg, "t_fill_date": td,
            "t_uncond_gid": tug, "t_uncond_date": tud,
            "n_fill_gid": cg, "n_fill_date": cd,
            "markout30_fill_c": mo30_fill,
            "markout30_unfilled_c": mo30_unf,
            "adverse_markout30_c": float(mo30_fill - mo30_unf) if mo30_fill is not None and mo30_unf is not None else None,
            "markout60_fill_c": mo60_fill,
            "markout60_unfilled_c": mo60_unf,
            "adverse_markout60_c": float(mo60_fill - mo60_unf) if mo60_fill is not None and mo60_unf is not None else None,
            "wealth": wealth_stats(pnl_f, cost_f, ts[fills]) if nf else {"n_trades": 0, "log_growth": 0.0, "max_drawdown": 0.0, "end_wealth": 1.0},
        })
    return out


def build_masks(d, lam_thresh, regime):
    """Variant gates over candidate (model-positive) rows d."""
    hit = d["hit"].to_numpy(float)
    lam = d["kyle_lambda"].to_numpy(float)
    r2 = d["kyle_r2"].to_numpy(float)
    fragile = np.isfinite(lam) & np.isfinite(r2) & (lam > lam_thresh) & (r2 > 0.15)
    depth_pull = d["depth_pull"].to_numpy(float) == 1
    burst = d["burst_flag"].to_numpy(float) == 1
    veto = fragile | depth_pull | burst
    veto_core = fragile | depth_pull
    v1 = d["g_v1"].to_numpy(int) == 1
    v2 = d["g_v2_25"].to_numpy(int) == 1
    base = np.ones(len(d), dtype=bool)
    masks = {
        "B0_baseline": base,
        "V1_microprice_gate": base & v1,
        "V2_l2_vwap_net_gate": base & v2,
        "V3_lambda_depthpull_veto": base & ~veto,
        "V4_combined": base & v1 & v2 & ~veto,
        "V4_core_no_burst": base & v1 & v2 & ~veto_core,
        "S_V2_5": base & (d["g_v2_5"].to_numpy(int) == 1),
        "S_V2_100": base & (d["g_v2_100"].to_numpy(int) == 1),
        "S_V2_250": base & (d["g_v2_250"].to_numpy(int) == 1),
    }
    gate_info = {
        "fragile_lambda_rate": float(fragile.mean()),
        "depth_pull_rate": float(depth_pull.mean()),
        "burst_rate": float(burst.mean()),
        "veto_rate": float(veto.mean()),
        "veto_core_rate": float(veto_core.mean()),
        "v1_rate": float(v1.mean()),
        "v2_rate": float(v2.mean()),
    }
    return masks, gate_info


def shadow_audit():
    log("running maker_fill_simulator shadow sim audit ...")
    s = MS.standardize_shadow_cache(str(SHADOW_SIM))
    # recompute ET slate_date from tip_ts (UTC epoch seconds)
    s["slate_date_et"] = pd.to_datetime(s["tip_ts"], unit="s", utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    n_diff = int((s["slate_date_et"] != s["slate_date"].astype(str)).sum())
    s["slate_date"] = s["slate_date_et"]
    s["gid"] = s["gid"].astype(str)
    for c in ["bid", "ask", "spread", "hit", "model_p", "future_min_ask", "L_bid", "L_1c"]:
        s[c] = pd.to_numeric(s[c], errors="coerce")
    bands = [
        ("ALL", 0.0, 1.0001),
        ("<15c", 0.0, 0.15),
        ("15-40c", 0.15, 0.40),
        ("40-70c", 0.40, 0.70),
        (">70c", 0.70, 1.0001),
    ]
    res = {"n_rows": int(len(s)), "n_et_dates": int(s["slate_date"].nunique()),
           "et_dates": sorted(s["slate_date"].unique().tolist()),
           "slate_date_recomputed_diff_rows": n_diff,
           "coverage_gate_15plus": bool(s["slate_date"].nunique() >= 15),
           "cells": {}}
    for bname, lo, hi in bands:
        sub = s[(s["ask"] >= lo) & (s["ask"] < hi)]
        cell = {}
        for policy, lcol, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            if len(sub) == 0:
                cell[policy] = None
                continue
            st = MS.cell_stats(sub, lcol, fcol, B=500, seed=SEED + 7, rate=MS.FEE_MAKER_RATE, include_date=True)
            pt = st["point"]
            cg = st.get("ci_gid", {})
            cd = st.get("ci_date", {})
            cell[policy] = {
                "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                "fill_rate": pt.get("fill_rate"),
                "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"), "y_unfilled": pt.get("y_unfilled"),
                "adverse_vs_all_pp": (pt.get("adverse_vs_all") * 100.0) if pt.get("adverse_vs_all") is not None else None,
                "adverse_vs_unfilled_pp": (pt.get("adverse_vs_unfilled") * 100.0) if pt.get("adverse_vs_unfilled") is not None else None,
                "adverse_vs_all_pp_ci_gid": [cg.get("adverse_vs_all", [None, None])[0] * 100.0 if cg.get("adverse_vs_all") and cg["adverse_vs_all"][0] is not None else None,
                                             cg.get("adverse_vs_all", [None, None])[1] * 100.0 if cg.get("adverse_vs_all") and cg["adverse_vs_all"][1] is not None else None],
                "adverse_vs_all_pp_ci_date": [cd.get("adverse_vs_all", [None, None])[0] * 100.0 if cd.get("adverse_vs_all") and cd["adverse_vs_all"][0] is not None else None,
                                              cd.get("adverse_vs_all", [None, None])[1] * 100.0 if cd.get("adverse_vs_all") and cd["adverse_vs_all"][1] is not None else None],
                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                "roi_uncond_ceil": pt.get("roi_uncond_ceil"),
                "roi_fill_ci_gid": [_safe(cg.get("roi_fill_ceil", [None, None])[0]), _safe(cg.get("roi_fill_ceil", [None, None])[1])],
                "roi_fill_ci_date": [_safe(cd.get("roi_fill_ceil", [None, None])[0]), _safe(cd.get("roi_fill_ceil", [None, None])[1])],
            }
        res["cells"][bname] = cell
    return res


def _safe(v):
    try:
        return float(v)
    except Exception:
        return None


def run_frozen_eval(name, d, status="discard"):
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    preds = TMP_DIR / f"_xres040_{name}_preds.csv"
    outp = EVAL_DIR / f"{name}.eval.json"
    tmp = pd.DataFrame({
        "outcome": d["hit"].to_numpy(int),
        "date": d["slate_et"].astype(str).to_numpy(),
        "gid": d["gid"].astype(str).to_numpy(),
        "p_market": np.clip(d["ask"].to_numpy(float), 0.001, 0.999),
        "p_model": np.clip(d["p_model_side"].to_numpy(float), 0.001, 0.999),
        "split": "test",
    })
    tmp.to_csv(preds, index=False)
    cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(preds),
           "--study-id", "XRES-040", "--variant-id", f"XRES040_{name}",
           "--family", "XRES040_KALSHI_CLOB_MICRO", "--status", status,
           "--liquidity", "taker", "--fee-series", "standard",
           "--bootstrap", str(B_BOOT), "--out", str(outp), "--no-log",
           "--note", f"XRES-040 OOS pregame_gt30 taker ask {name}"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return {"status": "error", "stderr": r.stderr[-500:]}
    with open(outp) as fh:
        res = json.load(fh)
    m = res.get("metrics", {})
    keep = ["n", "hit_rate", "brier", "log_loss", "ece_10bin", "roi_pre_fee",
            "roi_post_fee", "roi_post_fee_boot95_row", "roi_post_fee_boot95_cluster",
            "p_value_roi_post_fee_le0", "p_value_roi_post_fee_le0_row",
            "n_clusters", "cluster_col"]
    out = {k: m.get(k) for k in keep if k in m}
    out["status"] = "ok"
    return out, tmp


def blind_check(preds_df, claim):
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    pp = TMP_DIR / "_xres040_blind_preds.csv"
    cp = TMP_DIR / "_xres040_blind_claim.json"
    preds_df[["outcome", "date", "gid", "p_market", "p_model", "split"]].to_csv(pp, index=False)
    with open(cp, "w") as fh:
        json.dump({"headline_claim": claim}, fh, indent=2)
    cmd = [sys.executable, str(BLIND), "--preds", str(pp), "--claimed", str(cp),
           "--claims-path", "headline_claim", "--bootstrap", str(B_BOOT)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = {"result": "PROMOTE_OK" if r.returncode == 0 else "PROMOTE_BLOCKED",
           "exit_code": int(r.returncode),
           "stdout_tail": r.stdout[-400:], "stderr_tail": r.stderr[-400:]}
    for p in [pp, cp]:
        try:
            p.unlink()
        except OSError:
            pass
    return out


def main():
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    log("loading entries ...")
    ent = pd.read_parquet(PANEL)
    ent["ts"] = pd.to_datetime(ent["ts"], utc=True)
    ent["ts_30m"] = pd.to_datetime(ent["ts_30m"], utc=True)
    ent["fold"] = fold_of(ent["slate_et"])
    ent = prepare_arrays(ent)

    build = json.load(open(WORK / "build_summary.json"))
    tape = json.load(open(WORK / "tape_summary.json"))

    # live inventory from joined_ladder (read small jsonl)
    import glob
    live_files = sorted(glob.glob(str(ROOT / "research/live_game/capture/joined_ladder/batches_*.jsonl")))
    live_dates, live_batches, live_rungs, live_with_sizes = set(), 0, 0, 0
    for f in live_files:
        live_dates.add(f.split("batches_")[1][:10])
        for line in open(f):
            try:
                j = json.loads(line)
            except Exception:
                continue
            live_batches += 1
            rr = j.get("rungs") or []
            live_rungs += len(rr)
            live_with_sizes += sum(1 for r in rr if "yes_bid_size" in r)
    live_inventory = {
        "joined_ladder_dates": sorted(live_dates),
        "n_dates": len(live_dates),
        "n_batches": live_batches,
        "n_rungs": live_rungs,
        "rungs_with_sizes": live_with_sizes,
        "raw_quote_archive_nonpregame_rows": 0,
        "status": "NOT_ESTIMABLE",
        "reason": "quote_time_log is pregame-only (0 live rows); joined live ladder rungs (5 dates) carry no bid/ask sizes and no model_p, so live L2 microprice/Kyle/depth-pull entry gate cannot be estimated.",
    }

    # lambda p85 thresholds by regime and fold
    # candidate universe: model_p not null and model_p > mid
    ent["in_cand"] = (ent["model_p"].notna() & (ent["model_pos_mid"] == 1)).astype(int)
    log(f"total entries={len(ent):,}, candidate model-positive={int(ent['in_cand'].sum()):,}")

    def lam_p85(df, min_n=20):
        v = pd.to_numeric(df["kyle_lambda"], errors="coerce").to_numpy(float)
        v = v[np.isfinite(v)]
        if len(v) < min_n:
            return None, int(len(v))
        return float(np.percentile(v, 85)), int(len(v))

    regimes = ["pregame_gt30", "late_pregame_0_30"]
    folds = ["F1", "F2", "F3"]
    variants = ["B0_baseline", "V1_microprice_gate", "V2_l2_vwap_net_gate",
                "V3_lambda_depthpull_veto", "V4_combined", "V4_core_no_burst"]
    sens = ["S_V2_5", "S_V2_100", "S_V2_250"]
    modes = ["taker_ask", "taker_vwap25", "maker_bid"]

    fold_defs = {
        "F1": {"train": []},
        "F2": {"train": ["F1"]},
        "F3": {"train": ["F1", "F2"]},
    }

    results = {"by_regime": {}, "thresholds": {}, "multiplicity_tests": {}}
    oos_store = {}

    for regime in regimes:
        log(f"evaluating regime {regime} ...")
        reg_all = ent[(ent["regime"] == regime) & (ent["in_cand"] == 1)].copy()
        results["by_regime"][regime] = {"folds": {}, "pooled_oos": {}}
        results["thresholds"][regime] = {}
        # thresholds
        for f in folds:
            train_names = fold_defs[f]["train"] if f != "F1" else ["F1"]
            train_df = reg_all[reg_all["fold"].isin(train_names)]
            th, nlam = lam_p85(train_df)
            # for F1 descriptive, use F1 as its own reference train
            results["thresholds"][regime][f] = {
                "train_folds": train_names, "lambda_p85": th,
                "n_train_lambda": nlam, "r2_threshold": 0.15,
            }
        for f in folds:
            df_f = reg_all[reg_all["fold"] == f].copy()
            if len(df_f) == 0:
                continue
            th = results["thresholds"][regime][f]["lambda_p85"]
            if th is None:
                th = 1e18
            masks, ginfo = build_masks(df_f, th, regime)
            fcell = {"n_candidates": int(len(df_f)), "dates": int(df_f["slate_et"].nunique()),
                     "gids": int(df_f["gid"].nunique()), "gate_info": ginfo,
                     "variants": {}}
            for v in variants:
                fcell["variants"][v] = {}
                for m in modes:
                    if regime == "late_pregame_0_30" and m == "maker_bid":
                        fcell["variants"][v][m] = {"not_estimable": True,
                                                   "reason": "no post-entry pregame snapshot (future_min_ask missing for all late-pregame entries)"}
                        continue
                    fcell["variants"][v][m] = eval_selected(df_f, masks[v], m)
            # store delta bootstraps on each fold
            for v in variants[1:]:
                for m in modes:
                    if regime == "late_pregame_0_30" and m == "maker_bid":
                        continue
                    if m == "taker_ask":
                        pr = df_f["profit_ta"].to_numpy(float); co = df_f["cost_ta"].to_numpy(float)
                    elif m == "taker_vwap25":
                        pr = df_f["profit_tv25"].to_numpy(float); co = df_f["cost_tv25"].to_numpy(float)
                    else:
                        pr = df_f["profit_mb"].to_numpy(float); co = df_f["cost_mb"].to_numpy(float)
                    mask = masks[v]
                    if m.startswith("maker") and regime == "late_pregame_0_30":
                        continue
                    bd_g = boot_delta(pr, co, mask, df_f["gid"].to_numpy(), B_BOOT, SEED + 11)
                    bd_d = boot_delta(pr, co, mask, df_f["slate_et"].to_numpy(), B_BOOT, SEED + 23)
                    fcell["variants"][v][m]["delta_boot"] = {"gid": bd_g, "date": bd_d}
            results["by_regime"][regime]["folds"][f] = fcell
            if f in ("F2", "F3"):
                oos_store[(regime, f)] = (df_f, masks, th)

        # pooled OOS F2+F3 with fold-specific thresholds
        oos_df = reg_all[reg_all["fold"].isin(["F2", "F3"])].copy()
        if len(oos_df) > 0:
            masks_pool = {}
            for f in ["F2", "F3"]:
                sub_idx = oos_df.index[oos_df["fold"] == f]
                th = results["thresholds"][regime][f]["lambda_p85"] or 1e18
                mk, _ = build_masks(oos_df.loc[sub_idx], th, regime)
                for v in mk:
                    if v not in masks_pool:
                        masks_pool[v] = np.zeros(len(oos_df), dtype=bool)
                    pos = oos_df.index.get_indexer(sub_idx)
                    masks_pool[v][pos] = mk[v]
            pcell = {"n_candidates": int(len(oos_df)),
                     "dates": int(oos_df["slate_et"].nunique()),
                     "gids": int(oos_df["gid"].nunique()),
                     "variants": {}}
            # gate info pooled
            fragile = np.zeros(len(oos_df), bool)
            for f in ["F2", "F3"]:
                th = results["thresholds"][regime][f]["lambda_p85"] or 1e18
                mm = (oos_df["fold"] == f).to_numpy()
                lam = oos_df["kyle_lambda"].to_numpy(float)
                r2 = oos_df["kyle_r2"].to_numpy(float)
                fragile |= mm & np.isfinite(lam) & np.isfinite(r2) & (lam > th) & (r2 > 0.15)
            pcell["gate_info"] = {
                "fragile_lambda_rate": float(fragile.mean()),
                "depth_pull_rate": float((oos_df["depth_pull"].to_numpy(float) == 1).mean()),
                "burst_rate": float((oos_df["burst_flag"].to_numpy(float) == 1).mean()),
                "v1_rate": float((oos_df["g_v1"].to_numpy(int) == 1).mean()),
                "v2_rate": float((oos_df["g_v2_25"].to_numpy(int) == 1).mean()),
            }
            for v in variants + sens:
                pcell["variants"][v] = {}
                for m in modes:
                    if regime == "late_pregame_0_30" and m == "maker_bid":
                        pcell["variants"][v][m] = {"not_estimable": True}
                        continue
                    pcell["variants"][v][m] = eval_selected(oos_df, masks_pool[v], m)
                    if m == "taker_ask":
                        pr = oos_df["profit_ta"].to_numpy(float); co = oos_df["cost_ta"].to_numpy(float)
                    elif m == "taker_vwap25":
                        pr = oos_df["profit_tv25"].to_numpy(float); co = oos_df["cost_tv25"].to_numpy(float)
                    else:
                        pr = oos_df["profit_mb"].to_numpy(float); co = oos_df["cost_mb"].to_numpy(float)
                    bd_g = boot_delta(pr, co, masks_pool[v], oos_df["gid"].to_numpy(), B_BOOT, SEED + 31)
                    bd_d = boot_delta(pr, co, masks_pool[v], oos_df["slate_et"].to_numpy(), B_BOOT, SEED + 37)
                    pcell["variants"][v][m]["delta_boot"] = {"gid": bd_g, "date": bd_d}
            results["by_regime"][regime]["pooled_oos"] = pcell
            # store for frozen eval
            oos_store[(regime, "pooled")] = (oos_df, masks_pool)
        log(f"  {regime} done: folds candidates="
            f"{ {f: results['by_regime'][regime]['folds'].get(f,{}).get('n_candidates') for f in folds} }")

    # ------------------------------------------------------------------ multiplicity
    pvals = {}
    for regime in regimes:
        pc = results["by_regime"][regime].get("pooled_oos", {})
        for v in variants[1:] + sens:
            for m in modes:
                cell = pc.get("variants", {}).get(v, {}).get(m)
                if not cell or cell.get("not_estimable"):
                    continue
                db = cell.get("delta_boot", {})
                pg = db.get("gid", {}).get("p_delta_le0")
                pd_ = db.get("date", {}).get("p_delta_le0")
                if pg is None or pd_ is None:
                    continue
                key = f"{regime}|{v}|{m}"
                pvals[key] = max(pg, pd_)
    mult = bh_holm(pvals)
    results["multiplicity_tests"] = {
        "tests": {k: {"p_delta_cons": v, "q_bh": mult[k]["q_bh"], "p_holm": mult[k]["p_holm"]}
                  for k, v in pvals.items()},
        "n_tests": len(pvals),
        "min_q_bh": min([v["q_bh"] for v in mult.values()], default=None),
    }

    # ------------------------------------------------------------------ verdict / pass
    def get_fold_cell(regime, f, v, m):
        return results["by_regime"][regime]["folds"].get(f, {}).get("variants", {}).get(v, {}).get(m, {})

    verdicts = {}
    for regime in regimes:
        pc = results["by_regime"][regime].get("pooled_oos", {})
        vres = {}
        for v in variants[1:] + sens:
            # only declare formal PASS for V1-V4/V4_core; sensitivities reported too
            checks = {}
            any_pass = False
            for m in (["taker_ask", "taker_vwap25", "maker_bid"] if regime == "pregame_gt30" else ["taker_ask", "taker_vwap25"]):
                cell = pc.get("variants", {}).get(v, {}).get(m)
                if not cell or cell.get("not_estimable"):
                    continue
                f2 = get_fold_cell(regime, "F2", v, m)
                f3 = get_fold_cell(regime, "F3", v, m)
                db = cell.get("delta_boot", {})
                ci_d = db.get("gid", {}).get("ci_delta", [None, None])
                ci_d2 = db.get("date", {}).get("ci_delta", [None, None])
                pcons = max([x for x in [db.get("gid", {}).get("p_delta_le0"),
                                         db.get("date", {}).get("p_delta_le0")] if x is not None] or [1.0])
                # t cluster
                def cons_t(c):
                    if m.startswith("taker"):
                        ts_ = [c.get("t_gid"), c.get("t_date")]
                    else:
                        ts_ = [c.get("t_fill_gid"), c.get("t_fill_date")]
                    ts_ = [x for x in ts_ if x is not None]
                    return min(ts_) if ts_ else None
                t2 = cons_t(f2) if f2 else None
                t3 = cons_t(f3) if f3 else None
                tp = cons_t(cell)
                roi2 = f2.get("roi", f2.get("roi_fill")) if f2 else None
                roi3 = f3.get("roi", f3.get("roi_fill")) if f3 else None
                base2 = get_fold_cell(regime, "F2", "B0_baseline", m).get("roi", get_fold_cell(regime, "F2", "B0_baseline", m).get("roi_fill"))
                base3 = get_fold_cell(regime, "F3", "B0_baseline", m).get("roi", get_fold_cell(regime, "F3", "B0_baseline", m).get("roi_fill"))
                d2 = (roi2 - base2) if (roi2 is not None and base2 is not None) else None
                d3 = (roi3 - base3) if (roi3 is not None and base3 is not None) else None
                roi_imp = bool(cell.get("retention", 0) >= 0.5
                               and d2 is not None and d3 is not None and d2 > 0 and d3 > 0
                               and (cell.get("roi") if m.startswith("taker") else cell.get("roi_fill")) is not None
                               and (cell.get("roi") if m.startswith("taker") else cell.get("roi_fill")) > (pc["variants"]["B0_baseline"][m].get("roi", pc["variants"]["B0_baseline"][m].get("roi_fill")) or -9)
                               and pcons <= 0.05 and tp is not None and tp >= 2.0)
                # adverse-selection reduction for maker
                as_ok = None
                if m == "maker_bid":
                    base_pool = pc["variants"]["B0_baseline"][m]
                    as_var = cell.get("adverse_markout30_c")
                    as_base = base_pool.get("adverse_markout30_c")
                    as2 = f2.get("adverse_markout30_c"); as3 = f3.get("adverse_markout30_c")
                    b2 = get_fold_cell(regime, "F2", "B0_baseline", m).get("adverse_markout30_c")
                    b3 = get_fold_cell(regime, "F3", "B0_baseline", m).get("adverse_markout30_c")
                    as_ok = bool(as_var is not None and as_base is not None and as_var >= as_base
                                 and as2 is not None and b2 is not None and as2 >= b2
                                 and as3 is not None and b3 is not None and as3 >= b3)
                if m.startswith("taker"):
                    pass_here = roi_imp
                else:
                    pass_here = bool(roi_imp and as_ok)
                checks[m] = {
                    "retention": cell.get("retention"),
                    "roi_delta_F2": d2, "roi_delta_F3": d3,
                    "pooled_delta_ci_gid": ci_d, "pooled_delta_ci_date": ci_d2,
                    "p_delta_cons": pcons, "t_pooled_cons": tp,
                    "t_F2_cons": t2, "t_F3_cons": t3,
                    "adverse_sel_ok": as_ok,
                    "pass": pass_here,
                }
                if pass_here:
                    any_pass = True
            vres[v] = {"by_mode": checks, "pass": any_pass}
        verdicts[regime] = vres
    results["verdict_checks"] = verdicts
    any_formal_pass = any(
        vres["pass"]
        for regime in verdicts
        for v, vres in verdicts[regime].items()
        if v in variants[1:]
    )
    verdict = "PASS" if any_formal_pass else "NO EDGE"
    results["verdict"] = verdict
    log(f"verdict={verdict}")

    # ------------------------------------------------------------------ shadow audit
    shadow = shadow_audit()

    # ------------------------------------------------------------------ frozen eval + blind
    log("running frozen evaluator on OOS pregame V4 and baseline ...")
    frozen_out = {}
    oos_df, masks_pool = oos_store[("pregame_gt30", "pooled")]
    for v in ["B0_baseline", "V1_microprice_gate", "V2_l2_vwap_net_gate",
              "V3_lambda_depthpull_veto", "V4_combined"]:
        d_sel = oos_df[masks_pool[v]].copy()
        if len(d_sel) < 50:
            frozen_out[v] = {"status": "too_few_rows", "n": int(len(d_sel))}
            continue
        r = run_frozen_eval(v.lower(), d_sel, status="keep" if v == "V4_combined" else "discard")
        if isinstance(r, tuple):
            frozen_out[v] = r[0]
            if v == "V4_combined":
                v4_preds = r[1]
        else:
            frozen_out[v] = r
    results["frozen_eval"] = frozen_out
    blind = {"result": "NOT_RUN"}
    if "V4_combined" in frozen_out and frozen_out["V4_combined"].get("status") == "ok":
        fe = frozen_out["V4_combined"]
        claim = {k: fe.get(k) for k in ["n", "hit_rate", "brier", "log_loss", "roi_post_fee"]}
        # rebuild prediction frame for V4 (deterministic from oos_df)
        d_sel = oos_df[masks_pool["V4_combined"]].copy()
        preds_df = pd.DataFrame({
            "outcome": d_sel["hit"].to_numpy(int),
            "date": d_sel["slate_et"].astype(str).to_numpy(),
            "gid": d_sel["gid"].astype(str).to_numpy(),
            "p_market": np.clip(d_sel["ask"].to_numpy(float), 0.001, 0.999),
            "p_model": np.clip(d_sel["p_model_side"].to_numpy(float), 0.001, 0.999),
            "split": "test",
        })
        blind = blind_check(preds_df, claim)
        results["headline_claim"] = claim
    results["blind_recompute"] = blind
    results["shadow_maker_audit"] = shadow
    results["data"] = {
        "build": build,
        "tape": tape,
        "live": live_inventory,
        "snapshot_cadence_min_median": float(pd.concat([
            ent.loc[ent["regime"] == "pregame_gt30", "gap30_min"]
        ]).dropna().median()),
        "markout_30m_gap_median_min": float(ent.loc[ent["regime"] == "pregame_gt30", "gap30_min"].dropna().median()),
        "not_estimable": [
            "15s/30s/60s/120s/300s post-fill markouts: quote archive cadence is ~30-40 min (median next-snapshot gap 39.3 min); nearest snapshot markouts are +30m and +60m.",
            "true 60s/300s Kyle's lambda on the full entry universe: tape overlap is 20 entries / 5 tickers and lambda_300s is null; formal lambda is a snapshot-cadence (last 4 transitions ~2h) tick-rule proxy.",
            "full-depth L2 ladder: archive stores top-of-book sizes only; L2 VWAP for $5/$25/$100/$250 is top-of-book-exact plus flat-depth (+1c step, top-size per level) extrapolation, with conservative decay=0.5 sensitivity.",
            "top-3 depth-pull: only top-of-book sizes exist; depth-pull is top-of-book (>40% drop without matching volume).",
            "live in-game regime: quote_time_log has 0 live rows; joined live ladders (5 dates, 26,953 rungs) have no sizes and no model_p.",
            "NBA/NHL game lines and NFL: no model_p / settled join in this archive (universe is NBA/NHL props and NCAAB game lines).",
        ],
    }
    results["variants_definition"] = {
        "B0_baseline": "model_p_side > mid; naive midprice entry; realistic taker at ask or passive maker at bid with strict fill.",
        "V1_microprice_gate": "model_p_side - P_micro > 0 and microprice skew P_micro-mid > 0 (buy-side upward pressure).",
        "V2_l2_vwap_net_gate": "model_p_side > VWAP_ask($25) + exact taker fee; $5/$100/$250 sensitivity.",
        "V3_lambda_depthpull_veto": "veto if (lambda > train_fold_p85 and R2>0.15) or top-of-book depth_pull>40% unmatched or burst proxy flag.",
        "V4_combined": "V1 and V2 and not V3.",
        "V4_core_no_burst": "V1 and V2 and not (lambda-fragile or depth_pull) [burst veto removed sensitivity].",
    }
    payload = clean(results)
    with open(OUT_JSON, "w") as fh:
        json.dump(payload, fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON}")
    print_summary(payload)


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        return f"{100.0 * float(x):.{nd}f}%"
    except Exception:
        return str(x)


def print_summary(p):
    log("=== compact summary ===")
    def _i(x):
        try:
            return int(float(x))
        except Exception:
            return 0
    for regime in ["pregame_gt30", "late_pregame_0_30"]:
        pc = p["by_regime"][regime].get("pooled_oos", {})
        print(f"\n[{regime}] pooled OOS n={pc.get('n_candidates')} dates={pc.get('dates')}")
        for v in ["B0_baseline", "V1_microprice_gate", "V2_l2_vwap_net_gate",
                  "V3_lambda_depthpull_veto", "V4_combined", "V4_core_no_burst"]:
            for m in (["taker_ask", "taker_vwap25", "maker_bid"] if regime == "pregame_gt30" else ["taker_ask", "taker_vwap25"]):
                c = pc.get("variants", {}).get(v, {}).get(m, {})
                if not c or c.get("not_estimable"):
                    continue
                if m.startswith("taker"):
                    print(f"  {v:26s} {m:14s} n={_i(c.get('n_selected')):6d} ret={fmt(c.get('retention'),3)} "
                          f"hit={fmt(c.get('hit_rate'),3)} ROI={pct(c.get('roi'))} "
                          f"dROI_ci_g={fmt(c.get('delta_boot',{}).get('gid',{}).get('ci_delta',[None,None])[0],4)} "
                          f"p={fmt(c.get('delta_boot',{}).get('gid',{}).get('p_delta_le0'),3)} "
                          f"t_g={fmt(c.get('t_gid'),2)} t_d={fmt(c.get('t_date'),2)}")
                else:
                    print(f"  {v:26s} {m:14s} n={_i(c.get('n_selected')):6d} fills={_i(c.get('n_fills')):5d} "
                          f"fill={fmt(c.get('fill_rate'),3)} y_fill={fmt(c.get('hit_fill'),3)} "
                          f"ROI_fill={pct(c.get('roi_fill'))} AS_hit={fmt(c.get('adverse_hit_vs_all_pp'),2)} "
                          f"AS_mo30={fmt(c.get('adverse_markout30_c'),2)}")
    print("\nverdict:", p.get("verdict"))
    print("frozen V4:", p.get("frozen_eval", {}).get("V4_combined"))
    print("blind:", p.get("blind_recompute"))


if __name__ == "__main__":
    main()
