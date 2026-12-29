#!/usr/bin/env python3
"""MR-79 (B-MKT-04): Early-Listing vs Near-Tip Kalshi Execution & CLV.
Strictly follows PREREG.md. Streams all 492 quote_time_log snapshots in low-memory batches,
attaches settled Kalshi outcomes from scratch cache, and runs paired game- and date-clustered
bootstraps (B=2000, seed=20261225) with BH-FDR and Holm-Bonferroni multiplicity control.
"""
import gc, glob, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting")
SCRATCH = Path("/tmp/mr_overnight_20261225")
OUT_JSON = BASE / "research/model_researcher/overnight_2026-12-25/mr79_results.json"

sys.path.insert(0, str(BASE / "research/model_continuous/quote_time_log"))
import score_quote_log as S

B = 2000
SEED = 20261225
COLS = [
    "snapshot_ts_utc", "sport", "series", "market_type", "game_key", "ticker", "side",
    "game_date_pt", "game_start_utc", "minutes_to_tip", "pregame",
    "bid", "ask", "ask_valid", "mid", "model_p", "model_age_min", "saturated",
    "volume", "open_interest"
]

def taker_fee(a):
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6)) / 100.0

def stream_horizon(fs, mode, batch_size=40):
    """
    mode='early': earliest valid pregame snapshot in [180, 1440] min before tip (largest minutes_to_tip)
    mode='early360': earliest valid pregame snapshot in [360, 1440] min before tip
    mode='close': closest to 30 min in [5, 60] min before tip (ties -> later snapshot)
    """
    acc = None
    for i in range(0, len(fs), batch_size):
        chunk = []
        for f in fs[i:i+batch_size]:
            df = pd.read_parquet(f, columns=COLS)
            df = df[(df.pregame == True) & (df.ask_valid == True)]
            if mode == "early":
                df = df[(df.minutes_to_tip >= 180.0) & (df.minutes_to_tip <= 1440.0)]
            elif mode == "early360":
                df = df[(df.minutes_to_tip >= 360.0) & (df.minutes_to_tip <= 1440.0)]
            elif mode == "close":
                df = df[(df.minutes_to_tip >= 5.0) & (df.minutes_to_tip <= 60.0)]
            if not df.empty:
                chunk.append(df)
        if not chunk:
            continue
        part = pd.concat(chunk, ignore_index=True)
        if acc is not None:
            part = pd.concat([acc, part], ignore_index=True)
        if mode in ("early", "early360"):
            # Earliest = largest minutes_to_tip, tie -> earliest snapshot_ts_utc
            part = part.sort_values(["ticker", "side", "minutes_to_tip", "snapshot_ts_utc"], ascending=[True, True, False, True])
        else:
            part["_dist"] = (part.minutes_to_tip - 30.0).abs()
            part = part.sort_values(["ticker", "side", "_dist", "snapshot_ts_utc"], ascending=[True, True, True, False])
            part = part.drop(columns="_dist")
        acc = part.drop_duplicates(["ticker", "side"], keep="first")
        del chunk, part
        gc.collect()
    return acc if acc is not None else pd.DataFrame(columns=COLS)

print("Streaming 492 snapshots for Early [180,1440], Early360 [360,1440], and Close [5,60]...")
fs = sorted(glob.glob(str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
df_e = stream_horizon(fs, "early")
df_c = stream_horizon(fs, "close")
df_e360 = stream_horizon(fs, "early360")
print(f"Loaded: E={len(df_e)}, E360={len(df_e360)}, C={len(df_c)}")

# Attach outcomes from scratch merged cache
res = S.load_results(SCRATCH / "merged_results_cache.jsonl")

def build_paired(early_df, close_df):
    m = early_df.merge(
        close_df[["ticker", "side", "minutes_to_tip", "bid", "ask", "mid", "model_p", "model_age_min", "volume", "open_interest"]],
        on=["ticker", "side"], suffixes=("_e", "_c"), how="inner"
    )
    m = S.attach_outcomes(m, res)
    m = m[m.outcome_state == "graded"].copy()
    m["fee_e"] = taker_fee(m.ask_e.values)
    m["fee_c"] = taker_fee(m.ask_c.values)
    m["cost_e"] = m.ask_e + m.fee_e
    m["cost_c"] = m.ask_c + m.fee_c
    m["pnl_e"] = m.y - m.cost_e
    m["pnl_c"] = m.y - m.cost_c
    m["clv"] = m.ask_c - m.ask_e  # positive = early ask cheaper than close ask
    m["spread_e"] = np.where((m.bid_e > 0) & (m.bid_e < m.ask_e), m.ask_e - m.bid_e, np.nan)
    m["spread_c"] = np.where((m.bid_c > 0) & (m.bid_c < m.ask_c), m.ask_c - m.bid_c, np.nan)
    m["d_spread"] = m.spread_e - m.spread_c
    m["brier_e"] = (m.ask_e - m.y) ** 2
    m["brier_c"] = (m.ask_c - m.y) ** 2
    m["d_brier"] = m.brier_e - m.brier_c  # negative = early ask better calibrated
    m["split"] = np.where(m.game_date_pt <= "2026-12-13", "early_half",
                 np.where(m.game_date_pt >= "2026-12-16", "late_holdout", "mid"))
    # Strict causal model flag at Early snapshot
    m["causal_model_e"] = m.model_p_e.notna() & (m.saturated != True) & (m.model_age_min_e.fillna(-1) >= 0)
    m["edge_e"] = np.where(m.causal_model_e, m.model_p_e - m.ask_e, np.nan)
    # Market family: prop vs game_line
    prop_series = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"}
    m["family"] = np.where(m.series.isin(prop_series), "prop", "game_line")
    return m

P = build_paired(df_e, df_c)
P360 = build_paired(df_e360, df_c)
print(f"Graded PAIRED rows: P(>=180m)={len(P)} (games={P.game_key.nunique()}, dates={P.game_date_pt.nunique()}), P360(>=360m)={len(P360)}")
print("Split counts (P):", P.split.value_counts().to_dict())
print("Date range (P):", P.game_date_pt.min(), "..", P.game_date_pt.max())

# Paired cluster bootstrap helper
def boot_paired_roi(df, cluster_col, B=B, seed=SEED):
    g = df.groupby(cluster_col)[["pnl_e", "cost_e", "pnl_c", "cost_c", "clv", "d_brier"]].agg(
        pnl_e=("pnl_e", "sum"), cost_e=("cost_e", "sum"),
        pnl_c=("pnl_c", "sum"), cost_c=("cost_c", "sum"),
        clv_s=("clv", "sum"), db_s=("d_brier", "sum"), n=("pnl_e", "count")
    )
    G = len(g)
    if G < 2:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    pe = g.pnl_e.values[idx].sum(1); ce = g.cost_e.values[idx].sum(1)
    pc = g.pnl_c.values[idx].sum(1); cc = g.cost_c.values[idx].sum(1)
    clv_m = g.clv_s.values[idx].sum(1) / g.n.values[idx].sum(1)
    db_m = g.db_s.values[idx].sum(1) / g.n.values[idx].sum(1)
    roi_e = pe / ce
    roi_c = pc / cc
    droi = roi_e - roi_c
    def ci_p(arr):
        lo, hi = np.percentile(arr, [2.5, 97.5])
        p = 2.0 * min((arr <= 0).mean(), (arr >= 0).mean())
        return [round(float(lo), 5), round(float(hi), 5)], round(float(min(1.0, p)), 5)
    re_ci, re_p = ci_p(roi_e * 100.0)
    rc_ci, _ = ci_p(roi_c * 100.0)
    dr_ci, dr_p = ci_p(droi * 100.0)
    clv_ci, clv_p = ci_p(clv_m * 100.0)  # in cents / pp
    db_ci, db_p = ci_p(db_m)
    return {
        "G": int(G),
        "roi_e_ci": re_ci, "p_roi_e": re_p,
        "roi_c_ci": rc_ci,
        "droi_ci": dr_ci, "p_droi": dr_p,
        "clv_pp_ci": clv_ci, "p_clv": clv_p,
        "d_brier_ci": db_ci, "p_d_brier": db_p,
    }

def eval_cell(df, label, is_primary=True):
    n = len(df)
    if n < 20 or df.game_key.nunique() < 3 or df.game_date_pt.nunique() < 2:
        return {"cell": label, "n": int(n), "games": int(df.game_key.nunique()), "dates": int(df.game_date_pt.nunique()), "skipped": True}
    roi_e = float(df.pnl_e.sum() / df.cost_e.sum() * 100.0)
    roi_c = float(df.pnl_c.sum() / df.cost_c.sum() * 100.0)
    droi = roi_e - roi_c
    bg = boot_paired_roi(df, "game_key")
    bd = boot_paired_roi(df, "game_date_pt")
    return {
        "cell": label, "primary": is_primary,
        "n": int(n), "games": int(df.game_key.nunique()), "dates": int(df.game_date_pt.nunique()),
        "mean_mtt_e_hr": round(float(df.minutes_to_tip_e.mean() / 60.0), 2),
        "mean_mtt_c_min": round(float(df.minutes_to_tip_c.mean()), 1),
        "hit_pct": round(float(df.y.mean() * 100.0), 2),
        "ask_e_pct": round(float(df.ask_e.mean() * 100.0), 2),
        "ask_c_pct": round(float(df.ask_c.mean() * 100.0), 2),
        "clv_pp": round(float(df.clv.mean() * 100.0), 3),
        "clv_g_ci": bg["clv_pp_ci"], "clv_d_ci": bd["clv_pp_ci"], "p_clv_d": bd["p_clv"],
        "spread_e_c": round(float(df.spread_e.mean() * 100.0), 2) if df.spread_e.notna().any() else None,
        "spread_c_c": round(float(df.spread_c.mean() * 100.0), 2) if df.spread_c.notna().any() else None,
        "d_brier": round(float(df.d_brier.mean()), 5),
        "d_brier_g_ci": bg["d_brier_ci"], "d_brier_d_ci": bd["d_brier_ci"],
        "roi_e_pct": round(roi_e, 3), "roi_e_g_ci": bg["roi_e_ci"], "roi_e_d_ci": bd["roi_e_ci"], "p_roi_e_g": bg["p_roi_e"], "p_roi_e_d": bd["p_roi_e"],
        "roi_c_pct": round(roi_c, 3),
        "droi_pct": round(droi, 3), "droi_g_ci": bg["droi_ci"], "droi_d_ci": bd["droi_ci"], "p_droi_g": bg["p_droi"], "p_droi_d": bd["p_droi"],
    }

cells = []
# H1: Unconditional all, early_half, late_holdout, plus E360
for sp_lbl, sub in [("H1_ALL", P), ("H1_EARLY_HALF", P[P.split=="early_half"]), ("H1_LATE_HOLDOUT", P[P.split=="late_holdout"]),
                    ("H1_E360_ALL", P360), ("H1_E360_LATE", P360[P360.split=="late_holdout"])]:
    cells.append(eval_cell(sub, sp_lbl, is_primary=True))

# H2: Strictly causal model-selected early execution
M = P[P.causal_model_e].copy()
for name, mask in [
    ("H2_EDGE_GE03_ALL", M.edge_e >= 0.03),
    ("H2_EDGE_GE03_EARLY", (M.edge_e >= 0.03) & (M.split == "early_half")),
    ("H2_EDGE_GE03_LATE", (M.edge_e >= 0.03) & (M.split == "late_holdout")),
    ("H2_EDGE_GE05_ALL", M.edge_e >= 0.05),
    ("H2_EDGE_GE05_EARLY", (M.edge_e >= 0.05) & (M.split == "early_half")),
    ("H2_EDGE_GE05_LATE", (M.edge_e >= 0.05) & (M.split == "late_holdout")),
    ("H2_EDGE_GE03_ASK80_ALL", (M.edge_e >= 0.03) & (M.ask_e >= 0.80)),
    ("H2_EDGE_GE03_ASK80_LATE", (M.edge_e >= 0.03) & (M.ask_e >= 0.80) & (M.split == "late_holdout")),
    ("H2_EDGE_LE_M05_ALL", M.edge_e <= -0.05),  # negative control: model says overpriced early
]:
    cells.append(eval_cell(M[mask], name, is_primary=True))

# H3: Sport x family and Ask-band stratification (all + late holdout)
for sp, fam in [("NBA", "prop"), ("NBA", "game_line"), ("NCAAB", "game_line"), ("NHL", "prop"), ("NHL", "game_line"), ("NFL", "game_line")]:
    sub = P[(P.sport == sp) & (P.family == fam)]
    cells.append(eval_cell(sub, f"H3_{sp}_{fam}_ALL", is_primary=False))
    cells.append(eval_cell(sub[sub.split == "late_holdout"], f"H3_{sp}_{fam}_LATE", is_primary=False))

for lo_a, hi_a, tag in [(0.05, 0.35, "05_35"), (0.35, 0.65, "35_65"), (0.65, 0.80, "65_80"), (0.80, 0.99, "80_99")]:
    sub = P[(P.ask_e >= lo_a) & (P.ask_e < hi_a)]
    cells.append(eval_cell(sub, f"H3_ASK_{tag}_ALL", is_primary=False))
    cells.append(eval_cell(sub[sub.split == "late_holdout"], f"H3_ASK_{tag}_LATE", is_primary=False))

# Multiplicity correction (BH-FDR & Holm) on p_droi_d and p_roi_e_d across non-skipped cells
valid_cells = [c for c in cells if not c.get("skipped")]
def add_mult(key_p, key_bh, key_holm):
    m = len(valid_cells)
    pvals = np.array([c[key_p] for c in valid_cells])
    order = np.argsort(pvals)
    # BH
    bh = np.empty(m)
    prev = 1.0
    for rank_rev in range(m - 1, -1, -1):
        idx = order[rank_rev]
        val = min(prev, pvals[idx] * m / (rank_rev + 1))
        bh[idx] = val
        prev = val
    # Holm
    holm = np.empty(m)
    prev = 0.0
    for rank in range(m):
        idx = order[rank]
        val = max(prev, min(1.0, pvals[idx] * (m - rank)))
        holm[idx] = val
        prev = val
    for i, c in enumerate(valid_cells):
        c[key_bh] = round(float(bh[i]), 5)
        c[key_holm] = round(float(holm[i]), 5)

add_mult("p_droi_d", "q_bh_droi_d", "q_holm_droi_d")
add_mult("p_roi_e_d", "q_bh_roi_e_d", "q_holm_roi_e_d")

print("\n=== MR-79 SUMMARY TABLE ===")
hdr = f"{'CELL':26s} {'n':>6s} {'g':>4s} {'d':>2s} {'CLV(pp)':>8s} {'sprE->C':>11s} {'dBrier':>9s} {'ROI_E%':>8s} {'ROI_C%':>8s} {'dROI%':>8s} {'dROI_date_CI':>20s} {'qBH_dROI':>8s}"
print(hdr)
print("-" * len(hdr))
for c in valid_cells:
    spr = f"{c['spread_e_c']:.1f}->{c['spread_c_c']:.1f}" if c['spread_e_c'] is not None and c['spread_c_c'] is not None else "n/a"
    dci = f"[{c['droi_d_ci'][0]:+.2f},{c['droi_d_ci'][1]:+.2f}]"
    print(f"{c['cell']:26s} {c['n']:6d} {c['games']:4d} {c['dates']:2d} {c['clv_pp']:+8.3f} {spr:>11s} {c['d_brier']:+9.5f} {c['roi_e_pct']:+8.2f} {c['roi_c_pct']:+8.2f} {c['droi_pct']:+8.2f} {dci:>20s} {c['q_bh_droi_d']:8.4f}")

# Promotion check
promoted = []
for c in valid_cells:
    if c["roi_e_pct"] > 0 and c["roi_e_g_ci"][0] > 0 and c["roi_e_d_ci"][0] > 0 and c["q_bh_roi_e_d"] <= 0.05:
        promoted.append(c["cell"])
print("\nCells passing positive early ROI promotion gate (both CIs > 0 & q_BH <= 0.05):", promoted)

out = {
    "experiment": "MR-79",
    "backlog_id": "B-MKT-04",
    "panel_n": int(len(P)),
    "panel_games": int(P.game_key.nunique()),
    "panel_dates": int(P.game_date_pt.nunique()),
    "date_range_pt": [str(P.game_date_pt.min()), str(P.game_date_pt.max())],
    "panel_e360_n": int(len(P360)),
    "promoted_cells": promoted,
    "cells": cells,
}
with open(OUT_JSON, "w") as f:
    json.dump(out, f, indent=2)
print("Saved:", OUT_JSON)
