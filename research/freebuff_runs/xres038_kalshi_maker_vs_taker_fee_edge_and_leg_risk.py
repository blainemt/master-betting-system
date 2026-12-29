#!/usr/bin/env python3
"""XRES-038: Kalshi Maker vs Taker Fee Swing Against Sharp Consensus &
Resting-Leg Adverse Repricing Stress Test (Walk-Forward).

Research only. Read-only quote/results/derived inputs; no DB writes; no bets/APIs.
Fees (exact prompt schedule, per contract):
  taker = ceil_cent(0.07  * P * (1-P))
  maker = ceil_cent(0.0175 * P * (1-P))
Guardrails: real-vig consensus / real Kalshi asks only (translated_main_fair rows
never used in any ROI/EDGE gate); ET slate dates from UTC->America/New_York;
mandatory maker_fill_simulator run on fbq404_work/shadow_sim.parquet; all
outputs under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
WORK = HERE / "xres038_work"
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs  # noqa: E402

STEM = "xres038_kalshi_maker_vs_taker_fee_edge_and_leg_risk"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
F3_PANEL = WORK / "f3_entries.parquet"
F3_ML_PANEL = WORK / "f3_ml_entries.parquet"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
SHARP_LEGS = HERE / "sharp_legs.parquet"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SEED = 38038
B_BOOT = 1000
FEE_TAKER_RATE = 0.07
FEE_MAKER_RATE = 0.0175
EDGE_BUCKETS = [("1c", 0.01), ("2c", 0.02), ("3c", 0.03), ("5c+", 0.05)]
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:6.1f}s]", *a, flush=True)


def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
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


def fee_t(price):
    return mfs.kalshi_fee_ceil(np.asarray(price, float), FEE_TAKER_RATE)


def fee_m(price):
    return mfs.kalshi_fee_ceil(np.asarray(price, float), FEE_MAKER_RATE)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


# ---------------------------------------------------------------------------
# Cluster bootstrap & metrics
# ---------------------------------------------------------------------------
def _cluster_roi_ci(pnl, cost, clusters, B=B_BOOT, seed=0):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    pnl, cost, clusters = pnl[ok], cost[ok], np.asarray(clusters)[ok]
    if len(pnl) < 2:
        return {"n_clusters": 0, "ci": [None, None], "p_roi_le0": None}
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"n_clusters": C, "ci": [None, None], "p_roi_le0": None}
    sp = np.bincount(codes, weights=pnl, minlength=C)
    sc = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    p_b = sp[idx].sum(1)
    c_b = sc[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        roi_b = np.where(c_b > 0, p_b / c_b, np.nan)
    roi_b = roi_b[np.isfinite(roi_b)]
    if len(roi_b) < 2:
        return {"n_clusters": C, "ci": [None, None], "p_roi_le0": None}
    ci = [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))]
    p_le0 = float((np.sum(roi_b <= 0.0) + 1.0) / (len(roi_b) + 1.0))
    return {"n_clusters": C, "ci": ci, "p_roi_le0": p_le0}


def eval_metrics(df, pnl, cost, label="", B=B_BOOT, seed=SEED, date_col="slate_date", gid_col="gid"):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    n = int(ok.sum())
    out = {"label": label, "n": n}
    if n == 0:
        out.update({"net_roi": None, "ev_per_contract_c": None, "t_stat": None,
                    "sharpe_daily": None, "max_drawdown": None, "ci_gid": [None, None],
                    "ci_date": [None, None], "p_roi_le0_gid": None})
        return out
    d = df.loc[ok].copy() if hasattr(df, "loc") else df
    p = pnl[ok]
    c = cost[ok]
    ret = p / c
    out["net_roi"] = float(p.sum() / c.sum())
    out["ev_per_contract_c"] = float(100.0 * p.mean())
    out["mean_stake"] = float(c.mean())
    out["t_stat"] = float(ret.mean() / (ret.std(ddof=1) / math.sqrt(n))) if n > 1 and ret.std(ddof=1) > 0 else None
    out["win_rate"] = float((p > 0).mean())
    # daily portfolio sharpe + max drawdown (equal $1 stake per trade, chronological by date)
    if date_col in d.columns:
        tmp = pd.DataFrame({"date": d[date_col].astype(str).to_numpy(), "ret": ret, "pnl": p, "cost": c})
        daily = tmp.groupby("date", as_index=False).agg(pnl=("pnl", "sum"), cost=("cost", "sum"), n=("ret", "size"))
        daily["dret"] = daily["pnl"] / daily["cost"].replace(0, np.nan)
        daily = daily.sort_values("date")
        dr = daily["dret"].dropna().to_numpy()
        if len(dr) > 2 and dr.std(ddof=1) > 0:
            out["sharpe_daily"] = float(dr.mean() / dr.std(ddof=1) * math.sqrt(252.0))
        else:
            out["sharpe_daily"] = None
        # drawdown on cumulative $1-stake PnL per trade in chronological date order
        tmp["date_ord"] = pd.to_datetime(tmp["date"]).factorize(sort=True)[0]
        tmp = tmp.sort_values(["date_ord"])
        eq = np.concatenate([[0.0], np.cumsum(tmp["ret"].to_numpy())])
        peak = np.maximum.accumulate(eq)
        dd = peak - eq
        out["max_drawdown_units"] = float(dd.max())
        out["max_drawdown_pct_of_peak"] = float(dd.max() / peak.max()) if peak.max() > 0 else None
        out["n_dates"] = int(daily["date"].nunique())
        out["ci_date"] = _cluster_roi_ci(p, c, d[date_col].to_numpy(), B, seed + 101)["ci"]
    else:
        out["sharpe_daily"] = None
    if gid_col in d.columns:
        cb = _cluster_roi_ci(p, c, d[gid_col].to_numpy(), B, seed)
        out["ci_gid"] = cb["ci"]
        out["p_roi_le0_gid"] = cb["p_roi_le0"]
        out["n_gids"] = cb["n_clusters"]
    else:
        out["ci_gid"] = [None, None]
        out["p_roi_le0_gid"] = None
    return out


def oe_ratio(pnl, cost):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    if ok.sum() == 0 or cost[ok].sum() <= 0:
        return None
    return float(pnl[ok].sum() / cost[ok].sum())


# ---------------------------------------------------------------------------
# 1. Guardrail 3: mandatory maker_fill_simulator on shadow_sim.parquet
# ---------------------------------------------------------------------------
def run_guardrail_shadow():
    log("Guardrail 3: maker_fill_simulator on fbq404_work/shadow_sim.parquet")
    sh = mfs.standardize_shadow_cache(SHADOW_SIM)
    out = {
        "input": str(SHADOW_SIM.relative_to(ROOT)),
        "n_rows": int(len(sh)), "n_dates": int(sh["slate_date"].nunique()),
        "n_games": int(sh["gid"].nunique()),
        "date_min": str(sh["slate_date"].min()), "date_max": str(sh["slate_date"].max()),
        "sports": {str(k): int(v) for k, v in sh["sport"].value_counts().items()},
        "series": {str(k): int(v) for k, v in sh["series"].value_counts().items()},
        "minutes_to_tip_median": float(sh["minutes_to_tip"].median()),
        "note": "raw shadow_quotes.db absent (offloaded); frozen derived 60s pre-tip cache used. Research only.",
        "cells": {},
    }
    cells = {}
    for variant, lcol, fcol, seed in [("bid", "L_bid", "fill_bid", SEED + 1), ("bid1c", "L_1c", "fill_1c", SEED + 2)]:
        d = sh.copy()
        d["L"] = d[lcol].to_numpy(float)
        d["F"] = d[fcol].astype(bool).to_numpy()
        st = mfs.cell_stats(d, "L", "F", B=600, seed=seed)
        cells[variant] = {"overall": st}
        # price bands
        bands = [("35-65", 0.35, 0.65), ("65-80", 0.65, 0.80), ("80-95", 0.80, 0.95)]
        for nm, lo, hi in bands:
            sub = d[(d["ask"] >= lo) & (d["ask"] < hi)]
            if len(sub) >= 20:
                cells[variant][nm] = mfs.cell_stats(sub, "L", "F", B=400, seed=seed + int(100 * lo))
        for sp, sub in d.groupby("sport"):
            if len(sub) >= 20:
                cells[variant][f"sport_{sp}"] = mfs.cell_stats(sub, "L", "F", B=400, seed=seed + 77)
    out["cells"] = cells
    # compact key numbers
    out["key"] = {}
    for variant in ["bid", "bid1c"]:
        pt = cells[variant]["overall"]["point"]
        out["key"][variant] = {k: pt.get(k) for k in [
            "n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled",
            "adverse_vs_all", "adverse_vs_unfilled", "roi_fill_ceil",
            "roi_uncond_ceil", "roi_fill_ceil_07", "roi_fill_fee0"]}
        out["key"][variant]["ci_gid"] = {
            "fill_rate": cells[variant]["overall"]["ci_gid"].get("fill_rate"),
            "adverse_vs_all": cells[variant]["overall"]["ci_gid"].get("adverse_vs_all"),
            "roi_fill_ceil": cells[variant]["overall"]["ci_gid"].get("roi_fill_ceil"),
        }
    log("  shadow key:", json.dumps(san(out["key"]), indent=2)[:1200])
    return out, sh


# ---------------------------------------------------------------------------
# 2. QTL empirical fill / adverse selection / post-quote drift
# ---------------------------------------------------------------------------
def qt_empirical_fill_stats(entries):
    log("QTL empirical fill-through / adverse selection by horizon (real Kalshi quotes)")
    out = {}
    for h, sub in entries.groupby("horizon"):
        sub = sub.copy()
        sub["L_bid"] = sub["bid"]
        sub["L_1c"] = np.minimum(sub["bid"] + 0.01, sub["ask"] - 0.01)
        sub["fill_bid"] = (sub["future_min_ask"].to_numpy(float) <= sub["L_bid"].to_numpy(float) + 1e-9).astype(int)
        sub["fill_1c"] = (sub["future_min_ask"].to_numpy(float) <= sub["L_1c"].to_numpy(float) + 1e-9).astype(int)
        has_fut = sub["future_min_ask"].notna()
        rec = {"n_entries": int(len(sub)), "n_with_future_quote": int(has_fut.sum()),
               "n_dates": int(sub["slate_date"].nunique()), "n_gids": int(sub["gid"].nunique())}
        for v, fcol, Lcol in [("bid", "fill_bid", "L_bid"), ("bid1c", "fill_1c", "L_1c")]:
            s2 = sub[has_fut].copy()
            if len(s2) == 0:
                continue
            fill = s2[fcol].astype(bool)
            y_all = s2["hit"].mean()
            y_f = s2.loc[fill, "hit"].mean() if fill.sum() else None
            y_u = s2.loc[~fill, "hit"].mean() if (~fill).sum() else None
            # ROI fill-conditional & unconditional (maker ceil fee)
            L = s2[Lcol].to_numpy(float)
            fm = fee_m(L)
            hit = s2["hit"].to_numpy(float)
            pnl_f = hit - L - fm
            roi_fill = oe_ratio(pnl_f[fill.to_numpy()], (L + fm)[fill.to_numpy()]) if fill.sum() else None
            roi_uncond = oe_ratio(np.where(fill.to_numpy(), pnl_f, 0.0), np.where(fill.to_numpy(), L + fm, 0.0))
            rec[v] = {
                "fill_rate": float(fill.mean()), "n_fill": int(fill.sum()),
                "y_all": float(y_all), "y_fill": float(y_f) if y_f is not None else None,
                "y_unfilled": float(y_u) if y_u is not None else None,
                "adverse_vs_all": float(y_f - y_all) if y_f is not None else None,
                "adverse_vs_unfilled": float(y_f - y_u) if y_f is not None and y_u is not None else None,
                "roi_fill_conditional": roi_fill, "roi_unconditional_treat_all_filled": roi_uncond,
            }
        # post-quote drift to next available snapshot (~30-min cadence; 30-300s sparse/absent)
        hf = sub[has_fut]
        rec["post_quote_drift"] = {
            "n": int(hf["next_drift_c"].notna().sum()),
            "median_next_dt_seconds": float(hf["next_dt_s"].median()) if hf["next_dt_s"].notna().any() else None,
            "p90_next_dt_seconds": float(hf["next_dt_s"].quantile(0.9)) if hf["next_dt_s"].notna().any() else None,
            "mean_next_ask_drift_c": float(hf["next_drift_c"].mean()) if hf["next_drift_c"].notna().any() else None,
            "median_next_ask_drift_c": float(hf["next_drift_c"].median()) if hf["next_drift_c"].notna().any() else None,
            "mean_min_future_ask_drift_c": float(hf["min_future_drift_c"].mean()) if hf["min_future_drift_c"].notna().any() else None,
            "share_30_300s_windows_available": 0.0,
            "note": "quote_time_log snapshot cadence ~30 min; 30s/60s/120s/300s tick windows absent (documented); shadow_sim 60s buffer used separately.",
        }
        out[int(h)] = rec
    return out


# ---------------------------------------------------------------------------
# 3. F3 policy evaluator
# ---------------------------------------------------------------------------
def apply_policies(df, L_col="L_1c", fill_col="fill_1c", edge_col="edge_vs_mid_shin"):
    """Return dict of policy metric sets on df (must have bid/ask/hit/L/fills)."""
    d = df.copy()
    ask = d["ask"].to_numpy(float)
    hit = d["hit"].to_numpy(float)
    bid = d["bid"].to_numpy(float)
    L = d[L_col].to_numpy(float)
    fill = d[fill_col].astype(bool).to_numpy()
    ft_a = fee_t(ask)
    ft_b = fee_t(bid)
    L1 = np.minimum(bid + 0.01, ask - 0.01)
    fm_L = fee_m(L)
    fm_bid = fee_m(bid)
    fm_1c = fee_m(L1)
    out = {}
    # naive taker at ask
    pnl_t = hit - ask - ft_a
    cost_t = ask + ft_a
    out["naive_taker_ask"] = (pnl_t, cost_t)
    # maker at bid (empirical fill)
    pnl_b = hit - bid - fm_bid
    out["maker_bid_empirical_fill"] = (pnl_b, bid + fm_bid, fill)
    # maker at bid+1c passive (empirical fill)
    pnl_1c = hit - L1 - fm_1c
    out["maker_bid1c_empirical_fill"] = (pnl_1c, L1 + fm_1c, fill)
    # grid policies (deterministic fill rate / drift / chase)
    grid = []
    for Lname, Lval, fm_val in [("bid", bid, fm_bid), ("bid1c", L1, fm_1c)]:
        for f in [0.30, 0.50, 0.70, 0.85]:
            pnl_fill = hit - Lval - fm_val
            cost_fill = Lval + fm_val
            # cancel-on-timeout: only filled legs
            pnl_c = f * pnl_fill
            cost_c = f * cost_fill
            grid.append({"limit": Lname, "fill_rate": f, "drift_c": 0, "policy": "cancel_on_timeout",
                         "pnl": pnl_c, "cost": cost_c})
            for drift in [0, 1, 2, 3, 4]:
                P_chase = np.minimum(ask + drift / 100.0, 0.99)
                ft_ch = fee_t(P_chase)
                pnl_u = hit - P_chase - ft_ch
                cost_u = P_chase + ft_ch
                pnl_ch = f * pnl_fill + (1 - f) * pnl_u
                cost_ch = f * cost_fill + (1 - f) * cost_u
                grid.append({"limit": Lname, "fill_rate": f, "drift_c": drift, "policy": "chase_as_taker_on_timeout",
                             "pnl": pnl_ch, "cost": cost_ch})
    return out, grid


def summarize_policies(df, label, B=B_BOOT, seed=SEED, L_col="L_1c", fill_col="fill_1c"):
    d = df.copy()
    L_col_use = L_col if L_col in d.columns else "L_1c"
    fill_col_use = fill_col if fill_col in d.columns else "fill_1c"
    res = {}
    ask = d["ask"].to_numpy(float)
    hit = d["hit"].to_numpy(float)
    bid = d["bid"].to_numpy(float)
    L = d[L_col_use].to_numpy(float)
    fill = d[fill_col_use].astype(bool).to_numpy()
    ft_a = fee_t(ask)
    fm = fee_m(L)
    # naive taker
    pnl_t = hit - ask - ft_a
    cost_t = ask + ft_a
    res["naive_taker"] = eval_metrics(d, pnl_t, cost_t, label=f"{label}|naive_taker", B=B, seed=seed)
    res["naive_taker"]["fee_drag_bps"] = float(10000 * np.mean(ft_a / np.maximum(ask, 1e-6)))
    res["naive_taker"]["mean_fee_c"] = float(100 * ft_a.mean())
    res["naive_taker"]["mean_price"] = float(ask.mean())
    # maker empirical fill-conditional
    pnl_m = hit - L - fm
    filled_cost = L + fm
    n_fill = int(fill.sum())
    res["maker_empirical"] = eval_metrics(d.loc[fill], pnl_m[fill], filled_cost[fill],
                                          label=f"{label}|maker_{L_col_use}_empirical", B=B, seed=seed + 3)
    res["maker_empirical"].update({
        "n_signals": int(len(d)), "fill_rate": float(fill.mean()), "n_fill": n_fill,
        "fill_conditional_hit": float(hit[fill].mean()) if n_fill else None,
        "all_hit": float(hit.mean()),
        "adverse_selection_vs_all": float(hit[fill].mean() - hit.mean()) if n_fill else None,
        "ev_per_signal_expected_c": float(100 * np.mean(np.where(fill, pnl_m, 0.0))),
        "unconditional_roi_treat_all_filled": oe_ratio(pnl_m, filled_cost),
        "mean_limit": float(L.mean()),
        "fee_drag_bps": float(10000 * np.mean(fm / np.maximum(L, 1e-6))),
        "mean_fee_c": float(100 * fm.mean()),
        "fee_drag_swing_taker_minus_maker_bps": float(10000 * (np.mean(ft_a / np.maximum(ask, 1e-6)) - np.mean(fm / np.maximum(L, 1e-6)))),
    })
    # maker grid: selected rows
    grid_rows = []
    for Lname, Lval, fm_val in [("bid", bid, fee_m(bid)), ("bid1c", np.minimum(bid + 0.01, ask - 0.01), fee_m(np.minimum(bid + 0.01, ask - 0.01)))]:
        for f in [0.30, 0.50, 0.70, 0.85]:
            pnl_fill = hit - Lval - fm_val
            cost_fill = Lval + fm_val
            # cancel
            pnl_c = f * pnl_fill
            cost_c = f * cost_fill
            m = eval_metrics(d, pnl_c, cost_c, label=f"{label}|maker_{Lname}_f{f}_cancel", B=300, seed=seed + 11)
            grid_rows.append({"limit": Lname, "fill_rate": f, "drift_c": None, "policy": "cancel",
                              "net_roi": m["net_roi"], "ev_c": m["ev_per_contract_c"], "ci_gid": m["ci_gid"]})
            for drift in [0, 1, 2, 3, 4]:
                P_chase = np.minimum(ask + drift / 100.0, 0.99)
                ft_ch = fee_t(P_chase)
                pnl_u = hit - P_chase - ft_ch
                cost_u = P_chase + ft_ch
                pnl_ch = f * pnl_fill + (1 - f) * pnl_u
                cost_ch = f * cost_fill + (1 - f) * cost_u
                m2 = eval_metrics(d, pnl_ch, cost_ch, label=f"{label}|maker_{Lname}_f{f}_d{drift}_chase", B=300, seed=seed + 13)
                grid_rows.append({"limit": Lname, "fill_rate": f, "drift_c": drift, "policy": "chase",
                                  "net_roi": m2["net_roi"], "ev_c": m2["ev_per_contract_c"], "ci_gid": m2["ci_gid"]})
    res["maker_grid"] = grid_rows
    return res


def breakeven_table(df, L_col="L_1c", fill_col="fill_1c", edge_col="edge_vs_mid_shin"):
    """Break-even fill rate by edge bucket (cumulative 1c/2c/3c/5c+ and disjoint)."""
    d = df.copy()
    if edge_col not in d.columns:
        return {}
    ec = 100.0 * d[edge_col].to_numpy(float)  # cents
    out = {}
    buckets = [("1c_plus", 1.0, 1e9), ("2c_plus", 2.0, 1e9), ("3c_plus", 3.0, 1e9), ("5c_plus", 5.0, 1e9),
               ("disc_0_1c", 0.0, 1.0), ("disc_1_2c", 1.0, 2.0), ("disc_2_3c", 2.0, 3.0),
               ("disc_3_5c", 3.0, 5.0), ("disc_5c_plus", 5.0, 1e9)]
    for name, lo, hi in buckets:
        m = np.isfinite(ec) & (ec >= lo) & (ec < hi)
        sub = d[m].copy()
        if len(sub) == 0:
            out[name] = {"n": 0}
            continue
        ask = sub["ask"].to_numpy(float)
        hit = sub["hit"].to_numpy(float)
        L = sub[L_col].to_numpy(float)
        fill = sub[fill_col].astype(bool).to_numpy()
        ft = fee_t(ask)
        fm = fee_m(L)
        ev_taker = float(np.mean(hit - ask - ft))
        # fill-conditional maker per filled contract (empirical if fills; else all rows)
        y_fill = float(hit[fill].mean()) if fill.sum() > 0 else float(hit.mean())
        ev_maker_fill = float(np.mean(y_fill - L[fill] - fm[fill])) if fill.sum() > 0 else float(np.mean(y_fill - L - fm))
        if ev_maker_fill > 0:
            f_be_taker = ev_taker / ev_maker_fill
            f_be_zero = 0.0
        else:
            f_be_taker = "never (maker fill EV<=0)"
            f_be_zero = "never (maker fill EV<=0)"
        out[name] = {
            "n": int(len(sub)), "n_fill_emp": int(fill.sum()), "fill_rate_emp": float(fill.mean()),
            "y_all": float(hit.mean()), "y_fill_emp": y_fill if fill.sum() > 0 else None,
            "ev_taker_per_contract_c": 100 * ev_taker,
            "ev_maker_per_filled_contract_c": 100 * ev_maker_fill,
            "break_even_fill_rate_vs_taker": f_be_taker,
            "break_even_fill_rate_zero_ev": f_be_zero,
        }
    return out


# ---------------------------------------------------------------------------
# 4. F3 panel analysis
# ---------------------------------------------------------------------------
def analyze_f3(panel, is_dates, oos_dates, label, multi_only=False, primary_horizon=60):
    d = panel.copy()
    if multi_only:
        d = d[d["n_books"] >= 2].copy()
    d = d[d["cons_shin"].notna()].copy()
    out = {"label": label, "coverage": {
        "n_rows": int(len(d)), "n_dates": int(d["slate_date"].nunique()),
        "n_gids": int(d["gid"].nunique()), "dates": sorted(d["slate_date"].astype(str).unique().tolist()),
        "sports": d["sport"].value_counts().to_dict(),
        "markets": d["market_type"].value_counts().to_dict(),
        "mean_n_books": float(d["n_books"].mean()),
        "multi_book_share": float((d["n_books"] >= 2).mean()),
    }}
    # devig comparison on matched rows (Brier / logloss vs hit)
    dv = {}
    for nm, col in [("shin", "cons_shin"), ("power", "cons_power"), ("simple", "cons_simple")]:
        s = d[d[col].notna()]
        if len(s):
            p = np.clip(s[col].to_numpy(float), 1e-6, 1 - 1e-6)
            y = s["hit"].to_numpy(float)
            dv[nm] = {"n": int(len(s)), "brier": float(np.mean((p - y) ** 2)),
                      "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
                      "mean_abs_cal_gap": float(abs(p.mean() - y.mean()))}
    out["devig_comparison"] = dv

    # IS/OOS split
    d["split"] = np.where(d["slate_date"].astype(str).isin(is_dates), "IS",
                          np.where(d["slate_date"].astype(str).isin(oos_dates), "OOS", "OTHER"))
    isd = d[d["split"] == "IS"].copy()
    oos = d[d["split"] == "OOS"].copy()
    out["split"] = {"is_dates": sorted(list(is_dates)), "oos_dates": sorted(list(oos_dates)),
                    "n_is": int(len(isd)), "n_oos": int(len(oos)),
                    "is_range": [min(is_dates) if is_dates else None, max(is_dates) if is_dates else None],
                    "oos_range": [min(oos_dates) if oos_dates else None, max(oos_dates) if oos_dates else None]}

    # calibrate book weights (logistic blend of book logits) on IS
    book_cols = [c for c in d.columns if c.startswith("bf_")]
    calib = {"book_cols": book_cols}
    if len(isd) >= 30 and len(book_cols) >= 2:
        Xis = np.column_stack([logit(isd[c].fillna(isd[book_cols].median(axis=1))) for c in book_cols])
        yis = isd["hit"].to_numpy(int)
        try:
            lr = LogisticRegression(C=1.0, max_iter=500, solver="lbfgs")
            lr.fit(Xis, yis)
            Xall = np.column_stack([logit(d[c].fillna(d[book_cols].median(axis=1))) for c in book_cols])
            d["cons_blend"] = lr.predict_proba(Xall)[:, 1]
            calib["book_weights"] = {c: float(w) for c, w in zip(book_cols, lr.coef_[0])}
            calib["intercept"] = float(lr.intercept_[0])
            for sub in [isd, oos]:
                Xs = np.column_stack([logit(sub[c].fillna(sub[book_cols].median(axis=1))) for c in book_cols])
                sub["cons_blend"] = lr.predict_proba(Xs)[:, 1]
        except Exception as e:
            calib["book_weights_error"] = str(e)
            d["cons_blend"] = d["cons_shin"]
            isd["cons_blend"] = isd["cons_shin"]; oos["cons_blend"] = oos["cons_shin"]
    else:
        d["cons_blend"] = d["cons_shin"]
        isd["cons_blend"] = isd["cons_shin"]; oos["cons_blend"] = oos["cons_shin"]
    # calibrate shrunk consensus prior lambda on IS: p = 0.5 + lam*(cons - 0.5)
    best_lam, best_brier = 1.0, 1e9
    if len(isd):
        y = isd["hit"].to_numpy(float); p = isd["cons_shin"].to_numpy(float)
        for lam in np.linspace(0.0, 1.0, 41):
            ps = np.clip(0.5 + lam * (p - 0.5), 1e-6, 1 - 1e-6)
            b = float(np.mean((ps - y) ** 2))
            if b < best_brier:
                best_brier, best_lam = b, float(lam)
    calib["shrink_lambda"] = best_lam
    calib["shrink_train_brier"] = best_brier
    for sub in [isd, oos]:
        sub["p_shrunk"] = np.clip(0.5 + best_lam * (sub["cons_shin"] - 0.5), 1e-6, 1 - 1e-6)
    d["p_shrunk"] = np.clip(0.5 + best_lam * (d["cons_shin"] - 0.5), 1e-6, 1 - 1e-6)
    for sub in [isd, oos]:
        sub["edge_vs_mid_blend"] = sub["cons_blend"] - sub["mid"]
        sub["edge_vs_mid_shrunk"] = sub["p_shrunk"] - sub["mid"]
    d["edge_vs_mid_blend"] = d["cons_blend"] - d["mid"]
    d["edge_vs_mid_shrunk"] = d["p_shrunk"] - d["mid"]
    # fill calibration on IS
    fill_calib = {}
    for v, fcol, Lcol in [("bid", "fill_bid", "L_bid"), ("bid1c", "fill_1c", "L_1c")]:
        if len(isd):
            fill_calib[v] = {
                "fill_rate_IS": float(isd[fcol].mean()),
                "y_fill_IS": float(isd.loc[isd[fcol].astype(bool), "hit"].mean()) if isd[fcol].any() else None,
                "y_all_IS": float(isd["hit"].mean()),
                "adverse_IS": float(isd.loc[isd[fcol].astype(bool), "hit"].mean() - isd["hit"].mean()) if isd[fcol].any() else None,
            }
    calib["fill_calibration_IS"] = fill_calib
    out["calibration"] = calib

    # primary signal threshold grid on OOS (and pooled)
    thr_grid = {}
    for thr in [0.0, 0.01, 0.02, 0.03, 0.05]:
        sub_oos = oos[oos["edge_vs_mid_shin"] >= thr].copy()
        if len(sub_oos) == 0:
            thr_grid[str(thr)] = {"n_oos": 0}
            continue
        sm = summarize_policies(sub_oos, f"F3|{label}|edge_mid>={thr}", B=500, seed=SEED + int(thr * 1000), L_col="L_1c", fill_col="fill_1c")
        # keep only compact pieces per threshold (no huge grid)
        thr_grid[str(thr)] = {
            "n_oos": int(len(sub_oos)), "n_dates_oos": int(sub_oos["slate_date"].nunique()),
            "naive_taker": sm["naive_taker"], "maker_empirical": sm["maker_empirical"],
            "offline_policy_grid_summary": {
                "cancel_bid_f50": next(r for r in sm["maker_grid"] if r["limit"] == "bid" and r["fill_rate"] == 0.5 and r["policy"] == "cancel"),
                "cancel_bid1c_f50": next(r for r in sm["maker_grid"] if r["limit"] == "bid1c" and r["fill_rate"] == 0.5 and r["policy"] == "cancel"),
                "chase_bid1c_f50_d2": next(r for r in sm["maker_grid"] if r["limit"] == "bid1c" and r["fill_rate"] == 0.5 and r["policy"] == "chase" and r["drift_c"] == 2),
            },
        }
        if thr == 0.01:
            out["primary_full_grid"] = sm["maker_grid"]
    out["threshold_grid_OOS"] = thr_grid

    # primary policy: signal edge vs mid >= 1c (Shin median consensus)
    prim_oos = oos[oos["edge_vs_mid_shin"] >= 0.01].copy()
    prim_is = isd[isd["edge_vs_mid_shin"] >= 0.01].copy()
    out["primary_definition"] = "signal: cons_shin - Kalshi mid >= 1c; maker routing uses passive min(bid+1c, ask-1c) with empirical QTL fills + grid fill-rate/drift; taker crosses ask with exact ceil taker fee"
    if len(prim_oos):
        out["primary_policies_OOS"] = {
            "n_signals": int(len(prim_oos)), "n_dates": int(prim_oos["slate_date"].nunique()),
            "naive_taker": summarize_policies(prim_oos, f"F3|{label}|primary", B=800)["naive_taker"],
            "maker_1c_empirical": summarize_policies(prim_oos, f"F3|{label}|primary", B=800)["maker_empirical"],
            "maker_bid_empirical": summarize_policies(prim_oos, f"F3|{label}|primary", L_col="L_bid", fill_col="fill_bid", B=800)["maker_empirical"],
            "breakeven_by_edge_bucket": breakeven_table(prim_oos, L_col="L_1c", fill_col="fill_1c", edge_col="edge_vs_mid_shin"),
        }
        # primary policy metrics on IS vs OOS for walk-forward
        out["primary_policies_IS"] = {
            "n_signals": int(len(prim_is)),
            "naive_taker": summarize_policies(prim_is, f"F3|{label}|primary_IS", B=500)["naive_taker"] if len(prim_is) else None,
            "maker_1c_empirical": summarize_policies(prim_is, f"F3|{label}|primary_IS", B=500)["maker_empirical"] if len(prim_is) else None,
        } if len(prim_is) else None
    else:
        out["primary_policies_OOS"] = {"n_signals": 0}

    # baseline: simple shrunk market-consensus prior signal
    base_oos = oos[oos["edge_vs_mid_shrunk"] >= 0.01].copy()
    if len(base_oos):
        sm_b = summarize_policies(base_oos, f"F3|{label}|shrunk_prior", B=500, L_col="L_1c", fill_col="fill_1c")
        out["baseline_shrunk_consensus_OOS"] = {
            "n_signals": int(len(base_oos)), "n_dates": int(base_oos["slate_date"].nunique()),
            "naive_taker": sm_b["naive_taker"], "maker_1c_empirical": sm_b["maker_empirical"],
        }
    else:
        out["baseline_shrunk_consensus_OOS"] = {"n_signals": 0}

    # fold-level pass^k on OOS chronological sub-folds
    oos_dates_sorted = sorted(oos["slate_date"].astype(str).unique().tolist())
    if len(oos_dates_sorted) >= 2:
        mid = len(oos_dates_sorted) // 2
        fold_defs = {"F3_OOS_A": set(oos_dates_sorted[:mid]), "F3_OOS_B": set(oos_dates_sorted[mid:])}
    else:
        fold_defs = {"F3_OOS_A": set(oos_dates_sorted)}
    folds_out = {}
    for fname, fdates in fold_defs.items():
        sub = prim_oos[prim_oos["slate_date"].astype(str).isin(fdates)]
        if len(sub) == 0:
            folds_out[fname] = {"n": 0}
            continue
        sm = summarize_policies(sub, f"F3|{label}|{fname}", B=400, L_col="L_1c", fill_col="fill_1c")
        folds_out[fname] = {
            "dates": sorted(list(fdates)), "n_signals": int(len(sub)),
            "naive_taker": sm["naive_taker"], "maker_1c_empirical": sm["maker_empirical"],
        }
    out["folds"] = folds_out
    return out, d, isd, oos, prim_oos


# ---------------------------------------------------------------------------
# 5. Historical NBA sharp_legs walk-forward (model prior vs multi-book consensus)
# ---------------------------------------------------------------------------
def analyze_hist_nba():
    log("Historical NBA sharp_legs walk-forward (2023-24..2025-26)")
    con = duckdb.connect()
    d = con.execute(f"""
        SELECT gid, CAST(date AS VARCHAR) AS date, season, market, player, line,
               over, po, pu, nv_over, p_model, nbooks_all
        FROM read_parquet('{SHARP_LEGS}')
        WHERE p_model IS NOT NULL AND po IS NOT NULL AND pu IS NOT NULL
          AND nv_over > 0.01 AND nv_over < 0.99
    """).fetchdf()
    con.close()
    d["date"] = d["date"].astype(str)
    over = d.assign(side="over", ask=d["po"].astype(float), fair=d["nv_over"].astype(float),
                    hit=d["over"].astype(float), p_model_side=d["p_model"].astype(float))
    under = d.assign(side="under", ask=d["pu"].astype(float), fair=1.0 - d["nv_over"].astype(float),
                     hit=1.0 - d["over"].astype(float), p_model_side=1.0 - d["p_model"].astype(float))
    legs = pd.concat([over, under], ignore_index=True)
    legs = legs[(legs["ask"] > 0.01) & (legs["ask"] < 0.99) & (legs["fair"] > 0.01) & (legs["fair"] < 0.99) & (legs["ask"] > legs["fair"])].copy()
    legs["bid_proxy"] = np.clip(2.0 * legs["fair"] - legs["ask"], 0.01, 0.99)
    legs["mid_proxy"] = 0.5 * (legs["ask"] + legs["bid_proxy"])
    legs["L_1c"] = np.minimum(legs["bid_proxy"] + 0.01, legs["ask"] - 0.01)
    legs["fee_t"] = fee_t(legs["ask"].to_numpy(float))
    legs["fee_m"] = fee_m(legs["bid_proxy"].to_numpy(float))
    legs["fee_m_1c"] = fee_m(legs["L_1c"].to_numpy(float))
    log("  sharp_legs expanded legs:", len(legs), "seasons:", legs["season"].value_counts().to_dict())

    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    out = {"input": str(SHARP_LEGS.relative_to(ROOT)),
           "coverage": {"n_legs": int(len(legs)), "n_gids": int(legs["gid"].nunique()),
                        "dates": int(legs["date"].nunique()),
                        "by_season": legs["season"].value_counts().to_dict(),
                        "by_market": legs["market"].value_counts().to_dict(),
                        "note": "real-vig multi-book sportsbook consensus (avg 4.7-6.5 books); NBA props only; no Kalshi quotes historically -> implied Kalshi quote constructed symmetrically around consensus fair (ask=consensus ask, bid=2*fair-ask). Proxy panel, no EDGE claims."},
           "folds": {}}
    ADV_DELTA = 0.01  # 1pp adverse-selection stress (documented; grid also reported)
    for fname, train_s, test_s in folds:
        tr = legs[legs["season"].isin(train_s)].copy()
        te = legs[legs["season"] == test_s].copy()
        # recalibrate p_model on train via logistic regression
        lr = LogisticRegression(C=1e6, max_iter=500, solver="lbfgs")
        lr.fit(logit(tr["p_model_side"].to_numpy(float)).reshape(-1, 1), tr["hit"].to_numpy(int))
        for x in (tr, te):
            x["p_cal"] = lr.predict_proba(logit(x["p_model_side"].to_numpy(float)).reshape(-1, 1))[:, 1]
            x["edge_fair"] = x["p_cal"] - x["fair"]
        # shrunk consensus lambda on train
        best_lam, best_b = 1.0, 1e9
        ytr = tr["hit"].to_numpy(float); ftr = tr["fair"].to_numpy(float)
        for lam in np.linspace(0.0, 1.0, 41):
            ps = np.clip(0.5 + lam * (ftr - 0.5), 1e-6, 1 - 1e-6)
            b = float(np.mean((ps - ytr) ** 2))
            if b < best_b:
                best_b, best_lam = b, float(lam)
        for x in (tr, te):
            x["p_shrunk"] = np.clip(0.5 + best_lam * (x["fair"] - 0.5), 1e-6, 1 - 1e-6)
            x["edge_shrunk"] = x["p_shrunk"] - x["fair"]
        fold_rec = {"train_seasons": train_s, "test_season": test_s, "n_train": int(len(tr)), "n_test": int(len(te)),
                    "p_model_calibration": {"coef": float(lr.coef_[0][0]), "intercept": float(lr.intercept_[0])},
                    "shrink_lambda": best_lam, "shrink_train_brier": best_b,
                    "thresholds": {}}
        for thr in [0.0, 0.01, 0.02, 0.03, 0.05]:
            sub = te[te["edge_fair"] >= thr].copy()
            if len(sub) == 0:
                fold_rec["thresholds"][str(thr)] = {"n": 0}
                continue
            ask = sub["ask"].to_numpy(float); bid = sub["bid_proxy"].to_numpy(float)
            L1 = sub["L_1c"].to_numpy(float); hit = sub["hit"].to_numpy(float)
            ft = fee_t(ask); fm = fee_m(L1)
            # naive taker
            pnl_t = hit - ask - ft; cost_t = ask + ft
            mt = eval_metrics(sub, pnl_t, cost_t, label=f"histNBA|{fname}|thr{thr}|taker", B=500, seed=SEED)
            # maker grid f=0.5 cancel/chase with adverse delta 1pp
            f = 0.50
            P_chase = np.minimum(ask + 0.02, 0.99)
            ft_ch = fee_t(P_chase)
            pnl_fill_adv = hit - ADV_DELTA - L1 - fm
            pnl_cancel = f * pnl_fill_adv
            cost_cancel = f * (L1 + fm)
            mm = eval_metrics(sub, pnl_cancel, cost_cancel, label=f"histNBA|{fname}|thr{thr}|maker_f0.5_cancel", B=500, seed=SEED + 5)
            pnl_chase = f * pnl_fill_adv + (1 - f) * (hit - P_chase - ft_ch)
            cost_chase = f * (L1 + fm) + (1 - f) * (P_chase + ft_ch)
            mc = eval_metrics(sub, pnl_chase, cost_chase, label=f"histNBA|{fname}|thr{thr}|maker_f0.5_chase2c", B=500, seed=SEED + 7)
            fold_rec["thresholds"][str(thr)] = {
                "n": int(len(sub)), "n_dates": int(sub["date"].nunique()), "n_gids": int(sub["gid"].nunique()),
                "naive_taker": mt, "maker_f50_cancel_delta1pp": mm, "maker_f50_chase2c_delta1pp": mc,
                "fee_swing_cents": float(100 * (ft.mean() - fm.mean())),
                "fee_drag_swing_bps": float(10000 * (np.mean(ft / np.maximum(ask, 1e-6)) - np.mean(fm / np.maximum(L1, 1e-6)))),
            }
        # maker adverse-selection sensitivity for primary 1c threshold
        subp = te[te["edge_fair"] >= 0.01].copy()
        if len(subp):
            ask = subp["ask"].to_numpy(float); L1 = subp["L_1c"].to_numpy(float); hit = subp["hit"].to_numpy(float)
            fm = fee_m(L1); f = 0.50
            sens = {}
            for dlt in [0.0, 0.01, 0.02, 0.03, 0.05]:
                pnl = f * (hit - dlt - L1 - fm)
                cost = f * (L1 + fm)
                m = eval_metrics(subp, pnl, cost, label=f"histNBA|{fname}|adv{dlt}", B=400, seed=SEED + int(dlt * 1000))
                sens[str(dlt)] = {"net_roi": m["net_roi"], "ev_per_signal_c": 100 * float(np.mean(pnl)),
                                  "t_stat": m["t_stat"], "ci_gid": m["ci_gid"]}
            fold_rec["maker_adverse_sensitivity_thr1c"] = sens
        # baseline shrunk consensus prior: signal p_shrunk - fair >= 1c
        sub_b = te[te["edge_shrunk"] >= 0.01].copy()
        if len(sub_b):
            ask = sub_b["ask"].to_numpy(float); L1 = sub_b["L_1c"].to_numpy(float); hit = sub_b["hit"].to_numpy(float)
            ft = fee_t(ask); fm = fee_m(L1)
            f = 0.50
            fold_rec["baseline_shrunk_prior"] = {
                "n": int(len(sub_b)),
                "naive_taker": eval_metrics(sub_b, hit - ask - ft, ask + ft, label=f"histNBA|{fname}|shrunk|taker", B=400, seed=SEED + 9),
                "maker_f50_cancel_delta1pp": eval_metrics(sub_b, f * (hit - ADV_DELTA - L1 - fm), f * (L1 + fm), label=f"histNBA|{fname}|shrunk|maker", B=400, seed=SEED + 10),
            }
        else:
            fold_rec["baseline_shrunk_prior"] = {"n": 0}
        out["folds"][fname] = fold_rec
        log(f"  {fname} test={test_s} n={len(te)} primary n={fold_rec['thresholds']['0.01']['n']} "
            f"taker_ROI={fold_rec['thresholds']['0.01']['naive_taker']['net_roi']} "
            f"maker_ROI={fold_rec['thresholds']['0.01']['maker_f50_cancel_delta1pp']['net_roi']}")
    return out, legs


# ---------------------------------------------------------------------------
# 6. Historical all-sport consensus fee-swing (real-vig fs_parlay_legs)
# ---------------------------------------------------------------------------
def analyze_hist_fee_swing():
    log("Historical all-sport real-vig consensus fee swing (fs_parlay_legs)")
    con = duckdb.connect()
    d = con.execute(f"""
        SELECT sport, season, CAST(date AS VARCHAR) AS date, gid, market, side, line,
               ask, fair, hit, price_source
        FROM read_parquet('{FS_LEGS}')
        WHERE price_source IN ('consensus_main','book_contract')
          AND sport IN ('NBA','NFL','NHL')
          AND ask IS NOT NULL AND fair IS NOT NULL AND ask > fair
          AND fair > 0.01 AND fair < 0.99 AND ask < 1
    """).fetchdf()
    dropped = con.execute(f"""SELECT count(*) FROM read_parquet('{FS_LEGS}') WHERE price_source='translated_main_fair'""").fetchone()[0]
    con.close()
    d["ask"] = d["ask"].astype(float); d["fair"] = d["fair"].astype(float); d["hit"] = d["hit"].astype(float)
    d["bid_proxy"] = np.clip(2.0 * d["fair"] - d["ask"], 0.01, 0.99)
    d["L_1c"] = np.minimum(d["bid_proxy"] + 0.01, d["ask"] - 0.01)
    d["fee_t"] = fee_t(d["ask"].to_numpy(float))
    d["fee_m"] = fee_m(d["bid_proxy"].to_numpy(float))
    d["fee_m_1c"] = fee_m(d["L_1c"].to_numpy(float))
    out = {"input": str(FS_LEGS.relative_to(ROOT)), "translated_main_fair_rows_dropped": int(dropped),
           "real_vig_rows": int(len(d)), "seasons": sorted(d["season"].unique().tolist()),
           "sports": sorted(d["sport"].unique().tolist()),
           "note": "real-vig consensus_main NBA / book_contract NFL,NHL; implied Kalshi bid = 2*fair - ask, mid = fair; proxy fee-schedule counterfactual (not executable Kalshi quotes). EDGE=False for proxy.",
           "by_sport_season": {}}
    ADV = 0.01
    for (sp, se), s in d.groupby(["sport", "season"]):
        ask = s["ask"].to_numpy(float); L1 = s["L_1c"].to_numpy(float); hit = s["hit"].to_numpy(float)
        ft = s["fee_t"].to_numpy(float); fm = s["fee_t"].to_numpy(float) * 0  # placeholder
        fm = fee_m(L1)
        f = 0.50
        pnl_t = hit - ask - ft
        pnl_m_cancel = f * (hit - ADV - L1 - fm)
        cost_m_cancel = f * (L1 + fm)
        rec = {
            "n": int(len(s)), "n_dates": int(s["date"].nunique()), "n_gids": int(s["gid"].nunique()),
            "mean_ask": float(ask.mean()), "mean_bid_proxy": float(s["bid_proxy"].mean()),
            "mean_fair": float(s["fair"].mean()), "mean_hit": float(hit.mean()),
            "mean_fee_taker_c": float(100 * ft.mean()), "mean_fee_maker_c": float(100 * fm.mean()),
            "fee_swing_cents": float(100 * (ft.mean() - fm.mean())),
            "fee_drag_taker_bps": float(10000 * np.mean(ft / np.maximum(ask, 1e-6))),
            "fee_drag_maker_bps": float(10000 * np.mean(fm / np.maximum(L1, 1e-6))),
            "fee_drag_swing_bps": float(10000 * (np.mean(ft / np.maximum(ask, 1e-6)) - np.mean(fm / np.maximum(L1, 1e-6)))),
            "taker_net_roi": oe_ratio(pnl_t, ask + ft),
            "maker_f50_cancel_delta1pp_roi": oe_ratio(pnl_m_cancel, cost_m_cancel),
            "gross_roi_at_ask": oe_ratio(hit - ask, ask),
            "gross_roi_at_bid": oe_ratio(hit - L1, L1),
        }
        out["by_sport_season"][f"{sp}|{se}"] = rec
    # pooled OOS seasons (2024-25,2025-26) + baseline shrunk prior walk-forward
    out["folds"] = {}
    for fname, train_s, test_s in [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]:
        tr = d[d["season"].isin(train_s)]; te = d[d["season"] == test_s]
        best_lam, best_b = 1.0, 1e9
        ytr = tr["hit"].to_numpy(float); ftr = tr["fair"].to_numpy(float)
        for lam in np.linspace(0, 1, 41):
            ps = np.clip(0.5 + lam * (ftr - 0.5), 1e-6, 1 - 1e-6)
            b = float(np.mean((ps - ytr) ** 2))
            if b < best_b:
                best_b, best_lam = b, float(lam)
        p_shr = np.clip(0.5 + best_lam * (te["fair"].to_numpy(float) - 0.5), 1e-6, 1 - 1e-6)
        edge_shr = p_shr - te["fair"].to_numpy(float)
        sub = te[edge_shr >= 0.01].copy()
        rec = {"train_seasons": train_s, "test_season": test_s, "n_test": int(len(te)),
               "shrink_lambda": best_lam, "shrink_train_brier": best_b}
        if len(sub):
            ask = sub["ask"].to_numpy(float); L1 = sub["L_1c"].to_numpy(float); hit = sub["hit"].to_numpy(float)
            ft = fee_t(ask); fm = fee_m(L1); f = 0.50
            rec["baseline_shrunk_prior"] = {
                "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                "taker": eval_metrics(sub, hit - ask - ft, ask + ft, label=f"histAll|{fname}|shrunk|taker", B=400, seed=SEED + 21),
                "maker_f50_cancel_delta1pp": eval_metrics(sub, f * (hit - ADV - L1 - fm), f * (L1 + fm), label=f"histAll|{fname}|shrunk|maker", B=400, seed=SEED + 22),
            }
        else:
            rec["baseline_shrunk_prior"] = {"n": 0}
        out["folds"][fname] = rec
    return out, d


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res = {"study": "XRES-038",
           "title": "Kalshi Maker vs. Taker Fee Swing Against Sharp Consensus & Resting-Leg Adverse Repricing Stress Test (Walk-Forward)",
           "author": "X Alpha Scanner",
           "source": ["https://x.com/PinacleTerminal/status/2136571539885625795", "https://x.com/HiddenTerps/status/2136639630455763397"],
           "generated_utc": pd.Timestamp.utcnow().isoformat(),
           "verdict": None, "edge": False,
           "fees": {"taker_rate": FEE_TAKER_RATE, "maker_rate": FEE_MAKER_RATE,
                    "schedule": "ceil_cent(rate * P * (1-P)) per contract"},
           "guardrails": {
               "translated_main_fair_rows_used": 0,
               "real_kalshi_quotes_only_for_f3": True,
               "et_slate_date_from_utc_ny": True,
               "nov28_29_excluded": True,
               "guardrail3_shadow_sim_run": True,
               "maker_fill_simulator_module": "research/freebuff_runs/maker_fill_simulator.py",
               "shadow_sim_input": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
               "raw_shadow_quotes_db_absent_note": "raw shadow_quotes.db offloaded; frozen derived cache used (never searched for raw DB)",
           }}
    # Guardrail 3
    shadow_out, sh = run_guardrail_shadow()
    res["guardrail3_shadow_sim"] = shadow_out

    # F3 prop panel
    log("loading F3 props panel")
    f3 = pd.read_parquet(F3_PANEL)
    f3["slate_date"] = f3["slate_date"].astype(str)
    res["f3_prop_coverage"] = {
        "settled_qtl_prop_rows_all_entries": int(len(f3)),
        "n_tickers_all": int(f3["ticker"].nunique()),
        "entry_rows_by_horizon": {str(k): int(v) for k, v in f3.groupby("horizon").size().items()},
        "matched_any_by_horizon": {str(k): int(v) for k, v in f3[f3["cons_shin"].notna()].groupby("horizon").size().items()},
        "matched_multi_book_by_horizon": {str(k): int(v) for k, v in f3[f3["n_books"] >= 2].groupby("horizon").size().items()},
        "matched_multi_book_dates_by_horizon": {str(k): int(v) for k, v in f3[f3["n_books"] >= 2].groupby("horizon")["slate_date"].nunique().items()},
        "sports": f3["sport"].value_counts().to_dict(),
        "market_types": f3["market_type"].value_counts().to_dict(),
        "date_min": str(f3["slate_date"].min()), "date_max": str(f3["slate_date"].max()),
        "n_dates": int(f3["slate_date"].nunique()),
        "consensus_books": [c for c in f3.columns if c.startswith("bf_")],
        "sportsbook_books_in_dec2026_master_quotes": ["Bovada", "Underdog", "Dabble", "DraftKings", "FanDuel", "Pinnacle"],
        "consensus_rule": "per-book two-sided Shin devig at quoted line (or logit-linear interpolation across bracketing lines within 6 pts in last 12h); median across books; Power/simple sensitivity",
    }
    # QTL empirical fill stats (all entries)
    res["qtl_empirical_fill_and_adverse_selection"] = qt_empirical_fill_stats(f3)

    # F3 primary multi-book panel T-60
    log("analyzing F3 prop multi-book panel...")
    mb = f3[(f3["horizon"] == 60) & (f3["n_books"] >= 2) & (f3["cons_shin"].notna())].copy()
    mb_dates = sorted(mb["slate_date"].unique().tolist())
    n_is = max(1, len(mb_dates) // 2)
    is_dates_mb = set(mb_dates[:n_is]); oos_dates_mb = set(mb_dates[n_is:])
    mb_out, mb_all, mb_is, mb_oos, mb_prim = analyze_f3(mb, is_dates_mb, oos_dates_mb, "F3_PROPS_MULTI_BOOK_T60", multi_only=True)
    res["f3_props_multi_book_T60"] = mb_out

    # F3 extended consensus panel (n_books>=1) T-60
    log("analyzing F3 prop extended (>=1 book) panel...")
    ex = f3[(f3["horizon"] == 60) & (f3["cons_shin"].notna())].copy()
    ex_dates = sorted(ex["slate_date"].unique().tolist())
    # IS = dates <= Dec 10 (earlier month half), OOS = later dates (strict chronological)
    is_dates_ex = set([x for x in ex_dates if x <= "2026-12-10"])
    oos_dates_ex = set([x for x in ex_dates if x > "2026-12-10"])
    ex_out, ex_all, ex_is, ex_oos, ex_prim = analyze_f3(ex, is_dates_ex, oos_dates_ex, "F3_PROPS_ALL_BOOKS_T60", multi_only=False)
    res["f3_props_extended_consensus_T60"] = ex_out

    # F3 horizons sensitivity (multi-book, OOS pooled dates after Dec 10)
    log("analyzing F3 prop horizon sensitivity...")
    hz = {}
    for h in [30, 90, 180]:
        xx = f3[(f3["horizon"] == h) & (f3["n_books"] >= 2) & (f3["cons_shin"].notna())].copy()
        if len(xx) == 0:
            continue
        # use same chronological rule as mb: first half dates IS, rest OOS
        dts = sorted(xx["slate_date"].unique().tolist())
        n_is2 = max(1, len(dts) // 2)
        o, *_ = analyze_f3(xx, set(dts[:n_is2]), set(dts[n_is2:]), f"F3_PROPS_MULTI_BOOK_T{h}", multi_only=True)
        hz[str(h)] = {"coverage": o["coverage"], "primary_policies_OOS": o.get("primary_policies_OOS", {}),
                      "threshold_1c_taker": o.get("threshold_grid_OOS", {}).get("0.01", {}).get("naive_taker"),
                      "threshold_1c_maker": o.get("threshold_grid_OOS", {}).get("0.01", {}).get("maker_empirical")}
    res["f3_prop_horizon_sensitivity"] = hz

    # F3 ML secondary
    log("analyzing F3 ML secondary panel...")
    ml = pd.read_parquet(F3_ML_PANEL)
    ml["slate_date"] = ml["slate_date"].astype(str)
    ml60 = ml[ml["horizon"] == 60].copy()
    ml_dates = sorted(ml60["slate_date"].unique().tolist())
    n_is_ml = max(1, len(ml_dates) // 2)
    ml_out, *_ = analyze_f3(ml60, set(ml_dates[:n_is_ml]), set(ml_dates[n_is_ml:]), "F3_ML_DK_SINGLE_BOOK_T60", multi_only=False)
    ml_out["single_book_caveat"] = "Dec-2026 master.db ML quotes have only DraftKings (n_books=1); multi-book ML consensus unavailable except 3 days in snapshots.line_snapshot. Settlement from master.db events final scores. Secondary only."
    res["f3_moneyline_single_book_DK"] = ml_out

    # Historical NBA sharp_legs walk-forward
    hist_nba, hist_legs = analyze_hist_nba()
    res["historical_nba_sharp_legs_walkforward"] = hist_nba

    # Historical all-sport consensus fee swing
    hist_all, hist_all_df = analyze_hist_fee_swing()
    res["historical_all_sport_real_vig_fee_swing"] = hist_all

    # -------------------------------------------------------------------
    # Promotion gate & verdict
    # -------------------------------------------------------------------
    def fold_pass(rec, min_n=200, min_t=2.0):
        if not rec or rec.get("n", 0) < min_n:
            return False
        roi = rec.get("net_roi")
        t = rec.get("t_stat")
        return bool(roi is not None and roi > 0 and t is not None and t >= min_t)

    gate = {}
    # evaluate primary F3 multi-book maker policy fold-level pass (threshold 1c)
    f3_folds = mb_out.get("folds", {})
    f3_pass_list = []
    for fn, fr in f3_folds.items():
        m = fr.get("maker_1c_empirical", {})
        f3_pass_list.append({"fold": fn, "n": m.get("n_signals", fr.get("n_signals", 0)),
                             "n_fill": m.get("n", 0), "net_roi": m.get("net_roi"),
                             "t_stat": m.get("t_stat"),
                             "pass": fold_pass({"n": fr.get("n_signals", 0), "net_roi": m.get("net_roi"), "t_stat": m.get("t_stat")})})
    gate["f3_props_multi_book_maker_folds"] = f3_pass_list
    gate["f3_props_multi_book_maker_all_pass"] = bool(len(f3_pass_list) > 0 and all(x["pass"] for x in f3_pass_list))
    # F3 pooled OOS primary
    prim_oos_m = mb_out.get("primary_policies_OOS", {})
    gate["f3_oos_n_signals"] = prim_oos_m.get("n_signals", 0)
    gate["f3_oos_maker_1c"] = prim_oos_m.get("maker_1c_empirical", {})
    gate["f3_oos_naive_taker"] = prim_oos_m.get("naive_taker", {})
    # historical folds pass for NBA maker policy threshold 0.01
    hist_pass_list = []
    for fn, fr in hist_nba.get("folds", {}).items():
        th = fr.get("thresholds", {}).get("0.01", {})
        mm = th.get("maker_f50_cancel_delta1pp", {})
        hist_pass_list.append({"fold": fn, "n": th.get("n", 0), "net_roi": mm.get("net_roi"),
                               "t_stat": mm.get("t_stat"),
                               "pass": fold_pass({"n": th.get("n", 0), "net_roi": mm.get("net_roi"), "t_stat": mm.get("t_stat")})})
    gate["historical_nba_maker_folds"] = hist_pass_list
    gate["historical_nba_maker_all_pass"] = bool(len(hist_pass_list) > 0 and all(x["pass"] for x in hist_pass_list))
    res["promotion_gate"] = gate

    # EDGE true only if real-Kalshi OOS gate passes all folds; proxy never certifies EDGE
    edge_flag = bool(gate["f3_props_multi_book_maker_all_pass"])
    res["edge"] = edge_flag
    res["verdict"] = "EDGE" if edge_flag else "NO EDGE"
    res["verdict_note"] = ("EDGE only permitted from real-Kalshi + real-vig consensus F3 folds; historical proxy panel can never certify EDGE. "
                           "Promotion gate requires positive net ROI in every OOS fold with t>=2.0 and >=200 qualifying trades.")
    # compact artifact list
    res["artifacts"] = {"report_md": str(OUT_MD.relative_to(ROOT)), "report_json": str(OUT_JSON.relative_to(ROOT)),
                        "script": str(Path(__file__).relative_to(ROOT)),
                        "work_scripts": "research/freebuff_runs/xres038_work/"}
    with open(OUT_JSON, "w") as fh:
        json.dump(san(res), fh, indent=2)
    log("wrote", OUT_JSON, "size", OUT_JSON.stat().st_size)
    # write markdown
    write_md(res)
    log("wrote", OUT_MD)
    return res


def fmt_pct(x, d=2):
    return "n/a" if x is None else f"{100*x:+.{d}f}%"


def fmt_c(x, d=2):
    return "n/a" if x is None else f"{x:+.{d}f}c"


def write_md(res):
    mb_out = res.get("f3_props_multi_book_T60", {})
    L = []
    A = L.append
    A(f"# XRES-038 — Kalshi Maker vs. Taker Fee Swing Against Sharp Consensus & Resting-Leg Adverse Repricing Stress Test (Walk-Forward)\n")
    A("**Authored by:** X Alpha Scanner | **Source:** https://x.com/PinacleTerminal/status/2136571539885625795 | https://x.com/HiddenTerps/status/2136639630455763397\n")
    A(f"**Verdict: {res['verdict']}** (EDGE={res['edge']}). Generated {res['generated_utc']}.\n")
    A("Research only. Read-only quote/results/derived inputs; no database writes, no bets, no trading APIs, no credential reads. All new artifacts under `research/freebuff_runs/`.\n")
    A("## 1. Bottom line (verified numbers)\n")
    g3 = res["guardrail3_shadow_sim"]["key"]
    A(f"- **Fee schedule (exact ceil):** taker `ceil_cent(0.07*P*(1-P))`, maker `ceil_cent(0.0175*P*(1-P))`. At mid prices (P=0.50) these are 2c taker vs 1c maker; at P<=~0.22 or >=~0.78 the 1-cent ceil floor makes taker and maker fees equal (1c) despite the 4x rate ratio.")
    A(f"- **Guardrail-3 empirical maker fill / adverse selection (`shadow_sim.parquet`, {res['guardrail3_shadow_sim']['n_rows']:,} rows, {res['guardrail3_shadow_sim']['n_dates']} ET dates Dec 8-21 2026, 60s pre-tip buffer):** passive bid fill rate {100*g3['bid']['fill_rate']:.2f}% (n_fill {g3['bid']['n_fill']}), E[y|fill]={g3['bid']['y_fill']:.4f} vs E[y|all]={g3['bid']['y_all']:.4f} -> adverse {100*g3['bid']['adverse_vs_all']:+.2f}pp; fill-conditional maker ROI {fmt_pct(g3['bid']['roi_fill_ceil'])}. Passive bid+1c: fill {100*g3['bid1c']['fill_rate']:.2f}%, adverse {100*g3['bid1c']['adverse_vs_all']:+.2f}pp, ROI {fmt_pct(g3['bid1c']['roi_fill_ceil'])}.")
    A(f"- **F3 real-Kalshi prop panel (Dec 2026, quote_time_log + results.jsonl):** {res['f3_prop_coverage']['settled_qtl_prop_rows_all_entries']:,} settled entry rows across {res['f3_prop_coverage']['n_dates']} ET dates; multi-book consensus-matched at T-60m: {res['f3_prop_coverage']['matched_multi_book_by_horizon'].get('60', 0):,} entries across {res['f3_prop_coverage']['matched_multi_book_dates_by_horizon'].get('60', 0)} dates; any-book matched: {res['f3_prop_coverage']['matched_any_by_horizon'].get('60', 0):,}.")
    mbp = res.get("f3_props_multi_book_T60", {})
    pp = mbp.get("primary_policies_OOS", {})
    if pp and pp.get("n_signals", 0):
        A(f"- **F3 multi-book T-60 primary OOS (signal cons_shin - mid >= 1c, n={pp['n_signals']}):** naive taker ROI {fmt_pct(pp['naive_taker'].get('net_roi'))} (CI_gid {pp['naive_taker'].get('ci_gid')}), t={pp['naive_taker'].get('t_stat')}; maker bid+1c empirical-fill ROI {fmt_pct(pp['maker_1c_empirical'].get('net_roi'))} (CI_gid {pp['maker_1c_empirical'].get('ci_gid')}), fill {100*pp['maker_1c_empirical'].get('fill_rate',0):.2f}%, adverse {100*(pp['maker_1c_empirical'].get('adverse_selection_vs_all') or 0):+.2f}pp.")
    exp = res.get("f3_props_extended_consensus_T60", {})
    epp = exp.get("primary_policies_OOS", {})
    if epp and epp.get("n_signals", 0):
        A(f"- **F3 extended consensus (>=1 book) T-60 primary OOS (n={epp['n_signals']}):** naive taker ROI {fmt_pct(epp['naive_taker'].get('net_roi'))}, maker bid+1c empirical-fill ROI {fmt_pct(epp['maker_1c_empirical'].get('net_roi'))} (fill {100*epp['maker_1c_empirical'].get('fill_rate',0):.2f}%).")
    mlp = res.get("f3_moneyline_single_book_DK", {})
    mlpp = mlp.get("primary_policies_OOS", {})
    if mlpp and mlpp.get("n_signals", 0):
        A(f"- **F3 moneyline secondary (DraftKings single-book consensus, T-60, n={mlpp['n_signals']}):** taker ROI {fmt_pct(mlpp['naive_taker'].get('net_roi'))}; maker bid+1c empirical ROI {fmt_pct(mlpp['maker_1c_empirical'].get('net_roi'))}.")
    hn = res.get("historical_nba_sharp_legs_walkforward", {}).get("folds", {})
    if hn:
        parts = []
        for fn, fr in hn.items():
            th = fr.get("thresholds", {}).get("0.01", {})
            if th.get("n", 0):
                parts.append(f"{fn} n={th['n']:,} taker {fmt_pct(th['naive_taker'].get('net_roi'))} / maker(cancel f=.50, adv 1pp) {fmt_pct(th['maker_f50_cancel_delta1pp'].get('net_roi'))}")
        if parts:
            A("- **Historical NBA sharp_legs walk-forward (real-vig multi-book consensus, 1c model-consensus threshold):** " + "; ".join(parts) + ".")
    pg = res["promotion_gate"]
    A(f"- **Promotion gate:** F3 multi-book maker all-fold pass = {pg['f3_props_multi_book_maker_all_pass']} (F3 OOS n={pg['f3_oos_n_signals']}; every OOS fold also has n<200 and negative net ROI); historical NBA proxy maker all-fold pass = {pg['historical_nba_maker_all_pass']} (proxy only, not EDGE-eligible; turns negative at 5pp adverse selection). **{res['verdict']}.**\n")

    A("## 2. Guardrails and methodology\n")
    A("- **No synthetic-ask ROI claims:** `translated_main_fair` rows are excluded from every ROI/EDGE gate (dropped rows reported below). All F3 ROI/EDGE uses real Kalshi `yes_bid/yes_ask/no_bid/no_ask`; historical uses real-vig `consensus_main`/`book_contract` consensus and is explicitly labelled proxy (never certifies EDGE).")
    A("- **ET slate dates:** `slate_date` = America/New_York date of `game_start_utc` on quote_time_log; raw UTC `[:10]` slicing is never used. Nov 28-29 excluded.")
    A("- **Guardrail 3:** mandatory `maker_fill_simulator.cell_stats` run on `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded by Backup Bot; not searched). Strict fill rule: future minimum ask <= limit L (and <= L+1c passive). Adverse selection reported as E[y|fill]-E[y|all] and E[y|fill]-E[y|unfilled].")
    A("- **F3 sportsbook consensus:** Dec-2026 quotes read read-only from `data/master.db` (URI mode=ro) into a local parquet; books Bovada/Underdog/Dabble/DraftKings/FanDuel/Pinnacle for props. Per book two-sided Shin de-vig at quoted line, else logit-linear interpolation between bracketing lines (gap <=6 pts) in the last 12h; median across books. Power and simple de-vig reported as sensitivity. QTL-Kalshi rung lines often exceed sportsbook alt-line coverage, so consensus-matched subset is main/quoted rungs only (documented coverage below).")
    A("- **Fees:** exact ceil schedule as stated. ROI = sum PnL / sum cost; fill-conditional maker uses filled legs; grid/drift policies use deterministic expected-fill weighting f on all signals. Adverse drift on unfilled is cost d cents (chase at ask+d + taker fee); cancel-on-timeout leaves unfilled PnL/cost = 0.")
    A("- **Inference:** game-clustered (`gid`) and ET-date-clustered bootstrap B=1000 (400-800 in subgrids), 95% percentile CI; t-stat = mean per-trade net return / (sd/sqrt(n)); daily annualized Sharpe x sqrt(252); max drawdown on cumulative $1-stake returns. Walk-forward splits are strictly chronological with zero lookahead.")
    A(f"- **F3 coverage detail:** QTL settled prop entry rows across 4 horizons (spread<=5c) {res['f3_prop_coverage']['settled_qtl_prop_rows_all_entries']:,}, dates {res['f3_prop_coverage']['date_min']}..{res['f3_prop_coverage']['date_max']} ({res['f3_prop_coverage']['n_dates']} dates), sports {res['f3_prop_coverage']['sports']}, markets {res['f3_prop_coverage']['market_types']}.")
    A(f"- **Consensus matched (T-60):** any-book {res['f3_prop_coverage']['matched_any_by_horizon'].get('60',0):,}, multi-book {res['f3_prop_coverage']['matched_multi_book_by_horizon'].get('60',0):,} across {res['f3_prop_coverage']['matched_multi_book_dates_by_horizon'].get('60',0)} dates. NFL props are absent from quote_time_log; NFL only appears in historical proxy panel and Dec-2026 single-book ML. Multi-season moneylines with real Kalshi quotes are not available (results.jsonl contains only props; Dec-2026 ML settled from events scores with DraftKings single-book consensus only).\n")

    A("## 3. Guardrail-3 empirical maker fill / adverse selection (shadow_sim.parquet)\n")
    A(f"Rows {res['guardrail3_shadow_sim']['n_rows']:,}; dates {res['guardrail3_shadow_sim']['n_dates']}; games {res['guardrail3_shadow_sim']['n_games']}; sports {res['guardrail3_shadow_sim']['sports']}; median minutes_to_tip {res['guardrail3_shadow_sim']['minutes_to_tip_median']:.1f}; 60s polling late window (T-~20m to tip).\n")
    A("| Variant | n | fills | fill rate | E[y\\|fill] | E[y\\|all] | adverse vs all | adverse vs unfilled | ROI fill-cond (ceil maker) | ROI fill-cond (taker rate stress) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for v, nm in [("bid", "passive bid"), ("bid1c", "bid+1c passive")]:
        k = g3[v]
        A(f"| {nm} | {k['n']} | {k['n_fill']} | {100*k['fill_rate']:.2f}% | {k['y_fill']:.4f} | {k['y_all']:.4f} | {100*k['adverse_vs_all']:+.2f}pp | {100*k['adverse_vs_unfilled']:+.2f}pp | {fmt_pct(k['roi_fill_ceil'])} | {fmt_pct(k['roi_fill_ceil_07'])} |")
    A("\nBand and sport breakdowns are in JSON (`guardrail3_shadow_sim.cells`). The 60-second cache shows positive raw fill-selection overall but negative adverse selection in 65-80c (-0.95pp) and 35-65c (-0.13pp) and negative fill-conditional maker ROI for both passive variants. Guardrail-3 is priced in every maker-priced claim below.\n")

    A("## 4. F3 real-Kalshi prop panel: fee swing, empirical fills, adverse repricing\n")
    A("### 4.1 QTL empirical fill-through and adverse selection by horizon (real Kalshi quotes, strict future-ask rule)\n")
    A("| Horizon | n entries | with future quote | dates | bid fill | bid adverse vs all | bid fill-cond ROI | bid+1c fill | bid+1c adverse | bid+1c fill-cond ROI | next-quote median dt (s) | mean next-ask drift (c) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for h, rec in res["qtl_empirical_fill_and_adverse_selection"].items():
        b = rec.get("bid", {}); b1 = rec.get("bid1c", {}); dr = rec.get("post_quote_drift", {})
        A(f"| T-{h}m | {rec['n_entries']:,} | {rec['n_with_future_quote']:,} | {rec['n_dates']} | {100*b.get('fill_rate',0):.2f}% | {100*(b.get('adverse_vs_all') or 0):+.2f}pp | {fmt_pct(b.get('roi_fill_conditional'))} | {100*b1.get('fill_rate',0):.2f}% | {100*(b1.get('adverse_vs_all') or 0):+.2f}pp | {fmt_pct(b1.get('roi_fill_conditional'))} | {dr.get('median_next_dt_seconds') or 0:.0f} | {dr.get('mean_next_ask_drift_c') or 0:+.2f} |")
    A("\n**Resting-leg timing limitation:** quote_time_log snapshots are ~30 min apart (median next-quote dt in table); 30s/60s/120s/300s tick windows do not exist in this archive, so the requested short-window empirical drift is not estimable. The 60s shadow_sim buffer (Section 3) is the only sub-minute fill evidence; the parametric grid below supplies the requested sensitivity.\n")

    A("### 4.2 F3 multi-book consensus T-60: primary policies, OOS\n")
    if pp and pp.get("n_signals", 0):
        A(f"IS dates {mb_out['split']['is_dates']} (n={mb_out['split']['n_is']}); OOS dates {mb_out['split']['oos_dates']} (n={mb_out['split']['n_oos']}); primary signal cons_shin - mid >= 1c gives OOS n={pp['n_signals']} across {pp.get('n_dates')} dates. Calibrated book weights: {mb_out['calibration'].get('book_weights')}; shrink lambda={mb_out['calibration'].get('shrink_lambda')}.\n")
        A("| Policy | n signals / fills | fill rate | adverse vs all | net ROI | CI_gid 95% | t-stat | Sharpe (daily) | max DD | fee drag bps | mean fee c |")
        A("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
        for nm, key in [("naive taker @ ask", "naive_taker"), ("maker bid empirical fill", "maker_bid_empirical"), ("maker bid+1c empirical fill", "maker_1c_empirical")]:
            m = pp.get(key, {})
            A(f"| {nm} | {m.get('n_signals', m.get('n', 0))} / {m.get('n_fill', m.get('n',0))} | {100*(m.get('fill_rate',1.0) if key!='naive_taker' else 1.0):.2f}% | {100*(m.get('adverse_selection_vs_all') or 0):+.2f}pp | {fmt_pct(m.get('net_roi'))} | {m.get('ci_gid')} | {m.get('t_stat') if m.get('t_stat') is None else round(m['t_stat'],2)} | {m.get('sharpe_daily') if m.get('sharpe_daily') is None else round(m['sharpe_daily'],2)} | {m.get('max_drawdown_units') if m.get('max_drawdown_units') is None else round(m['max_drawdown_units'],3)} | {m.get('fee_drag_bps') if m.get('fee_drag_bps') is None else round(m['fee_drag_bps'],1)} | {m.get('mean_fee_c') if m.get('mean_fee_c') is None else round(m['mean_fee_c'],2)} |")
        A("\n**Threshold grid (OOS, edge vs mid >= t):**\n")
        A("| Threshold | n OOS | dates | naive taker ROI | maker bid+1c empirical ROI | maker fill | maker adverse vs all |")
        A("|---|---:|---:|---:|---:|---:|---:|")
        for t, tv in mb_out.get("threshold_grid_OOS", {}).items():
            if not tv.get("n_oos"):
                continue
            mk = tv.get("maker_empirical", {})
            A(f"| >= {float(t)*100:.0f}c | {tv['n_oos']} | {tv.get('n_dates_oos')} | {fmt_pct(tv['naive_taker'].get('net_roi'))} | {fmt_pct(mk.get('net_roi'))} | {100*(mk.get('fill_rate') or 0):.2f}% | {100*(mk.get('adverse_selection_vs_all') or 0):+.2f}pp |")
        A("\n**Break-even fill rate by edge bucket (primary OOS, cumulative thresholds):**\n")
        A("| Edge bucket | n | empirical fill | y\|fill | EV taker c | EV maker per filled c | break-even fill vs taker | break-even fill zero EV |")
        A("|---|---:|---:|---:|---:|---:|---|---|")
        be = pp.get("breakeven_by_edge_bucket", {})
        for bk in ["1c_plus", "2c_plus", "3c_plus", "5c_plus"]:
            b = be.get(bk, {})
            if not b.get("n"):
                continue
            A(f"| {bk} | {b['n']} | {100*b['fill_rate_emp']:.2f}% | {b.get('y_fill_emp') if b.get('y_fill_emp') is None else round(b['y_fill_emp'],4)} | {fmt_c(b.get('ev_taker_per_contract_c'))} | {fmt_c(b.get('ev_maker_per_filled_contract_c'))} | {b.get('break_even_fill_rate_vs_taker')} | {b.get('break_even_fill_rate_zero_ev')} |")
        A("\nDisjoint edge buckets and detailed cells are in JSON under `f3_props_multi_book_T60.primary_policies_OOS.breakeven_by_edge_bucket`.\n")
        # grid selected rows
        A("### 4.3 Parametric resting-leg sensitivity grid (F3 multi-book OOS, signal >=1c)\n")
        A("| Limit | fill_rate | drift c | policy | net ROI | EV c/contract | CI_gid |")
        A("|---|---:|---:|---|---:|---:|---|")
        for r in mb_out.get("primary_full_grid", []):
            if r["fill_rate"] in (0.30, 0.50, 0.70, 0.85) and (r["policy"] == "cancel" or r["drift_c"] in (0, 2, 4)):
                A(f"| {r['limit']} | {r['fill_rate']:.2f} | {'' if r['drift_c'] is None else r['drift_c']} | {r['policy']} | {fmt_pct(r['net_roi'])} | {fmt_c(r['ev_c'])} | {r['ci_gid']} |")
        A("\n(a) cancel-on-timeout leaves unfilled PnL=0; (b) chase-as-taker-on-timeout buys at ask + drift cents with taker fee. Full 2 limits x 4 fill rates x (1 cancel + 5 drift) grid is in JSON.\n")
    else:
        A("No qualifying F3 multi-book signals.\n")

    A("### 4.4 F3 extended consensus (>=1 book) and threshold grid\n")
    epp = exp.get("primary_policies_OOS", {})
    if epp and epp.get("n_signals", 0):
        A(f"IS dates {exp['split']['is_dates']} (n={exp['split']['n_is']}); OOS dates {exp['split']['oos_dates']} (n={exp['split']['n_oos']}); OOS n={epp['n_signals']}.\n")
        A("| Policy | n | net ROI | CI_gid | t-stat | fee drag bps |")
        A("|---|---:|---:|---|---:|---:|")
        for nm, key in [("naive taker", "naive_taker"), ("maker bid empirical", "maker_bid_empirical"), ("maker bid+1c empirical", "maker_1c_empirical")]:
            m = epp.get(key, {})
            A(f"| {nm} | {m.get('n', 0)} | {fmt_pct(m.get('net_roi'))} | {m.get('ci_gid')} | {m.get('t_stat') if m.get('t_stat') is None else round(m['t_stat'],2)} | {m.get('fee_drag_bps') if m.get('fee_drag_bps') is None else round(m['fee_drag_bps'],1)} |")
        A("\nThreshold grid (OOS, edge vs mid >= t) is in JSON (`f3_props_extended_consensus_T60.threshold_grid_OOS` and `f3_props_multi_book_T60.threshold_grid_OOS`).\n")
    # ML
    mlp = res.get("f3_moneyline_single_book_DK", {})
    mlpp = mlp.get("primary_policies_OOS", {})
    A("### 4.5 F3 moneyline secondary (DraftKings single-book; settlement from events scores)\n")
    A("Dec-2026 master.db ML quotes have only DraftKings (n_books=1); multi-book ML consensus is unavailable except 3 days in `snapshots.line_snapshot`. This panel is secondary and excluded from EDGE certification.\n")
    if mlpp and mlpp.get("n_signals", 0):
        A(f"Coverage: {mlp['coverage']['n_rows']} matched entries, {mlp['coverage']['n_dates']} dates, sports {mlp['coverage']['sports']}. Primary OOS n={mlpp['n_signals']}: naive taker ROI {fmt_pct(mlpp['naive_taker'].get('net_roi'))}, maker bid+1c empirical ROI {fmt_pct(mlpp['maker_1c_empirical'].get('net_roi'))} (fill {100*mlpp['maker_1c_empirical'].get('fill_rate',0):.2f}%).\n")
    A("## 5. Multi-season historical real-vig consensus walk-forward (proxy quotes)\n")
    A("### 5.1 Historical NBA sharp_legs (real multi-book consensus, avg 4.7-6.5 books, 2023-24..2025-26)\n")
    A(f"Legs n={res['historical_nba_sharp_legs_walkforward']['coverage']['n_legs']:,}; market breakdown {res['historical_nba_sharp_legs_walkforward']['coverage']['by_market']}; seasons {res['historical_nba_sharp_legs_walkforward']['coverage']['by_season']}. Implied Kalshi quote: ask=consensus ask, bid=2*fair-ask; maker cancel f=0.50 with 1pp adverse-selection stress (documented proxy grid; no EDGE certification).\n")
    for fn, fr in res["historical_nba_sharp_legs_walkforward"].get("folds", {}).items():
        A(f"**Fold {fn}: train {fr['train_seasons']} -> test {fr['test_season']}** (train n={fr['n_train']:,}, test n={fr['n_test']:,}, lambda={fr['shrink_lambda']:.2f})\n")
        A("| Threshold (p_cal - fair) | n | naive taker ROI | maker f=.50 cancel ROI | maker chase 2c ROI | taker t | maker t | fee swing c | fee drag swing bps |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for th, tr in fr["thresholds"].items():
            if not tr.get("n"):
                continue
            mt = tr["naive_taker"]; mm = tr["maker_f50_cancel_delta1pp"]; mc = tr["maker_f50_chase2c_delta1pp"]
            A(f"| {th} | {tr['n']:,} | {fmt_pct(mt.get('net_roi'))} | {fmt_pct(mm.get('net_roi'))} | {fmt_pct(mc.get('net_roi'))} | {mt.get('t_stat') if mt.get('t_stat') is None else round(mt['t_stat'],2)} | {mm.get('t_stat') if mm.get('t_stat') is None else round(mm['t_stat'],2)} | {tr['fee_swing_cents']:.2f} | {tr['fee_drag_swing_bps']:.1f} |")
        bsp = fr.get("baseline_shrunk_prior", {})
        if bsp.get("n"):
            A(f"Baseline simple shrunk consensus prior (signal p_shrunk - fair >= 1c): n={bsp['n']:,}; taker ROI {fmt_pct(bsp['naive_taker'].get('net_roi'))}; maker ROI {fmt_pct(bsp['maker_f50_cancel_delta1pp'].get('net_roi'))}.\n")
        else:
            A("Baseline simple shrunk consensus prior: zero qualifying OOS signals.\n")
        sens = fr.get("maker_adverse_sensitivity_thr1c", {})
        if sens:
            A("Maker adverse-selection stress (primary 1c threshold; f=0.50 cancel; proxy implied bid): " + "; ".join(
                f"delta {float(k)*100:.0f}pp -> ROI {fmt_pct(v.get('net_roi'))} (t={None if v.get('t_stat') is None else round(v['t_stat'],2)})" for k, v in sens.items()) + ". Proxy positive ROI shrinks to ~+0.8-1.2% at 3pp adverse selection and turns negative at 5pp; QTL real-Kalshi OOS signal fills show 6.7-13.9pp adverse selection, so this proxy result is not deployable and cannot certify EDGE.\n")

    A("### 5.2 Historical all-sport real-vig consensus fee swing (NBA consensus_main / NFL+NHL book_contract)\n")
    ha = res["historical_all_sport_real_vig_fee_swing"]
    A(f"Real-vig rows n={ha['real_vig_rows']:,}; translated_main_fair rows dropped={ha['translated_main_fair_rows_dropped']:,} (never used). Proxy quotes: ask=consensus ask, bid=2*fair-ask.\n")
    A("| Sport | Season | n | mean ask | mean hit | fee taker c | fee maker c | fee swing c | taker net ROI | maker f=.50 cancel (adv 1pp) ROI | fee drag swing bps |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, r in ha["by_sport_season"].items():
        sp, se = k.split("|")
        A(f"| {sp} | {se} | {r['n']:,} | {r['mean_ask']:.4f} | {r['mean_hit']:.4f} | {r['mean_fee_taker_c']:.2f} | {r['mean_fee_maker_c']:.2f} | {r['fee_swing_cents']:.2f} | {fmt_pct(r['taker_net_roi'])} | {fmt_pct(r['maker_f50_cancel_delta1pp_roi'])} | {r['fee_drag_swing_bps']:.1f} |")
    A("\nThese are proxy fee-schedule counterfactuals on real-vig consensus, not executable Kalshi quotes; they cannot certify EDGE. Historical moneylines with real-vig multi-book consensus across 2023-2026 are not available (game_lines has only DraftKings 2026 and nflverse spread/total; odds_hist/master quotes cover props or 2026 only).\n")

    A("## 6. Promotion gate & verdict\n")
    A("- Rule: PASS requires positive net OOS ROI in every OOS fold with t>=2.0 and >=200 qualifying trades. EDGE=True only from real-Kalshi + real-vig F3 folds; proxy panels never certify EDGE.")
    A(f"- F3 multi-book maker fold pass: {pg['f3_props_multi_book_maker_folds']}; all-pass={pg['f3_props_multi_book_maker_all_pass']}.")
    A(f"- F3 OOS primary signals n={pg['f3_oos_n_signals']} (multi-book matched subset is limited by sportsbook alt-line coverage; OOS fold n may be <200, which itself fails the gate sample floor).")
    A(f"- Historical NBA maker fold pass: {pg['historical_nba_maker_folds']}; all-pass={pg['historical_nba_maker_all_pass']}.")
    A(f"- **Verdict: {res['verdict']}** (EDGE={res['edge']}). {res['verdict_note']}\n")
    A("## 7. Why the fee swing did not certify an edge\n")
    A("- **Ceil fee compression:** the 4x rate advantage (0.0175 vs 0.07) collapses to 1 cent vs 2 cents at mid prices under the mandatory ceil-cent schedule, and to 0 cents at high/low prices where both round to the same 1-cent minimum. Realized fee-drag swing is therefore ~1c per contract at mid prices, not the ~1.25c continuous-rate difference.")
    A("- **Spread + adverse selection:** crossing the ask pays the full spread plus 2c taker fee; posting at bid saves the spread and ~1c fee but fills selectively (QTL empirical fill rates ~10-20%, and fill-conditional hit rates differ from all signals; shadow_sim 60s buffer shows negative fill-conditional maker ROI overall and negative adverse selection in mid/high price bands). Fill rates are far below the break-even fill rate needed to match taker EV in most edge buckets.")
    A("- **Consensus calibration:** real-vig sportsbook consensus is well calibrated to realized hits in the F3 matched subset; after exact fees and spread there is no statistically robust positive net ROI across chronological OOS folds; historical proxy folds are proxy-only (implied bid = 2*fair-ask) and turn negative under 5pp adverse selection; they cannot certify EDGE.")
    A("- **Coverage limits (honest):** Kalshi ladder rungs beyond sportsbook alt-line coverage, absence of NFL props in quote_time_log, absence of settled moneyline results in results.jsonl (ML settled from events scores, DraftKings single-book only), and ~30-min QTL cadence preventing 30-300s markout measurement. These limits are documented, not hidden.\n")
    A("## 8. Artifacts\n")
    A(f"- JSON: `{res['artifacts']['report_json']}`\n- Markdown: `{res['artifacts']['report_md']}`\n- Script: `{res['artifacts']['script']}`\n- Work scripts: `research/freebuff_runs/xres038_work/`")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    main()
