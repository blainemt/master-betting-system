#!/usr/bin/env python3
"""FBQ-FS-20261229-1534-0094: microstructure_rfq_timing walk-forward variants G1-G7.

New variants beyond fbq886 (A-E) and FBQ-FS-20261228-1733-0022 (F1-F6):
  G1 shadow_maker_adverse_selection: reusable maker_fill_simulator on shadow_sim.parquet,
     strict min ask <= L at bid and bid+1c, fill-conditional adverse selection (CoS-064).
  G2 full_f3_maker_adverse_selection: same strict maker simulator on the full multi-date
     quote_time_log F3 panel (19 ET dates, 61k legs) at horizon 90.
  G3 quote_refresh_depth_imbalance: FBQ-562 features (side-book depth imbalance, ask change,
     prior-snapshot count) high/low per train-fold median, OOS real-ask taker ROI.
  G4 taker_entry_timing_frontier: horizon 60/90/180/30 (FBQ-443) real-ask calibration/ROI.
  G5 spread_compression_timing: first-to-entry spread compression high/low per train fold,
     OOS real-ask taker ROI (FBQ-536 / FBQ-428).
  G6 liquidity_tier_maker_taker: spread tier 1c/2c/3-5c and volume tier real-ask ROI (FBQ-473).
  G7 near_miss_inverse_full_F3: max-volume main rung vs adjacent ladder near-miss rung, YES/NO
     (inverse side), paired hit contrasts and exact same-ticker inverse check.

Read-only derived inputs only. All data ET slate_date <= 2026-12-26. Real Kalshi bid/ask only,
no translated_main_fair/synthetic fair. Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # research/freebuff_runs
STUDY = "FBQ-FS-20261229-1534-0094"
FAMILY = "microstructure_rfq_timing"
CUTOFF = "2026-12-26"
OOS_MIN = "2026-12-09"  # union of the 3 expanding walk-forward fold test windows
PANEL = HERE / "full_f3_entries.parquet"
SHADOW = ROOT / "fbq404_work" / "shadow_sim.parquet"
B_BOOT = 400
MIN_N_FORMAL = 20
MIN_DATES_FORMAL = 3
ALPHA = 0.05

sys.path.insert(0, str(ROOT / "fbq667_work"))
import maker_fill_simulator as mfs  # noqa: E402

SPORTS = ["NBA", "NCAAB", "NHL"]
SPORT_KEYS = ["ALL", "NBA", "NCAAB", "NHL"]
LIMITS = [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]
BANDS = [("ALL35-95", 0.35, 0.95), ("35-65", 0.35, 0.65), ("65-80", 0.65, 0.80), ("80-95", 0.80, 0.95)]
FOLDS = [
    ("F1", "2026-12-08", "2026-12-09", "2026-12-13"),
    ("F2", "2026-12-13", "2026-12-14", "2026-12-18"),
    ("F3", "2026-12-18", "2026-12-19", "2026-12-26"),
]

LEDGER = []


def in_band(ask, lo, hi, first=False):
    a = np.asarray(ask, float)
    if first:
        return (a >= lo - 1e-12) & (a <= hi + 1e-12)
    return (a > lo + 1e-12) & (a <= hi + 1e-12)


def ledger_row(phase, variant, sport, period, mtype, band, side, near_miss, inverse_side,
               n, n_dates, n_games, stat_name, stat, ci, p, formal, note=""):
    LEDGER.append({
        "phase": phase, "study_id": STUDY, "family": FAMILY, "variant_id": variant,
        "sport": sport, "period": period, "mtype": mtype, "band": band, "side": side,
        "near_miss": bool(near_miss), "inverse_side": bool(inverse_side),
        "n": int(n) if n is not None else None,
        "n_dates": int(n_dates) if n_dates is not None else None,
        "n_games": int(n_games) if n_games is not None else None,
        "stat_name": stat_name,
        "stat": None if stat is None or (isinstance(stat, float) and not math.isfinite(stat)) else float(stat),
        "ci_lo": None if ci is None or ci[0] is None or not math.isfinite(ci[0]) else float(ci[0]),
        "ci_hi": None if ci is None or ci[1] is None or not math.isfinite(ci[1]) else float(ci[1]),
        "p": None if p is None or not math.isfinite(p) else float(p),
        "q_bh": None, "holm": None, "formal": bool(formal), "note": note,
    })


def finalize_ledger(path):
    formal = [r for r in LEDGER if r["formal"]]
    pv = np.array([r["p"] if r["p"] is not None else np.nan for r in formal], float)
    q = mfs.bh_adjust(pv)
    h = mfs.holm_adjust(pv)
    for i, r in enumerate(formal):
        r["q_bh"] = None if not np.isfinite(q[i]) else float(q[i])
        r["holm"] = None if not np.isfinite(h[i]) else float(h[i])
    cols = ["phase", "study_id", "variant_id", "sport", "period", "mtype", "band", "side",
            "near_miss", "inverse_side", "n", "n_dates", "n_games", "stat_name", "stat",
            "ci_lo", "ci_hi", "p", "q_bh", "holm", "formal", "note"]
    with open(path, "w", newline="") as f:
        w = pd.DataFrame(LEDGER)[cols]
        w.to_csv(f, index=False)
    return formal


# ------------------------------------------------------------------------------------
# taker real-ask cluster bootstrap
# ------------------------------------------------------------------------------------
def taker_cell(df, B=B_BOOT, seed=0):
    """Real-ask taker cell: ROI post exact taker fee + hit-ask gap, date & game cluster boot."""
    if df is None or len(df) == 0:
        return None
    y = df["hit"].to_numpy(float)
    a = df["ask"].to_numpy(float)
    # Flat-$1 stake ROI matching frozen_evaluator (stake='dollar'): contracts=1/ask.
    contracts = 1.0 / a
    fee = np.ceil(mfs.FEE_TAKER_RATE * contracts * a * (1.0 - a) * 100.0 - 1e-12) / 100.0
    pnl = contracts * (y - a) - fee
    cost = contracts * a + fee
    # One-contract ROI reported in note for reference to prior-study ledger convention.
    fee1 = mfs.taker_fee_ceil(a)
    pnl1 = y - a - fee1
    cost1 = a + fee1
    gap = y - a
    n = len(df)
    point = {
        "n": int(n),
        "n_dates": int(df["slate_date"].nunique()),
        "n_games": int(df["gid"].nunique()),
        "mean_ask": float(a.mean()),
        "hit": float(y.mean()),
        "gap": float(gap.mean()),
        "roi": float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None,
        "roi_one_contract": float(pnl1.sum() / cost1.sum()) if cost1.sum() > 0 else None,
        "brier": float(np.mean((a - y) ** 2)),
    }

    def boot(col, seed_i):
        codes, uniq = pd.factorize(df[col].astype(str).to_numpy(), sort=False)
        C = len(uniq)
        if C < 2:
            return None
        g_n = np.bincount(codes, minlength=C).astype(float)
        g_pnl = np.bincount(codes, weights=pnl, minlength=C)
        g_cost = np.bincount(codes, weights=cost, minlength=C)
        g_gap = np.bincount(codes, weights=gap, minlength=C)
        rng = np.random.default_rng(seed_i)
        idx = rng.integers(0, C, size=(B, C))
        n_b = g_n[idx].sum(1)
        cost_b = g_cost[idx].sum(1)
        pnl_b = g_pnl[idx].sum(1)
        gap_b = g_gap[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            roi_b = np.where(cost_b > 0, pnl_b / cost_b, np.nan)
            gap_bm = np.where(n_b > 0, gap_b / n_b, np.nan)
        roi_b = roi_b[np.isfinite(roi_b)]
        gap_bm = gap_bm[np.isfinite(gap_bm)]
        out = {"n_clusters": int(C)}
        if len(roi_b):
            out["roi_ci"] = [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))]
            out["p_roi_le0"] = float((np.sum(roi_b <= 0) + 1) / (len(roi_b) + 1))
        if len(gap_bm):
            out["gap_ci"] = [float(np.percentile(gap_bm, 2.5)), float(np.percentile(gap_bm, 97.5))]
            p_lo = (np.sum(gap_bm <= 0) + 1) / (len(gap_bm) + 1)
            p_hi = (np.sum(gap_bm >= 0) + 1) / (len(gap_bm) + 1)
            out["p_gap_two"] = float(min(1.0, 2 * min(p_lo, p_hi)))
        return out

    bg = boot("gid", seed + 17)
    bd = boot("slate_date", seed + 100003)
    return {"point": point, "ci_gid": bg, "ci_date": bd}


def taker_note(res):
    p = res["point"]
    bd = res["ci_date"] or {}
    bg = res["ci_gid"] or {}
    ci = bd.get("roi_ci") or [None, None]
    return (f"mean_ask={p['mean_ask']:.4f} hit={p['hit']:.4f} gap_pp={100*p['gap']:.2f} "
            f"p_gap_two={bd.get('p_gap_two')} roi_ci_date=[{ci[0]},{ci[1]}] "
            f"p_roi_le0_date={bd.get('p_roi_le0')} p_roi_le0_gid={bg.get('p_roi_le0')} "
            f"roi_one_contract={p.get('roi_one_contract')}")


def log_taker_cell(variant, df, sport, period, mtype, band, side, near_miss, inverse_side,
                   formal, seed, fold_note=""):
    res = taker_cell(df, seed=seed)
    if res is None:
        return None
    p = res["point"]
    bd = res["ci_date"] or {}
    bg = res["ci_gid"] or {}
    ci = bd.get("roi_ci") or [None, None]
    p_d = bd.get("p_roi_le0")
    p_g = bg.get("p_roi_le0")
    pv = max([x for x in [p_d, p_g] if x is not None]) if (p_d is not None or p_g is not None) else None
    ledger_row("V_formal" if formal else "V_diag", variant, sport, period, mtype, band, side,
               near_miss, inverse_side, p["n"], p["n_dates"], p["n_games"],
               "roi_post_fee_flat1usd", p["roi"], ci, pv, formal,
               note=taker_note(res) + ((" " + fold_note) if fold_note else ""))
    return res


# ------------------------------------------------------------------------------------
# maker cell (reusable maker_fill_simulator)
# ------------------------------------------------------------------------------------
def log_maker_cell(variant, df, sport, period, band, limit_name, limit_col, fill_col,
                   formal, seed, fold_note=""):
    if df is None or len(df) == 0:
        return None
    st = mfs.cell_stats(df, limit_col, fill_col, B=B_BOOT, seed=seed, rate=mfs.FEE_MAKER_RATE,
                        include_date=True)
    if st is None:
        return None
    pt = st["point"]
    bd = st.get("ci_date") or {}
    bg = st.get("ci_gid") or {}
    ci = bd.get("roi_fill_ceil") or [None, None]
    p_d = bd.get("p_roi_fill_pos")
    p_g = bg.get("p_roi_fill_pos")
    p = max([x for x in [p_d, p_g] if x is not None]) if (p_d is not None or p_g is not None) else None
    nfill = pt.get("n_fill")
    note = (f"limit={limit_name} horizon={pt.get('n') and period} n_fill={nfill} "
            f"fill_rate={pt.get('fill_rate'):.4f} y_fill={pt.get('y_fill')} y_all={pt.get('y_all'):.4f} "
            f"adverse_vs_all={pt.get('adverse_vs_all')} edge_cents_fill={pt.get('edge_cents_fill')} "
            f"roi_ci_date={ci} p_gid={bg.get('p_roi_fill_pos')} ci_gid={bg.get('roi_fill_ceil')}"
            + ((" " + fold_note) if fold_note else ""))
    ledger_row("V_formal" if formal else "V_diag", variant, sport, period, "FILL_ROI", band, "both",
               False, False, pt.get("n"), pt.get("n_dates"), pt.get("n_games"),
               "roi_fill_ceil_maker", pt.get("roi_fill_ceil"), ci, p, formal, note=note)
    return st


# ------------------------------------------------------------------------------------
# helpers for feature walk-forward
# ------------------------------------------------------------------------------------
def add_features(df):
    df = df.copy()
    df["depth_imb"] = (df["yes_bid_size"] - df["yes_ask_size"]) / (
        (df["yes_bid_size"] + df["yes_ask_size"]).replace(0, np.nan))
    df["ask_chg"] = df["ask"] - df["prev_ask"]
    df["spread_comp"] = df["first_spread"] - df["spread"]
    return df


def walkforward_split(h, feature, sport_key):
    """Return OOS test rows with level high/low using train-only fold medians."""
    parts = []
    for fname, tr_max, te_min, te_max in FOLDS:
        tr = h[(h["slate_date"] <= tr_max)]
        te = h[(h["slate_date"] >= te_min) & (h["slate_date"] <= te_max)]
        if sport_key != "ALL":
            tr = tr[tr["sport"] == sport_key]
            te = te[te["sport"] == sport_key]
        tr_f = tr[feature].dropna()
        if len(tr_f) == 0 or len(te) == 0:
            continue
        thr = float(tr_f.median())
        te = te[te[feature].notna()].copy()
        te["level"] = np.where(te[feature] > thr, "high", "low")
        te["fold"] = fname
        te["thr"] = thr
        parts.append(te)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


# ------------------------------------------------------------------------------------
# G1/G2 maker sims
# ------------------------------------------------------------------------------------
def run_maker_variants(full):
    # G1: shadow_sim.parquet via maker_fill_simulator (CoS-064 required)
    sh = mfs.standardize_shadow_cache(SHADOW)
    sh = sh[sh["slate_date"].astype(str) <= CUTOFF].copy()
    sh_cross = int(sh["ask_crosses_bid_pretip"].sum())
    sh["ask"] = pd.to_numeric(sh["ask"], errors="coerce")
    sh = sh[sh["ask"].between(0.35, 0.95)].copy()
    seed = 1000
    g1_cells = []
    for sport in SPORTS:
        for limit_name, lcol, fcol in LIMITS:
            for band, lo, hi in BANDS:
                sub = sh[sh["sport"] == sport]
                if band == "ALL35-95":
                    sub = sub[sub["ask"].between(lo, hi)]
                else:
                    sub = sub[(sub["ask"] > lo + 1e-12) & (sub["ask"] <= hi + 1e-12)]
                if len(sub) == 0:
                    continue
                st = log_maker_cell("G1_shadow_maker_adverse_selection", sub, sport, "shadow",
                                    band, limit_name, lcol, fcol, True, seed)
                if st:
                    g1_cells.append({"sport": sport, "band": band, "limit": limit_name,
                                     "n": st["point"]["n"], "n_fill": st["point"]["n_fill"]})
                seed += 1
    # G2: full F3 panel horizon 90, walk-forward OOS test dates >= 2026-12-09 (13 ET dates)
    h90 = full[(full["horizon"] == 90) & (full["slate_date"] >= OOS_MIN)].copy()
    h90 = h90[h90["ask"].between(0.35, 0.95)].copy()
    g2_cells = []
    for sport in SPORTS:
        for limit_name, lcol, fcol in LIMITS:
            for band, lo, hi in BANDS:
                sub = h90[h90["sport"] == sport]
                if band == "ALL35-95":
                    sub = sub[sub["ask"].between(lo, hi)]
                else:
                    sub = sub[(sub["ask"] > lo + 1e-12) & (sub["ask"] <= hi + 1e-12)]
                if len(sub) == 0:
                    continue
                st = log_maker_cell("G2_full_f3_maker_adverse_selection", sub, sport, "h90",
                                    band, limit_name, lcol, fcol, True, seed)
                if st:
                    g2_cells.append({"sport": sport, "band": band, "limit": limit_name,
                                     "n": st["point"]["n"], "n_fill": st["point"]["n_fill"]})
                seed += 1
    # G2 diagnostic: OOS horizon 60 and 180 pooled ALL sports, bid, ALL35-95; full-panel h90 ALL
    for hz in [60, 180]:
        sub = full[(full["horizon"] == hz) & (full["slate_date"] >= OOS_MIN) &
                   (full["ask"].between(0.35, 0.95))]
        log_maker_cell("G2_full_f3_maker_adverse_selection", sub, "ALL", f"h{hz}", "ALL35-95",
                       "bid", "L_bid", "fill_bid", False, seed)
        seed += 1
    for lname, lcol, fcol in LIMITS:
        sub = full[(full["horizon"] == 90) & (full["ask"].between(0.35, 0.95))]
        log_maker_cell("G2_full_f3_maker_adverse_selection", sub, "ALL", "h90_full19", "ALL35-95",
                       lname, lcol, fcol, False, seed)
        seed += 1
    return {
        "shadow_crossing_events": sh_cross,
        "g1_cells": g1_cells,
        "g2_cells": g2_cells,
    }


# ------------------------------------------------------------------------------------
# G3/G5 feature variants
# ------------------------------------------------------------------------------------
def run_feature_variants(full):
    h90 = full[full["horizon"] == 90].copy()
    h90 = add_features(h90)
    seed = 5000
    g3_cells, g5_cells = [], []
    # G3: depth_imb, ask_chg, quote_seq_pos (prior snapshot count; no lookahead)
    for feature in ["depth_imb", "ask_chg", "quote_seq_pos"]:
        for sport_key in SPORT_KEYS:
            oos = walkforward_split(h90, feature, sport_key)
            if len(oos) == 0:
                continue
            for level in ["low", "high"]:
                sub = oos[oos["level"] == level]
                formal = len(sub) >= MIN_N_FORMAL and sub["slate_date"].nunique() >= MIN_DATES_FORMAL
                thr_note = ("thr_by_fold=" + ",".join(
                    f"{fn}:{thr:.4g}" for fn, thr in
                    oos[oos["level"] == level].groupby("fold")["thr"].first().items()))
                res = log_taker_cell("G3_quote_refresh_depth_imbalance", sub, sport_key, "h90",
                                     "TAKER_ROI", "ALL35-95", "both", False, False, formal, seed,
                                     fold_note=f"feature={feature} level={level} {thr_note}")
                if res:
                    g3_cells.append({"feature": feature, "sport": sport_key, "level": level,
                                     "n": res["point"]["n"], "roi": res["point"]["roi"],
                                     "gap_pp": 100 * res["point"]["gap"]})
                seed += 1
    # G5: spread_comp high/low per train fold median
    for sport_key in SPORT_KEYS:
        oos = walkforward_split(h90, "spread_comp", sport_key)
        if len(oos) == 0:
            continue
        for level in ["low", "high"]:
            sub = oos[oos["level"] == level]
            formal = len(sub) >= MIN_N_FORMAL and sub["slate_date"].nunique() >= MIN_DATES_FORMAL
            thr_note = ("thr_by_fold=" + ",".join(
                f"{fn}:{thr:.4g}" for fn, thr in
                oos[oos["level"] == level].groupby("fold")["thr"].first().items()))
            res = log_taker_cell("G5_spread_compression_timing", sub, sport_key, "h90",
                                 "TAKER_ROI", "ALL35-95", "both", False, False, formal, seed,
                                 fold_note=f"feature=spread_comp level={level} {thr_note}")
            if res:
                g5_cells.append({"sport": sport_key, "level": level, "n": res["point"]["n"],
                                 "roi": res["point"]["roi"]})
            seed += 1
    return {"g3_cells": g3_cells, "g5_cells": g5_cells}


# ------------------------------------------------------------------------------------
# G4 horizon frontier & G6 liquidity tiers
# ------------------------------------------------------------------------------------
def run_horizon_liquidity(full):
    seed = 7000
    g4_cells, g6_cells = [], []
    oos = full[full["slate_date"] >= OOS_MIN].copy()
    for hz in [30, 60, 90, 180]:
        sub_h = oos[oos["horizon"] == hz]
        for sport_key in SPORT_KEYS:
            sub = sub_h if sport_key == "ALL" else sub_h[sub_h["sport"] == sport_key]
            if len(sub) == 0:
                continue
            formal = (hz != 30) and len(sub) >= MIN_N_FORMAL and sub["slate_date"].nunique() >= MIN_DATES_FORMAL
            res = log_taker_cell("G4_taker_entry_timing_frontier", sub, sport_key, f"h{hz}",
                                 "TAKER_ROI", "ALL35-95", "both", False, False, formal, seed,
                                 fold_note="walk-forward OOS folds; horizon cells overlap same legs across horizons")
            if res:
                g4_cells.append({"horizon": hz, "sport": sport_key, "n": res["point"]["n"],
                                 "roi": res["point"]["roi"], "gap_pp": 100 * res["point"]["gap"]})
            seed += 1
    # G4 diagnostic: full 19-date panel h90 ALL
    log_taker_cell("G4_taker_entry_timing_frontier", full[full["horizon"] == 90], "ALL", "h90_full19",
                   "TAKER_ROI", "ALL35-95", "both", False, False, False, seed,
                   fold_note="full 19-date panel robustness (no fitted parameters)")
    seed += 1
    # G6 spread tier on horizon 90, OOS test dates
    h90 = full[(full["horizon"] == 90) & (full["slate_date"] >= OOS_MIN)].copy()
    tiers = [("1c", 0.0, 0.011), ("2c", 0.011, 0.021), ("3-5c", 0.021, 0.0501)]
    for tier, lo, hi in tiers:
        tdf = h90[(h90["spread"] >= lo - 1e-12) & (h90["spread"] <= hi + 1e-12)]
        for sport_key in SPORT_KEYS:
            sub = tdf if sport_key == "ALL" else tdf[tdf["sport"] == sport_key]
            if len(sub) == 0:
                continue
            formal = len(sub) >= MIN_N_FORMAL and sub["slate_date"].nunique() >= MIN_DATES_FORMAL
            res = log_taker_cell("G6_liquidity_tier_maker_taker", sub, sport_key, "h90",
                                 "TAKER_ROI", tier, "both", False, False, formal, seed,
                                 fold_note=f"spread_tier={tier}")
            if res:
                g6_cells.append({"tier": tier, "sport": sport_key, "n": res["point"]["n"],
                                 "roi": res["point"]["roi"]})
            seed += 1
    # G6 diagnostic: full 19-date panel spread tiers ALL
    h90_full = full[full["horizon"] == 90].copy()
    for tier, lo, hi in tiers:
        tdf = h90_full[(h90_full["spread"] >= lo - 1e-12) & (h90_full["spread"] <= hi + 1e-12)]
        log_taker_cell("G6_liquidity_tier_maker_taker", tdf, "ALL", "h90_full19",
                       "TAKER_ROI", tier, "both", False, False, False, seed,
                       fold_note=f"full 19-date panel robustness spread_tier={tier}")
        seed += 1
    # G6 diagnostic volume tier (zero vs positive volume) on OOS h90
    for vtier, mask in [("vol0", h90["volume"] <= 0), ("vol_pos", h90["volume"] > 0)]:
        tdf = h90[mask]
        for sport_key in SPORT_KEYS:
            sub = tdf if sport_key == "ALL" else tdf[tdf["sport"] == sport_key]
            if len(sub) < MIN_N_FORMAL or sub["slate_date"].nunique() < MIN_DATES_FORMAL:
                continue
            log_taker_cell("G6_liquidity_tier_maker_taker", sub, sport_key, "h90",
                           "TAKER_ROI", vtier, "both", False, False, False, seed,
                           fold_note=f"volume_tier={vtier}")
            seed += 1
    return {"g4_cells": g4_cells, "g6_cells": g6_cells}


# ------------------------------------------------------------------------------------
# G7 near-miss lines and inverse side (full F3 horizon 90)
# ------------------------------------------------------------------------------------
def paired_diff(near_df, main_df, value_col="hit", B=B_BOOT, seed=0):
    """Date-cluster bootstrap of mean(value)_near - mean(value)_main (paired by date)."""
    if len(near_df) == 0 or len(main_df) == 0:
        return None
    dates = sorted(set(near_df["slate_date"]) | set(main_df["slate_date"]))
    d_idx = {d: i for i, d in enumerate(dates)}
    C = len(dates)

    def sums(df):
        codes = df["slate_date"].map(d_idx).to_numpy()
        n = np.bincount(codes, minlength=C).astype(float)
        y = np.bincount(codes, weights=df[value_col].to_numpy(float), minlength=C)
        return n, y

    n_n, y_n = sums(near_df)
    n_m, y_m = sums(main_df)
    pn, pm = near_df[value_col].mean(), main_df[value_col].mean()
    diff = pn - pm
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n_nb, y_nb = n_n[idx].sum(1), y_n[idx].sum(1)
    n_mb, y_mb = n_m[idx].sum(1), y_m[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        db = np.where((n_nb > 0) & (n_mb > 0), y_nb / n_nb - y_mb / n_mb, np.nan)
    db = db[np.isfinite(db)]
    if len(db) == 0:
        return None
    ci = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
    p_lo = (np.sum(db <= 0) + 1) / (len(db) + 1)
    p_hi = (np.sum(db >= 0) + 1) / (len(db) + 1)
    p = float(min(1.0, 2 * min(p_lo, p_hi)))
    return {"n_near": int(len(near_df)), "n_main": int(len(main_df)),
            "hit_near": float(pn), "hit_main": float(pm), "diff": float(diff),
            "ci": ci, "p": p, "n_dates": int(C)}


def run_near_miss_inverse(full):
    h_all = full[full["horizon"] == 90].copy()
    h_all = h_all[h_all["line"].notna()].copy()
    key = ["slate_date", "rung_group", "side"]
    # main rung per ladder = highest volume (tie: open_interest, then line)
    hs = h_all.sort_values(key + ["volume", "open_interest", "line"])
    main_line = hs.groupby(key).tail(1)[key + ["line"]].rename(columns={"line": "main_line"})
    h = h_all.merge(main_line, on=key, how="left")
    # distinct rung lines per group
    lines = h[key + ["line"]].drop_duplicates().sort_values(key + ["line"]).reset_index(drop=True)
    lines["prev_line"] = lines.groupby(key)["line"].shift(1)
    lines["next_line"] = lines.groupby(key)["line"].shift(-1)
    main_rows = main_line.merge(lines[key + ["line", "prev_line", "next_line"]],
                                left_on=key + ["main_line"], right_on=key + ["line"], how="inner")
    n1 = main_rows[key + ["main_line"]].assign(adj_line=main_rows["prev_line"])
    n2 = main_rows[key + ["main_line"]].assign(adj_line=main_rows["next_line"])
    adj = pd.concat([n1, n2]).dropna(subset=["adj_line"])
    adj_idx = pd.MultiIndex.from_frame(adj[key + ["adj_line"]])
    h["is_adj"] = pd.MultiIndex.from_frame(h[key + ["line"]]).isin(adj_idx)
    h["role"] = np.where(h["line"] == h["main_line"], "main",
                         np.where(h["is_adj"], "near_miss", "other"))
    h["gap"] = h["hit"] - h["ask"]
    full_roles = h.copy()
    h = h[h["slate_date"] >= OOS_MIN].copy()  # formal cells = OOS test dates
    seed = 9000
    cells = {}
    for side in ["yes", "no"]:
        for role in ["main", "near_miss"]:
            sub = h[(h["side"] == side) & (h["role"] == role)]
            formal = len(sub) >= MIN_N_FORMAL and sub["slate_date"].nunique() >= MIN_DATES_FORMAL
            res = log_taker_cell("G7_near_miss_inverse_full_F3", sub, "ALL", "h90", "TAKER_ROI",
                                 "ALL35-95", side, role == "near_miss", side == "no", formal, seed,
                                 fold_note=f"rung_role={role} side={side}")
            if res:
                cells[f"{role}_{side}"] = res["point"]
            seed += 1
    h["gap"] = h["hit"] - h["ask"]
    for side in ["yes", "no"]:
        near = h[(h["side"] == side) & (h["role"] == "near_miss")]
        main = h[(h["side"] == side) & (h["role"] == "main")]
        pd_res = paired_diff(near, main, "hit", B=B_BOOT, seed=seed)
        if pd_res:
            ledger_row("V_formal", "G7_near_miss_inverse_full_F3", "ALL", "h90", "PAIRED_HIT_DIFF",
                       "ALL35-95", side, True, side == "no", len(near) + len(main),
                       pd_res["n_dates"], None, "hit_diff_near_minus_main", pd_res["diff"],
                       pd_res["ci"], pd_res["p"], True,
                       note=(f"n_near={pd_res['n_near']} hit_near={pd_res['hit_near']:.4f} "
                             f"n_main={pd_res['n_main']} hit_main={pd_res['hit_main']:.4f} "
                             f"side={side} NOTE price-level composition differs: main ask="
                             f"{main['ask'].mean():.4f} near ask={near['ask'].mean():.4f}"))
            cells[f"paired_diff_{side}"] = pd_res
        seed += 1
        pg_res = paired_diff(near, main, "gap", B=B_BOOT, seed=seed)
        if pg_res:
            ledger_row("V_formal", "G7_near_miss_inverse_full_F3", "ALL", "h90", "PAIRED_GAP_DIFF",
                       "ALL35-95", side, True, side == "no", len(near) + len(main),
                       pg_res["n_dates"], None, "gap_diff_near_minus_main", pg_res["diff"],
                       pg_res["ci"], pg_res["p"], True,
                       note=(f"n_near={pg_res['n_near']} gap_near_pp={100*pg_res['hit_near']:.2f} "
                             f"n_main={pg_res['n_main']} gap_main_pp={100*pg_res['hit_main']:.2f} "
                             f"diff_pp={100*pg_res['diff']:.2f} side={side} "
                             f"(gap = hit - ask, pre-fee; prices differ so hit diff is confounded)"))
            cells[f"paired_gap_diff_{side}"] = pg_res
        seed += 1
    # full 19-date panel robustness diagnostic: paired gap diff near vs main
    for side in ["yes", "no"]:
        nf = full_roles[(full_roles["side"] == side) & (full_roles["role"] == "near_miss")]
        mf = full_roles[(full_roles["side"] == side) & (full_roles["role"] == "main")]
        pg = paired_diff(nf, mf, "gap", B=B_BOOT, seed=seed)
        if pg:
            ledger_row("V_diag", "G7_near_miss_inverse_full_F3", "ALL", "h90_full19",
                       "PAIRED_GAP_DIFF", "ALL35-95", side, True, side == "no",
                       len(nf) + len(mf), pg["n_dates"], None, "gap_diff_near_minus_main",
                       pg["diff"], pg["ci"], pg["p"], False,
                       note=(f"full19 robustness gap_near_pp={100*pg['hit_near']:.2f} "
                             f"gap_main_pp={100*pg['hit_main']:.2f} diff_pp={100*pg['diff']:.2f} "
                             f"side={side}"))
        seed += 1
    # exact same-ticker inverse pair diagnostic (YES ask vs NO ask at same ticker/horizon)
    y = h[h["side"] == "yes"][["ticker", "ask", "bid", "hit", "slate_date", "gid"]].rename(
        columns={"ask": "ask_yes", "bid": "bid_yes", "hit": "hit_yes"})
    nn = h[h["side"] == "no"][["ticker", "ask", "bid", "hit"]].rename(
        columns={"ask": "ask_no", "bid": "bid_no", "hit": "hit_no"})
    pair = y.merge(nn, on="ticker", how="inner")
    if len(pair) > 0:
        pair_yes = pd.DataFrame({"hit": pair["hit_yes"], "ask": pair["ask_yes"],
                                 "slate_date": pair["slate_date"], "gid": pair["gid"]})
        # use taker_cell on synthetic dataframe with both outcomes? compute inverse-side ROI directly
        fee_y = mfs.taker_fee_ceil(pair["ask_yes"].to_numpy(float))
        fee_n = mfs.taker_fee_ceil(pair["ask_no"].to_numpy(float))
        roi_y = ((pair["hit_yes"] - pair["ask_yes"] - fee_y).sum() /
                 (pair["ask_yes"] + fee_y).sum())
        roi_n = ((pair["hit_no"] - pair["ask_no"] - fee_n).sum() /
                 (pair["ask_no"] + fee_n).sum())
        ledger_row("V_diag", "G7_near_miss_inverse_full_F3", "ALL", "h90", "EXACT_INVERSE",
                   "ALL35-95", "yes/no", False, True, len(pair), pair["slate_date"].nunique(),
                   pair["gid"].nunique(), "roi_pair_yes_vs_no", float(roi_y),
                   [None, None], None, False,
                   note=(f"paired_tickers={len(pair)} mean_ask_yes={pair['ask_yes'].mean():.4f} "
                         f"mean_ask_no={pair['ask_no'].mean():.4f} hit_yes={pair['hit_yes'].mean():.4f} "
                         f"hit_no={pair['hit_no'].mean():.4f} roi_yes={roi_y:.4f} roi_no={roi_n:.4f} "
                         f"hit_sum_unique={pair['hit_yes'].add(pair['hit_no']).nunique()}"))
        cells["exact_inverse_pair"] = {"n": int(len(pair)), "roi_yes": float(roi_y),
                                       "roi_no": float(roi_n),
                                       "mean_ask_yes": float(pair["ask_yes"].mean()),
                                       "mean_ask_no": float(pair["ask_no"].mean())}
    return cells


# ------------------------------------------------------------------------------------
# calibration table (OOS test dates pooled)
# ------------------------------------------------------------------------------------
def run_calibration(full):
    h90 = full[full["horizon"] == 90].copy()
    # OOS test dates = union of fold test windows (exclude first train-only dates <= 2026-12-08)
    oos = h90[h90["slate_date"] >= "2026-12-09"].copy()
    rows = []
    seed = 11000
    for side in ["yes", "no"]:
        for band, lo, hi in [("35-65", 0.35, 0.65), ("65-80", 0.65, 0.80), ("80-95", 0.80, 0.95)]:
            sub = oos[oos["side"] == side]
            sub = sub[(sub["ask"] > lo + 1e-12) & (sub["ask"] <= hi + 1e-12)]
            if len(sub) == 0:
                continue
            res = taker_cell(sub, seed=seed)
            p = res["point"]
            rows.append({"side": side, "band": band, "n": p["n"], "n_dates": p["n_dates"],
                         "mean_ask": p["mean_ask"], "hit": p["hit"], "gap_pp": 100 * p["gap"],
                         "roi_post_fee": p["roi"], "brier": p["brier"]})
            ledger_row("V_diag", "CAL_oos_ask_band", side, "h90", "CALIBRATION", band, side,
                       False, side == "no", p["n"], p["n_dates"], p["n_games"],
                       "roi_post_fee_flat1usd", p["roi"],
                       (res["ci_date"] or {}).get("roi_ci"),
                       (res["ci_date"] or {}).get("p_roi_le0"), False,
                       note=taker_note(res))
            seed += 1
    return rows, int(len(oos)), int(oos["slate_date"].nunique())


# ------------------------------------------------------------------------------------
def leakage_checks(full):
    h = full[full["horizon"] == 90].copy()
    checks = {}
    checks["max_slate_date"] = str(full["slate_date"].max())
    checks["cutoff"] = CUTOFF
    checks["all_dates_le_cutoff"] = bool((full["slate_date"] <= CUTOFF).all())
    checks["n_dates_entries"] = int(full["slate_date"].nunique())
    try:
        ps = json.loads((HERE / "full_f3_panel_summary.json").read_text())
        checks["n_legs_unique_sum_across_dates"] = ps.get("n_legs_unique_sum_across_dates")
        checks["n_dates_coverage"] = ps.get("n_dates")
    except Exception:
        checks["n_legs_unique_sum_across_dates"] = None
    checks["minutes_to_tip_positive_all"] = bool((full["minutes_to_tip"] > 0).all())
    checks["ask_valid_range_all"] = bool(((full["ask"] > 0) & (full["ask"] < 1) &
                                          (full["bid"] > 0) & (full["bid"] <= full["ask"])).all())
    checks["spread_0_5c_all"] = bool(((full["spread"] >= 0) & (full["spread"] <= 0.0500001)).all())
    checks["sides_yes_no_only"] = bool(set(full["side"].unique()) <= {"yes", "no"})
    checks["snapshot_ts_before_tip_all"] = bool(
        (pd.to_datetime(full["snapshot_ts_utc"], utc=True) <
         pd.to_datetime(full["game_start_utc"], utc=True)).all()) if "game_start_utc" in full.columns else None
    fold_ok = []
    for fname, tr_max, te_min, te_max in FOLDS:
        tr = h[h["slate_date"] <= tr_max]
        te = h[(h["slate_date"] >= te_min) & (h["slate_date"] <= te_max)]
        fold_ok.append({
            "fold": fname, "train_max_date": str(tr["slate_date"].max()),
            "test_min_date": str(te["slate_date"].min()),
            "test_max_date": str(te["slate_date"].max()),
            "chronological": bool(tr["slate_date"].max() < te["slate_date"].min()),
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "gid_overlap": int(len(set(tr["gid"]) & set(te["gid"]))),
            "train_dates": int(tr["slate_date"].nunique()),
            "test_dates": int(te["slate_date"].nunique()),
        })
    checks["folds"] = fold_ok
    checks["all_folds_chronological"] = all(x["chronological"] for x in fold_ok)
    checks["all_folds_gid_overlap_zero"] = all(x["gid_overlap"] == 0 for x in fold_ok)
    checks["synthetic_fair_used"] = False
    checks["et_dates_native"] = True
    return checks


def main():
    full = pd.read_parquet(PANEL, columns=[
        "slate_date", "sport", "side", "ticker", "gid", "series", "rung_group", "line",
        "horizon", "bid", "ask", "spread", "minutes_to_tip", "hit", "model_p", "future_min_ask",
        "fill_bid", "fill_1c", "L_bid", "L_1c", "L_mid", "yes_bid_size", "yes_ask_size",
        "volume", "open_interest", "prev_ask", "prev_spread", "first_spread", "quote_seq_pos",
        "snapshot_ts_utc", "game_start_utc", "ask_crosses_bid_pretip",
    ])
    full["slate_date"] = full["slate_date"].astype(str)
    full = full[full["slate_date"] <= CUTOFF].copy()
    # verify no synthetic fair column exists; real asks only
    assert "translated_main_fair" not in full.columns
    print("full panel rows", len(full), "dates", full["slate_date"].nunique(), flush=True)

    checks = leakage_checks(full)
    mres = run_maker_variants(full)
    print("maker variants done", len(LEDGER), flush=True)
    fres = run_feature_variants(full)
    print("feature variants done", len(LEDGER), flush=True)
    hres = run_horizon_liquidity(full)
    print("horizon/liquidity done", len(LEDGER), flush=True)
    nres = run_near_miss_inverse(full)
    print("near-miss done", len(LEDGER), flush=True)
    calib, n_oos, n_oos_dates = run_calibration(full)
    print("calibration done", len(LEDGER), flush=True)

    formal = finalize_ledger(HERE / "multiple_testing_ledger.csv")
    sig_q = [r for r in formal if r["q_bh"] is not None and r["q_bh"] <= ALPHA]
    sig_h = [r for r in formal if r["holm"] is not None and r["holm"] <= ALPHA]
    print("ledger rows", len(LEDGER), "formal", len(formal),
          "q<=.05", len(sig_q), "holm<=.05", len(sig_h), flush=True)

    summary = {
        "study_id": STUDY, "family": FAMILY, "cutoff": CUTOFF,
        "n_ledger_rows": int(len(LEDGER)),
        "n_formal_cells": int(len(formal)),
        "n_formal_q_bh_le_05": int(len(sig_q)),
        "n_formal_holm_le_05": int(len(sig_h)),
        "nominal_q_cells": [
            {k: r[k] for k in ["variant_id", "sport", "period", "band", "side", "n",
                               "stat_name", "stat", "ci_lo", "ci_hi", "p", "q_bh", "holm"]}
            for r in sig_q
        ],
        "leakage_checks": checks,
        "maker": mres,
        "features": fres,
        "horizons_liquidity": hres,
        "near_miss_inverse": nres,
        "calibration_oos": {"n_oos_rows": n_oos, "n_oos_dates": n_oos_dates, "rows": calib},
    }
    with open(HERE / "variant_results.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(json.dumps({k: summary[k] for k in
                      ["n_ledger_rows", "n_formal_cells", "n_formal_q_bh_le_05",
                       "n_formal_holm_le_05"]}, indent=2))


if __name__ == "__main__":
    main()
